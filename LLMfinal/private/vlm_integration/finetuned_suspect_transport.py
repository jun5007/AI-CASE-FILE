from __future__ import annotations

import os
import json
import time
import hashlib
import urllib.request

from pathlib import Path

from ai_case_file.suspect_dialogue import (
    AgentTransportOutput,
)


ROOT = Path(__file__).resolve().parents[2]

ADAPTER = (
    ROOT / "private/persona_sft_v2/"
    "adapter_conversion_BHNV70lS/"
    "qwen3-8b-persona-lora-f16.gguf"
)

ADAPTER_SHA256 = (
    "56d53202764c3050d90cd034bdf69b4193"
    "adda80fce4b8879dbe90b900299c88"
)

BASE_MODEL = "Qwen3-8B-Q4_K_M.gguf"


class FineTunedSuspectTransport:

    provider = "local_qwen_lora"

    model = (
        "Qwen3-8B-Q4_K_M.gguf"
        "+persona-lora-v1"
    )

    def __init__(
        self,
        key_path=None,
        port=8767,
    ):

        if port not in (8767, 8784):
            raise ValueError(
                "Unsupported LLM port"
            )

        self.port = port

        self.key_path = Path(
            key_path
            or os.getenv(
                "AI_CASE_QWEN_API_KEY_FILE"
            )
            or ROOT / "private/llama_api_key.txt"
        ).resolve()

        if not self.key_path.is_relative_to(ROOT):
            raise ValueError(
                "Invalid API key location"
            )

        self.successful_calls = 0
        self.adapter_verified = False

    def _request(
        self,
        endpoint,
        payload=None,
    ):

        key = self.key_path.read_text(
            encoding="utf-8"
        ).strip()

        if not key:
            raise RuntimeError(
                "Missing LLM authentication"
            )

        headers = {
            "Authorization": f"Bearer {key}",
        }

        data = None

        if payload is not None:

            headers["Content-Type"] = (
                "application/json"
            )

            data = json.dumps(
                payload,
                ensure_ascii=False,
            ).encode("utf-8")

        request = urllib.request.Request(
            (
                f"http://127.0.0.1:"
                f"{self.port}{endpoint}"
            ),
            data=data,
            headers=headers,
        )

        with urllib.request.urlopen(
            request,
            timeout=90,
        ) as response:

            return json.load(response)

    def verify_adapter(self):

        self.adapter_verified = False

        if not ADAPTER.is_file():
            raise RuntimeError(
                "Trained adapter unavailable"
            )

        digest = hashlib.sha256(
            ADAPTER.read_bytes()
        ).hexdigest()

        if digest != ADAPTER_SHA256:
            raise RuntimeError(
                "Trained adapter hash mismatch"
            )

        models = self._request("/v1/models")

        available = {
            Path(item["id"]).name
            for item in models["data"]
        }

        if BASE_MODEL not in available:
            raise RuntimeError(
                "Unexpected base model"
            )

        adapters = self._request(
            "/lora-adapters"
        )

        if not isinstance(adapters, list):
            raise RuntimeError(
                "Invalid adapter registry"
            )

        matches = [
            item for item in adapters
            if Path(item["path"]).resolve()
            == ADAPTER.resolve()
        ]

        if len(matches) != 1:
            raise RuntimeError(
                "Expected trained adapter "
                "not registered"
            )

        selected = matches[0]

        if float(selected["scale"]) != 0.0:
            raise RuntimeError(
                "Unsafe global adapter scale"
            )

        adapter_id = selected["id"]

        if type(adapter_id) is not int:
            raise RuntimeError(
                "Invalid adapter identifier"
            )

        self.adapter_verified = True

        return adapter_id

    def public_status(self):

        return {
            "ready": (
                self.key_path.is_file()
                and ADAPTER.is_file()
                and self.adapter_verified
            ),
            "actual_model": (
                self.successful_calls > 0
                and self.adapter_verified
            ),
            "successful_real_calls": (
                self.successful_calls
            ),
            "endpoint": "local-only",
            "fine_tuned": True,
            "adapter_verified": (
                self.adapter_verified
            ),
            "adapter_scale": 1.0,
            "base_model": BASE_MODEL,
            "adapter_sha256": ADAPTER_SHA256,
        }

    def generate_suspect_reply(
        self,
        invocation,
        prompt,
        intent,
    ):

        del invocation, intent

        started = time.monotonic()

        adapter_id = self.verify_adapter()

        payload = {
            "messages": prompt,
            "temperature": 0.4,
            "max_tokens": 192,
            "stream": False,
            "cache_prompt": False,
            "chat_template_kwargs": {
                "enable_thinking": False,
            },
            "lora": [
                {
                    "id": adapter_id,
                    "scale": 1.0,
                }
            ],
        }

        result = self._request(
            "/v1/chat/completions",
            payload,
        )

        choice = result["choices"][0]

        reply = choice["message"].get(
            "content", ""
        )

        if (
            not isinstance(reply, str)
            or not reply.strip()
        ):
            raise ValueError(
                "Empty fine-tuned response"
            )

        finish = choice.get("finish_reason")

        if finish != "stop":
            raise ValueError(
                "Incomplete fine-tuned response"
            )

        usage = {
            key: value
            for key, value in (
                result.get("usage") or {}
            ).items()
            if (
                isinstance(value, int)
                and not isinstance(value, bool)
            )
        }

        self.successful_calls += 1

        return AgentTransportOutput(
            reply=reply.strip(),
            provider=self.provider,
            model=self.model,
            mode="generative",
            latency_ms=int(
                (time.monotonic() - started)
                * 1000
            ),
            usage_metadata=usage,
            finish_reason=finish,
        )
