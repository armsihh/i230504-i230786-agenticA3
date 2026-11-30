"""Step 3: QLoRA SFT (A1). Run on a CUDA GPU (Colab T4) after building the data.

    python -m harness.build_sft_data --out data_sft.jsonl
    python -m harness.leakage_check data_sft.jsonl
    python scripts/train_sft.py

Every training setting comes from harness/config.yaml. The one thing we do to the data:
a prompt longer than max_seq_len would push the answer off the end (nothing to learn),
so we shorten the DOCUMENTS block until prompt + answer fit. MEMORY, QUESTION and the
answer are never cut. Writes adapters/a1/, sft_loss.png and training_stats.json.
"""
import inspect
import json
import sys
import time
from pathlib import Path

import torch
import yaml
from datasets import Dataset
from peft import LoraConfig
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
from trl import SFTConfig, SFTTrainer

ROOT = Path(__file__).resolve().parent.parent
cfg = yaml.safe_load(open(ROOT / "harness" / "config.yaml", encoding="utf-8"))
T, BASE, SEED = cfg["training"], cfg["model"]["base_model"], cfg["seeds"][0]
MARK = "\n\nMEMORY:\n"


def fit(row, tok):
    """Trim the end of DOCUMENTS until the whole chat fits max_seq_len."""
    system, user, reply = (dict(m) for m in row["messages"])
    docs, tail = user["content"].split(MARK, 1)
    trimmed = False
    while True:
        user["content"] = docs + MARK + tail
        n = len(tok.apply_chat_template([system, user, reply], tokenize=True))
        if n <= T["max_seq_len"]:
            return {"prompt": [system, user], "completion": [reply]}, trimmed, n
        if len(docs) < 200:
            return None, True, n
        docs, trimmed = docs[: int(len(docs) * 0.85)], True


def only_known(cls, **kw):
    """Pass only the settings this TRL version knows (names changed between versions)."""
    names = set(getattr(cls, "__dataclass_fields__", {})) or set(inspect.signature(cls).parameters)
    if "max_length" not in names and "max_seq_length" in names:
        kw["max_seq_length"] = kw.pop("max_length")
    dropped = [k for k in kw if k not in names]
    if dropped:
        print("note: this TRL version ignores", dropped)
    return cls(**{k: v for k, v in kw.items() if k in names})


def main():
    assert torch.cuda.is_available(), "No GPU: in Colab choose Runtime > Change runtime type > T4 GPU"
    tok = AutoTokenizer.from_pretrained(BASE)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token

    rows = [json.loads(l) for l in open(ROOT / "data_sft.jsonl", encoding="utf-8")]
    assert len(rows) <= T["max_train_examples"], "more examples than the fixed budget"
    kept, n_trimmed, n_dropped = [], 0, 0
    for r in rows:
        example, trimmed, _ = fit(r, tok)
        if example is None:
            n_dropped += 1
            continue
        n_trimmed += trimmed
        kept.append(example)
    print(f"{len(kept)} examples ({n_trimmed} with shortened documents, {n_dropped} dropped)")
    data = Dataset.from_list(kept).shuffle(seed=SEED)

    bnb = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                             bnb_4bit_compute_dtype=torch.float16, bnb_4bit_use_double_quant=True)
    model = AutoModelForCausalLM.from_pretrained(BASE, quantization_config=bnb, device_map="auto",
                                                 torch_dtype=torch.float16)
    model.config.use_cache = False
    lora = LoraConfig(r=T["lora_r"], lora_alpha=T["lora_alpha"], lora_dropout=T["lora_dropout"],
                      target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
                      task_type="CAUSAL_LM")
    args = only_known(
        SFTConfig, output_dir=str(ROOT / "outputs" / "sft"), num_train_epochs=T["epochs"],
        learning_rate=T["learning_rate"], per_device_train_batch_size=1, gradient_accumulation_steps=8,
        lr_scheduler_type="cosine", warmup_ratio=0.03, logging_steps=10, save_strategy="no", fp16=True,
        bf16=False, gradient_checkpointing=True, max_length=T["max_seq_len"], completion_only_loss=True,
        seed=SEED, report_to="none")
    key = "processing_class" if "processing_class" in inspect.signature(SFTTrainer.__init__).parameters else "tokenizer"
    trainer = SFTTrainer(model=model, args=args, train_dataset=data, peft_config=lora, **{key: tok})

    t0 = time.time()
    trainer.train()
    minutes = (time.time() - t0) / 60
    out = ROOT / "adapters" / "a1"
    trainer.model.save_pretrained(out)
    tok.save_pretrained(out)

    history = [h for h in trainer.state.log_history if "loss" in h]
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.plot([h["step"] for h in history], [h["loss"] for h in history])
    plt.xlabel("step")
    plt.ylabel("training loss")
    plt.title("SFT training loss")
    plt.savefig(ROOT / "sft_loss.png", dpi=150, bbox_inches="tight")

    stats = {
        "examples": len(kept), "documents_shortened": n_trimmed, "dropped": n_dropped,
        "minutes": round(minutes, 1), "gpu_hours": round(minutes / 60, 3),
        "gpu": torch.cuda.get_device_name(0), "first_loss": history[0]["loss"], "last_loss": history[-1]["loss"],
        "steps": history[-1]["step"], "seed": SEED, **{k: T[k] for k in (
            "epochs", "lora_r", "lora_alpha", "lora_dropout", "learning_rate", "max_seq_len")},
    }
    (ROOT / "training_stats.json").write_text(json.dumps(stats, indent=2))
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    sys.exit(main())
