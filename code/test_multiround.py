"""Protocol tests: finite capacity, leakage, frequencies, retention and zero support."""
import unittest
from filtering import TASKS
from multiround import make_bank, proposed, retain, schedule_for


class MultiRoundTests(unittest.TestCase):
    def test_bank_capacity_and_disjoint_rounds(self):
        bank,_=make_bank([],rounds=2,per_round_cell=8,holdout_cell=4)
        self.assertEqual(bank,make_bank([],2,8,4)[0])
        self.assertEqual(len({q['prompt_id'] for q in bank}),len(bank))
        self.assertTrue({q['split'] for q in bank}=={'train','selection','test'})
        with self.assertRaises(ValueError): make_bank([],4,400,64)
        new,_=make_bank(bank,2,8,4)
        self.assertFalse({q['prompt_id'] for q in bank}&{q['prompt_id'] for q in new})

    def test_frequency_and_difficulty(self):
        bank,_=make_bank([],2,16,4)
        first=proposed(bank,1,[4,2,1,1],64)
        self.assertEqual([sum(q['task']==t for q in first) for t in TASKS],[32,16,8,8])
        self.assertFalse({q['prompt_id'] for q in first}&{q['prompt_id'] for q in proposed(bank,2,[4,2,1,1],64)})

    def test_short_length_support_does_not_exhaust_before_holdout(self):
        bank,_=make_bank([])
        for task in ('reverse','sort'):
            for split in ('train','selection','test'):
                lengths={len(q['input']) for q in bank if q['task']==task and q['difficulty']=='easy' and q['split']==split}
                self.assertEqual(lengths,{3,4})

    def test_retention_zero_support_and_replay(self):
        old=[dict(prompt_id=t,task=t,answer='x',origin_round=1,origin='generated') for t in TASKS]
        current=[{**old[0],'origin_round':2}]
        self.assertEqual(len(retain(current,old,'cumulative')),4)
        self.assertEqual(len(retain(current,old,'current')),1)
        with self.assertRaises(ValueError): schedule_for(current,'balanced_correct',32,15,'current',old)
        truth=[{**q,'origin':'seed_truth','origin_round':0} for q in old]
        schedule=schedule_for(old,'balanced_correct',32,15,'replay',truth)
        self.assertEqual(sum(q['origin']=='seed_truth' for q in schedule),8)
        self.assertEqual([sum(q['task']==t for q in schedule) for t in TASKS],[8]*4)


if __name__=='__main__': unittest.main()
