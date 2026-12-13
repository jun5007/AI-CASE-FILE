
import argparse
import hashlib
import json
import os
import subprocess
from pathlib import Path

ROOT = Path("/data/REDACTED/AI-CASE-FILE")
PRIVATE = ROOT / "private"
DATA = PRIVATE / "llm_sft_v1"
REV = "b968826d9c46dd6066d109eabc6255188de91218"
MODEL = PRIVATE / "models" / ("Qwen3-8B-" + REV)

SPECS = {
    "train": (
        "train_8b_context_candidate_unverified_step154.jsonl",
        "afdcf9f9f1e75b53e478abf4dd1609d70c54eea0fa974ec3cdf12e8154cc7c80",
        1090
    ),
    "dev": (
        "dev_8b_context_candidate_unverified_step154.jsonl",
        "c8376d62f4fe9b705f141c89295022069706193d735418af4e54d64c678095c6",
        109
    )
}

os.environ["HF_HOME"] = str(PRIVATE / "hf_cache")
os.environ["HF_HUB_CACHE"] = str(PRIVATE / "hf_cache" / "hub")
os.environ["HF_XET_CACHE"] = str(PRIVATE / "hf_cache" / "xet")
os.environ["XDG_CACHE_HOME"] = str(PRIVATE / "cache")
os.environ["TMPDIR"] = str(ROOT / "tmp")
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["TOKENIZERS_PARALLELISM"] = "false"

def verify_data():
    if not MODEL.is_dir():
        raise RuntimeError("Qwen3-8B model missing")

    loaded = {}
    all_cases = {}

    for split, (name, sha, count) in SPECS.items():
        path = DATA / name
        if not path.is_file() or path.is_symlink():
            raise RuntimeError(split + " file missing")

        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != sha:
            raise RuntimeError(split + " SHA256 mismatch")

        records = [
            json.loads(line)
            for line in raw.decode("utf-8").splitlines()
            if line.strip()
        ]

        if len(records) != count:
            raise RuntimeError(split + " count mismatch")

        cases = set()

        for row in records:
            cases.add(str(row["case_id"]))

            if row.get("train_eligible") is not False:
                raise RuntimeError("Unexpected approval flag")

            if not (
                row["required_article_count"] >= 1
                and row["missing_article_count"] == 0
            ):
                raise RuntimeError("Strict filter violation")

            if row["total_tokens"] > 512:
                raise RuntimeError("Sequence length violation")

        loaded[split] = records
        all_cases[split] = cases

        print(split, "verified:", len(records), flush=True)

    if all_cases["train"] & all_cases["dev"]:
        raise RuntimeError("Case leakage")

    return loaded

def verify_approval():
    path = DATA / "training_approval.json"

    if not path.is_file() or path.is_symlink():
        raise RuntimeError(
            "TRAINING BLOCKED: approval record not created"
        )

    approval = json.loads(path.read_text(encoding="utf-8"))

    required = [
        "license_terms_reviewed",
        "privacy_review_completed",
        "legal_answer_review_completed",
        "gpu_use_authorized"
    ]

    if any(approval.get(key) is not True for key in required):
        raise RuntimeError("TRAINING BLOCKED: approval incomplete")

    if approval.get("train_sha256") != SPECS["train"][1]:
        raise RuntimeError("TRAINING BLOCKED: approved data mismatch")

    if approval.get("dev_sha256") != SPECS["dev"][1]:
        raise RuntimeError("TRAINING BLOCKED: approved dev mismatch")

def verify_gpu():
    output = subprocess.check_output(
        [
            "nvidia-smi",
            "--query-gpu=memory.used,memory.free",
            "--format=csv,noheader,nounits"
        ],
        text=True
    )

    line = output.strip().splitlines()
    if len(line) != 1:
        raise RuntimeError("Expected exactly one GPU")

    used, free = [
        int(x.strip()) for x in line[0].split(",")
    ]

    print("GPU used MiB:", used)
    print("GPU free MiB:", free)

    if used > 1500 or free < 10300:
        raise RuntimeError(
            "TRAINING BLOCKED: GPU not available exclusively"
        )

