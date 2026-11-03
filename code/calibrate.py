"""Selection-only seed calibration; fixed original holdout and candidate IDs."""
import argparse
from collections import Counter
import gc
import hashlib
import json
from pathlib import Path
import random
import time

from filtering import TASKS, audit, generate, prompt_id, target, read_jsonl, write_new
from pilot import partition, train, sample_schedule, generate_rows, metrics


def calibration_parts(questions, config):
    parts = partition(questions, config['seed_per_cell'], config['candidate_per_cell'],
                      config['selection_per_cell'], config['seed'])
    expanded = list(parts['seed'])
    reserved = {q['prompt_id'] for q in questions}
    bank = generate(config['extra_bank_per_cell'], config['extra_bank_seed'])
    rng = random.Random(config['extra_bank_seed'])
    extra = []
    need = config['expanded_seed_per_cell'] - config['seed_per_cell']
    if need <= 0:
        raise ValueError('Expanded seed count must increase')
    for task in TASKS:
        for difficulty in ('easy', 'hard'):
            pool = [q for q in bank if q['split'] == 'train' and q['task'] == task
                    and q['difficulty'] == difficulty and q['prompt_id'] not in reserved]
            if len(pool) < need:
                raise ValueError('Insufficient independent extra train questions')
            rng.shuffle(pool)
            chosen = pool[:need]
            extra.extend(chosen)
            expanded.extend(chosen)
    parts['expanded_seed'] = expanded
    if config.get('short_string_lengths'):
        # Replace only reverse/sort domains. Numeric/count partitions remain identical.
        rng_short = random.Random(config['short_string_seed'])
        seen = {q['prompt_id'] for q in questions + extra}
        additions = []
        string_parts = {k: [] for k in ('seed','expanded_seed','candidate','selection')}
        for task in ('reverse','sort'):
            instruction = ('Reverse this string' if task == 'reverse' else
                           'Sort these characters in ascending alphabetical order')
            for difficulty, (low, high) in config['short_string_lengths'].items():
                def make(split):
                    while True:
                        value = ''.join(rng_short.choices('abcdef', k=rng_short.randint(low,high)))
                        key = prompt_id(task,value)
                        if key not in seen:
                            seen.add(key)
                            q = {'prompt_id':key, 'task':task, 'difficulty':difficulty,
                                 'split':split, 'input':value, 'target':target(task,value),
                                 'prompt':instruction + ': ' + value + '\nOutput only the answer, with no explanation.'}
                            additions.append(q)
                            return q
                seeds = [make('train') for _ in range(config['expanded_seed_per_cell'])]
                string_parts['seed'].extend(seeds[:config['seed_per_cell']])
                string_parts['expanded_seed'].extend(seeds)
                string_parts['candidate'].extend(make('train') for _ in range(config['candidate_per_cell']))
                string_parts['selection'].extend(make('selection') for _ in range(config['selection_per_cell']))
        for key, rows in string_parts.items():
            parts[key] = [q for q in parts[key] if q['task'] not in ('reverse','sort')] + rows
        extra.extend(additions)
    # Same small supervised diagnostic across conditions, never substituted for selection.
    parts['seed_diagnostic'] = [q for task in TASKS for difficulty in ('easy', 'hard')
        for q in [q for q in parts['seed'] if q['task'] == task and q['difficulty'] == difficulty]
        [:config['seed_diagnostic_per_cell']]]
    return parts, questions + extra


def readiness(questions, candidates, minimum):
    report = audit(questions, candidates)
    counts = {t: sum(c['accepted'] for c in report['groups'][0]['cells'] if c['task'] == t)
              for t in TASKS}
    return {'accepted_by_task': counts, 'minimum_required_per_task': minimum,
            'candidate_pool_floor_met': all(n >= minimum for n in counts.values()),
            'warning': 'Pool floor alone does not freeze difficulty or prove generalization.'}


