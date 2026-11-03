"""Verify and archive the combined calibration download without deleting its source."""
from collections import Counter
import hashlib
import io
import json
import math
from pathlib import Path, PurePosixPath
import shutil
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'code'))
from filtering import read_jsonl, audit
from pilot import metrics


def equal(a,b):
    if isinstance(a,dict):
        return a.keys()==b.keys() and all(equal(a[k],b[k]) for k in a)
    if isinstance(a,list):
        return len(a)==len(b) and all(equal(x,y) for x,y in zip(a,b))
    if isinstance(a,(int,float)) and isinstance(b,(int,float)):
        return math.isclose(a,b,rel_tol=0,abs_tol=1e-12)
    return a==b


def unpack(data, destination):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        assert z.testzip() is None
        manifest=json.loads(z.read('manifest.json'))
        expected={'results/'+n for n in manifest['result_sha256']} | {'source.zip','source-manifest.json','manifest.json'}
        assert set(z.namelist())==expected and len(z.namelist())==len(expected)
        assert sum(i.file_size for i in z.infolist()) < 100_000_000
        for n,h in manifest['result_sha256'].items():
            assert hashlib.sha256(z.read('results/'+n)).hexdigest()==h,n
        assert hashlib.sha256(z.read('source.zip')).hexdigest()==manifest['source_sha256']
        with zipfile.ZipFile(io.BytesIO(z.read('source.zip'))) as s:
            for n,h in json.loads(z.read('source-manifest.json')).items():
                assert hashlib.sha256(s.read(n)).hexdigest()==h,n
        for name in z.namelist():
            path=PurePosixPath(name)
            assert not path.is_absolute() and '..' not in path.parts and ':' not in name
            p=destination/name
            p.parent.mkdir(parents=True,exist_ok=True)
            with p.open('xb') as f:f.write(z.read(name))
    return len(manifest['result_sha256'])


def verify_run(directory):
    state=json.loads((directory/'run.json').read_text())
    assert state['status']=='complete' and state['test_viewed'] is False
    questions=read_jsonl(directory/'questions.jsonl')
    audit(questions,[])
    parts=json.loads((directory/'partition.json').read_text())
    for a,b in [('expanded_seed','candidate'),('expanded_seed','selection'),('candidate','selection')]:
        assert not set(parts[a]) & set(parts[b])
    hashes={}
    for name, report in state['conditions'].items():
        p=directory/name
        for split in ['selection','seed_diagnostic']:
            rows=read_jsonl(p/(split+'.jsonl'))
            assert len(rows)==len(parts[split]) and {r['prompt_id'] for r in rows}==set(parts[split])
            result=metrics(questions,rows)
            result['split']='selection' if split=='selection' else 'train_seed_diagnostic'
            assert equal(result,report[split])
        candidates=read_jsonl(p/'candidate.jsonl')
        assert {r['prompt_id'] for r in candidates}==set(parts['candidate'])
        result=audit(questions,candidates)
        assert equal(result,json.loads((p/'audit.json').read_text()))
        counts={t:sum(c['accepted'] for c in result['groups'][0]['cells'] if c['task']==t) for t in ['reverse','sort','add','count']}
        assert counts==report['readiness']['accepted_by_task']
        exposure=read_jsonl(p/'exposure.jsonl'); training=json.loads((p/'training.json').read_text())
        assert dict(Counter(r['task'] for r in exposure))==training['sample_exposure']
        tokens=Counter()
        for r in exposure:tokens[r['task']]+=r['loss_tokens']
        assert dict(tokens)==training['loss_token_exposure']
        assert len(exposure)==training['optimizer_updates']*training['effective_batch']
        allowed=set(parts['seed' if name=='more_steps' else 'expanded_seed'])
        assert all(r['prompt_id'] in allowed for r in exposure)
        hashes[name]=hashlib.sha256((p/'adapter/adapter_model.safetensors').read_bytes()).hexdigest()
    return hashes


if __name__=='__main__':
    source=Path(sys.argv[1]); dest=Path(sys.argv[2]); assert not dest.exists()
    content=source.read_bytes()
    assert hashlib.sha256(content).hexdigest()=='b2d5a1a171046ea5d6b6bd5d1223c4f888e4290290e6cd0d92b98bee4fdd1725'
    outer=unpack(content,dest/'short')
    inner=unpack((dest/'short/results/prior-calibration.zip').read_bytes(),dest/'raw')
    hashes={**verify_run(dest/'raw/results/calibration'),**verify_run(dest/'short/results/calibration-short')}
    assert len(set(hashes.values()))==3
    shutil.copyfile(source,dest/'export.zip')
    result={'verified':True,'outer_result_files':outer,'inner_result_files':inner,'adapter_sha256':hashes}
    with (dest/'verification.json').open('x') as f:json.dump(result,f,indent=2)
    with (dest/'README.md').open('x',encoding='utf-8') as f:f.write('# 校准归档\n\n`raw/`含原长度两个条件；`short/`含短字符串条件，均保留源码、manifest、原始输出与adapter。`verification.json`记录独立复核结果。原下载件保留不动。\n')
    print(json.dumps(result,indent=2))
