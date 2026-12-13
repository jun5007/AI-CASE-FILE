#!/usr/bin/env bash

set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if [[ $# -ne 1 ]]; then
    echo "Usage: bash setup_linux_runtime.sh RUNTIME_ROOT"
    exit 1
fi

RUNTIME="$(realpath "$1")"

REVISION="52975342ff6b85127ff31930d39e36725fd08809"

echo "===== SYSTEM REQUIREMENTS ====="

command -v python3.12
command -v git
command -v cmake
command -v nvcc
command -v nvidia-smi
command -v ss
command -v c++

nvidia-smi
nvcc --version
python3.12 --version
cmake --version

test -d "$RUNTIME/source/src"
test -d "$RUNTIME/private/vlm_integration"

echo "===== PYTHON ENVIRONMENTS ====="

python3.12 -m venv "$RUNTIME/.venv"
python3.12 -m venv "$RUNTIME/.venv-train"

"$RUNTIME/.venv/bin/python" -m pip install \
    --upgrade pip

"$RUNTIME/.venv-train/bin/python" -m pip install \
    --upgrade pip

echo "===== GAME DEPENDENCIES ====="

"$RUNTIME/.venv/bin/python" -m pip install \
    -r "$REPO/reproducibility/environment/runtime_requirements.txt"

echo "===== CUDA PYTORCH ====="

"$RUNTIME/.venv-train/bin/python" -m pip install \
    torch==2.9.1 \
    --index-url https://download.pytorch.org/whl/cu128

echo "===== TRAINING AND VLM DEPENDENCIES ====="

"$RUNTIME/.venv-train/bin/python" -m pip install \
    -r "$REPO/reproducibility/environment/training_requirements.txt" \
    --extra-index-url https://download.pytorch.org/whl/cu128

"$RUNTIME/.venv/bin/python" -m pip check
"$RUNTIME/.venv-train/bin/python" -m pip check

"$RUNTIME/.venv-train/bin/python" -c \
    'import torch; assert torch.cuda.is_available(); print(torch.__version__); print(torch.cuda.get_device_name(0))'


echo "===== VLM IMAGE DEPENDENCY ====="

"$RUNTIME/.venv-train/bin/python" -m pip install pillow==11.3.0
"$RUNTIME/.venv-train/bin/python" -m pip check
"$RUNTIME/.venv-train/bin/python" -c 'from PIL import Image; print("Pillow import: PASS")'

echo "===== LLAMA.CPP SOURCE ====="

LLAMA="$RUNTIME/private/llama_runtime"

if [[ ! -d "$LLAMA/.git" ]]; then
    git clone https://github.com/ggml-org/llama.cpp.git "$LLAMA"
fi

git -C "$LLAMA" checkout --detach "$REVISION"

test "$(git -C "$LLAMA" rev-parse HEAD)" = "$REVISION"

echo "===== CUDA BUILD ====="

cmake \
    -S "$LLAMA" \
    -B "$LLAMA/build_cuda" \
    -DGGML_CUDA=ON \
    -DCMAKE_BUILD_TYPE=Release

cmake --build "$LLAMA/build_cuda" \
    --config Release \
    --target llama-server \
    -j 4

test -x "$LLAMA/build_cuda/bin/llama-server"

"$LLAMA/build_cuda/bin/llama-server" --version

echo "===== MODEL DOWNLOAD ====="

"$RUNTIME/.venv/bin/python" \
    "$REPO/reproducibility/download_base_models.py" \
    --root "$RUNTIME" \
    --download

echo "===== LINUX RUNTIME SETUP: PASS ====="
echo "Full game execution has not yet been verified."
