
import os
import json
import math
import hashlib
from pathlib import Path

ROOT = Path('/data/REDACTED/AI-CASE-FILE')
BASE = Path('/data/REDACTED/AI-CASE-FILE/private/corpus_expansion_v3/qwen3_8b_v3_fast_experiment')
DATA = Path('/data/REDACTED/AI-CASE-FILE/private/corpus_expansion_v3/tokenized_korean_fast_384_r1')
MODEL = Path('/data/REDACTED/AI-CASE-FILE/private/models/Qwen3-8B-b968826d9c46dd6066d109eabc6255188de91218')

CONFIG = {'model': 'Qwen3-8B-b968826d9c46dd6066d109eabc6255188de91218', 'quantization': 'nf4', 'double_quantization': True, 'compute_dtype': 'bfloat16', 'lora_rank': 8, 'lora_alpha': 16, 'lora_dropout': 0.05, 'batch_size': 1, 'gradient_accumulation_steps': 4, 'epochs': 1, 'learning_rate': 0.0001, 'max_sequence_length': 384, 'optimizer': 'paged_adamw_8bit', 'gradient_checkpointing': True, 'seed': 42}

os.environ["HF_HOME"] = str(ROOT / "private/hf_home")
os.environ["XDG_CACHE_HOME"] = str(ROOT / "private/cache")
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
os.environ["TOKENIZERS_PARALLELISM"] = "false"
os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"
os.environ["WANDB_DISABLED"] = "true"

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def train(datasets):

    import torch

    from torch.utils.data import Dataset
    from torch.nn.utils.rnn import pad_sequence

    from transformers import (
        AutoTokenizer,
        AutoModelForCausalLM,
        BitsAndBytesConfig,
        TrainingArguments,
        Trainer,
        TrainerCallback,
        set_seed,
    )

    from peft import (
        LoraConfig,
        get_peft_model,
        prepare_model_for_kbit_training,
    )

    set_seed(CONFIG["seed"])

    assert torch.cuda.is_available()
    assert torch.cuda.is_bf16_supported()

    free, total = torch.cuda.mem_get_info(0)

    print(
        "CUDA free after initialization MiB:",
        round(free / 1048576, 2),
    )

    if free / 1048576 < 10000:
        raise RuntimeError(
            "TRAINING BLOCKED: insufficient CUDA memory"
        )

    torch.cuda.reset_peak_memory_stats(0)

    tokenizer = AutoTokenizer.from_pretrained(
        str(MODEL),
        local_files_only=True,
        trust_remote_code=False,
    )

    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token

    quant = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_use_double_quant=True,
        bnb_4bit_compute_dtype=torch.bfloat16,
    )

    print("Loading Qwen3-8B NF4...", flush=True)

    model = AutoModelForCausalLM.from_pretrained(
        str(MODEL),
        local_files_only=True,
        trust_remote_code=False,
        quantization_config=quant,
        device_map={"": 0},
        dtype=torch.bfloat16,
        attn_implementation="sdpa",
        low_cpu_mem_usage=True,
    )

    model.config.use_cache = False

    model = prepare_model_for_kbit_training(
        model,
        use_gradient_checkpointing=True,
        gradient_checkpointing_kwargs={
            "use_reentrant": False,
        },
    )

    adapter_config = LoraConfig(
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
            "down_proj",
        ],
    )

    model = get_peft_model(
        model,
        adapter_config,
    )

    model.print_trainable_parameters()

    trainable = [
        (name, parameter)
        for name, parameter in model.named_parameters()
        if parameter.requires_grad
    ]

    assert trainable

    assert all(
        "lora_" in name
        for name, _ in trainable
    )

    trainable_count = sum(
        parameter.numel()
        for _, parameter in trainable
    )

    initial_weights = {
        name: parameter.detach().cpu().clone()
        for name, parameter in trainable
    }

    class PersonaDataset(Dataset):

        def __init__(self, rows):
            self.rows = rows

        def __len__(self):
            return len(self.rows)

        def __getitem__(self, index):

            row = self.rows[index]

            return {
                key: row[key]
                for key in [
                    "input_ids",
                    "attention_mask",
                    "labels",
                ]
            }

    def collate(items):

        def pad(field, value):

            tensors = [
                torch.tensor(
                    item[field],
                    dtype=torch.long,
                )
                for item in items
            ]

            return pad_sequence(
                tensors,
                batch_first=True,
                padding_value=value,
            )

        return {
            "input_ids": pad(
                "input_ids",
                tokenizer.pad_token_id,
            ),
            "attention_mask": pad(
                "attention_mask", 0
            ),
            "labels": pad("labels", -100),
        }

    class SafetyCallback(TrainerCallback):

        def on_step_end(
            self,
            args,
            state,
            control,
            **kwargs,
        ):

            torch.cuda.synchronize(0)

            free_before, total = torch.cuda.mem_get_info(0)

            allocated = torch.cuda.memory_allocated(0)
            reserved = torch.cuda.memory_reserved(0)

            # Release unused cached blocks only when
            # memory pressure is present.
            cache_released = False

            if free_before / 1048576 < 1024:

                torch.cuda.empty_cache()
                torch.cuda.synchronize(0)

                cache_released = True

            free_after, _ = torch.cuda.mem_get_info(0)

            memory_record = {
                "step": state.global_step,
                "allocated_mib": round(
                    allocated / 1048576, 2
                ),
                "reserved_before_mib": round(
                    reserved / 1048576, 2
                ),
                "reserved_after_mib": round(
                    torch.cuda.memory_reserved(0)
                    / 1048576, 2
                ),
                "free_before_mib": round(
                    free_before / 1048576, 2
                ),
                "free_after_mib": round(
                    free_after / 1048576, 2
                ),
                "cache_release_attempted": cache_released,
            }

            with (run / "gpu_memory_steps.jsonl").open(
                "a", encoding="utf-8"
            ) as stream:
                stream.write(
                    json.dumps(memory_record) + "\n"
                )

            print(
                "GPU_MEMORY:",
                json.dumps(memory_record),
                flush=True,
            )

            # Preserve the original safety threshold.
            if free_after / 1048576 < 256:
                raise RuntimeError(
                    "TRAINING STOPPED: GPU safety margin"
                )

        def on_log(
            self,
            args,
            state,
            control,
            logs=None,
            **kwargs,
        ):

            loss = (logs or {}).get("loss")

            if loss is not None:
                if not math.isfinite(loss):
                    raise RuntimeError(
                        "Non-finite training loss"
                    )

    run = BASE / "training_runs/qwen3_8b_persona_v3_fast"

    if run.exists():
        raise RuntimeError(
            "Training run already exists"
        )

    run.mkdir(
        parents=True,
        mode=0o700,
    )

    arguments = TrainingArguments(
        output_dir=str(run / "trainer"),
        per_device_train_batch_size=1,
        gradient_accumulation_steps=4,
        num_train_epochs=1,
        max_steps=250,
        learning_rate=0.0001,
        lr_scheduler_type="cosine",
        warmup_steps=2,
        optim="paged_adamw_8bit",
        gradient_checkpointing=True,
        gradient_checkpointing_kwargs={
            "use_reentrant": False,
        },
        bf16=True,
        fp16=False,
        max_grad_norm=1.0,
        save_strategy="no",
        eval_strategy="no",
        logging_steps=1,
        logging_nan_inf_filter=False,
        dataloader_num_workers=0,
        dataloader_pin_memory=False,
        remove_unused_columns=False,
        report_to="none",
        seed=42,
        data_seed=42,
    )

    trainer = Trainer(
        model=model,
        args=arguments,
        train_dataset=PersonaDataset(
            datasets["train"]
        ),
        data_collator=collate,
        callbacks=[SafetyCallback()],
    )

    print("Actual Qwen3-8B QLoRA training", flush=True)

    result = trainer.train()

    assert math.isfinite(result.training_loss)
    assert trainer.state.global_step == 250

    max_delta = max(
        (
            parameter.detach().cpu()
            - initial_weights[name]
        ).abs().max().item()
        for name, parameter in trainable
    )

    assert math.isfinite(max_delta)
    assert max_delta > 0

    adapter = run / "adapter"

    model.save_pretrained(
        str(adapter),
        safe_serialization=True,
    )

    tokenizer.save_pretrained(str(adapter))

    assert (
        adapter / "adapter_config.json"
    ).is_file()

    weights = adapter / "adapter_model.safetensors"

    assert weights.is_file()
    assert weights.stat().st_size > 0

    report = {
        "training_completed": True,
        "model": MODEL.name,
        "config": CONFIG,
        "training_examples": len(datasets["train"]),
        "optimizer_steps": trainer.state.global_step,
        "training_loss": result.training_loss,
        "trainable_parameters": trainable_count,
        "max_lora_weight_change": max_delta,
        "peak_allocated_mib": (
            torch.cuda.max_memory_allocated(0)
            / 1048576
        ),
        "peak_reserved_mib": (
            torch.cuda.max_memory_reserved(0)
            / 1048576
        ),
        "adapter_sha256": sha(weights),
        "adapter_bytes": weights.stat().st_size,
        "dev_used_for_training": False,
        "test_used_for_training": False,
        "evaluation_completed": False,
        "experiment_version": "persona_lora_v3_fast",
        "allocator_configuration": "expandable_segments:True",
        "cache_release_trigger_mib": 1024,
        "gpu_safety_margin_mib": 256,
        "gpu_memory_monitoring": True,
        "initialization": "base_model_fresh_lora",
        "corpus_informed_synthetic_data": False,
        "direct_english_translation_used": False,
        "independent_human_review_completed": False,
        "dev_used_during_training": False,
        "deployed_to_game": False,
        "log_history": trainer.state.log_history,
    }

    (run / "training_result.json").write_text(
        json.dumps(
            report,
            ensure_ascii=False,
            indent=2,
        )
    )

    print(json.dumps(report, indent=2))
    print("Adapter saved:", adapter)
    print("ACTUAL QWEN3-8B TRAINING COMPLETE")

if __name__ == "__main__":

    expected = {'train': (1000, 'eed2612806df211f250822fac8489715ec371993f02d7dda9b2cf792150be63d'), 'dev': (200, '5b1d923a976cbe4297dfde3b516b920ff32769620a7465390905a12a3c731683')}
    datasets = {}

    for split, (count, digest) in expected.items():

        path = DATA / (split + ".jsonl")

        assert sha(path) == digest

        rows = [
            json.loads(line)
            for line in path.read_text().splitlines()
            if line.strip()
        ]

        assert len(rows) == count
        datasets[split] = rows

    train(datasets)