def prepare_examples(records, tokenizer):
    import hashlib
    import importlib.util
    from pathlib import Path
    from torch.utils.data import Dataset

    spec = importlib.util.find_spec("trl")

    if not spec or not spec.submodule_search_locations:
        raise RuntimeError("TRL unavailable")

    template_path = (
        Path(spec.submodule_search_locations[0])
        / "chat_templates"
        / "qwen3_training.jinja"
    )

    template_bytes = template_path.read_bytes()

    expected_sha = (
        "1907918feb7afcf18fac8db1a419985b4773ac434e353cfae91b1949dcbf592b"
    )

    if hashlib.sha256(template_bytes).hexdigest() != expected_sha:
        raise RuntimeError("Qwen3 training template changed")

    template = template_bytes.decode("utf-8")

    def flat(value):
        if hasattr(value, "keys"):
            value = value["input_ids"]

        if hasattr(value, "tolist"):
            value = value.tolist()

        if isinstance(value, tuple):
            value = list(value)

        if not isinstance(value, list):
            raise RuntimeError("Unexpected tokenizer output")

        if value and isinstance(value[0], (list, tuple)):
            if len(value) != 1:
                raise RuntimeError("Unexpected tokenizer batch")
            value = list(value[0])

        if any(not isinstance(x, int) for x in value):
            raise RuntimeError("Non-integer token value")

        return value

    class LegalDataset(Dataset):
        def __init__(self, rows):
            self.rows = rows

        def __len__(self):
            return len(self.rows)

        def __getitem__(self, index):
            messages = self.rows[index]["messages"]

            if (
                not isinstance(messages, list)
                or len(messages) < 2
                or messages[-1].get("role") != "assistant"
            ):
                raise RuntimeError("Invalid chat messages")

            kwargs = {
                "chat_template": template,
                "tokenize": True,
                "enable_thinking": False
            }

            prompt = flat(
                tokenizer.apply_chat_template(
                    messages[:-1],
                    add_generation_prompt=True,
                    **kwargs
                )
            )

            result = tokenizer.apply_chat_template(
                messages,
                add_generation_prompt=False,
                return_dict=True,
                return_assistant_tokens_mask=True,
                **kwargs
            )

            ids = flat(result["input_ids"])
            mask = flat(result["assistant_masks"])

            if len(ids) > 512:
                raise RuntimeError("Sequence over 512 tokens")

            if ids[:len(prompt)] != prompt:
                raise RuntimeError("Prompt boundary mismatch")

            if len(ids) != len(mask):
                raise RuntimeError("Assistant mask length mismatch")

            if not 0 < sum(mask) < len(ids):
                raise RuntimeError("Invalid supervised token count")

            if any(x not in (0, 1) for x in mask):
                raise RuntimeError("Invalid assistant mask value")

            if any(mask[:len(prompt)]):
                raise RuntimeError("Prompt tokens are supervised")

            selected = [
                token for token, marked in zip(ids, mask)
                if marked
            ]

            decoded = tokenizer.decode(
                selected,
                skip_special_tokens=False,
                clean_up_tokenization_spaces=False
            )

            expected = messages[-1]["content"]

            if not decoded.startswith(expected):
                raise RuntimeError("Supervised answer mismatch")

            end_id = tokenizer.convert_tokens_to_ids("<|im_end|>")

            if end_id not in selected:
                raise RuntimeError("Missing supervised answer end")

            labels = [
                token if marked else -100
                for token, marked in zip(ids, mask)
            ]

            return {
                "input_ids": ids,
                "attention_mask": [1] * len(ids),
                "labels": labels
            }

    return LegalDataset(records)

