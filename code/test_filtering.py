import copy
from pathlib import Path
import tempfile
import unittest

from filtering import audit, correct, generate, illustrate, target, write_new


class FilteringChecks(unittest.TestCase):
    def setUp(self):
        self.questions = generate(per_cell=2, seed=15)
        self.train = [q for q in self.questions if q["split"] == "train"]

    def row(self, q, prediction, candidate="0", round_id=0):
        return {"arm": "test", "seed": 15, "round": round_id,
                "prompt_id": q["prompt_id"], "candidate_id": candidate,
                "prediction": prediction}

    def test_disjoint_splits_and_determinism(self):
        self.assertEqual(self.questions, generate(per_cell=2, seed=15))
        self.assertEqual(len(self.questions), 48)
        self.assertEqual(len({q["prompt_id"] for q in self.questions}), 48)
        self.assertEqual(len(generate()), 1536)

    def test_verifier_and_malformed_outputs(self):
        self.assertEqual(target("reverse", "abca"), "acba")
        self.assertEqual(target("sort", "dcaba"), "aabcd")
        self.assertEqual(target("add", "89+17"), "106")
        self.assertEqual(target("count", "abacada"), "4")
        for q in self.train:
            self.assertTrue(correct(q, " " + q["target"] + "\n"))
            self.assertFalse(correct(q, "The answer is " + q["target"]))
            self.assertFalse(correct(q, ""))
        q = next(q for q in self.train if q["task"] == "add")
        self.assertTrue(correct(q, "000" + q["target"]))
        self.assertFalse(correct(q, "1e3"))
        self.assertFalse(correct(q, "import os"))

    def test_known_counts_shares_and_unique_coverage(self):
        a = next(q for q in self.train if q["task"] == "reverse")
        b = next(q for q in self.train if q["task"] == "sort")
        rows = [self.row(a, a["target"], "0"), self.row(a, a["target"], "1"),
                self.row(b, b["target"], "0"), self.row(b, "wrong", "1")]
        report = audit(self.questions, rows)["groups"][0]
        self.assertEqual(report["accepted"], 3)
        self.assertAlmostEqual(report["tv_tasks_accepted_vs_proposed"], 1 / 6)
        cell = next(c for c in report["cells"]
                    if c["task"] == "reverse" and c["difficulty"] == a["difficulty"])
        self.assertEqual(cell["unique_accepted_prompts"], 1)
        self.assertEqual(cell["accepted"], 2)
        self.assertEqual(cell["question_coverage"], 1)

    def test_empty_pool_is_not_uniform(self):
        report = audit(self.questions, [self.row(self.train[0], "wrong")])["groups"][0]
        self.assertEqual(report["status"], "empty_accepted_pool")
        self.assertIsNone(report["tv_tasks_accepted_vs_proposed"])
        self.assertTrue(all(c["accepted_share"] is None for c in report["cells"]))

    def test_holdout_unknown_and_duplicate_rejected(self):
        q = next(q for q in self.questions if q["split"] == "test")
        with self.assertRaises(ValueError):
            audit(self.questions, [self.row(q, q["target"])])
        row = self.row(self.train[0], "")
        with self.assertRaises(ValueError):
            audit(self.questions, [row, row])
        row["prompt_id"] = "unknown"
        with self.assertRaises(ValueError):
            audit(self.questions, [row])

    def test_tampered_target_and_invalid_fields_rejected(self):
        questions = copy.deepcopy(self.questions)
        questions[0]["target"] = "wrong"
        with self.assertRaises(ValueError):
            audit(questions, [])
        for field, value in [("round", True), ("round", -1), ("prediction", None),
                             ("seed", "15"), ("arm", ""), ("candidate_id", "")]:
            row = self.row(self.train[0], "")
            row[field] = value
            with self.assertRaises(ValueError):
                audit(self.questions, [row])

    def test_rounds_separate_and_extra_correct_flag_ignored(self):
        row = self.row(self.train[0], "wrong")
        row["correct"] = True
        other = self.row(self.train[0], self.train[0]["target"], round_id=1)
        reports = audit(self.questions, [row, other])["groups"]
        self.assertEqual([r["accepted"] for r in reports], [0, 1])

    def test_formula_and_refusal_to_overwrite(self):
        example = illustrate()
        self.assertAlmostEqual(sum(example["expected_accepted_shares"]), 1)
        self.assertAlmostEqual(example["expected_accepted_shares"][0], 9 / 19)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "new.json"
            write_new(path, example)
            with self.assertRaises(FileExistsError):
                write_new(path, example)


if __name__ == "__main__":
    unittest.main()
