"""Immutable study plan, provenance-checked jobs, held-out evaluation and resumable ledger."""
import argparse
from collections import Counter
import datetime
import gc
import hashlib
import json
import math
import os
from pathlib import Path
import shutil

from filtering import TASKS, audit, read_jsonl, write_new
from multiround import ARMS, make_bank, proposed, retain, schedule_for, initial_signature, cached_initial, generate_batch, run
from paired_update import source_inputs
from pilot import metrics

ROOT=Path(__file__).resolve().parents[1]


def canonical(value): return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def digest(value): return hashlib.sha256(canonical(value)).hexdigest()
def now(): return datetime.datetime.now(datetime.timezone.utc).isoformat()


def equal(a,b):
    if isinstance(a,dict): return a.keys()==b.keys() and all(equal(a[k],b[k]) for k in a)
    if isinstance(a,list): return len(a)==len(b) and all(equal(x,y) for x,y in zip(a,b))
    if isinstance(a,(int,float)) and isinstance(b,(int,float)): return math.isclose(a,b,abs_tol=1e-12,rel_tol=0)
    return a==b


def matrix(plan):
    jobs=[]
    for tier,frequencies,policies,arms in [
        ('core',plan['core_frequencies'],['current'],list(ARMS)),
        ('rotation',plan['rotation_frequencies'],['current'],list(ARMS)),
        ('retention',plan['retention_frequencies'],plan['retention_policies'],plan['retention_arms'])]:
        for seed in plan['training_seeds']:
            for weights in frequencies:
                for policy in policies:
                    name=f"s{seed}-q{''.join(map(str,weights))}-{policy}"
                    jobs.append({'id':name,'tier':tier,'seed':seed,'weights':weights,'retention':policy,'arms':arms})
    if len({j['id'] for j in jobs})!=len(jobs): raise ValueError('Duplicate planned job')
    return jobs


def code_hashes():
    files=list((ROOT/'code').glob('*.py'))+list((ROOT/'configs').glob('*.json'))+[ROOT/'requirements-pilot.txt']
    return {p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes().replace(b'\r\n',b'\n')).hexdigest() for p in sorted(files)}


def prepare(calibration, destination, plan_path):
    source,old,_,_,_,initial_sha=source_inputs(calibration)
    plan=json.loads(Path(plan_path).read_text())
    config=json.loads((ROOT/plan['training_config']).read_text())
    if plan['training_seeds']!=config['training_seeds'] or plan['evaluation_rounds']!=list(range(config['rounds']+1)):
        raise ValueError('Study seeds or rounds differ from training configuration')
    bank,capacity=make_bank(old,config['rounds'],config['bank_per_round_cell'],config['holdout_per_cell'],config['data_seed'])
    jobs=matrix(plan)
    for job in jobs:
        if job['weights'] not in config['frequency_weights']: raise ValueError('Unconfigured frequency')
        for r in range(1,config['rounds']+1): proposed(bank,r,job['weights'],config['candidates_per_round'])
    payload={'created_utc':now(),'test_viewed_at_lock':False,'plan':plan,'training_config':config,
             'source_config':source['config'],'source_question_bank_sha256':sha(Path(calibration)/'questions.jsonl'),
             'seed15_adapter_sha256':initial_sha,'bank_sha256':digest(bank),'capacity':capacity,
             'code_sha256':code_hashes(),'jobs':jobs}
    lock={'sha256':digest(payload),'payload':payload}
    dest=Path(destination);dest.mkdir(parents=True,exist_ok=False)
    write_new(dest/'protocol-lock.json',lock)
    write_new(dest/'questions.jsonl',bank,jsonl=True)
    write_new(dest/'training-config.json',config)
    write_new(dest/'suite.json',{'lock_sha256':lock['sha256'],'jobs':{},'test_viewed':False})
    event(dest,'protocol_frozen',lock_sha256=lock['sha256'],planned_jobs=len(jobs))
    return lock


