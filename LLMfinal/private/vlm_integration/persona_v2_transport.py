from __future__ import annotations

import hashlib
import json
import os
import time

from pathlib import Path
from urllib.request import Request, urlopen

from ai_case_file.suspect_dialogue import (
    AgentTransportOutput,
)


ROOT = Path(__file__).resolve().parents[2]

ADAPTER = (
    ROOT / "private/persona_sft_v3"
    / "adapter_conversion_v2_5dql9m6p"
    / "qwen3-8b-persona-lora-v2-f16.gguf"
)

EXPECTED_SHA256 = (
    "44d3c724a978976aaa7029eed4ec4fb044a"
    "46ad65afb4411fc313209a3055d9e"
)

BASE_MODEL = "Qwen3-8B-Q4_K_M.gguf"


def verify_adapter_file():

    if not ADAPTER.is_file():
        raise FileNotFoundError(
            "V2 adapter unavailable"
        )

    digest = hashlib.sha256(
        ADAPTER.read_bytes()
    ).hexdigest()

    if digest != EXPECTED_SHA256:
        raise ValueError(
            "V2 adapter hash mismatch"
        )

    return digest


def identify_adapter(adapters):

    if not isinstance(adapters, list):
        raise ValueError(
            "Invalid adapter registry"
        )

    matches = [
        row for row in adapters
        if Path(row["path"]).resolve()
        == ADAPTER.resolve()
    ]

    if len(matches) != 1:
        raise ValueError(
            "Expected exactly one V2 adapter"
        )

    for row in adapters:
        if float(row["scale"]) != 0.0:
            raise ValueError(
                "Unexpected global LoRA scale"
            )

    ids = [row["id"] for row in adapters]

    if any(type(i) is not int for i in ids):
        raise ValueError(
            "Invalid adapter ID"
        )

    if len(ids) != len(set(ids)):
        raise ValueError(
            "Duplicate adapter IDs"
        )

    return matches[0]["id"]


class PersonaV2Transport:

    provider = "local_qwen_lora"

    model = (
        BASE_MODEL + "+persona-lora-v2"
    )

    def __init__(
        self,
        key_path=None,
        port=8767,
    ):

        if port not in {8767, 8784}:
            raise ValueError(
                "Unsupported model port"
            )

        self.port = port

        configured_key = (
            key_path
            or os.getenv(
                "AI_CASE_QWEN_API_KEY_FILE"
            )
        )

        if not configured_key:
            raise ValueError(
                "API key file is required"
            )

        self.key_path = Path(
            configured_key
        ).resolve()

        if not self.key_path.is_relative_to(
            ROOT
        ):
            raise ValueError(
                "API key must be inside project"
            )

        if not self.key_path.is_file():
            raise FileNotFoundError(
                "API key file unavailable"
            )

        self.adapter_sha256 = (
            verify_adapter_file()
        )

        self.successful_calls = 0


    def _request(
        self,
        path,
        payload=None,
    ):

        key = self.key_path.read_text(
            encoding="utf-8"
        ).strip()

        if not key:
            raise ValueError(
                "Empty API key"
            )

        request = Request(
            f"http://127.0.0.1:{self.port}"
            + path,
            data=(
                json.dumps(
                    payload,
                    ensure_ascii=False,
                ).encode("utf-8")
                if payload is not None
                else None
            ),
            headers={
                "Authorization": f"Bearer {key}",
                "Content-Type": "application/json",
            },
        )

        with urlopen(
            request,
            timeout=90,
        ) as response:

            return json.loads(
                response.read()
            )


    def verify_server(self):

        models = self._request(
            "/v1/models"
        )

        model_ids = [
            Path(row["id"]).name
            for row in models["data"]
        ]

        if BASE_MODEL not in model_ids:
            raise ValueError(
                "Unexpected base model"
            )

        adapters = self._request(
            "/lora-adapters"
        )

        adapter_id = identify_adapter(
            adapters
        )

        return {
            "adapter_id": adapter_id,
            "adapters": adapters,
        }


    def public_status(self):

        try:
            self.verify_server()
            ready = True
        except Exception:
            ready = False

        return {
            "provider": self.provider,
            "model": self.model,
            "ready": ready,
            "actual_model": (
                ready
                and self.successful_calls > 0
            ),
            "fine_tuned": ready,
            "adapter_version": "v2",
            "adapter_scale": 1.0,
            "adapter_sha256": (
                self.adapter_sha256
            ),
            "successful_calls": (
                self.successful_calls
            ),
        }


    def generate_suspect_reply(
        self,
        invocation,
        prompt,
        intent,
    ):

        del invocation, intent

        server = self.verify_server()

        adapter_id = server["adapter_id"]

        scales = [
            {
                "id": row["id"],
                "scale": (
                    1.0
                    if row["id"] == adapter_id
                    else 0.0
                ),
            }
            for row in server["adapters"]
        ]

        payload = {
            "messages": prompt,
            "temperature": 0.4,
            "max_tokens": 192,
            "stream": False,
            "cache_prompt": False,
            "chat_template_kwargs": {
                "enable_thinking": False
            },
            "lora": scales,
        }

        started = time.monotonic()

        response = self._request(
            "/v1/chat/completions",
            payload,
        )

        latency_ms = round(
            (time.monotonic() - started)
            * 1000
        )

        choice = response["choices"][0]

        reply = choice["message"]["content"]

        if (
            not isinstance(reply, str)
            or not reply.strip()
        ):
            raise ValueError(
                "Empty model response"
            )

        self.verify_server()

        usage = {
            key: value
            for key, value in response.get(
                "usage", {}
            ).items()
            if type(value) is int
        }

        self.successful_calls += 1

        return AgentTransportOutput(
            reply=reply.strip(),
            provider=self.provider,
            model=self.model,
            mode="generative",
            latency_ms=latency_ms,
            usage_metadata=usage,
            finish_reason=choice.get(
                "finish_reason"
            ),
        )
