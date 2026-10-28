"""Frozen causal-LM feasibility probe on train questions; no optimizer or training."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import random
import time

from filtering import TASKS, audit, correct, read_jsonl


def select_questions(questions, per_cell, seed):
    audit(questions, [])  # validate IDs, targets and splits before loading any model
    if type(per_cell) is not int or per_cell < 1:
        raise ValueError("per-cell count must be a positive integer")
    rng = random.Random(seed)
    selected = []
    for task in TASKS:
        for difficulty in ("easy", "hard"):
            pool = sorted((q for q in questions if q["split"] == "train"
                           and q["task"] == task and q["difficulty"] == difficulty),
                          key=lambda q: q["prompt_id"])
            if len(pool) < per_cell:
                raise ValueError("Not enough train questions in every task/difficulty cell")
            selected.extend(rng.sample(pool, per_cell))
    return selected


def summarize(questions, candidates):
    lookup = {q["prompt_id"]: q for q in questions}
    groups = defaultdict(lambda: {"count": 0, "correct": 0,
                                  "input_tokens": 0, "generated_tokens": 0})
    for row in candidates:
        q = lookup[row["prompt_id"]]
        cell = groups[(q["task"], q["difficulty"])]
        cell["count"] += 1
        cell["correct"] += int(correct(q, row["prediction"]))
        cell["input_tokens"] += row["input_tokens"]
        cell["generated_tokens"] += row["generated_tokens"]
    cells = [{"task": task, "difficulty": difficulty, **values,
              "accuracy": values["correct"] / values["count"]}
             for (task, difficulty), values in sorted(groups.items())]
    return {"evidence_type": "frozen_train_probe_not_self_training",
            "candidate_count": len(candidates), "cells": cells}


def run(questions_path, config_path, output):
    config = json.loads(Path(config_path).read_text(encoding="utf-8"))
    questions = read_jsonl(questions_path)
    selected = select_questions(questions, config["max_questions_per_cell"], config["seed"])
    if type(config["seed"]) is not int or type(config["round"]) is not int or config["round"] < 0:
        raise ValueError("seed/round must be valid integers")
    if type(config["allow_cpu"]) is not bool or type(config["do_sample"]) is not bool:
        raise ValueError("allow_cpu/do_sample must be booleans")
    if not isinstance(config["arm"], str) or not config["arm"].strip():
        raise ValueError("arm must be a nonempty string")
    for key in ("max_input_tokens", "max_new_tokens"):
        if type(config[key]) is not int or config[key] < 1:
            raise ValueError("Token budgets must be positive integers")
    if config["do_sample"] and config["temperature"] <= 0:
        raise ValueError("Sampling temperature must be positive")
    model_path = Path(config["model_name"])
    if not model_path.is_dir() and not config.get("revision"):
        raise ValueError("Remote models need an explicit revision")
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    start = time.perf_counter()
    metadata = {"status": "running", "evidence_type": "frozen_train_probe_not_self_training",
                "selected_prompt_ids": [q["prompt_id"] for q in selected],
                "questions_sha256": hashlib.sha256(Path(questions_path).read_bytes()).hexdigest(),
                "config": config, "parameter_updates": 0}

    def save_json(name, value):
        (output / name).write_text(json.dumps(value, indent=2, allow_nan=False) + "\n",
                                  encoding="utf-8")

    save_json("config.json", config)
    save_json("run.json", metadata)
    try:
        import torch
        import transformers
        from transformers import AutoModelForCausalLM, AutoTokenizer, set_seed

        cuda = torch.cuda.is_available()
        if not cuda and not config["allow_cpu"]:
            raise RuntimeError("CUDA required by this config; select a GPU runtime")
        device = "cuda" if cuda else "cpu"
        set_seed(config["seed"])
        common = {"trust_remote_code": False}
        if config.get("revision"):
            common["revision"] = config["revision"]
        tokenizer = AutoTokenizer.from_pretrained(config["model_name"], **common)
        model = AutoModelForCausalLM.from_pretrained(
            config["model_name"], torch_dtype=torch.float16 if cuda else torch.float32,
            **common).to(device).eval()
        pad = tokenizer.pad_token_id
        if pad is None:
            pad = tokenizer.eos_token_id
        if pad is None:
            raise ValueError("Tokenizer needs a pad or EOS token")
        metadata.update({"torch": torch.__version__, "transformers": transformers.__version__,
                         "device": device, "resolved_revision": getattr(model.config, "_commit_hash", None)})
        if cuda:
            metadata["gpu"] = torch.cuda.get_device_name()
            torch.cuda.reset_peak_memory_stats()
        save_json("run.json", metadata)
        rows = []
        with (output / "candidates.jsonl").open("x", encoding="utf-8") as handle:
            for q in selected:
                batch = tokenizer(q["prompt"] + "\nAnswer:", return_tensors="pt",
                                  truncation=False).to(device)
                length = batch["input_ids"].shape[1]
                if length > config["max_input_tokens"]:
                    raise ValueError("Prompt exceeds max_input_tokens; refusing silent truncation")
                settings = {"max_new_tokens": config["max_new_tokens"],
                            "do_sample": config["do_sample"], "pad_token_id": pad}
                if config["do_sample"]:
                    settings["temperature"] = config["temperature"]
                if cuda:
                    torch.cuda.synchronize()
                tick = time.perf_counter()
                with torch.inference_mode():
                    generated = model.generate(**batch, **settings)[0, length:]
                if cuda:
                    torch.cuda.synchronize()
                row = {"arm": config["arm"], "seed": config["seed"], "round": config["round"],
                       "prompt_id": q["prompt_id"], "candidate_id": "0",
                       "prediction": tokenizer.decode(generated, skip_special_tokens=True),
                       "input_tokens": length, "generated_tokens": len(generated),
                       "generation_seconds": time.perf_counter() - tick}
                rows.append(row)
                handle.write(json.dumps(row) + "\n")
                handle.flush()
        save_json("audit.json", audit(questions, rows))
        save_json("metrics.json", summarize(questions, rows))
        metadata["status"] = "complete"
        metadata["candidate_count"] = len(rows)
        if cuda:
            metadata["peak_allocated_bytes"] = torch.cuda.max_memory_allocated()
    except Exception as error:
        metadata.update({"status": "failed", "error_type": type(error).__name__,
                         "error": str(error)})
        raise
    finally:
        metadata["wall_seconds"] = time.perf_counter() - start
        save_json("run.json", metadata)
    return metadata


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--questions", required=True)
    parser.add_argument("--config", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = run(args.questions, args.config, args.output)
    print("PROBE_COMPLETE", result["candidate_count"])


if __name__ == "__main__":
    main()
