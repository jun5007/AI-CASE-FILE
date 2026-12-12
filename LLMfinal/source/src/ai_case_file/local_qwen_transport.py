from __future__ import annotations

import json
import os
import time
import urllib.request
from pathlib import Path

from .suspect_dialogue import AgentTransportOutput


class LocalQwenSuspectTransport:
    provider = "local_qwen"
    model = "Qwen3-4B-Q4_K_M.gguf"

    def __init__(self):
        root = Path(__file__).resolve().parents[3]
        self.key_path = Path(
            os.getenv("AI_CASE_QWEN_API_KEY_FILE")
            or root / "private/llama_api_key.txt"
        )
        self.successful_calls = 0
        self.qwen_port = int(os.getenv("AI_CASE_QWEN_PORT", "8766"))
        if self.qwen_port not in (8766, 8767):
            raise ValueError("Unsupported Qwen server port")
        self.model = (
            "Qwen3-8B-Q4_K_M.gguf"
            if self.qwen_port == 8767
            else "Qwen3-4B-Q4_K_M.gguf"
        )

    def public_status(self):
        return {
            "ready": self.key_path.is_file(),
            "actual_model": self.successful_calls > 0,
            "successful_real_calls": self.successful_calls,
            "endpoint": "local-only",
        }

    def generate_suspect_reply(self, invocation, prompt, intent):
        del invocation, intent

        api_key = self.key_path.read_text(encoding="utf-8").strip()
        if not api_key:
            raise RuntimeError("Qwen API 인증 파일이 비어 있습니다.")

        payload = {
            "messages": prompt,
            "temperature": 0.4,
            "max_tokens": 192,
            "stream": False,
            "chat_template_kwargs": {"enable_thinking": False},
        }

        request = urllib.request.Request(
            f"http://127.0.0.1:{self.qwen_port}/v1/chat/completions",
            data=json.dumps(
                payload, ensure_ascii=False
            ).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
            },
            method="POST",
        )

        start = time.monotonic()
        with urllib.request.urlopen(request, timeout=45) as response:
            result = json.load(response)

        choice = result["choices"][0]
        reply = choice["message"].get("content", "")
        if not isinstance(reply, str) or not reply.strip():
            raise ValueError("Qwen 모델이 빈 답변을 반환했습니다.")

        usage = result.get("usage") or {}
        usage = {
            key: value for key, value in usage.items()
            if isinstance(value, int) and not isinstance(value, bool)
        }

        self.successful_calls += 1
        return AgentTransportOutput(
            reply=reply.strip(),
            provider=self.provider,
            model=self.model,
            mode="generative",
            latency_ms=int((time.monotonic() - start) * 1000),
            usage_metadata=usage,
            finish_reason=choice.get("finish_reason"),
        )
