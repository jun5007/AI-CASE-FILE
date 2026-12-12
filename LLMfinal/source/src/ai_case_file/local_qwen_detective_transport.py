from __future__ import annotations

import json
import os
import time
import urllib.request
from pathlib import Path

from .detective_dialogue import DetectiveTransportOutput


class LocalQwenDetectiveTransport:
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

    def generate_detective_reply(self, invocation, prompt, decision):
        del invocation, decision

        system_data = json.loads(prompt[0]["content"])
        public_facts = system_data.get("allowed_evidence_facts") or []
        discovered = system_data.get("discovered_public_evidence") or []

        fact_ids = sorted({
            item["fact_id"] for item in public_facts
            if isinstance(item, dict) and isinstance(item.get("fact_id"), str)
        })
        evidence_ids = sorted(
            {
                item["evidence_id"] for item in public_facts
                if isinstance(item, dict)
                and isinstance(item.get("evidence_id"), str)
            } | {
                item["id"] for item in discovered
                if isinstance(item, dict) and isinstance(item.get("id"), str)
            }
        )

        def id_array_schema(allowed):
            items = {"type": "string"}
            if allowed:
                items["enum"] = allowed
            return {
                "type": "array",
                "items": items,
                "maxItems": len(allowed),
            }

        response_schema = {
            "type": "object",
            "properties": {
                "reply": {"type": "string"},
                "evidence_ids": id_array_schema(evidence_ids),
                "fact_ids": id_array_schema(fact_ids),
            },
            "required": ["reply", "evidence_ids", "fact_ids"],
            "additionalProperties": False,
        }

        api_key = self.key_path.read_text(encoding="utf-8").strip()
        if not api_key:
            raise RuntimeError("Qwen API 인증 파일이 비어 있습니다.")

        payload = {
            "messages": prompt,
            "temperature": 0.1,
            "max_tokens": 512,
            "stream": False,
            "response_format": {
                "type": "json_schema",
                "schema": response_schema,
            },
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

        with urllib.request.urlopen(request, timeout=60) as response:
            result = json.load(response)

        choice = result["choices"][0]
        raw = choice["message"].get("content", "")

        if not isinstance(raw, str):
            raise ValueError("Qwen 한별 응답이 문자열이 아닙니다.")

        data = json.loads(raw)

        if not isinstance(data, dict):
            raise ValueError("Qwen 한별 응답은 JSON 객체여야 합니다.")

        allowed_keys = {"reply", "evidence_ids", "fact_ids"}
        if set(data) - allowed_keys:
            raise ValueError("허용되지 않은 JSON 필드가 있습니다.")

        reply = data.get("reply")
        evidence_ids = data.get("evidence_ids")
        fact_ids = data.get("fact_ids", [])

        if not isinstance(reply, str) or not reply.strip():
            raise ValueError("한별의 답변이 비어 있습니다.")

        if not isinstance(evidence_ids, list) or not all(
            isinstance(item, str) for item in evidence_ids
        ):
            raise ValueError("evidence_ids 형식이 잘못되었습니다.")

        if not isinstance(fact_ids, list) or not all(
            isinstance(item, str) for item in fact_ids
        ):
            raise ValueError("fact_ids 형식이 잘못되었습니다.")

        # Remove duplicate references without deleting unknown IDs.
        # The server's original security validation remains authoritative.
        fact_ids = list(dict.fromkeys(fact_ids))
        evidence_ids = list(dict.fromkeys(evidence_ids))

        usage = result.get("usage") or {}
        usage = {
            key: value for key, value in usage.items()
            if isinstance(value, int) and not isinstance(value, bool)
        }

        self.successful_calls += 1

        return DetectiveTransportOutput(
            reply=reply.strip(),
            evidence_ids=evidence_ids,
            fact_ids=fact_ids,
            provider=self.provider,
            model=self.model,
            mode="generative",
            latency_ms=int((time.monotonic() - start) * 1000),
            usage_metadata=usage,
            finish_reason=choice.get("finish_reason"),
            diagnostics={"parse_success": True},
        )
