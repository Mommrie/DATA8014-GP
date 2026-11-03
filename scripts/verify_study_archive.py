"""Verify a full or chunked study ZIP, then recompute training and held-out outcomes."""
import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import sys
import zipfile
from archive_study import file_sha, ROOT
sys.path.insert(0,str(ROOT/'code'))
from study import load_lock, audit_training, verify_evaluation
from multiround import cached_initial
from filtering import read_jsonl


def entry_sha(z,name):
    h=hashlib.sha256()
    with z.open(name) as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()


def unpack(archive,destination,expected_sha):
    archive=Path(archive);destination=Path(destination)
    if file_sha(archive)!=expected_sha: raise ValueError('Download SHA mismatch')
    with zipfile.ZipFile(archive) as z:
        infos=z.infolist()
        if len(infos)>10000 or sum(i.file_size for i in infos)>500_000_000: raise ValueError('Archive exceeds explicit verification size limit; use per-job chunks')
        manifest=json.loads(z.read('manifest.json'))
        expected={'results/'+n for n in manifest['result_sha256']}|{'source.zip','source-manifest.json','manifest.json'}
        if set(z.namelist())!=expected or len(infos)!=len(expected): raise ValueError('Unexpected or duplicate ZIP members')
        for n,h in manifest['result_sha256'].items():
            if entry_sha(z,'results/'+n)!=h: raise ValueError('Result hash mismatch: '+n)
        if entry_sha(z,'source.zip')!=manifest['source_sha256']: raise ValueError('Source archive hash mismatch')
        source_manifest=json.loads(z.read('source-manifest.json'))
        with zipfile.ZipFile(io.BytesIO(z.read('source.zip'))) as s:
            if set(s.namelist())!=set(source_manifest): raise ValueError('Source file list mismatch')
            for n,h in source_manifest.items():
                if entry_sha(s,n)!=h: raise ValueError('Source file hash mismatch')
        for info in infos:
            name=info.filename;parts=PurePosixPath(name)
            if parts.is_absolute() or '..' in parts.parts or ':' in name or '\\' in name or (info.external_attr>>16)&0o170000==0o120000: raise ValueError('Unsafe ZIP path')
            p=destination/name
            if p.exists():
                if file_sha(p)!=entry_sha(z,name):
                    # Shared source/manifest copies differ between per-job chunks;
                    # each stays beside its archive-specific provenance directory.
                    if name not in ('manifest.json',): raise ValueError('Refuse to replace existing different file: '+name)
                    p=destination/'chunk-manifests'/(archive.stem+'.json')
                    if p.exists(): raise ValueError('Chunk manifest already exists')
                else:continue
            p.parent.mkdir(parents=True,exist_ok=True)
            with z.open(name) as src,p.open('xb') as dst:
                for chunk in iter(lambda:src.read(1024*1024),b''):dst.write(chunk)
    return len(manifest['result_sha256'])


def verify(root,calibration):
    root=Path(root);lock=load_lock(root,check_code=False);suite=json.loads((root/'suite.json').read_text())
    if suite['lock_sha256']!=lock['sha256']: raise ValueError('Ledger lock mismatch')
    source_file=root.parent.parent/'source-manifest.json'
    if source_file.exists():
        source_manifest=json.loads(source_file.read_text())
        if any(source_manifest.get(n)!=h for n,h in lock['payload']['code_sha256'].items()): raise ValueError('Archived source differs from frozen protocol')
    else:
        from study import code_hashes
        if code_hashes()!=lock['payload']['code_sha256']: raise ValueError('Local verification code differs from frozen protocol')
    expected=lock['payload']['source_config']
    for file in list((root/'initial').rglob('adapter_config.json'))+list((root/'jobs').rglob('adapter_config.json')):
        c=json.loads(file.read_text())
        if c['r']!=expected['lora_rank'] or c['lora_alpha']!=expected['lora_alpha'] or c['lora_dropout']!=0 or set(c['target_modules'])!={'q_proj','v_proj'} or c['task_type']!='CAUSAL_LM':
            raise ValueError('Saved LoRA configuration differs from locked initialization: '+str(file))
    checked=[];initials={};paired_initial_pools={};frozen_predictions={}
    for job in lock['payload']['jobs']:
        entries=suite['jobs'].get(job['id'],[])
        for e in entries:
            if e['status']!='complete': continue
            p=root/e['directory'];audit_training(p,calibration,job,lock['payload'])
            verify_evaluation(root/e['evaluation'],read_jsonl(p/'questions.jsonl'),job,lock)
            state=json.loads((p/'run.json').read_text())
            _,initial_sha=cached_initial(root/'initial'/f"seed-{job['seed']}",state['initial_signature'])
            if initial_sha!=state['seed_adapter_sha256']:raise ValueError('Archived initial weights differ from training')
            if job['seed'] in initials and initials[job['seed']]!=initial_sha:raise ValueError('Same seed used inconsistent initial weights')
            initials[job['seed']]=initial_sha
            key=(job['seed'],tuple(job['weights']))
            pool_sha=file_sha(p/'shared-initial-candidates.jsonl')
            if key in paired_initial_pools and paired_initial_pools[key]!=pool_sha:raise ValueError('Same initial model/frequency did not reproduce the paired candidate pool')
            paired_initial_pools[key]=pool_sha
            frozen_sha=file_sha(root/e['evaluation']/'frozen-r0.jsonl')
            if job['seed'] in frozen_predictions and frozen_predictions[job['seed']]!=frozen_sha:raise ValueError('Frozen test predictions differ within a seed')
            frozen_predictions[job['seed']]=frozen_sha
            checked.append(job['id'])
    events=read_jsonl(root/'events.jsonl')
    if not events or events[0]['event']!='protocol_frozen':raise ValueError('Missing freeze event')
    if suite['test_viewed'] and not any(e['event']=='test_decode_started' for e in events):raise ValueError('Missing test-access event')
    return {'verified':True,'frozen_source_verified':True,'lock_sha256':lock['sha256'],'test_viewed':suite['test_viewed'],
            'completed_jobs_verified':checked,'planned_jobs':len(lock['payload']['jobs']),
            'initial_adapter_sha256':initials,'same_seed_initial_and_frozen_predictions_verified':True}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--archive');p.add_argument('--sha256');p.add_argument('--output');p.add_argument('--study');p.add_argument('--calibration',required=True)
    a=p.parse_args()
    if a.archive:
        if not a.sha256 or not a.output: p.error('--archive requires --sha256 and --output')
        dest=Path(a.output)
        if dest.exists():p.error('Use a new output directory')
        count=unpack(a.archive,dest,a.sha256);print('ARCHIVE_FILES',count)
        root=dest/'results/study'
    else:root=Path(a.study)
    print(json.dumps(verify(root,a.calibration),indent=2))