def train(records, max_steps):
    import torch
    from torch.nn.utils.rnn import pad_sequence
    from transformers import (
        AutoModelForCausalLM,
        AutoTokenizer,
        BitsAndBytesConfig,
        Trainer,
        TrainingArguments
    )
    from peft import (
        LoraConfig,
        get_peft_model,
        prepare_model_for_kbit_training
    )

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU unavailable")

    os.environ["PYTORCH_CUDA_ALLOC_CONF"] = \
        "expandable_segments:True"

    dtype = (
        torch.bfloat16
        if torch.cuda.is_bf16_supported()
        else torch.float16
    )

    tokenizer = AutoTokenizer.from_pretrained(
        str(MODEL),
        local_files_only=True,
        trust_remote_code=False
    )

    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token

    quant = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_use_double_quant=True,
        bnb_4bit_compute_dtype=dtype
    )

    print("Loading Qwen3-8B in 4-bit...", flush=True)

    model = AutoModelForCausalLM.from_pretrained(
        str(MODEL),
        quantization_config=quant,
        device_map={"": 0},
        dtype=dtype,
        attn_implementation="sdpa",
        low_cpu_mem_usage=True,
        local_files_only=True,
        trust_remote_code=False
    )

    model.config.use_cache = False

    model = prepare_model_for_kbit_training(
        model,
        use_gradient_checkpointing=True,
        gradient_checkpointing_kwargs={
            "use_reentrant": False
        }
    )

    lora = LoraConfig(
        r=8,
        lora_alpha=16,
        lora_dropout=0.05,
        bias="none",
        task_type="CAUSAL_LM",
        target_modules=[
            "q_proj",
            "k_proj",
            "v_proj",
            "o_proj",
            "gate_proj",
            "up_proj",
            "down_proj"
        ]
    )

    model = get_peft_model(model, lora)
    model.print_trainable_parameters()

    train_data = prepare_examples(
        records["train"], tokenizer
    )

    def collate(items):
        def pad(field, value):
            arrays = [
                torch.tensor(x[field], dtype=torch.long)
                for x in items
            ]
            return pad_sequence(
                arrays,
                batch_first=True,
                padding_value=value
            )

        return {
            "input_ids": pad(
                "input_ids", tokenizer.pad_token_id
            ),
            "attention_mask": pad("attention_mask", 0),
            "labels": pad("labels", -100)
        }

    run_dir = (
        DATA / "training_runs"
        / ("qwen3_8b_qlora_v2_step157_" + str(max_steps))
    )

    if run_dir.exists() or run_dir.is_symlink():
        raise RuntimeError("Run directory already exists")

    run_dir.mkdir(parents=True, mode=0o700)

    args = TrainingArguments(
        output_dir=str(run_dir / "trainer"),
        per_device_train_batch_size=1,
        gradient_accumulation_steps=8,
        max_steps=max_steps,
        learning_rate=0.0001,
        warmup_steps=0.03,
        lr_scheduler_type="cosine",
        optim="paged_adamw_8bit",
        gradient_checkpointing=True,
        gradient_checkpointing_kwargs={
            "use_reentrant": False
        },
        bf16=(dtype == torch.bfloat16),
        fp16=(dtype == torch.float16),
        save_strategy="no",
        eval_strategy="no",
        logging_steps=5,
        dataloader_num_workers=0,
        dataloader_pin_memory=False,
        remove_unused_columns=False,
        report_to="none",
        seed=42,
        data_seed=42
    )

    trainer = Trainer(
        model=model,
        args=args,
        train_dataset=train_data,
        data_collator=collate
    )

    print("Starting Qwen3-8B QLoRA training", flush=True)
    trainer.train()

    adapter_dir = run_dir / "adapter"
    model.save_pretrained(str(adapter_dir))
    tokenizer.save_pretrained(str(adapter_dir))

    print("TRAINING FINISHED", flush=True)
    print("Adapter location:", adapter_dir)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--mode",
        choices=["preflight", "train"],
        default="preflight"
    )
    parser.add_argument(
        "--max-steps",
        type=int,
        default=80
    )
    args = parser.parse_args()

    print("=== Qwen3-8B QLoRA Trainer ===", flush=True)

    records = verify_data()

    if args.mode == "preflight":
        print("Dataset integrity: PASS")
        print("Training approval: NOT ASSUMED")
        print("GPU model loading: NO")
        print("Training performed: NO")
        return

    if not 1 <= args.max_steps <= 1000:
        raise RuntimeError("Invalid max steps")

    verify_approval()
    verify_gpu()
    train(records, args.max_steps)

if __name__ == "__main__":
    main()
