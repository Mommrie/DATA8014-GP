"""Fresh-prompt, arm-specific multi-round self-training; selection-only by default."""
import argparse
from collections import Counter
import gc
import hashlib
import itertools
import json
from pathlib import Path
import random
import time

from filtering import TASKS, audit, prompt_id, target, read_jsonl, write_new
from paired_update import source_inputs
from pilot import pool_for, sample_schedule, train, metrics

INSTRUCTIONS = dict(reverse='Reverse this string', sort='Sort these characters in ascending alphabetical order',
                    add='Add these two non-negative integers', count='Count occurrences of the character a in this string')
ARMS=('oracle','unfiltered','pooled_correct','balanced_correct')


def initial_signature(source, prompt_ids, seed):
    keys=('model_name','revision','lora_rank','lora_alpha','micro_batch','gradient_accumulation','learning_rate','max_sequence_tokens')
    value={'seed':seed,'steps':480,'prompt_ids':sorted(prompt_ids),
           'config':{k:source['config'][k] for k in keys}}
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def cached_initial(directory, signature):
    directory=Path(directory)
    metadata=json.loads((directory/'metadata.json').read_text())
    digest=hashlib.sha256((directory/'adapter/adapter_model.safetensors').read_bytes()).hexdigest()
    if metadata['signature']!=signature or metadata['adapter_sha256']!=digest:
        raise ValueError('Cached initial checkpoint provenance mismatch')
    return directory/'adapter',digest


