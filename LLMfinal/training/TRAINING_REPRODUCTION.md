# QLoRA Training Reproduction Guide

## 1. Environment

Original training environment:

- Ubuntu 24.04.3 LTS
- Python 3.12.3
- NVIDIA RTX 4070 12 GB
- PyTorch 2.9.1+cu128
- Transformers 5.24.1
- PEFT 0.22.0
- BitsAndBytes 0.50.2

Use a dedicated NVIDIA GPU environment with BF16 support.
Do not terminate other users' processes.

## 2. Original Training Configuration

| Parameter | V1 | V2 R1 | V3 Fast |
|---|---:|---:|---:|
| Train examples | 96 | 159 | 1000 |
| Dev examples | 24 | 27 | 200 |
| Test examples | 24 | 0 | 0 |
| Epochs | 2 | 2 | 1 |
| Optimizer steps | 48 | 80 | 250 |
| Max sequence length | 512 | 640 | 384 |

Common configuration:

- Base model: Qwen3-8B
- Revision: b968826d9c46dd6066d109eabc6255188de91218
- Quantization: 4-bit NF4
- Double quantization: enabled
- Compute dtype: BF16
- LoRA rank: 8
- LoRA alpha: 16
- LoRA dropout: 0.05
- Learning rate: 0.0001
- Batch size: 1
- Gradient accumulation: 4
- Optimizer: paged_adamw_8bit
- Scheduler: cosine
- Warmup steps: 2
- Seed: 42

Each adapter was trained independently from the base model.
V1, V2 and V3 are not sequential fine-tuning checkpoints.

## 3. Prepare Environment

Run the following commands from the LLMfinal directory
on a compatible Linux computer.

    export TRAIN_ROOT="$HOME/AI_CASE_FILE_TRAINING"
    python3.12 -m venv "$TRAIN_ROOT/.venv-train"

    "$TRAIN_ROOT/.venv-train/bin/python" -m pip install \
      torch==2.9.1 \
      --index-url https://download.pytorch.org/whl/cu128

    "$TRAIN_ROOT/.venv-train/bin/python" -m pip install \
      -r reproducibility/environment/training_requirements.txt \
      --extra-index-url https://download.pytorch.org/whl/cu128

    "$TRAIN_ROOT/.venv-train/bin/python" -m pip check

## 4. Download Training Base Model

    "$TRAIN_ROOT/.venv-train/bin/python" \
      reproducibility/download_training_model.py \
      --root "$TRAIN_ROOT" --download

This downloads the pinned original Qwen3-8B snapshot.
Original shard sizes and tokenizer metadata are checked.
Historical SHA256 values for the five weight shards
were not available.

## 5. Prepare Training Datasets

V1 and V2:

    "$TRAIN_ROOT/.venv-train/bin/python" \
      reproducibility/prepare_training.py \
      --training-root "$TRAIN_ROOT"

V3 tokenized train/dev files and their manifest are registered in
`datasets/v3_tokenized/`. Their presence does not establish AI Hub
redistribution permission. Confirm permitted access and use before
providing or using these files. In an authorized environment, from
LLMfinal, use the following path directly:

    "$TRAIN_ROOT/.venv-train/bin/python" \
      reproducibility/prepare_training.py \
      --training-root "$TRAIN_ROOT" \
      --v3-tokenized "$PWD/datasets/v3_tokenized"

Alternatively, obtain the original data through AI Hub and reconstruct
the tokenized files using `reproducibility/reproduce_v3_dataset.py`.
Exact reconstruction requires the original ZIP and historical sampling
and example ID maps, subject to permitted access and use. See the main
README for the verified Windows preprocessing environment. The original
ZIP and processed dialogue text are not included in this repository.
Training does not require reconstruction if authorized tokenized files
are already available.

Official dataset:
https://aihub.or.kr/aihubdata/data/view.do?dataSetSn=71302

## 6. Training Authorization

V1 and V2 require explicit approval records.

Approval file locations:

- private/persona_sft_v2/training_approval_8b.json
- private/persona_sft_v3/training_approval_8b_v2_r1.json

Required fields:

- dataset_review_completed
- synthetic_data_training_authorized
- gpu_use_authorized
- service_maintenance_authorized
- model
- trainer_sha256
- dataset_sha256

The four authorization fields must reflect actual
review and authorization.

The model name, trainer hash and dataset hashes must
match the prepared training environment.

Do not fabricate or reuse incompatible approval records.
Original training scripts retain their safety checks,
including historical process checks.

## 7. Execute Training

Only after actual authorization, dataset verification,
GPU availability and exclusive training conditions:

    export AI_CASE_PROJECT_ROOT="$TRAIN_ROOT"

V1:

    "$TRAIN_ROOT/.venv-train/bin/python" \
      "$TRAIN_ROOT/training/v1/train_qwen3_8b_persona.py" \
      --mode train

V2:

    "$TRAIN_ROOT/.venv-train/bin/python" \
      "$TRAIN_ROOT/training/v2/train_qwen3_8b_persona_v2_r1.py" \
      --mode train

V3:

    "$TRAIN_ROOT/.venv-train/bin/python" \
      "$TRAIN_ROOT/training/v3/train_v3_fast.py"

WARNING: The V3 script starts actual training directly.
Run it only after authorization and GPU checks.
Do not run training while game inference is active.

## 8. Original Trained Models

The original trained adapters are stored in:

- models/v1/
- models/v2/
- models/v3/

Use Git LFS to obtain the actual weight files.

The original safetensors and GGUF hashes are recorded
in models/trained_model_manifest.json.

A newly trained adapter must not overwrite the original.

## 9. Verification Status

Verified on Windows laptop, 2026-12-13:

- V1 dataset hashes: 3/3
- V2 dataset hashes: 2/2
- V3 dataset hashes: 2/2
- Total dataset records: 1530
- V1 trainer preflight: PASS
- V2 trainer preflight: PASS
- V3 dataset integrity and trainer syntax: PASS
- Model weights loaded: NO
- Training performed: NO
- Authorization records generated: NO

Independent GPU retraining remains unverified.
Identical numerical training results are not guaranteed.
