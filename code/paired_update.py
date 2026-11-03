"""One paired update from a calibrated checkpoint and its frozen candidate pool."""
import argparse
import gc
import hashlib
import json
import math
from pathlib import Path
import time
from filtering import audit, read_jsonl, write_new
from pilot import pool_for, sample_schedule, train, generate_rows, metrics


def source_inputs(directory):
    directory=Path(directory)
    state=json.loads((directory/'run.json').read_text())
    if state['status']!='complete' or state['test_viewed'] is not False:
        raise ValueError('Require complete selection-only calibration')
    questions=read_jsonl(directory/'questions.jsonl')
    parts=json.loads((directory/'partition.json').read_text())
    lookup={q['prompt_id']:q for q in questions}
    if set(parts['expanded_seed']) & (set(parts['candidate']) | set(parts['selection'])):
        raise ValueError('Seed leakage')
    if set(parts['candidate']) & set(parts['selection']):
        raise ValueError('Candidate leakage')
    selection=[lookup[i] for i in parts['selection']]
    if any(q['split']!='selection' for q in selection):
        raise ValueError('Wrong evaluation split')
    candidates=read_jsonl(directory/'short_strings/candidate.jsonl')
    audit(questions,candidates)
    if len(candidates)!=len(parts['candidate']) or {r['prompt_id'] for r in candidates}!=set(parts['candidate']):
        raise ValueError('Candidate pool differs from saved partition')
    adapter=directory/'short_strings/adapter'
    digest=hashlib.sha256((adapter/'adapter_model.safetensors').read_bytes()).hexdigest()
    if digest!='3e7b1313ccc7eefc9179537264404cc95d98880de285ccd1cac6aa785cfbc212':
        raise ValueError('Unexpected seed adapter weights')
    return state,questions,selection,candidates,adapter,digest


def run(source,output,steps,learning_rate=None):
    if type(steps) is not int or steps<1:
        raise ValueError('Positive update count required')
    state,questions,selection,candidates,adapter,digest=source_inputs(source)
    config=dict(state['config'])
    if learning_rate is not None:
        if type(learning_rate) not in (int,float) or not math.isfinite(learning_rate) or not 0<learning_rate<1:
            raise ValueError('Learning rate must be finite and between 0 and 1')
        config['learning_rate']=learning_rate
    effective=config['micro_batch']*config['gradient_accumulation']
    if steps*effective%4:
        raise ValueError('Cannot satisfy exactly balanced task exposure')
    output=Path(output);output.mkdir(parents=True,exist_ok=False)
    start=time.perf_counter()
    result={'status':'running','evidence_type':'fixed_pool_one_round_short_domain',
            'test_viewed':False,'selection_previously_viewed':True,'seed_adapter_sha256':digest,
            'config':config,'seed_sft_learning_rate':state['config']['learning_rate'],
            'learning_rate_overridden':learning_rate is not None,'update_steps':steps,'metrics':{},
            'budget_note':'Same seed adapter and candidate pool; updates/batch matched, actual token totals logged.'}
    def save():
        (output/'run.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    save()
    write_new(output/'source-candidates.jsonl',candidates,jsonl=True)
    write_new(output/'questions.jsonl',questions,jsonl=True)
    write_new(output/'audit.json',audit(questions,candidates))
    try:
        import torch
        import transformers
        import peft
        from transformers import AutoTokenizer,AutoModelForCausalLM,set_seed
        from peft import PeftModel
        if not torch.cuda.is_available():
            raise RuntimeError('Colab GPU required')
        common={'revision':config['revision'],'trust_remote_code':False}
        tokenizer=AutoTokenizer.from_pretrained(config['model_name'],**common)
        if tokenizer.pad_token_id is None:tokenizer.pad_token=tokenizer.eos_token
        result.update(torch=torch.__version__,transformers=transformers.__version__,peft=peft.__version__,
                      gpu=torch.cuda.get_device_name(),cuda=torch.version.cuda)
        def load(trainable):
            set_seed(config['seed'])
            base=AutoModelForCausalLM.from_pretrained(config['model_name'],torch_dtype=torch.float32,**common).to('cuda')
            return PeftModel.from_pretrained(base,adapter,is_trainable=trainable)
        model=load(False)
        rows=generate_rows(model,tokenizer,selection,config,'frozen',0,output/'frozen-selection.jsonl')
        frozen=metrics(questions,rows)
        expected=state['conditions']['short_strings']['selection']
        if frozen!=expected:
            raise RuntimeError('Restored frozen checkpoint does not reproduce saved selection metrics')
        result['metrics']['frozen']=frozen
        save()
        del model;gc.collect();torch.cuda.empty_cache()
        for arm in ['oracle','unfiltered','pooled_correct','balanced_correct']:
            pool,reason=pool_for(arm,questions,candidates)
            if reason:raise RuntimeError(arm+': '+reason)
            model=load(True)
            torch.cuda.reset_peak_memory_stats()
            stats=train(model,tokenizer,sample_schedule(pool,arm,steps*effective,config['seed']),
                        config,steps,output/arm,'cuda')
            rows=generate_rows(model,tokenizer,selection,config,arm,1,output/(arm+'-selection.jsonl'))
            result['metrics'][arm]=metrics(questions,rows)
            result.setdefault('training',{})[arm]=stats
            result.setdefault('peak_allocated_bytes',{})[arm]=torch.cuda.max_memory_allocated()
            save()
            print('PAIRED_RESULT',arm,json.dumps(result['metrics'][arm]),flush=True)
            del model;gc.collect();torch.cuda.empty_cache()
        result['status']='complete'
    except Exception as error:
        result.update(status='failed',error_type=type(error).__name__,error=str(error))
        raise
    finally:
        result['wall_seconds']=time.perf_counter()-start
        save()
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--calibration',required=True);p.add_argument('--output',required=True)
    p.add_argument('--steps',type=int,default=40)
    p.add_argument('--learning-rate',type=float)
    args=p.parse_args();run(args.calibration,args.output,args.steps,args.learning_rate)
