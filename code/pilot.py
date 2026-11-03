"""One-round feasibility pilot. Selection only; no confirmatory test claims."""
import argparse
from collections import Counter
import gc
import hashlib
import json
from pathlib import Path
import random
import time

from filtering import TASKS, audit, correct, read_jsonl, write_new


def partition(questions, seed_count, candidate_count, eval_count, seed):
    audit(questions, [])
    rng = random.Random(seed)
    result = {"seed": [], "candidate": [], "selection": []}
    for task in TASKS:
        for difficulty in ("easy", "hard"):
            train = sorted([q for q in questions if q["split"] == "train"
                            and q["task"] == task and q["difficulty"] == difficulty],
                           key=lambda q: q["prompt_id"])
            holdout = sorted([q for q in questions if q["split"] == "selection"
                              and q["task"] == task and q["difficulty"] == difficulty],
                             key=lambda q: q["prompt_id"])
            if min(seed_count, candidate_count, eval_count) < 1:
                raise ValueError("Partition counts must be positive")
            if len(train) < seed_count + candidate_count or len(holdout) < eval_count:
                raise ValueError("Insufficient questions per cell")
            rng.shuffle(train)
            rng.shuffle(holdout)
            result["seed"].extend(train[:seed_count])
            result["candidate"].extend(train[seed_count:seed_count + candidate_count])
            result["selection"].extend(holdout[:eval_count])
    return result


def pool_for(arm, questions, candidates):
    lookup = {q["prompt_id"]: q for q in questions}
    audit(questions, candidates)
    result = []
    for row in candidates:
        q = lookup[row["prompt_id"]]
        if arm in ("pooled_correct", "balanced_correct") and not correct(q, row["prediction"]):
            continue
        result.append({**q, "answer": q["target"] if arm == "oracle" else row["prediction"]})
    if arm not in ("oracle", "unfiltered", "pooled_correct", "balanced_correct"):
        raise ValueError("Unknown arm")
    missing = [t for t in TASKS if not any(q["task"] == t for q in result)]
    reason = "empty_pool" if not result else (
        "zero_acceptance_tasks:" + ",".join(missing) if arm == "balanced_correct" and missing else None)
    return result, reason


def sample_schedule(pool, arm, count, seed):
    if not pool:
        raise ValueError("Empty training pool")
    rng = random.Random(seed)
    if arm == "balanced_correct":
        groups = {t: [q for q in pool if q["task"] == t] for t in TASKS}
        if any(not v for v in groups.values()) or count % len(TASKS):
            raise ValueError("Cannot satisfy equal task exposure")
        chosen = [rng.choice(groups[TASKS[i % len(TASKS)]]) for i in range(count)]
        rng.shuffle(chosen)
        return chosen
    return [rng.choice(pool) for _ in range(count)]


def encode_example(tokenizer, question, answer, max_length):
    prompt = tokenizer.encode(question["prompt"] + "\nAnswer:", add_special_tokens=False)
    response = tokenizer.encode(answer, add_special_tokens=False)
    if tokenizer.eos_token_id is None:
        raise ValueError("EOS token required")
    response.append(tokenizer.eos_token_id)
    if not prompt or len(prompt) + len(response) > max_length:
        raise ValueError("Sequence exceeds budget; refusing truncation")
    return prompt + response, [-100] * len(prompt) + response


def sequence_loss(logits, labels):
    import torch.nn.functional as F
    shifted = labels[:, 1:]
    tokens = F.cross_entropy(logits[:, :-1].float().transpose(1, 2), shifted,
                             reduction="none", ignore_index=-100)
    counts = shifted.ne(-100).sum(dim=1)
    if (counts == 0).any():
        raise ValueError("No supervised tokens")
    return (tokens.sum(dim=1) / counts).mean()


