#!/usr/bin/env bash

set -euo pipefail
umask 077

if [[ $# -ne 1 ]]; then
    echo "Usage: bash launch_final_game.sh RUNTIME_ROOT"
    exit 1
fi

ROOT="$(realpath "$1")"

cd "$ROOT"

GAME="$ROOT/private/corpus_expansion_v3/qwen3_8b_v3_fast_experiment/game_v3"
VLM="$ROOT/private/vlm_integration"
RUN="$VLM/browser_test_reproduction"

LLAMA="$ROOT/private/llama_runtime/build_cuda/bin/llama-server"

LLM_MODEL="$ROOT/data/models/qwen3-8b/Qwen3-8B-Q4_K_M.gguf"
EMBED_MODEL="$ROOT/private/models/embeddings/Qwen3-Embedding-0.6B-Q8_0.gguf"
VLM_MODEL="$ROOT/private/models/Qwen3-VL-2B-Instruct/model.safetensors"

V1="$ROOT/private/persona_sft_v2/adapter_conversion_BHNV70lS/qwen3-8b-persona-lora-f16.gguf"

V2="$ROOT/private/persona_sft_v3/adapter_conversion_v2_5dql9m6p/qwen3-8b-persona-lora-v2-f16.gguf"

V3="$ROOT/private/corpus_expansion_v3/qwen3_8b_v3_fast_experiment/adapter_conversion_v3/qwen3-8b-persona-lora-v3-f16.gguf"

LLM_KEY="$ROOT/private/llama_api_key.txt"
EMBED_KEY="$RUN/embedding_api.key"

LOG="$ROOT/runtime_logs"

mkdir -p "$LOG"

echo "===== PREFLIGHT ====="

command -v curl
command -v ss
command -v nvidia-smi

test -x "$LLAMA"
test -x "$ROOT/.venv/bin/python"
test -x "$ROOT/.venv-train/bin/python"

for file in \
    "$LLM_MODEL" "$EMBED_MODEL" "$VLM_MODEL" \
    "$V1" "$V2" "$V3" \
    "$LLM_KEY" "$EMBED_KEY" \
    "$RUN/integration_config.json"
do
    test -s "$file" || {
        echo "MISSING: $file"
        exit 1
    }
done

chmod 600 "$LLM_KEY" "$EMBED_KEY"

for port in 8767 8783 8785
do
    if [[ -n "$(ss -H -ltn "sport = :$port")" ]]; then
        echo "PORT ALREADY IN USE: $port"
        exit 1
    fi
done

export PYTHONPATH="$GAME:$VLM:$ROOT/source/src"

export AI_CASE_SESSION_PERSISTENCE_ENABLED=1
export AI_CASE_SESSION_PERSISTENCE_DIR="$RUN/sessions"

export AI_CASE_QWEN_PORT=8767
export AI_CASE_QWEN_API_KEY_FILE="$LLM_KEY"

export HF_HUB_OFFLINE=1
export TRANSFORMERS_OFFLINE=1

LLM_PID=""
EMBED_PID=""
GAME_PID=""

cleanup() {
    for pid in "$GAME_PID" "$EMBED_PID" "$LLM_PID"
    do
        if [[ -n "$pid" ]]; then
            kill "$pid" 2>/dev/null || true
            wait "$pid" 2>/dev/null || true
        fi
    done
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

wait_ready() {

    local port="$1"
    local pid="$2"
    local key_file="$3"
    local endpoint="$4"

    for attempt in $(seq 1 180)
    do

        if ! kill -0 "$pid" 2>/dev/null; then
            echo "SERVER EXITED: $port"
            return 1
        fi

        if [[ -n "$key_file" ]]; then

            if curl --silent --fail --max-time 3 \
                -H "Authorization: Bearer $(cat "$key_file")" \
                "http://127.0.0.1:$port$endpoint" \
                >/dev/null
            then
                echo "SERVER READY: $port"
                return 0
            fi

        else

            if curl --silent --fail --max-time 3 \
                "http://127.0.0.1:$port$endpoint" \
                >/dev/null
            then
                echo "SERVER READY: $port"
                return 0
            fi

        fi

        sleep 2

    done

    echo "SERVER STARTUP TIMEOUT: $port"
    return 1
}


echo "===== LLAMA.CPP OPTION COMPATIBILITY ====="

LLAMA_HELP="$("$LLAMA" --help 2>&1)"

LORA_HELP="$(printf '%s\\n' "$LLAMA_HELP" | grep -m 1 -- '--lora-scaled' || true)"

echo "$LORA_HELP"

if [[ "$LORA_HELP" == *FNAME*SCALE* && "$LORA_HELP" != *:* ]]; then
    LORA_ARGS=(--lora-scaled "$V1" 0.0 --lora-scaled "$V2" 0.0 --lora-scaled "$V3" 0.0)
elif [[ "$LORA_HELP" == *:* ]]; then
    LORA_ARGS=(--lora-scaled "$V1:0.0" --lora-scaled "$V2:0.0" --lora-scaled "$V3:0.0")
else
    echo "Unsupported or unrecognized LoRA option syntax."
    exit 1
fi

echo "===== START LLM SERVER ====="

"$LLAMA" \
    --model "$LLM_MODEL" \
    --host 127.0.0.1 \
    --port 8767 \
    --ctx-size 4096 \
    --parallel 1 \
    --n-gpu-layers 99 \
    --threads 4 \
    --api-key-file "$LLM_KEY" \
    "${LORA_ARGS[@]}" \
    >"$LOG/llm.log" 2>&1 &

LLM_PID=$!

wait_ready 8767 "$LLM_PID" "$LLM_KEY" "/health"

echo "===== START EMBEDDING SERVER ====="

CUDA_VISIBLE_DEVICES="" "$LLAMA" \
    --model "$EMBED_MODEL" \
    --host 127.0.0.1 \
    --port 8783 \
    --embedding \
    --pooling last \
    --n-gpu-layers 0 \
    --threads 2 \
    --ctx-size 512 \
    --batch-size 256 \
    --ubatch-size 256 \
    --parallel 1 \
    --api-key-file "$EMBED_KEY" \
    >"$LOG/embedding.log" 2>&1 &

EMBED_PID=$!

wait_ready 8783 "$EMBED_PID" "$EMBED_KEY" "/health"

echo "===== START FINAL GAME ====="

"$ROOT/.venv/bin/python" -m uvicorn \
    v4_final_recovery_game_app:app \
    --host 127.0.0.1 \
    --port 8785 \
    --workers 1 \
    >"$LOG/game.log" 2>&1 &

GAME_PID=$!

wait_ready 8785 "$GAME_PID" "" "/"

echo "===== FINAL GAME HTTP READINESS: PASS ====="

echo "Game URL: http://127.0.0.1:8785"
echo "Logs: $LOG"
echo "Press Ctrl+C to stop all three servers."
echo "Full gameplay functionality requires separate testing."

wait "$GAME_PID"
