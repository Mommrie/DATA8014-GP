"""Deterministic symbolic questions and correctness-filter audits; no model training."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import random
import re


TASKS = ("reverse", "sort", "add", "count")
SPLITS = ("train", "selection", "test")


def target(task, value):
    if task == "reverse":
        return value[::-1]
    if task == "sort":
        return "".join(sorted(value))
    if task == "count":
        return str(value.count("a"))
    if task == "add":
        a, b = value.split("+")
        return str(int(a) + int(b))
    raise ValueError("Unknown task")


def prompt_id(task, value):
    return hashlib.sha256((task + "\n" + value).encode()).hexdigest()


def generate(per_cell=64, seed=801415):
    if type(per_cell) is not int or not 1 <= per_cell <= 512:
        raise ValueError("per_cell must be an integer in [1, 512]")
    rng = random.Random(seed)
    seen = set()
    rows = []
    instructions = {
        "reverse": "Reverse this string",
        "sort": "Sort these characters in ascending alphabetical order",
        "count": "Count occurrences of the character a in this string",
        "add": "Add these two non-negative integers",
    }
    for split in SPLITS:
        for task in TASKS:
            for difficulty in ("easy", "hard"):
                made = 0
                while made < per_cell:
                    if task == "add":
                        low, high = (0, 99) if difficulty == "easy" else (100, 9999)
                        value = f"{rng.randint(low, high)}+{rng.randint(low, high)}"
                    else:
                        low, high = (5, 7) if difficulty == "easy" else (10, 14)
                        value = "".join(rng.choices("abcdef", k=rng.randint(low, high)))
                    key = prompt_id(task, value)
                    if key in seen:
                        continue
                    seen.add(key)
                    rows.append({
                        "prompt_id": key, "split": split, "task": task,
                        "difficulty": difficulty, "input": value,
                        "target": target(task, value),
                        "prompt": instructions[task] + ": " + value
                        + "\nOutput only the answer, with no explanation.",
                    })
                    made += 1
    return rows


def correct(question, prediction):
    if not isinstance(prediction, str):
        raise ValueError("prediction must be a string")
    value = prediction.strip()
    expected = target(question["task"], question["input"])
    if question["task"] in ("add", "count"):
        if not re.fullmatch(r"[0-9]{1,20}", value):
            return False
        return str(int(value)) == expected
    return value == expected


def audit(questions, candidates):
    lookup = {}
    for q in questions:
        key = q["prompt_id"]
        if key in lookup or key != prompt_id(q["task"], q["input"]):
            raise ValueError("Duplicate or invalid question ID")
        if q["task"] not in TASKS or q["split"] not in SPLITS:
            raise ValueError("Unknown task or split")
        if q["difficulty"] not in ("easy", "hard"):
            raise ValueError("Unknown difficulty")
        if q["target"] != target(q["task"], q["input"]):
            raise ValueError("Incorrect stored target")
        lookup[key] = q
    if not lookup:
        raise ValueError("Question bank is empty")
    groups = defaultdict(list)
    seen = set()
    for row in candidates:
        if not isinstance(row["arm"], str) or not row["arm"].strip():
            raise ValueError("arm must be a nonempty string")
        if type(row["seed"]) is not int or type(row["round"]) is not int or row["round"] < 0:
            raise ValueError("seed/round must be integers; round must be nonnegative")
        if not isinstance(row["candidate_id"], str) or not row["candidate_id"]:
            raise ValueError("candidate_id must be a nonempty string")
        group = (row["arm"], row["seed"], row["round"])
        key = group + (row["prompt_id"], row["candidate_id"])
        if key in seen:
            raise ValueError("Duplicate candidate")
        seen.add(key)
        q = lookup.get(row["prompt_id"])
        if q is None or q["split"] != "train":
            raise ValueError("Unknown or holdout question in training audit")
        groups[group].append((q, correct(q, row["prediction"])))
    reports = []
    for (arm, seed, round_id), observations in sorted(groups.items()):
        generated = Counter((q["task"], q["difficulty"]) for q, _ in observations)
        accepted = Counter((q["task"], q["difficulty"]) for q, ok in observations if ok)
        total = len(observations)
        passed = sum(accepted.values())
        cells = []
        for task in TASKS:
            for difficulty in ("easy", "hard"):
                cell = (task, difficulty)
                n, k = generated[cell], accepted[cell]
                all_ids = {q["prompt_id"] for q, _ in observations
                           if (q["task"], q["difficulty"]) == cell}
                good_ids = {q["prompt_id"] for q, ok in observations
                            if ok and (q["task"], q["difficulty"]) == cell}
                cells.append({
                    "task": task, "difficulty": difficulty, "generated": n,
                    "accepted": k, "acceptance_rate": k / n if n else None,
                    "proposed_share": n / total,
                    "accepted_share": k / passed if passed else None,
                    "unique_proposed_prompts": len(all_ids),
                    "unique_accepted_prompts": len(good_ids),
                    "question_coverage": len(good_ids) / len(all_ids) if all_ids else None,
                })
        tv = (sum(abs(c["accepted_share"] - c["proposed_share"]) for c in cells) / 2
              if passed else None)
        task_tv = (sum(abs(sum(c["accepted"] for c in cells if c["task"] == t) / passed
                           - sum(c["generated"] for c in cells if c["task"] == t) / total)
                       for t in TASKS) / 2 if passed else None)
        reports.append({"arm": arm, "seed": seed, "round": round_id,
                        "generated": total, "accepted": passed,
                        "status": "accepted_pool" if passed else "empty_accepted_pool",
                        "tv_cells_accepted_vs_proposed": tv,
                        "tv_tasks_accepted_vs_proposed": task_tv, "cells": cells})
    return {"evidence_type": "candidate_audit_not_training_exposure",
            "groups": reports, "candidate_count": len(seen)}


def illustrate():
    q = [0.25] * 4
    rates = [0.9, 0.6, 0.3, 0.1]
    mass = sum(x * a for x, a in zip(q, rates))
    p = [x * a / mass for x, a in zip(q, rates)]
    return {"evidence_type": "analytical_illustration_no_model",
            "proposed_shares": q, "assumed_acceptance_rates": rates,
            "expected_accepted_shares": p,
            "tv_accepted_vs_proposed": sum(abs(a - b) for a, b in zip(q, p)) / 2,
            "warning": "One-step selection identity; no training or capability evidence."}


def read_jsonl(path):
    with Path(path).open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def write_new(path, value, jsonl=False):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as handle:
        if jsonl:
            for row in value:
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")
        else:
            json.dump(value, handle, indent=2, ensure_ascii=False, allow_nan=False)
            handle.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    gen = sub.add_parser("generate")
    gen.add_argument("--per-cell", type=int, default=64)
    gen.add_argument("--seed", type=int, default=801415)
    gen.add_argument("--output", required=True)
    demo = sub.add_parser("illustrate")
    demo.add_argument("--output", required=True)
    check = sub.add_parser("audit")
    check.add_argument("--questions", required=True)
    check.add_argument("--candidates", required=True)
    check.add_argument("--output", required=True)
    args = parser.parse_args()
    if args.command == "generate":
        write_new(args.output, generate(args.per_cell, args.seed), jsonl=True)
    elif args.command == "illustrate":
        write_new(args.output, illustrate())
    else:
        result = audit(read_jsonl(args.questions), read_jsonl(args.candidates))
        write_new(args.output, result)
    print("WROTE", args.output)


if __name__ == "__main__":
    main()
