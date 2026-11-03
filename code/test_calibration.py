import json
from pathlib import Path
import unittest
from filtering import generate
from calibrate import calibration_parts, readiness


class CalibrationChecks(unittest.TestCase):
    def test_nested_supervision_without_leakage_or_changed_evaluation(self):
        config = json.loads((Path(__file__).resolve().parents[1] / 'configs/calibration.json').read_text())
        questions = generate(64, 801415)
        parts, bank = calibration_parts(questions, config)
        seed = {q['prompt_id'] for q in parts['seed']}
        expanded = {q['prompt_id'] for q in parts['expanded_seed']}
        original = {q['prompt_id'] for q in questions}
        self.assertEqual(len(expanded), 1024)
        self.assertTrue(seed <= expanded)
        self.assertEqual(expanded & original, seed)
        for key in ('selection', 'candidate'):
            self.assertFalse(expanded & {q['prompt_id'] for q in parts[key]})
        self.assertEqual(len(bank), len(questions) + 768)
        self.assertTrue(all(q['split'] == 'train' for q in parts['seed_diagnostic']))
        self.assertEqual(parts, calibration_parts(questions, config)[0])

    def test_readiness_does_not_hide_zero_acceptance(self):
        questions = generate(1, 15)
        rows = [{'arm':'c', 'seed':15, 'round':0, 'candidate_id':'0',
                 'prompt_id':q['prompt_id'], 'prediction':q['target'] if q['task']!='reverse' else ''}
                for q in questions if q['split']=='train']
        result = readiness(questions, rows, 1)
        self.assertFalse(result['candidate_pool_floor_met'])
        self.assertEqual(result['accepted_by_task']['reverse'], 0)

    def test_short_domain_separation_and_unchanged_numeric_partitions(self):
        root = Path(__file__).resolve().parents[1]
        base = json.loads((root/'configs/calibration.json').read_text())
        short = json.loads((root/'configs/calibration-short.json').read_text())
        questions = generate(64,801415)
        original, original_bank = calibration_parts(questions, base)
        changed, bank = calibration_parts(questions, short)
        forbidden = {q['prompt_id'] for q in original_bank}
        ids = {k: {q['prompt_id'] for q in changed[k]} for k in ('expanded_seed','candidate','selection')}
        self.assertFalse(ids['expanded_seed'] & ids['candidate'])
        self.assertFalse(ids['expanded_seed'] & ids['selection'])
        self.assertFalse(ids['candidate'] & ids['selection'])
        for key in ('expanded_seed','candidate','selection'):
            self.assertEqual([q for q in changed[key] if q['task'] in ('add','count')],
                             [q for q in original[key] if q['task'] in ('add','count')])
            for q in changed[key]:
                if q['task'] in ('reverse','sort'):
                    self.assertNotIn(q['prompt_id'],forbidden)
                    low,high = short['short_string_lengths'][q['difficulty']]
                    self.assertTrue(low <= len(q['input']) <= high)


if __name__ == '__main__':
    unittest.main()