def train(model, tokenizer, schedule, config, steps, directory, device):
    import torch
    directory.mkdir()
    micro, accumulation = config["micro_batch"], config["gradient_accumulation"]
    effective = micro * accumulation
    assert len(schedule) == steps * effective
    optimizer = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad],
                                 lr=config["learning_rate"])
    model.train()
    model.config.use_cache = False
    exposures = Counter()
    token_exposures = Counter()
    losses = []
    start = time.perf_counter()
    with (directory / "exposure.jsonl").open("x", encoding="utf-8") as log:
        for step in range(steps):
            optimizer.zero_grad(set_to_none=True)
            step_loss = 0.0
            for sub in range(accumulation):
                offset = step * effective + sub * micro
                rows = schedule[offset:offset + micro]
                encoded = [encode_example(tokenizer, q, q["answer"], config["max_sequence_tokens"])
                           for q in rows]
                width = max(len(ids) for ids, _ in encoded)
                ids = torch.full((micro, width), tokenizer.pad_token_id, dtype=torch.long, device=device)
                labels = torch.full_like(ids, -100)
                mask = torch.zeros_like(ids)
                for i, (q, (values, targets)) in enumerate(zip(rows, encoded)):
                    ids[i, :len(values)] = torch.tensor(values, device=device)
                    labels[i, :len(values)] = torch.tensor(targets, device=device)
                    mask[i, :len(values)] = 1
                    n = sum(x != -100 for x in targets)
                    exposures[q["task"]] += 1
                    token_exposures[q["task"]] += n
                    log.write(json.dumps({"step": step, "prompt_id": q["prompt_id"],
                                          "task": q["task"], "difficulty": q["difficulty"],
                                          "loss_tokens": n}) + "\n")
                loss = sequence_loss(model(input_ids=ids, attention_mask=mask).logits, labels)
                (loss / accumulation).backward()
                step_loss += loss.item() / accumulation
            torch.nn.utils.clip_grad_norm_([p for p in model.parameters() if p.requires_grad], 1.0)
            optimizer.step()
            losses.append(step_loss)
            if (step + 1) % 10 == 0 or step + 1 == steps:
                print("TRAIN", directory.name, step + 1, "/", steps, "loss", round(step_loss, 4), flush=True)
    model.save_pretrained(directory / "adapter")
    unique = len({q["prompt_id"] for q in schedule})
    result = {"optimizer_updates": steps, "effective_batch": effective,
              "sample_exposure": dict(exposures), "loss_token_exposure": dict(token_exposures),
              "unique_training_prompts": unique, "repeat_fraction": 1 - unique / len(schedule),
              "loss": losses, "seconds": time.perf_counter() - start,
              "loss_weighting": "mean_per_answer_sequence_including_eos"}
    write_new(directory / "training.json", result)
    model.config.use_cache = True
    del optimizer
    return result


def generate_rows(model, tokenizer, questions, config, arm, round_id, destination):
    import torch
    model.eval()
    rows = []
    start = time.perf_counter()
    with destination.open("x", encoding="utf-8") as log:
        for q in questions:
            batch = tokenizer(q["prompt"] + "\nAnswer:", add_special_tokens=False,
                              return_tensors="pt").to(next(model.parameters()).device)
            length = batch["input_ids"].shape[1]
            if length > config["max_sequence_tokens"] - config["max_new_tokens"]:
                raise ValueError("Prompt exceeds generation budget")
            with torch.inference_mode():
                generated = model.generate(**batch, max_new_tokens=config["max_new_tokens"],
                                           do_sample=False, pad_token_id=tokenizer.pad_token_id,
                                           eos_token_id=tokenizer.eos_token_id)[0, length:]
            row = {"arm": arm, "seed": config["seed"], "round": round_id,
                   "prompt_id": q["prompt_id"], "candidate_id": "0",
                   "prediction": tokenizer.decode(generated, skip_special_tokens=True),
                   "input_tokens": length, "generated_tokens": len(generated)}
            rows.append(row)
            log.write(json.dumps(row) + "\n")
            log.flush()
            if len(rows) % 32 == 0:
                print("GENERATE", arm, len(rows), "/", len(questions), flush=True)
    write_new(destination.with_suffix(".cost.json"), {"seconds": time.perf_counter() - start,
              "input_tokens": sum(r["input_tokens"] for r in rows),
              "generated_tokens": sum(r["generated_tokens"] for r in rows)})
    return rows


def metrics(questions, rows):
    lookup = {q["prompt_id"]: q for q in questions}
    totals, passed = Counter(), Counter()
    for row in rows:
        q = lookup[row["prompt_id"]]
        key = q["task"] + "/" + q["difficulty"]
        totals[key] += 1
        passed[key] += int(correct(q, row["prediction"]))
    task_acc = {t: sum(passed[k] for k in totals if k.startswith(t + "/")) /
                sum(totals[k] for k in totals if k.startswith(t + "/")) for t in TASKS}
    return {"split": "selection", "task_accuracy": task_acc,
            "cell_accuracy": {k: passed[k] / v for k, v in totals.items()},
            "macro_accuracy": sum(task_acc.values()) / len(TASKS),
            "worst_task_accuracy": min(task_acc.values()), "count": len(rows)}