def load_lock(directory, expected=None, check_code=True):
    root=Path(directory);lock=json.loads((root/'protocol-lock.json').read_text())
    if digest(lock['payload'])!=lock['sha256'] or (expected is not None and expected!=lock['sha256']):
        raise ValueError('Protocol fingerprint mismatch')
    if digest(read_jsonl(root/'questions.jsonl'))!=lock['payload']['bank_sha256']:
        raise ValueError('Locked question bank was changed')
    if json.loads((root/'training-config.json').read_text())!=lock['payload']['training_config']:
        raise ValueError('Locked training settings were changed')
    if check_code and code_hashes()!=lock['payload']['code_sha256']:
        raise ValueError('Source changed after locking; create a separately labelled study before any test evaluation')
    return lock


def event(root,kind,**fields):
    with (Path(root)/'events.jsonl').open('a',encoding='utf-8') as f:
        f.write(json.dumps({'utc':now(),'event':kind,**fields},allow_nan=False)+'\n');f.flush()


def evaluation_metrics(bank, rows, deployment_weights, proposal_weights):
    result=metrics(bank,rows);result['split']='test'
    result['weighted_accuracy']=sum(result['task_accuracy'][t]*w for t,w in zip(TASKS,deployment_weights))/sum(deployment_weights)
    rare=[t for t,w in zip(TASKS,proposal_weights) if w==min(proposal_weights)] if len(set(proposal_weights))>1 else []
    result['rare_tasks']=rare
    result['rare_task_accuracy']=sum(result['task_accuracy'][t] for t in rare)/len(rare) if rare else None
    return result


def validate_job_state(state,job,payload):
    if state['status'] not in ('complete','complete_with_infeasible_arms') or state['test_viewed'] is not False:
        raise ValueError('Expected completed selection-only training')
    if (state['seed'],state['frequency_weights'],state['retention'],state['rounds'],state['arms'])!=(job['seed'],job['weights'],job['retention'],payload['training_config']['rounds'],job['arms']):
        raise ValueError('Training job differs from frozen plan')
    expected={**payload['source_config'],**payload['training_config'],'seed':job['seed']}
    if state['config']!=expected: raise ValueError('Training hyperparameters differ from lock')


