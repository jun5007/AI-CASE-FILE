import os
import json
import math
import time
import argparse
import hashlib
import statistics
import subprocess
from pathlib import Path

ROOT = Path("/data/REDACTED/AI-CASE-FILE")
BASE = ROOT / "private/persona_sft_v2"

MODEL = (
    ROOT / "private/models/"
    "Qwen3-8B-b968826d9c46dd6066d109eabc6255188de91218"
)

DATA = BASE / "tokenized_8b_v1"

MAINTENANCE = (
    BASE / "maintenance_preflight_rpIa9jGb"
)

EVALUATION = (
    MAINTENANCE / "frozen_evaluation.json"
)

EXPECTED_EVAL_SHA = (
    "9d02e49d2c8bfb08c6551b13c25fabbf"
    "09bad85c62e4065197e053a1c1c4170e"
)

EXPECTED_TEST_SHA = (
    "7eb44c7bb3059a7e57d22352a0481c0dae"
    "6c97a8007119c623b79cf908cdbecc"
)

os.environ["HF_HOME"] = str(
    ROOT / "private/hf_home"
)

os.environ["XDG_CACHE_HOME"] = str(
    ROOT / "private/cache"
)

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["TOKENIZERS_PARALLELISM"] = "false"
os.environ["WANDB_DISABLED"] = "true"


def sha(path):

    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def verify_data():

    assert MODEL.is_dir()
    assert sha(EVALUATION) == EXPECTED_EVAL_SHA

    raw_test = DATA / "test.jsonl"

    assert sha(raw_test) == EXPECTED_TEST_SHA

    frozen = json.loads(
        EVALUATION.read_text()
    )

    assert frozen["model"] == "Qwen3-8B"

    samples = frozen["evaluation"]

    tokens = {
        row["example_id"]: row
        for row in (
            json.loads(line)
            for line in raw_test.read_text().splitlines()
            if line.strip()
        )
    }

    assert len(samples) == len(tokens) == 24

    assert {
        row["example_id"] for row in samples
    } == set(tokens)

    print("Evaluation dataset integrity: PASS")
    print("Held-out evaluation examples:", len(samples))

    return samples, tokens


def rouge_l(reference, prediction):

    # Whitespace-tokenized ROUGE-L F1.
    a = reference.split()
    b = prediction.split()

    if not a or not b:
        return 0.0

    previous = [0] * (len(b) + 1)

    for x in a:

        current = [0]

        for j, y in enumerate(b, 1):

            if x == y:
                current.append(previous[j - 1] + 1)
            else:
                current.append(
                    max(previous[j], current[-1])
                )

        previous = current

    lcs = previous[-1]

    precision = lcs / len(b)
    recall = lcs / len(a)

    if precision + recall == 0:
        return 0.0

    return (
        2 * precision * recall
        / (precision + recall)
    )


def verify_gpu():

    result = subprocess.check_output(
        [
            "nvidia-smi",
            "--query-gpu=memory.used,memory.free",
            "--format=csv,noheader,nounits",
        ],
        text=True,
    )

    lines = result.strip().splitlines()

    assert len(lines) == 1

    used, free = [
        int(value.strip())
        for value in lines[0].split(",")
    ]

    print("GPU used MiB:", used)
    print("GPU free MiB:", free)

    if used > 1500 or free < 10300:

        raise RuntimeError(
            "EVALUATION BLOCKED: "
            "GPU memory condition not met"
        )

    if Path("/proc/2691631").exists():

        raise RuntimeError(
            "EVALUATION BLOCKED: "
            "original LLM still running"
        )


