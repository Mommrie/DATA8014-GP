"""Tiny random CPU training integration only; no pretrained model/download."""
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "code"))


def main():
    import torch
    from transformers import GPT2Config, GPT2LMHeadModel
    from pilot import train, sequence_loss, sample_schedule
    from filtering import generate
    torch.set_num_threads(1)
    torch.manual_seed(15)
    # Unequal answer lengths: check mean-of-sequence loss, not pooled-token mean.
    logits = torch.randn(2, 5, 8, requires_grad=True)
    labels = torch.tensor([[-100, -100, 2, -100, -100], [-100, -100, 3, 4, 1]])
    actual = sequence_loss(logits, labels)
    first = torch.nn.functional.cross_entropy(logits[0, 1:2], torch.tensor([2]))
    second = torch.nn.functional.cross_entropy(logits[1, 1:4], torch.tensor([3, 4, 1]))
    assert torch.allclose(actual, (first + second) / 2)
    actual.backward()
    assert torch.all(logits.grad[:, 0] == 0), "Prompt-only tokens leaked into loss"
    class Tokenizer:
        pad_token_id = 0
        eos_token_id = 1
        def encode(self, value, add_special_tokens=False):
            return [2 + ord(c) % 6 for c in value]
    model = GPT2LMHeadModel(GPT2Config(vocab_size=8, n_layer=1, n_head=1, n_embd=16,
                                      n_positions=256, eos_token_id=1, pad_token_id=0))
    before = model.transformer.wte.weight.detach().clone()
    pool = [{**q, "answer": q["target"]} for q in generate(1, 15) if q["split"] == "train"]
    schedule = sample_schedule(pool, "balanced_correct", 16, 15)
    with tempfile.TemporaryDirectory(prefix="data8014-pilot-smoke-") as directory:
        result = train(model, Tokenizer(), schedule,
                       {"micro_batch": 2, "gradient_accumulation": 2,
                        "learning_rate": 0.003, "max_sequence_tokens": 256},
                       4, Path(directory) / "train", "cpu")
        assert not torch.equal(before, model.transformer.wte.weight)
        assert result["sample_exposure"] == {t: 4 for t in ("reverse", "sort", "add", "count")}
        assert sum(result["loss_token_exposure"].values()) > 16
        assert len((Path(directory) / "train/exposure.jsonl").read_text().splitlines()) == 16
        assert (Path(directory) / "train/adapter/config.json").exists()
        print(json.dumps({"evidence_type": "tiny_random_cpu_training_only",
                          "sequence_equal_loss_and_masking": True, "parameter_update": True,
                          "optimizer_updates": 4, "exposure_rows": 16,
                          "lora_and_qwen_gpu_verified": False}))


if __name__ == "__main__":
    main()
