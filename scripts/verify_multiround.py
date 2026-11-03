"""Recompute multi-round metrics, support, exact schedules and actual exposures."""
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import sys
sys.path.insert(0,sys.argv[2] if len(sys.argv)>2 else str(Path(__file__).resolve().parents[1]/'code'))
from filtering import TASKS, audit, read_jsonl
from multiround import proposed, retain, schedule_for
from pilot import metrics, pool_for


def equal(a,b):
    if isinstance(a,dict): return a.keys()==b.keys() and all(equal(a[k],b[k]) for k in a)
    if isinstance(a,list): return len(a)==len(b) and all(equal(x,y) for x,y in zip(a,b))
    if isinstance(a,(float,int)) and isinstance(b,(float,int)): return math.isclose(a,b,rel_tol=0,abs_tol=1e-12)
    return a==b


def verify(directory, calibration):
    directory=Path(directory);calibration=Path(calibration)
    state=json.loads((directory/'run.json').read_text())
    assert state['status']=='complete' and state['test_viewed'] is False
    questions=read_jsonl(directory/'questions.jsonl');audit(questions,[])
    old=read_jsonl(calibration/'questions.jsonl')
    assert not {q['prompt_id'] for q in questions}&{q['prompt_id'] for q in old}
    selection_ids={q['prompt_id'] for q in questions if q['split']=='selection'}
    first=read_jsonl(directory/'shared-initial-candidates.jsonl')
    frozen=read_jsonl(directory/'frozen-selection.jsonl')
    assert {r['prompt_id'] for r in frozen}==selection_ids and len(frozen)==len(selection_ids)
    assert metrics(questions,frozen)==state['frozen']
    parts=json.loads((calibration/'partition.json').read_text())
    lookup={q['prompt_id']:q for q in old}
    seed_pool=[{**lookup[i],'answer':lookup[i]['target'],'origin_round':0,'origin':'seed_truth'} for i in parts['expanded_seed']]
    config=state['config'];hashes={};summaries={}
    for arm,trajectory in state['trajectories'].items():
        history=[];summaries[arm]=[]
        for report in trajectory:
            r=report['round'];path=directory/arm/f'round-{r}'
            candidates=read_jsonl(path/'candidates.jsonl')
            ids={q['prompt_id'] for q in proposed(questions,r,state['frequency_weights'],config['candidates_per_round'])}
            assert {row['prompt_id'] for row in candidates}==ids and len(candidates)==len(ids)
            assert all(row['arm']==arm and row['round']==r for row in candidates)
            if r==1: assert [{**row,'arm':arm} for row in first]==candidates
            assert equal(audit(questions,candidates),report['audit'])
            assert report['audit']==json.loads((path/'audit.json').read_text())
            current,_=pool_for(arm,questions,candidates)
            current=[{**q,'origin_round':r,'origin':'generated' if arm!='oracle' else 'oracle_truth'} for q in current]
            pool=retain(current,history,state['retention'])
            history=pool if state['retention']=='cumulative' else []
            count=config['update_steps']*config['micro_batch']*config['gradient_accumulation']
            expected=schedule_for(pool,arm,count,state['seed']+r*1000,state['retention'],seed_pool)
            schedule=read_jsonl(path/'schedule.jsonl')
            assert schedule==[{k:q[k] for k in ('prompt_id','task','answer','origin','origin_round')} for q in expected]
            exposure=read_jsonl(path/'update/exposure.jsonl')
            assert [e['prompt_id'] for e in exposure]==[q['prompt_id'] for q in schedule]
            stats=report['training']
            assert stats==json.loads((path/'update/training.json').read_text())
            assert dict(Counter(q['task'] for q in schedule))==stats['sample_exposure']
            tokens=Counter()
            for e in exposure: tokens[e['task']]+=e['loss_tokens']
            assert dict(tokens)==stats['loss_token_exposure']
            assert stats['repeat_fraction']==1-len({q['prompt_id'] for q in schedule})/count
            assert len(exposure)==count
            evaluated=read_jsonl(path/'selection.jsonl')
            assert len(evaluated)==len(selection_ids) and {e['prompt_id'] for e in evaluated}==selection_ids
            assert metrics(questions,evaluated)==report['selection']
            h=hashlib.sha256((path/'update/adapter/adapter_model.safetensors').read_bytes()).hexdigest()
            assert h==report['adapter_sha256'];hashes[f'{arm}/{r}']=h
            cells=report['audit']['groups'][0]['cells']
            summaries[arm].append({'round':r,'selection':report['selection'],
                'accepted_by_task':{t:sum(c['accepted'] for c in cells if c['task']==t) for t in TASKS},
                'task_tv':report['audit']['groups'][0]['tv_tasks_accepted_vs_proposed'],
                'sample_exposure':stats['sample_exposure'],'loss_token_exposure':stats['loss_token_exposure'],
                'unique_training_prompts':stats['unique_training_prompts'],'repeat_fraction':stats['repeat_fraction']})
    assert len(set(hashes.values()))==len(hashes)
    return {'verified':True,'test_viewed':False,'seed':state['seed'],'rounds':state['rounds'],
            'frozen':state['frozen'],'trajectories':summaries,'adapter_sha256':hashes,
            'config':config,'wall_seconds':state['wall_seconds'],
            'checks':['all evaluation IDs selection-only','old/new ID disjointness','same initial candidate predictions',
                      'round-specific candidate IDs','audit recomputation','exact retention and sampling schedules',
                      'actual sample/token exposure','selection recomputation','distinct saved adapter hashes']}


if __name__=='__main__':
    root=Path(sys.argv[1])
    calibration=Path(sys.argv[3]) if len(sys.argv)>3 else root.parent/'restored-oracle/calibration-source'
    result=verify(root,calibration)
    print('VERIFIED_MULTIrOUND_JSON '+json.dumps(result,allow_nan=False))