def evaluate(mode, samples, tokens):

    # Use the same approval gate as actual training.
    from train_qwen3_8b_persona import verify_approval

    verify_approval()
    verify_gpu()

    import torch

    from transformers import (
        AutoTokenizer,
        AutoModelForCausalLM,
        BitsAndBytesConfig,
        set_seed,
    )

    from peft import PeftModel

    output = (
        MAINTENANCE / f"evaluation_{mode}.json"
    )

    if output.exists():
        raise RuntimeError(
            "Evaluation output already exists"
        )

    set_seed(42)

    assert torch.cuda.is_available()
    assert torch.cuda.is_bf16_supported()

    free, _ = torch.cuda.mem_get_info(0)

    if free / 1048576 < 10000:
        raise RuntimeError(
            "Insufficient CUDA memory"
        )

    torch.cuda.reset_peak_memory_stats(0)

    tokenizer = AutoTokenizer.from_pretrained(
        str(MODEL),
        local_files_only=True,
        trust_remote_code=False,
    )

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

    adapter_sha = None

    if mode == "after":

        adapter = (
            BASE / "training_runs/"
            "qwen3_8b_persona_v1/adapter"
        )

        report = json.loads(
            (
                adapter.parent / "training_result.json"
            ).read_text()
        )

        assert report["training_completed"] is True
        assert report["model"] == MODEL.name

        weights = (
            adapter / "adapter_model.safetensors"
        )

        adapter_sha = sha(weights)

        assert adapter_sha == report["adapter_sha256"]

        model = PeftModel.from_pretrained(
            model,
            str(adapter),
            is_trainable=False,
            local_files_only=True,
        )

        print("Trained adapter loaded: YES")

    model.eval()
    model.config.use_cache = True

    rows = []

    for index, sample in enumerate(samples, 1):

        record = tokens[sample["example_id"]]

        inputs = {
            key: torch.tensor(
                [record[key]],
                dtype=torch.long,
                device="cuda:0",
            )
            for key in [
                "input_ids",
                "attention_mask",
                "labels",
            ]
        }

        with torch.inference_mode():

            loss = model(**inputs).loss.item()

        assert math.isfinite(loss)

        supervised = sum(
            label != -100
            for label in record["labels"][1:]
        )

        del inputs

        encoded = tokenizer.apply_chat_template(
            sample["prompt_messages"],
            tokenize=True,
            add_generation_prompt=True,
            enable_thinking=False,
            return_dict=True,
            return_tensors="pt",
        ).to("cuda:0")

        prompt_length = encoded["input_ids"].shape[1]

        torch.cuda.synchronize()

        started = time.monotonic()

        with torch.inference_mode():

            generated = model.generate(
                **encoded,
                do_sample=False,
                max_new_tokens=128,
                pad_token_id=tokenizer.eos_token_id,
            )

        torch.cuda.synchronize()

        elapsed = time.monotonic() - started

        new_ids = generated[0, prompt_length:]

        answer = tokenizer.decode(
            new_ids,
            skip_special_tokens=True,
        ).strip()

        row = {
            "example_id": sample["example_id"],
            "persona_id": sample["persona_id"],
            "task": sample["task"],
            "reference": sample["reference_answer"],
            "prediction": answer,
            "assistant_nll": loss,
            "supervised_tokens": supervised,
            "rouge_l_f1": rouge_l(
                sample["reference_answer"],
                answer,
            ),
            "generated_tokens": len(new_ids),
            "seconds": elapsed,
            "manual_semantic_review": "pending",
        }

        rows.append(row)

        print(
            f"\n[{index}/{len(samples)}]",
            sample["example_id"],
            flush=True,
        )

        print("Reference:", row["reference"])
        print("Prediction:", row["prediction"])
        print("NLL:", round(loss, 5))
        print("ROUGE-L:", round(row["rouge_l_f1"], 5))
        print("Seconds:", round(elapsed, 3))

        del encoded, generated, new_ids

    weighted_nll = (
        sum(
            row["assistant_nll"]
            * row["supervised_tokens"]
            for row in rows
        )
        /
        sum(
            row["supervised_tokens"]
            for row in rows
        )
    )

    summary = {
        "mode": mode,
        "model": MODEL.name,
        "quantization": "nf4_double_quant_bf16",
        "adapter_sha256": adapter_sha,
        "evaluation_examples": len(rows),
        "evaluation_sha256": sha(EVALUATION),
        "assistant_nll": weighted_nll,
        "assistant_perplexity": math.exp(weighted_nll),
        "mean_rouge_l_f1": statistics.mean(
            row["rouge_l_f1"]
            for row in rows
        ),
        "mean_generation_seconds": statistics.mean(
            row["seconds"]
            for row in rows
        ),
        "mean_generated_tokens": statistics.mean(
            row["generated_tokens"]
            for row in rows
        ),
        "peak_allocated_mib": (
            torch.cuda.max_memory_allocated(0)
            / 1048576
        ),
        "peak_reserved_mib": (
            torch.cuda.max_memory_reserved(0)
            / 1048576
        ),
        "semantic_review": "pending",
    }

    output.write_text(
        json.dumps(
            {
                "summary": summary,
                "samples": rows,
            },
            ensure_ascii=False,
            indent=2,
        )
    )

    print("\n=== EVALUATION SUMMARY ===")
    print(json.dumps(summary, indent=2))
    print("Result:", output)


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--mode",
        choices=[
            "preflight",
            "before",
            "after",
        ],
        default="preflight",
    )

    args = parser.parse_args()

    samples, tokens = verify_data()

    if args.mode == "preflight":

        assert rouge_l("가 나 다", "가 나 다") == 1
        assert rouge_l("가 나", "다 라") == 0
        assert rouge_l("가 나", "가") == 2 / 3

        print("ROUGE-L implementation: PASS")
        print("Evaluation code preflight: PASS")
        print("Model weights loaded: NO")
        print("Actual inference performed: NO")

        return

    evaluate(args.mode, samples, tokens)


if __name__ == "__main__":
    main()