def run(questions_path, config_path, output):
    config = json.loads(Path(config_path).read_text(encoding="utf-8"))
    for key in ("seed_per_cell", "candidate_per_cell", "selection_per_cell", "seed_steps",
                "update_steps", "micro_batch", "gradient_accumulation", "lora_rank",
                "lora_alpha", "max_sequence_tokens", "max_new_tokens"):
        if type(config[key]) is not int or config[key] < 1:
            raise ValueError("Expected positive integer: " + key)
    if type(config["seed"]) is not int or not config.get("revision"):
        raise ValueError("Integer seed and explicit model revision required")
    if not 0 < config["learning_rate"] < 1:
        raise ValueError("Invalid learning rate")
    if config["max_new_tokens"] >= config["max_sequence_tokens"]:
        raise ValueError("Generation budget leaves no prompt room")
    effective = config["micro_batch"] * config["gradient_accumulation"]
    if any(config[k] * effective % len(TASKS) for k in ("seed_steps", "update_steps")):
        raise ValueError("Budget must permit exactly equal task exposure")
    questions = read_jsonl(questions_path)
    parts = partition(questions, config["seed_per_cell"], config["candidate_per_cell"],
                      config["selection_per_cell"], config["seed"])
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    metadata = {"status": "running", "evidence_type": "one_round_selection_pilot",
                "config": config, "test_viewed": False,
                "questions_sha256": hashlib.sha256(Path(questions_path).read_bytes()).hexdigest(),
                "budget_note": "Updates/batch matched; answer-token totals measured, not forced equal."}
    start = time.perf_counter()
    def save_status():
        (output / "run.json").write_text(json.dumps(metadata, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    def save_metrics(report):
        (output / "selection-metrics.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    save_status()
    write_new(output / "partition.json", {k: [q["prompt_id"] for q in v] for k, v in parts.items()})
    try:
        import torch
        import transformers
        import peft
        from transformers import AutoModelForCausalLM, AutoTokenizer, set_seed
        from peft import LoraConfig, PeftModel, get_peft_model
        if not torch.cuda.is_available():
            raise RuntimeError("Pilot requires Colab GPU; no CPU fallback")
        set_seed(config["seed"])
        common = {"revision": config["revision"], "trust_remote_code": False}
        tokenizer = AutoTokenizer.from_pretrained(config["model_name"], **common)
        if tokenizer.pad_token_id is None:
            tokenizer.pad_token = tokenizer.eos_token
        metadata.update({"torch": torch.__version__, "transformers": transformers.__version__,
                         "peft": peft.__version__, "cuda": torch.version.cuda,
                         "gpu": torch.cuda.get_device_name()})
        torch.cuda.reset_peak_memory_stats()
        def base():
            return AutoModelForCausalLM.from_pretrained(config["model_name"],
                    torch_dtype=torch.float32, **common).to("cuda")
        model = get_peft_model(base(), LoraConfig(task_type="CAUSAL_LM", r=config["lora_rank"],
                              lora_alpha=config["lora_alpha"], lora_dropout=0.0,
                              target_modules=["q_proj", "v_proj"]))
        metadata["resolved_revision"] = getattr(model.config, "_commit_hash", None)
        metadata["trainable_parameters"] = sum(p.numel() for p in model.parameters() if p.requires_grad)
        save_status()
        cold = generate_rows(model, tokenizer, parts["selection"], config, "cold", 0, output / "cold.jsonl")
        report = {"cold": metrics(parts["selection"], cold)}
        save_metrics(report)
        seed_pool = [{**q, "answer": q["target"]} for q in parts["seed"]]
        effective = config["micro_batch"] * config["gradient_accumulation"]
        train(model, tokenizer, sample_schedule(seed_pool, "balanced_correct", config["seed_steps"] * effective,
              config["seed"]), config, config["seed_steps"], output / "seed_sft", "cuda")
        rows = generate_rows(model, tokenizer, parts["selection"], config, "seed", 0, output / "seed-selection.jsonl")
        report["frozen_seed"] = metrics(parts["selection"], rows)
        save_metrics(report)
        candidates = generate_rows(model, tokenizer, parts["candidate"], config, "seed_pool", 0, output / "candidates.jsonl")
        write_new(output / "audit.json", audit(questions, candidates))
        del model
        gc.collect()
        torch.cuda.empty_cache()
        for arm in ("oracle", "unfiltered", "pooled_correct", "balanced_correct"):
            pool, reason = pool_for(arm, questions, candidates)
            if reason:
                report[arm] = {"status": "infeasible", "reason": reason}
                save_metrics(report)
                continue
            set_seed(config["seed"])
            model = PeftModel.from_pretrained(base(), output / "seed_sft/adapter", is_trainable=True)
            train(model, tokenizer, sample_schedule(pool, arm, config["update_steps"] * effective,
                  config["seed"]), config, config["update_steps"], output / arm, "cuda")
            rows = generate_rows(model, tokenizer, parts["selection"], config, arm, 1, output / (arm + "-selection.jsonl"))
            report[arm] = {"status": "complete", **metrics(parts["selection"], rows)}
            save_metrics(report)
            del model
            gc.collect()
            torch.cuda.empty_cache()
        metadata["status"] = "complete"
        metadata["peak_allocated_bytes"] = torch.cuda.max_memory_allocated()
    except Exception as error:
        metadata.update(status="failed", error_type=type(error).__name__, error=str(error))
        raise
    finally:
        metadata["wall_seconds"] = time.perf_counter() - start
        save_status()
    return metadata


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--questions", required=True)
    parser.add_argument("--config", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    run(args.questions, args.config, args.output)
