"""Exploratory 2x2 oracle LR/update diagnostic with nested sampling schedules."""
import argparse
import gc
import hashlib
import json
import math
from pathlib import Path
import time

from filtering import read_jsonl, write_new
from paired_update import source_inputs
from pilot import pool_for, sample_schedule, train, generate_rows, metrics


def settings(config):
    if config['seed'] != 15 or config['learning_rates'] != [0.0003, 0.00005] or config['updates'] != [10,40]:
        raise ValueError('This diagnostic is the prespecified seed15 2x2 grid')
    return [(f'lr{lr:.0e}_s{steps}',lr,steps) for lr in config['learning_rates'] for steps in config['updates']]


def run(calibration, paired, config_path, output):
    source,questions,selection,candidates,seed_adapter,digest=source_inputs(calibration)
    paired=Path(paired)
    previous=json.loads((paired/'run.json').read_text())
    config=json.loads(Path(config_path).read_text())
    grid=settings(config)
    if previous['status']!='complete' or previous['seed_adapter_sha256']!=digest or previous['test_viewed'] is not False:
        raise ValueError('Expected verified completed paired run')
    if previous['update_steps']!=40 or previous['config']['learning_rate']!=0.0003:
        raise ValueError('Cached oracle setting differs')
    if read_jsonl(paired/'source-candidates.jsonl')!=candidates:
        raise ValueError('Cached run used another candidate pool')
    cached=paired/'oracle/adapter'
    if hashlib.sha256((cached/'adapter_model.safetensors').read_bytes()).hexdigest()!='2858ee9960d88673107023b818c76defed00515bb920cdd6467977d322845745':
        raise ValueError('Unexpected cached oracle weights')
    pool,reason=pool_for('oracle',questions,candidates)
    if reason:raise ValueError(reason)
    candidate_questions=[next(q for q in questions if q['prompt_id']==r['prompt_id']) for r in candidates]
    base_config=source['config']
    batch=base_config['micro_batch']*base_config['gradient_accumulation']
    full_schedule=sample_schedule(pool,'oracle',40*batch,config['seed'])
    cached_schedule=read_jsonl(paired/'oracle/exposure.jsonl')
    if [q['prompt_id'] for q in full_schedule]!=[r['prompt_id'] for r in cached_schedule]:
        raise ValueError('Cached oracle schedule differs')
    output=Path(output);output.mkdir(parents=True,exist_ok=False)
    start=time.perf_counter()
    state={'status':'running','evidence_type':'exploratory_oracle_2x2_diagnostic',
           'test_viewed':False,'selection_previously_viewed':True,
           'config':config,'seed_adapter_sha256':digest,
           'frozen_selection':previous['metrics']['frozen'], 'conditions':{},
           'protocol':'Same oracle prompts/answers; 80-sample schedule is prefix of 320. Cached high-LR40 reused; no per-arm tuning.'}
    def save():
        (output/'run.json').write_text(json.dumps(state,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    save()
    write_new(output/'questions.jsonl',questions,jsonl=True)
    write_new(output/'candidate-ids.json',[q['prompt_id'] for q in candidate_questions])
    try:
        import torch
        import transformers
        import peft
        from transformers import AutoTokenizer,AutoModelForCausalLM,set_seed
        from peft import PeftModel
        if not torch.cuda.is_available():raise RuntimeError('Colab GPU required')
        state.update(torch=torch.__version__,transformers=transformers.__version__,peft=peft.__version__,
                     gpu=torch.cuda.get_device_name(),cuda=torch.version.cuda)
        common={'revision':base_config['revision'],'trust_remote_code':False}
        tokenizer=AutoTokenizer.from_pretrained(base_config['model_name'],**common)
        if tokenizer.pad_token_id is None:tokenizer.pad_token=tokenizer.eos_token
        for name,lr,steps in grid:
            use_cached=(lr==0.0003 and steps==40)
            cfg={**base_config,'learning_rate':lr}
            set_seed(config['seed'])
            base=AutoModelForCausalLM.from_pretrained(cfg['model_name'],torch_dtype=torch.float32,**common).to('cuda')
            model=PeftModel.from_pretrained(base,cached if use_cached else seed_adapter,is_trainable=not use_cached)
            directory=output/name
            if use_cached:
                directory.mkdir()
                training=json.loads((paired/'oracle/training.json').read_text())
            else:
                training=train(model,tokenizer,full_schedule[:steps*batch],cfg,steps,directory,'cuda')
            report={'learning_rate':lr,'updates':steps,'new_optimizer_updates':0 if use_cached else steps,
                    'reused_checkpoint':use_cached,'training':training}
            for label,prompts in [('selection',selection),('candidate_diagnostic',candidate_questions)]:
                rows=generate_rows(model,tokenizer,prompts,cfg,name,1,directory/(label+'.jsonl'))
                result=metrics(questions,rows)
                if label=='candidate_diagnostic':result['split']='train_candidate_diagnostic'
                if use_cached and label=='selection' and result!=previous['metrics']['oracle']:
                    raise RuntimeError('Cached oracle metrics no longer reproduce')
                report[label]=result
            state['conditions'][name]=report
            save()
            print('ORACLE_DIAGNOSTIC',name,json.dumps({k:v for k,v in report.items() if k!='training'}),flush=True)
            del model,base
            gc.collect();torch.cuda.empty_cache()
        state['status']='complete'
    except Exception as error:
        state.update(status='failed',error_type=type(error).__name__,error=str(error));raise
    finally:
        state['wall_seconds']=time.perf_counter()-start;save()
    return state


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--calibration',required=True);parser.add_argument('--paired',required=True)
    parser.add_argument('--config',required=True);parser.add_argument('--output',required=True)
    args=parser.parse_args();run(args.calibration,args.paired,args.config,args.output)
