"""Optional offline random tiny-LM integration test; not research evidence."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]


def main():
    import torch
    import transformers
    from tokenizers import Tokenizer
    from tokenizers.models import WordLevel
    from tokenizers.pre_tokenizers import Whitespace
    from transformers import GPT2Config, GPT2LMHeadModel, PreTrainedTokenizerFast

    sys.path.insert(0, str(ROOT / "code"))
    from filtering import generate, write_new

    torch.set_num_threads(1)
    with tempfile.TemporaryDirectory(prefix="data8014-tiny-") as directory:
        work = Path(directory)
        model_dir = work / "tiny"
        vocab = {"[PAD]": 0, "[EOS]": 1, "[UNK]": 2, "Answer": 3, ":": 4, "0": 5, "1": 6}
        tokenizer = Tokenizer(WordLevel(vocab, unk_token="[UNK]"))
        tokenizer.pre_tokenizer = Whitespace()
        tokenizer = PreTrainedTokenizerFast(tokenizer_object=tokenizer, pad_token="[PAD]",
                                            eos_token="[EOS]", unk_token="[UNK]")
        tokenizer.save_pretrained(model_dir)
        GPT2LMHeadModel(GPT2Config(vocab_size=len(vocab), n_layer=1, n_head=1, n_embd=16,
                                 n_positions=256, bos_token_id=1, eos_token_id=1,
                                 pad_token_id=0)).save_pretrained(model_dir)
        questions = generate(1, 15)
        write_new(work / "questions.jsonl", questions, jsonl=True)
        config = json.loads((ROOT / "configs/probe.json").read_text(encoding="utf-8"))
        config.update({"model_name": str(model_dir), "revision": None, "allow_cpu": True,
                       "max_questions_per_cell": 1, "max_new_tokens": 2})
        write_new(work / "config.json", config)
        cmd = [sys.executable, str(ROOT / "code/lm_probe.py"), "--questions", str(work / "questions.jsonl"),
               "--config", str(work / "config.json"), "--output", str(work / "run")]
        result = subprocess.run(cmd, capture_output=True, text=True)
        assert result.returncode == 0, result.stderr
        metadata = json.loads((work / "run/run.json").read_text())
        audit = json.loads((work / "run/audit.json").read_text())
        assert metadata["status"] == "complete" and metadata["candidate_count"] == 8
        assert audit["candidate_count"] == 8 and metadata["parameter_updates"] == 0
        # A second run with an impossible context limit must retain a failed manifest.
        config["max_input_tokens"] = 1
        write_new(work / "bad-config.json", config)
        bad = [sys.executable, str(ROOT / "code/lm_probe.py"), "--questions", str(work / "questions.jsonl"),
               "--config", str(work / "bad-config.json"), "--output", str(work / "failed")]
        result = subprocess.run(bad, capture_output=True, text=True)
        failed = json.loads((work / "failed/run.json").read_text())
        assert result.returncode != 0 and failed["status"] == "failed"
        print(json.dumps({"evidence_type": "random_tiny_cpu_integration_only",
                          "candidate_count": 8, "failed_run_manifest_checked": True,
                          "torch": torch.__version__, "transformers": transformers.__version__}))


if __name__ == "__main__":
    main()
