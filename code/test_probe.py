import unittest

from filtering import generate
from lm_probe import select_questions, summarize


class ProbeChecks(unittest.TestCase):
    def test_balanced_selection_uses_only_train_and_is_deterministic(self):
        questions = generate(3, 15)
        selected = select_questions(questions, 2, 15)
        self.assertEqual(selected, select_questions(questions, 2, 15))
        self.assertEqual(len(selected), 16)
        self.assertEqual(len({q["prompt_id"] for q in selected}), 16)
        self.assertTrue(all(q["split"] == "train" for q in selected))

    def test_insufficient_cell_and_invalid_bank_fail(self):
        with self.assertRaises(ValueError):
            select_questions(generate(1, 15), 2, 15)
        with self.assertRaises(ValueError):
            select_questions(generate(1, 15), True, 15)
        questions = generate(1, 15)
        questions[0]["target"] = "wrong"
        with self.assertRaises(ValueError):
            select_questions(questions, 1, 15)

    def test_metrics_keep_bad_format_and_token_costs(self):
        questions = generate(1, 15)
        q = questions[0]
        rows = [{"prompt_id": q["prompt_id"], "prediction": q["target"],
                 "input_tokens": 10, "generated_tokens": 2},
                {"prompt_id": q["prompt_id"], "prediction": "No answer",
                 "input_tokens": 10, "generated_tokens": 3}]
        summary = summarize(questions, rows)
        self.assertEqual(summary["cells"][0]["accuracy"], 0.5)
        self.assertEqual(summary["cells"][0]["generated_tokens"], 5)
        self.assertEqual(summary["candidate_count"], 2)


if __name__ == "__main__":
    unittest.main()
