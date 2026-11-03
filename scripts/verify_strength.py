"""Independently verify the downloaded 2026-10-30 nested strength archive."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
from verify_calibration import unpack, equal
from filtering import read_jsonl, audit
from pilot import metrics, pool_for, sample_schedule


def verify(destination):
    dest = Path(destination)
    low = dest/'low/results/paired-low-lr'
    oracle = dest/'oracle/results/oracle-diagnostic'
    high = dest.parent/'paired-a100-20261030/results/paired'
    states = [json.loads((p/'run.json').read_text()) for p in (low, oracle, high)]
    assert all(s['status']=='complete' and s['test_viewed'] is False for s in states)
    low_state, grid, high_state = states
    questions = read_jsonl(low/'questions.jsonl')
    candidates = read_jsonl(low/'source-candidates.jsonl')
    assert candidates == read_jsonl(high/'source-candidates.jsonl')
    assert equal(audit(questions, candidates), json.loads((low/'audit.json').read_text()))
    hashes = {}
    for arm in ['frozen','oracle','unfiltered','pooled_correct','balanced_correct']:
        assert equal(metrics(questions,read_jsonl(low/(arm+'-selection.jsonl'))),low_state['metrics'][arm])
        if arm=='frozen': continue
        rows = read_jsonl(low/arm/'exposure.jsonl')
        assert rows == read_jsonl(high/arm/'exposure.jsonl')
        training = low_state['training'][arm]
        assert len(rows)==training['optimizer_updates']*training['effective_batch']
        assert dict(Counter(r['task'] for r in rows))==training['sample_exposure']
        tokens=Counter()
        for r in rows: tokens[r['task']]+=r['loss_tokens']
        assert dict(tokens)==training['loss_token_exposure']
        hashes[arm]=hashlib.sha256((low/arm/'adapter/adapter_model.safetensors').read_bytes()).hexdigest()
    assert len(set(hashes.values()))==4
    full=sample_schedule(pool_for('oracle',questions,candidates)[0],'oracle',320,15)
    ids=[q['prompt_id'] for q in full]
    for name,report in grid['conditions'].items():
        path=oracle/name
        for label in ['selection','candidate_diagnostic']:
            result=metrics(questions,read_jsonl(path/(label+'.jsonl')))
            if label=='candidate_diagnostic': result['split']='train_candidate_diagnostic'
            assert equal(result,report[label])
        exposure_path=(high/'oracle' if report['reused_checkpoint'] else path)/'exposure.jsonl'
        assert [r['prompt_id'] for r in read_jsonl(exposure_path)]==ids[:report['updates']*8]
    assert hashes['oracle']==hashlib.sha256((oracle/'lr5e-05_s40/adapter/adapter_model.safetensors').read_bytes()).hexdigest()
    result={'verified':True,'test_viewed':False,'adapter_sha256':hashes,
            'checks':['nested manifests and source hashes','selection and candidate metrics',
                      'audit','exact high/low exposure match','nested oracle schedules','oracle weight replay']}
    (dest/'verification.json').write_text(json.dumps(result,indent=2)+'\n')
    return result


if __name__=='__main__':
    # Already-extracted archive or fresh archive + new destination.
    if len(sys.argv)==3:
        data=Path(sys.argv[1]).read_bytes()
        assert hashlib.sha256(data).hexdigest()=='41df17a85199b67b08d29498c900a9ea898f5a81ec64b60f98ce0fff35dbb6e3'
        dest=Path(sys.argv[2]); assert not dest.exists()
        assert unpack(data,dest/'low')==39
        assert unpack((dest/'low/results/prior-oracle-diagnostic.zip').read_bytes(),dest/'oracle')==62
    else: dest=Path(sys.argv[1])
    print(json.dumps(verify(dest),indent=2))