def make_bank(excluded, rounds=4, per_round_cell=128, holdout_cell=64, seed=8014151102):
    """Allocate all finite easy-string capacity before sampling, with no rejection loop."""
    if any(type(n) is not int or n<1 for n in (rounds,per_round_cell,holdout_cell)):
        raise ValueError('Positive integer bank sizes required')
    rng=random.Random(seed)
    seen={q['prompt_id'] for q in excluded}
    rows=[]; capacity=[]
    need=rounds*per_round_cell+2*holdout_cell
    for task in TASKS:
        for difficulty in ('easy','hard'):
            short=task in ('reverse','sort') and difficulty=='easy'
            if short:
                available=[''.join(v) for n in (3,4) for v in itertools.product('abcdef',repeat=n)
                           if prompt_id(task,''.join(v)) not in seen]
                if len(available)<need:
                    raise ValueError(f'{task}/{difficulty}: need {need}, available {len(available)}')
                # Uniform unused strings across the finite domain. Allocate one random
                # permutation to all splits so early rounds cannot exhaust length 3.
                rng.shuffle(available)
                values=available[:need]
                capacity.append({'task':task,'difficulty':difficulty,'available':len(available),'requested':need})
            else:
                values=[]
                # Bound all other rejection sampling and fail explicitly rather than hang.
                for _ in range(need*100):
                    if task=='add':
                        lo,hi=(0,99) if difficulty=='easy' else (100,9999)
                        value=f'{rng.randint(lo,hi)}+{rng.randint(lo,hi)}'
                    else:
                        lo,hi=((5,7) if difficulty=='hard' else (3,4)) if task in ('reverse','sort') else ((5,7) if difficulty=='easy' else (10,14))
                        value=''.join(rng.choices('abcdef',k=rng.randint(lo,hi)))
                    key=prompt_id(task,value)
                    if key in seen: continue
                    seen.add(key); values.append(value)
                    if len(values)==need: break
                if len(values)!=need: raise ValueError('Bank sampling exhausted its attempt budget')
            for i,value in enumerate(values):
                split='train' if i<rounds*per_round_cell else ('selection' if i<rounds*per_round_cell+holdout_cell else 'test')
                rows.append({'prompt_id':prompt_id(task,value),'input':value,'target':target(task,value),
                             'prompt':INSTRUCTIONS[task]+': '+value+'\nOutput only the answer, with no explanation.',
                             'task':task,'difficulty':difficulty,'split':split,
                             'bank_round':i//per_round_cell+1 if split=='train' else None})
    audit(rows,[])
    assert not {q['prompt_id'] for q in rows}&{q['prompt_id'] for q in excluded}
    return rows,capacity


def proposed(bank, round_id, weights, count=512):
    if len(weights)!=4 or any(type(x) is not int or x<1 for x in weights):
        raise ValueError('Four positive integer frequency weights required')
    total=sum(weights)
    if any(count*w%(2*total) for w in weights): raise ValueError('Budget must permit exact task/difficulty allocation')
    result=[]
    for task,w in zip(TASKS,weights):
        for difficulty in ('easy','hard'):
            pool=[q for q in bank if q['split']=='train' and q['bank_round']==round_id and q['task']==task and q['difficulty']==difficulty]
            n=count*w//(2*total)
            if len(pool)<n: raise ValueError('Insufficient round capacity')
            result.extend(pool[:n])
    if len(result)!=count: raise ValueError('Wrong candidate budget')
    return result


def retain(current, history, policy, seed_pool=()):
    if policy not in ('current','cumulative','replay'): raise ValueError('Unknown retention policy')
    rows=history+current if policy=='cumulative' else current
    unique={}
    for q in rows: unique.setdefault((q['prompt_id'],q['answer']),q)
    # Replay is sampled explicitly later; never silently changes current pool support.
    return list(unique.values())


def schedule_for(pool, arm, count, seed, policy, seed_pool):
    if policy!='replay': return sample_schedule(pool,arm,count,seed)
    if count%16: raise ValueError('25% balanced replay requires budget divisible by 16')
    generated=sample_schedule(pool,arm,count*3//4,seed)
    replay=sample_schedule(seed_pool,'balanced_correct',count//4,seed+1)
    result=generated+replay
    random.Random(seed+2).shuffle(result)
    return result


def generate_batch(model, tokenizer, questions, config, arm, round_id, destination):
    import torch
    model.eval(); rows=[]; started=time.perf_counter()
    original_padding=tokenizer.padding_side; tokenizer.padding_side='left'
    try:
        with destination.open('x',encoding='utf-8') as handle:
            for offset in range(0,len(questions),config['generation_batch']):
                chunk=questions[offset:offset+config['generation_batch']]
                batch=tokenizer([q['prompt']+'\nAnswer:' for q in chunk],padding=True,
                                add_special_tokens=False,return_tensors='pt').to(next(model.parameters()).device)
                width=batch['input_ids'].shape[1]
                if width+config['max_new_tokens']>config['max_sequence_tokens']: raise ValueError('Generation exceeds budget')
                with torch.inference_mode():
                    outputs=model.generate(**batch,max_new_tokens=config['max_new_tokens'],do_sample=False,
                        pad_token_id=tokenizer.pad_token_id,eos_token_id=tokenizer.eos_token_id)[:,width:]
                for q,output,mask in zip(chunk,outputs,batch['attention_mask']):
                    ids=output.tolist()
                    if tokenizer.eos_token_id in ids: ids=ids[:ids.index(tokenizer.eos_token_id)+1]
                    row={'arm':arm,'seed':config['seed'],'round':round_id,'prompt_id':q['prompt_id'],
                         'candidate_id':'0','prediction':tokenizer.decode(ids,skip_special_tokens=True),
                         'input_tokens':int(mask.sum()),'generated_tokens':len(ids)}
                    rows.append(row);handle.write(json.dumps(row)+'\n')
                handle.flush()
                if len(rows)%128==0: print('GENERATE',arm,round_id,len(rows),'/',len(questions),flush=True)
    finally: tokenizer.padding_side=original_padding
    write_new(destination.with_suffix('.cost.json'),{'seconds':time.perf_counter()-started,
              'input_tokens':sum(r['input_tokens'] for r in rows),'generated_tokens':sum(r['generated_tokens'] for r in rows)})
    return rows


def run(calibration, config_path, output, seed, rounds=None, weights=None, retention='current', initial_cache=None, arms=None):
    source,old,_,_,adapter,digest=source_inputs(calibration)
    spec=json.loads(Path(config_path).read_text())
    if seed not in spec['training_seeds']: raise ValueError('Seed outside planned list')
    rounds=spec['rounds'] if rounds is None else rounds
    if type(rounds) is not int or not 1<=rounds<=spec['rounds']: raise ValueError('Unsupported round count')
    weights=spec['frequency_weights'][0] if weights is None else weights
    if weights not in spec['frequency_weights']: raise ValueError('Frequency outside planned list')
    config={**source['config'],**spec,'seed':seed}
    arms=list(ARMS if arms is None else arms)
    if not arms or len(set(arms))!=len(arms) or any(a not in ARMS for a in arms):
        raise ValueError('Distinct supported training arms required')
    if retention not in spec['retention_options']: raise ValueError('Unsupported retention')
    bank,capacity=make_bank(old,spec['rounds'],spec['bank_per_round_cell'],spec['holdout_per_cell'],spec['data_seed'])
    for r in range(1,rounds+1): proposed(bank,r,weights,spec['candidates_per_round'])
    selection=[q for q in bank if q['split']=='selection']
    parts=json.loads((Path(calibration)/'partition.json').read_text())
    signature=initial_signature(source,parts['expanded_seed'],seed)
    if initial_cache is not None:
        adapter,digest=cached_initial(initial_cache,signature)
    lookup={q['prompt_id']:q for q in old}
    seed_pool=[{**lookup[i],'answer':lookup[i]['target'],'origin_round':0,'origin':'seed_truth'} for i in parts['expanded_seed']]
    output=Path(output);output.mkdir(parents=True,exist_ok=False)
    write_new(output/'questions.jsonl',bank,jsonl=True)
    write_new(output/'capacity.json',capacity)
    write_new(output/'protocol.json',spec)
    state={'status':'running','evidence_type':'expanded_selection_multiround_feasibility',
           'test_viewed':False,'seed':seed,'rounds':rounds,'frequency_weights':weights,'retention':retention,
           'seed_adapter_sha256':digest if seed==15 or initial_cache is not None else None,
           'initial_signature':signature,'arms':arms,
           'initialization':'verified_cache' if initial_cache is not None else ('restored_seed15' if seed==15 else 'independent_balanced_sft'),
           'config':config,'trajectories':{},'budget_note':'Updates and sequence count matched; token totals measured, not equalized. Optimizer reset each round.'}
    def save(): (output/'run.json').write_text(json.dumps(state,indent=2,allow_nan=False)+'\n')
    save(); started=time.perf_counter()
    try:
        import torch,transformers,peft
        from transformers import AutoTokenizer,AutoModelForCausalLM,set_seed
        from peft import PeftModel,LoraConfig,get_peft_model
        if not torch.cuda.is_available(): raise RuntimeError('Colab GPU required; no local CPU fallback')
        state.update(gpu=torch.cuda.get_device_name(),torch=torch.__version__,transformers=transformers.__version__,peft=peft.__version__)
        common={'revision':config['revision'],'trust_remote_code':False}
        tokenizer=AutoTokenizer.from_pretrained(config['model_name'],**common)
        if tokenizer.pad_token_id is None: tokenizer.pad_token=tokenizer.eos_token
        def base():
            set_seed(seed)
            return AutoModelForCausalLM.from_pretrained(config['model_name'],torch_dtype=torch.float32,**common).to('cuda')
        if seed!=15 and initial_cache is None:
            model=get_peft_model(base(),LoraConfig(task_type='CAUSAL_LM',r=config['lora_rank'],lora_alpha=config['lora_alpha'],lora_dropout=0.,target_modules=['q_proj','v_proj']))
            initial_cfg={**config,'learning_rate':source['config']['learning_rate']}
            state['initial_training']=train(model,tokenizer,sample_schedule(seed_pool,'balanced_correct',480*8,seed),initial_cfg,480,output/'initial','cuda')
            adapter=output/'initial/adapter'
            state['seed_adapter_sha256']=hashlib.sha256((adapter/'adapter_model.safetensors').read_bytes()).hexdigest()
            del model;gc.collect();torch.cuda.empty_cache()
        model=PeftModel.from_pretrained(base(),adapter,is_trainable=False)
        frozen_rows=generate_batch(model,tokenizer,selection,config,'frozen',0,output/'frozen-selection.jsonl')
        state['frozen']=metrics(bank,frozen_rows)
        first_prompts=proposed(bank,1,weights,spec['candidates_per_round'])
        first=generate_batch(model,tokenizer,first_prompts,config,'shared_initial',1,output/'shared-initial-candidates.jsonl')
        del model;gc.collect();torch.cuda.empty_cache();save()
        for arm in arms:
            trajectory=[];state['trajectories'][arm]=trajectory
            previous_adapter=adapter;history=[]
            for r in range(1,rounds+1):
                directory=output/arm/f'round-{r}';directory.mkdir(parents=True)
                model=PeftModel.from_pretrained(base(),previous_adapter,is_trainable=True)
                prompts=proposed(bank,r,weights,spec['candidates_per_round'])
                if r==1:
                    candidates=[{**row,'arm':arm} for row in first]
                    write_new(directory/'candidates.jsonl',candidates,jsonl=True)
                else: candidates=generate_batch(model,tokenizer,prompts,config,arm,r,directory/'candidates.jsonl')
                report={'round':r,'audit':audit(bank,candidates),'candidate_source':'shared_initial' if r==1 else 'own_previous_checkpoint',
                        'parent_adapter_sha256':hashlib.sha256((previous_adapter/'adapter_model.safetensors').read_bytes()).hexdigest()}
                write_new(directory/'audit.json',report['audit'])
                current,_=pool_for(arm,bank,candidates)
                current=[{**q,'origin_round':r,'origin':'generated' if arm!='oracle' else 'oracle_truth'} for q in current]
                pool=retain(current,history,retention)
                missing=[t for t in TASKS if not any(q['task']==t for q in pool)]
                if not pool or (arm=='balanced_correct' and missing):
                    report.update(status='infeasible',missing_tasks=missing)
                    trajectory.append(report);save();del model;gc.collect();torch.cuda.empty_cache();break
                history=pool if retention=='cumulative' else []
                effective=config['micro_batch']*config['gradient_accumulation']
                schedule=schedule_for(pool,arm,spec['update_steps']*effective,seed+r*1000,retention,seed_pool)
                write_new(directory/'schedule.jsonl',[{k:q[k] for k in ('prompt_id','task','answer','origin','origin_round')} for q in schedule],jsonl=True)
                torch.cuda.reset_peak_memory_stats()
                report['training']=train(model,tokenizer,schedule,config,spec['update_steps'],directory/'update','cuda')
                report['peak_allocated_bytes']=torch.cuda.max_memory_allocated()
                report['source_exposure']=dict(Counter(f"{q['origin']}/round-{q['origin_round']}" for q in schedule))
                selected=generate_batch(model,tokenizer,selection,config,arm,r,directory/'selection.jsonl')
                report.update(status='complete',selection=metrics(bank,selected),
                              pool_unique_prompts=len({q['prompt_id'] for q in pool}))
                previous_adapter=directory/'update/adapter'
                report['adapter_sha256']=hashlib.sha256((previous_adapter/'adapter_model.safetensors').read_bytes()).hexdigest()
                trajectory.append(report);save()
                print('ROUND_RESULT',arm,r,json.dumps(report['selection']),flush=True)
                del model;gc.collect();torch.cuda.empty_cache()
        state['status']='complete_with_infeasible_arms' if any(t[-1]['status']=='infeasible' for t in state['trajectories'].values()) else 'complete'
    except Exception as error:
        state.update(status='failed',error_type=type(error).__name__,error=str(error));raise
    finally: state['wall_seconds']=time.perf_counter()-started;save()
    return state


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--calibration',required=True);p.add_argument('--config',required=True);p.add_argument('--output',required=True)
    p.add_argument('--seed',type=int,default=15);p.add_argument('--rounds',type=int)
    p.add_argument('--weights',type=int,nargs=4);p.add_argument('--retention',choices=['current','cumulative','replay'],default='current')
    p.add_argument('--initial-cache');p.add_argument('--arms',nargs='+',choices=ARMS)
    a=p.parse_args();run(a.calibration,a.config,a.output,a.seed,a.rounds,a.weights,a.retention,a.initial_cache,a.arms)