def run(questions_path, config_path, output):
    config = json.loads(Path(config_path).read_text(encoding='utf-8'))
    questions = read_jsonl(questions_path)
    parts, bank = calibration_parts(questions, config)
    directory = Path(output)
    directory.mkdir(parents=True, exist_ok=False)
    start = time.perf_counter()
    state = {'status': 'running', 'evidence_type': 'exploratory_seed_calibration',
             'test_viewed': False, 'selection_previously_viewed': True,
             'config': config, 'questions_sha256': hashlib.sha256(Path(questions_path).read_bytes()).hexdigest(),
             'conditions': {}, 'budget_note': config.get('budget_note', 'Two 480-update conditions, same model/LoRA/loss/holdout/candidate pool; supervision coverage differs.')}
    def save():
        (directory / 'run.json').write_text(json.dumps(state, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    save()
    write_new(directory / 'partition.json', {k: [q['prompt_id'] for q in v] for k,v in parts.items()})
    write_new(directory / 'questions.jsonl', bank, jsonl=True)
    try:
        import torch
        import transformers
        import peft
        from transformers import AutoModelForCausalLM, AutoTokenizer, set_seed
        from peft import LoraConfig, get_peft_model
        if not torch.cuda.is_available():
            raise RuntimeError('Colab GPU required')
        common = {'revision': config['revision'], 'trust_remote_code': False}
        tokenizer = AutoTokenizer.from_pretrained(config['model_name'], **common)
        if tokenizer.pad_token_id is None:
            tokenizer.pad_token = tokenizer.eos_token
        state.update(torch=torch.__version__, transformers=transformers.__version__,
                     peft=peft.__version__, cuda=torch.version.cuda, gpu=torch.cuda.get_device_name())
        # Tokenization is diagnostic evidence; no change to task or output protocol.
        tokenization = []
        for q in parts['seed_diagnostic']:
            for field in ('input','target'):
                ids = tokenizer.encode(q[field], add_special_tokens=False)
                tokenization.append({'prompt_id':q['prompt_id'], 'task':q['task'],
                                     'field':field, 'text':q[field], 'ids':ids,
                                     'tokens':tokenizer.convert_ids_to_tokens(ids)})
        write_new(directory / 'tokenization.json', tokenization)
        for condition, key in config.get('conditions', [('more_steps', 'seed'), ('more_data', 'expanded_seed')]):
            set_seed(config['seed'])
            torch.cuda.reset_peak_memory_stats()
            model = AutoModelForCausalLM.from_pretrained(config['model_name'], torch_dtype=torch.float32,
                                                        **common).to('cuda')
            model = get_peft_model(model, LoraConfig(task_type='CAUSAL_LM', r=config['lora_rank'],
                      lora_alpha=config['lora_alpha'], lora_dropout=0.0, target_modules=['q_proj','v_proj']))
            state['resolved_revision'] = getattr(model.config, '_commit_hash', None)
            state['current_condition'] = condition
            save()
            pool = [{**q, 'answer': q['target']} for q in parts[key]]
            effective = config['micro_batch'] * config['gradient_accumulation']
            train(model, tokenizer, sample_schedule(pool, 'balanced_correct',
                  config['calibration_steps'] * effective, config['seed']), config,
                  config['calibration_steps'], directory / condition, 'cuda')
            report = {}
            for name in ('seed_diagnostic', 'selection', 'candidate'):
                rows = generate_rows(model, tokenizer, parts[name], config, condition, 0,
                                     directory / condition / (name + '.jsonl'))
                if name == 'candidate':
                    write_new(directory / condition / 'audit.json', audit(bank, rows))
                    report['readiness'] = readiness(bank, rows, config['minimum_accepted_per_task'])
                else:
                    result = metrics(bank, rows)
                    result['split'] = 'train_seed_diagnostic' if name == 'seed_diagnostic' else 'selection'
                    report[name] = result
            report['seed_question_count'] = len(pool)
            report['peak_allocated_bytes'] = torch.cuda.max_memory_allocated()
            write_new(directory / condition / 'metrics.json', report)
            state['conditions'][condition] = report
            save()
            print('CALIBRATION_RESULT', condition, json.dumps(report), flush=True)
            del model
            gc.collect()
            torch.cuda.empty_cache()
        state['status'] = 'complete'
    except Exception as error:
        state.update(status='failed', error_type=type(error).__name__, error=str(error))
        raise
    finally:
        state['wall_seconds'] = time.perf_counter() - start
        save()
    return state


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--questions', required=True)
    parser.add_argument('--config', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    run(args.questions, args.config, args.output)
