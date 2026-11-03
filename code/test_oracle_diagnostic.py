import unittest
from filtering import generate
from pilot import pool_for,sample_schedule


class OracleScheduleCheck(unittest.TestCase):
    def test_oracle_update_contrast_uses_same_schedule_prefix_and_truth(self):
        questions=generate(2,15)
        candidates=[{'arm':'seed','seed':15,'round':0,'candidate_id':'0',
                     'prompt_id':q['prompt_id'],'prediction':'wrong'} for q in questions if q['split']=='train']
        pool,reason=pool_for('oracle',questions,candidates)
        self.assertIsNone(reason)
        short=sample_schedule(pool,'oracle',80,15)
        long=sample_schedule(pool,'oracle',320,15)
        self.assertEqual(short,long[:80])
        self.assertTrue(all(q['answer']==q['target'] for q in long))


if __name__=='__main__':unittest.main()
