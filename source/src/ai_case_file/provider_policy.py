from __future__ import annotations

import os
from dataclasses import dataclass


REMOTE_PROVIDER_KEYS = {
    "gemini": "GEMINI_API_KEY",
    "groq": "GROQ_API_KEY",
    "cloudflare": "CLOUDFLARE_API_TOKEN",
}

REMOTE_PROVIDER_REQUEST_TYPES = {
    "gemini": frozenset({
        "suspect_dialogue", "detective_dialogue", "judge_analysis", "vision_observation"
    }),
}

REMOTE_PROVIDER_MODELS = {
    "gemini": frozenset({"gemini-3.5-flash-lite"}),
}


@dataclass(frozen=True)
class RemoteProviderGate:
    """Non-secret readiness metadata for a future remote adapter.

    This class never reads or returns the credential value. A future transport
    must call ``require_ready`` immediately before a network request and then
    read the credential directly from the environment.
    """

    provider: str
    external_calls_enabled: bool
    key_environment_variable: str
    key_configured: bool

    @classmethod
    def from_environment(cls, provider: str) -> "RemoteProviderGate":
        normalized = provider.casefold()
        if normalized not in REMOTE_PROVIDER_KEYS:
            raise ValueError(f"unsupported remote provider: {provider}")
        key_name = REMOTE_PROVIDER_KEYS[normalized]
        return cls(
            provider=normalized,
            external_calls_enabled=os.getenv(
                "AI_CASE_EXTERNAL_CALLS_ENABLED", "false"
            ).casefold()
            == "true",
            key_environment_variable=key_name,
            key_configured=bool(os.getenv(key_name)),
        )

    def require_ready(
        self,
        *,
        request_type: str | None = None,
        model: str | None = None,
    ) -> None:
        if not self.external_calls_enabled:
            raise RuntimeError(
                "external AI calls are disabled; explicit user activation is required"
            )
        if not self.key_configured:
            raise RuntimeError(
                f"remote provider credential is missing: {self.key_environment_variable}"
            )
        if request_type is not None and request_type not in REMOTE_PROVIDER_REQUEST_TYPES.get(
            self.provider, frozenset()
        ):
            raise RuntimeError(
                f"remote request type is not approved: {request_type}"
            )
        if model is not None and model not in REMOTE_PROVIDER_MODELS.get(
            self.provider, frozenset()
        ):
            raise RuntimeError(f"remote model is not approved: {model}")

    def public_status(self) -> dict[str, str | bool]:
        return {
            "provider": self.provider,
            "external_calls_enabled": self.external_calls_enabled,
            "key_environment_variable": self.key_environment_variable,
            "key_configured": self.key_configured,
        }

