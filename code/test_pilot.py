import unittest
from collections import Counter

from filtering import generate, TASKS
from pilot import partition, pool_for, sample_schedule, encode_example, metrics


class PilotChecks(unittest.TestCase):
    def setUp(self):
        self.questions = generate(6, 15)
        self.parts = partition(self.questions, 3, 2, 2, 15)

    def candidates(self):
        return [{"arm": "seed", "seed": 15, "round": 0,
                 "prompt_id": q["prompt_id"], "candidate_id": "0",
                 "prediction": q["target"] if q["task"] != "reverse" else "wrong"}
                for q in self.parts["candidate"]]

    def test_partition_no_leakage(self):
        ids = {k: {q["prompt_id"] for q in v} for k, v in self.parts.items()}
        self.assertFalse(ids["seed"] & ids["candidate"])
        self.assertFalse(ids["selection"] & (ids["seed"] | ids["candidate"]))
        self.assertEqual(self.parts, partition(self.questions, 3, 2, 2, 15))
        self.assertTrue(all(q["split"] == "selection" for q in self.parts["selection"]))
        with self.assertRaises(ValueError):
            partition(self.questions, 4, 3, 2, 15)

    def test_zero_acceptance_balanced_is_infeasible(self):
        pool, reason = pool_for("balanced_correct", self.questions, self.candidates())
        self.assertEqual(reason, "zero_acceptance_tasks:reverse")
        self.assertTrue(all(q["task"] != "reverse" for q in pool))
        pool, reason = pool_for("pooled_correct", self.questions, self.candidates())
        self.assertIsNone(reason)
        pool, reason = pool_for("oracle", self.questions, self.candidates())
        self.assertTrue(all(q["answer"] == q["target"] for q in pool))
        pool, reason = pool_for("unfiltered", self.questions, self.candidates())
        self.assertEqual(len(pool), 16)
        self.assertTrue(any(q["answer"] == "wrong" for q in pool))

    def test_exact_balance_with_replacement(self):
        pool = [{**q, "answer": q["target"]} for q in self.parts["seed"]]
        rows = sample_schedule(pool, "balanced_correct", 80, 15)
        self.assertEqual(Counter(q["task"] for q in rows), {t: 20 for t in TASKS})
        self.assertLess(len({q["prompt_id"] for q in rows}), len(rows))
        self.assertEqual(rows, sample_schedule(pool, "balanced_correct", 80, 15))

    def test_answer_mask_and_no_silent_truncation(self):
        class Tokenizer:
            eos_token_id = 1
            def encode(self, text, add_special_tokens=False):
                return [2] * len(text)
        q = self.parts["seed"][0]
        ids, labels = encode_example(Tokenizer(), q, q["target"], 256)
        self.assertEqual(sum(x != -100 for x in labels), len(q["target"]) + 1)
        self.assertEqual(ids[-1], 1)
        with self.assertRaises(ValueError):
            encode_example(Tokenizer(), q, q["target"], 2)

    def test_selection_metrics_include_wrong_answers(self):
        rows = [{"prompt_id": q["prompt_id"], "prediction": q["target"] if q["task"] != "reverse" else ""}
                for q in self.parts["selection"]]
        result = metrics(self.parts["selection"], rows)
        self.assertEqual(result["macro_accuracy"], 0.75)
        self.assertEqual(result["worst_task_accuracy"], 0)


if __name__ == "__main__":
    unittest.main()