def audit_training(directory, calibration, job, payload):
    """Recompute checks without loading a model; includes terminated-arm accounting."""
    from pilot import pool_for
    path=Path(directory);source,old,_,_,_,_=source_inputs(calibration)
    state=json.loads((path/'run.json').read_text());validate_job_state(state,job,payload)
    bank=read_jsonl(path/'questions.jsonl');audit(bank,[])
    if digest(bank)!=payload['bank_sha256']: raise ValueError('Run used another bank')
    if set(state['trajectories'])!=set(job['arms']): raise ValueError('Missing or unexpected arm')
    selection_ids={q['prompt_id'] for q in bank if q['split']=='selection'}
    def check_selection(file,expected):
        rows=read_jsonl(file)
        if len(rows)!=len(selection_ids) or {r['prompt_id'] for r in rows}!=selection_ids or not equal(metrics(bank,rows),expected):
            raise ValueError('Selection metrics or IDs differ')
    check_selection(path/'frozen-selection.jsonl',state['frozen'])
    parts=json.loads((Path(calibration)/'partition.json').read_text());lookup={q['prompt_id']:q for q in old}
    seed_pool=[{**lookup[i],'answer':lookup[i]['target'],'origin_round':0,'origin':'seed_truth'} for i in parts['expanded_seed']]
    if state['initial_signature']!=initial_signature(source,parts['expanded_seed'],job['seed']): raise ValueError('Wrong initialization protocol')
    first=read_jsonl(path/'shared-initial-candidates.jsonl');cfg=state['config'];hashes={};infeasible=[]
    for arm,reports in state['trajectories'].items():
        history=[];parent=state['seed_adapter_sha256']
        if [r['round'] for r in reports]!=list(range(1,len(reports)+1)): raise ValueError('Missing intermediate round')
        if len(reports)!=state['rounds'] and reports[-1]['status']!='infeasible': raise ValueError('Incomplete arm marked complete')
        for report in reports:
            r=report['round'];p=path/arm/f'round-{r}'
            candidates=read_jsonl(p/'candidates.jsonl')
            ids={q['prompt_id'] for q in proposed(bank,r,job['weights'],cfg['candidates_per_round'])}
            if {q['prompt_id'] for q in candidates}!=ids or len(candidates)!=len(ids): raise ValueError('Candidate coverage mismatch')
            if any(row['arm']!=arm or row['round']!=r or row['seed']!=job['seed'] for row in candidates): raise ValueError('Wrong candidate metadata')
            if r==1 and candidates!=[{**row,'arm':arm} for row in first]: raise ValueError('Initial pools are not paired')
            if not equal(audit(bank,candidates),report['audit']): raise ValueError('Audit mismatch')
            if report['parent_adapter_sha256']!=parent: raise ValueError('Checkpoint chain mismatch')
            current,_=pool_for(arm,bank,candidates)
            current=[{**q,'origin_round':r,'origin':'oracle_truth' if arm=='oracle' else 'generated'} for q in current]
            pool=retain(current,history,job['retention'])
            missing=[t for t in TASKS if not any(q['task']==t for q in pool)]
            if report['status']=='infeasible':
                if pool and not (arm=='balanced_correct' and missing): raise ValueError('Unjustified infeasible arm')
                if report!=reports[-1] or report['missing_tasks']!=missing: raise ValueError('Invalid termination')
                infeasible.append({'arm':arm,'round':r,'missing_tasks':missing});break
            history=pool if job['retention']=='cumulative' else []
            count=cfg['update_steps']*cfg['micro_batch']*cfg['gradient_accumulation']
            schedule=schedule_for(pool,arm,count,job['seed']+r*1000,job['retention'],seed_pool)
            recorded=read_jsonl(p/'schedule.jsonl')
            if recorded!=[{k:q[k] for k in ('prompt_id','task','answer','origin','origin_round')} for q in schedule]: raise ValueError('Schedule mismatch')
            exposure=read_jsonl(p/'update/exposure.jsonl');stats=json.loads((p/'update/training.json').read_text())
            tokens=Counter()
            for e in exposure: tokens[e['task']]+=e['loss_tokens']
            if [e['prompt_id'] for e in exposure]!=[q['prompt_id'] for q in schedule]: raise ValueError('Exposure IDs differ')
            if len(exposure)!=count or stats!=report['training'] or stats['sample_exposure']!=dict(Counter(q['task'] for q in schedule)) or stats['loss_token_exposure']!=dict(tokens): raise ValueError('Exposure budget mismatch')
            if stats['unique_training_prompts']!=len({q['prompt_id'] for q in schedule}): raise ValueError('Unique exposure mismatch')
            if not equal(stats['repeat_fraction'],1-stats['unique_training_prompts']/count): raise ValueError('Repetition mismatch')
            if report['source_exposure']!=dict(Counter(f"{q['origin']}/round-{q['origin_round']}" for q in schedule)): raise ValueError('Origin mismatch')
            check_selection(p/'selection.jsonl',report['selection'])
            parent=sha(p/'update/adapter/adapter_model.safetensors')
            if parent!=report['adapter_sha256']: raise ValueError('Saved adapter mismatch')
            hashes[f'{arm}/{r}']=parent
    return {'verified':True,'test_decoded_during_training':False,'adapter_sha256':hashes,'infeasible':infeasible}


def save_initial_cache(root, calibration, directory, seed):
    root=Path(root);directory=Path(directory);cache=root/'initial'/f'seed-{seed}'
    state=json.loads((directory/'run.json').read_text())
    source,_,_,_,seed15,_=source_inputs(calibration)
    src=seed15 if seed==15 else directory/'initial/adapter'
    if cache.exists():
        _,h=cached_initial(cache,state['initial_signature'])
        if h!=state['seed_adapter_sha256']: raise ValueError('A seed has two different initial checkpoints')
    else:
        cache.mkdir(parents=True)
        shutil.copytree(src,cache/'adapter')
        write_new(cache/'metadata.json',{'seed':seed,'signature':state['initial_signature'],'adapter_sha256':sha(cache/'adapter/adapter_model.safetensors')})
    return cache


