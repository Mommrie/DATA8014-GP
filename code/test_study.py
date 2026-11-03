"""Guard the study boundary and statistical handling, without model downloads."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from filtering import TASKS, target, prompt_id
from study import digest, matrix, load_lock, evaluation_metrics, validate_job_state
from study_report import stats, aggregate, paired
from multiround import cached_initial, initial_signature


class StudyTests(unittest.TestCase):
    def plan(self): return json.loads((Path(__file__).resolve().parents[1]/'configs/study.json').read_text())

    def test_matrix_and_missing_data(self):
        jobs=matrix(self.plan())
        self.assertEqual(len(jobs),27);self.assertEqual(sum(j['tier']=='core' for j in jobs),6)
        self.assertEqual({j['seed'] for j in jobs},{15,16,17})
        self.assertEqual(stats([1,None]),{'n':1,'mean':1,'sample_sd':None})
        self.assertEqual(stats([None]),{'n':0,'mean':None,'sample_sd':None})
        self.assertAlmostEqual(stats([0,2])['sample_sd'],2**.5)

    def test_lock_detects_bank_config_and_code_changes(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp);bank=[{'prompt_id':'a'}];cfg={'rounds':4}
            payload={'bank_sha256':digest(bank),'training_config':cfg,'code_sha256':{'x':'h'}}
            lock={'sha256':digest(payload),'payload':payload}
            (p/'protocol-lock.json').write_text(json.dumps(lock));(p/'questions.jsonl').write_text(json.dumps(bank[0])+'\n');(p/'training-config.json').write_text(json.dumps(cfg))
            with patch('study.code_hashes',return_value={'x':'h'}): self.assertEqual(load_lock(p)['sha256'],lock['sha256'])
            with patch('study.code_hashes',return_value={'x':'changed'}):
                with self.assertRaises(ValueError):load_lock(p)
            (p/'questions.jsonl').write_text(json.dumps({'prompt_id':'b'})+'\n')
            with self.assertRaises(ValueError):load_lock(p,check_code=False)

    def test_rare_and_fixed_deployment_weights(self):
        bank=[];rows=[]
        for t in TASKS:
            value='1+2' if t=='add' else 'abc'
            q={'prompt_id':prompt_id(t,value),'task':t,'difficulty':'easy','input':value,'target':target(t,value),'split':'test'}
            bank.append(q);rows.append({'prompt_id':q['prompt_id'],'prediction':q['target'] if t in ('reverse','sort') else 'wrong'})
        r=evaluation_metrics(bank,rows,[4,2,1,1],[4,2,1,1])
        self.assertEqual(r['macro_accuracy'],.5);self.assertEqual(r['weighted_accuracy'],.75)
        self.assertEqual(r['rare_tasks'],['add','count']);self.assertEqual(r['rare_task_accuracy'],0)
        self.assertIsNone(evaluation_metrics(bank,rows,[4,2,1,1],[1,1,1,1])['rare_task_accuracy'])

    def test_initial_cache_rejects_wrong_weights(self):
        import hashlib
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp);(p/'adapter').mkdir();file=p/'adapter/adapter_model.safetensors';file.write_bytes(b'a')
            (p/'metadata.json').write_text(json.dumps({'signature':'s','adapter_sha256':hashlib.sha256(b'a').hexdigest()}))
            cached_initial(p,'s')
            with self.assertRaises(ValueError):cached_initial(p,'different-seed-signature')
            file.write_bytes(b'b')
            with self.assertRaises(ValueError):cached_initial(p,'s')

    def test_paired_effects_require_same_seed(self):
        rows=[]
        for arm,seed,value in [('pooled_correct',15,.5),('balanced_correct',16,.9),('balanced_correct',15,.6)]:
            rows.append(dict(frequency='4:2:1:1',retention='current',arm=arm,round=4,seed=seed,status='complete',macro_accuracy=value,worst_task_accuracy=value,rare_task_accuracy=value,weighted_accuracy=value))
        effect=next(x for x in paired(rows,[15,16,17]) if x['contrast'].startswith('balanced'))
        self.assertEqual(effect['paired_seeds'],[15]);self.assertEqual(effect['missing_seeds'],[16,17])
        self.assertAlmostEqual(effect['outcomes']['macro_accuracy']['mean'],.1)

    def test_missing_rounds_never_become_zero_accuracy(self):
        row=dict(frequency='1:1:1:1',retention='current',arm='pooled_correct',round=4,
                 seed=15,status='complete',macro_accuracy=.6,worst_task_accuracy=.4,
                 rare_task_accuracy=None,weighted_accuracy=.7)
        missing={**row,'seed':16,'status':'missing_after_infeasible','macro_accuracy':None}
        a=aggregate([row,missing],[15,16,17])[0]
        self.assertEqual(a['seeds_missing'],[16,17]);self.assertEqual(a['outcomes']['macro_accuracy']['mean'],.6)
        self.assertEqual(a['outcomes']['rare_task_accuracy']['n'],0)

    def test_job_cannot_change_arms_or_hyperparameters(self):
        job=matrix(self.plan())[0]
        payload={'training_config':{'rounds':4,'learning_rate':5e-5},'source_config':{'model_name':'fixed'}}
        state={'status':'complete','test_viewed':False,'seed':job['seed'],'frequency_weights':job['weights'],
               'retention':job['retention'],'rounds':4,'arms':job['arms'],
               'config':{'rounds':4,'learning_rate':5e-5,'model_name':'fixed','seed':job['seed']}}
        validate_job_state(state,job,payload)
        state['config']['learning_rate']=.0003
        with self.assertRaises(ValueError):validate_job_state(state,job,payload)


if __name__=='__main__':unittest.main()