def evaluate(root,job,directory,cache,lock):
    root=Path(root);directory=Path(directory)
    load_lock(root,lock['sha256'])
    state=json.loads((directory/'run.json').read_text());validate_job_state(state,job,lock['payload'])
    bank=read_jsonl(directory/'questions.jsonl')
    if digest(bank)!=lock['payload']['bank_sha256']: raise ValueError('Evaluation bank mismatch')
    tests=[q for q in bank if q['split']=='test'];ids={q['prompt_id'] for q in tests}
    attempts=sorted(directory.glob('test-evaluation-*'))
    for attempt in reversed(attempts):
        metadata=attempt/'evaluation.json'
        if metadata.exists() and json.loads(metadata.read_text())['status']=='complete':
            verify_evaluation(attempt,bank,job,lock)
            return attempt
    dest=directory/f'test-evaluation-{len(attempts)+1:03d}';dest.mkdir()
    result={'status':'running','lock_sha256':lock['sha256'],'job':job['id'],'test_count':len(tests),'metrics':{},'predictions':{},'checkpoint_sha256':{}}
    def save(): (dest/'evaluation.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    save();event(root,'test_decode_started',job=job['id'],lock_sha256=lock['sha256'],evaluation=dest.relative_to(root).as_posix())
    try:
        import torch
        from transformers import AutoTokenizer,AutoModelForCausalLM,set_seed
        from peft import PeftModel
        cfg=state['config'];common={'revision':cfg['revision'],'trust_remote_code':False}
        tokenizer=AutoTokenizer.from_pretrained(cfg['model_name'],**common)
        if tokenizer.pad_token_id is None: tokenizer.pad_token=tokenizer.eos_token
        initial,h=cached_initial(cache,state['initial_signature'])
        if h!=state['seed_adapter_sha256']: raise ValueError('Frozen checkpoint differs')
        checkpoints=[('frozen',0,initial)]+[(arm,r['round'],directory/arm/f"round-{r['round']}"/'update/adapter') for arm,rs in state['trajectories'].items() for r in rs if r['status']=='complete']
        for arm,r,adapter in checkpoints:
            set_seed(job['seed'])
            model=PeftModel.from_pretrained(AutoModelForCausalLM.from_pretrained(cfg['model_name'],torch_dtype=torch.float32,**common).to('cuda'),adapter,is_trainable=False)
            name=f'{arm}-r{r}';file=dest/(name+'.jsonl')
            rows=generate_batch(model,tokenizer,tests,cfg,arm,r,file)
            if len(rows)!=len(ids) or {q['prompt_id'] for q in rows}!=ids: raise ValueError('Wrong test coverage')
            result['metrics'][name]=evaluation_metrics(bank,rows,lock['payload']['plan']['deployment_weights'],job['weights'])
            result['predictions'][file.name]=sha(file);result['checkpoint_sha256'][name]=sha(adapter/'adapter_model.safetensors')
            save();print('TEST_RESULT',job['id'],name,json.dumps(result['metrics'][name]),flush=True)
            del model;gc.collect();torch.cuda.empty_cache()
        result['status']='complete';save()
    except BaseException as error:
        result.update(status='failed',error_type=type(error).__name__,error=str(error));save();raise
    verify_evaluation(dest,bank,job,lock)
    event(root,'test_decode_complete',job=job['id'],evaluation=dest.relative_to(root).as_posix())
    return dest


def verify_evaluation(directory,bank,job,lock):
    directory=Path(directory);r=json.loads((directory/'evaluation.json').read_text())
    state=json.loads((directory.parent/'run.json').read_text())
    expected={'frozen-r0':state['seed_adapter_sha256'],**{f"{a}-r{x['round']}":x['adapter_sha256'] for a,rs in state['trajectories'].items() for x in rs if x['status']=='complete'}}
    if r['status']!='complete' or r['lock_sha256']!=lock['sha256'] or r['job']!=job['id'] or r['checkpoint_sha256']!=expected: raise ValueError('Evaluation provenance/round coverage mismatch')
    if set(r['metrics'])!=set(expected) or set(r['predictions'])!={n+'.jsonl' for n in expected}: raise ValueError('Missing test round')
    ids={q['prompt_id'] for q in bank if q['split']=='test'}
    if r['test_count']!=len(ids): raise ValueError('Wrong test size')
    for name,expected_sha in r['predictions'].items():
        p=directory/name;rows=read_jsonl(p)
        if sha(p)!=expected_sha or len(rows)!=len(ids) or {x['prompt_id'] for x in rows}!=ids: raise ValueError('Test predictions changed')
        key=Path(name).stem
        if not equal(evaluation_metrics(bank,rows,lock['payload']['plan']['deployment_weights'],job['weights']),r['metrics'][key]): raise ValueError('Test metrics mismatch')
    return True


def execute(root,calibration,expected,jobs=None):
    root=Path(root);lock=load_lock(root,expected);payload=lock['payload']
    if sha(Path(calibration)/'questions.jsonl')!=payload['source_question_bank_sha256']: raise ValueError('Initialization source changed')
    if source_inputs(calibration)[0]['config']!=payload['source_config']: raise ValueError('Initialization configuration changed')
    selected=[j for j in payload['jobs'] if jobs is None or j['id'] in jobs]
    if jobs is not None and {j['id'] for j in selected}!=set(jobs): raise ValueError('Unknown job requested')
    lease=root/'runner-lease.json'
    if lease.exists():
        previous=json.loads(lease.read_text())
        if previous['active']:
            try: os.kill(previous['pid'],0)
            except ProcessLookupError: pass
            else: raise RuntimeError('A study runner is still active; do not start another copy')
    lease.write_text(json.dumps({'active':True,'pid':os.getpid(),'utc':now()}))
    suite=json.loads((root/'suite.json').read_text())
    def save(): (root/'suite.json').write_text(json.dumps(suite,indent=2,allow_nan=False)+'\n')
    try:
        for job in selected:
            load_lock(root,expected)
            entries=suite['jobs'].setdefault(job['id'],[])
            complete=[e for e in entries if e['status']=='complete']
            if complete:
                e=complete[-1];d=root/e['directory'];audit_training(d,calibration,job,payload)
                verify_evaluation(root/e['evaluation'],read_jsonl(d/'questions.jsonl'),job,lock)
                print('SKIP_VERIFIED',job['id'],flush=True);continue
            existing=[e for e in entries if e.get('training_verified')]
            if existing:
                entry=existing[-1];directory=root/entry['directory']
            else:
                directory=root/'jobs'/job['id']/f'attempt-{len(entries)+1:03d}'
                entry={'status':'running','started_utc':now(),'directory':directory.relative_to(root).as_posix()}
                entries.append(entry);save();event(root,'job_started',job=job['id'],attempt=len(entries))
            try:
                cache=root/'initial'/f"seed-{job['seed']}"
                if not entry.get('training_verified'):
                    run(calibration,root/'training-config.json',directory,job['seed'],payload['training_config']['rounds'],job['weights'],job['retention'],cache if cache.exists() else None,job['arms'])
                    checks=audit_training(directory,calibration,job,payload)
                    write_new(directory/'training-verification.json',checks)
                    save_initial_cache(root,calibration,directory,job['seed'])
                    entry['training_verified']=True;save()
                else: audit_training(directory,calibration,job,payload)
                suite['test_viewed']=True;save()
                evaluation=evaluate(root,job,directory,cache,lock)
                entry.update(status='complete',evaluation=evaluation.relative_to(root).as_posix(),completed_utc=now())
                event(root,'job_complete',job=job['id']);save()
            except BaseException as error:
                entry.update(status='failed',error_type=type(error).__name__,error=str(error));event(root,'job_failed',job=job['id'],error_type=type(error).__name__);save();raise
    finally: lease.write_text(json.dumps({'active':False,'pid':os.getpid(),'utc':now()}))
    return suite


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='action',required=True)
    a=sub.add_parser('prepare');a.add_argument('--calibration',required=True);a.add_argument('--output',required=True);a.add_argument('--plan',default=str(ROOT/'configs/study.json'))
    a=sub.add_parser('run');a.add_argument('--study',required=True);a.add_argument('--calibration',required=True);a.add_argument('--lock-sha',required=True);a.add_argument('--jobs',nargs='+')
    a=p.parse_args()
    if a.action=='prepare': print('STUDY_LOCK',prepare(a.calibration,a.output,a.plan)['sha256'],flush=True)
    else: execute(a.study,a.calibration,a.lock_sha,a.jobs)
