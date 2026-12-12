import asyncio
import json
import os

import httpx

import ai_case_file.main as main_module
from ai_case_file.environment import load_dotenv_file
from ai_case_file.provider_policy import RemoteProviderGate
from ai_case_file.suspect_dialogue import SuspectDialogueService


def request(method, path, **kwargs):
    async def send():
        transport = httpx.ASGITransport(app=main_module.app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://testserver"
        ) as client:
            return await client.request(method, path, **kwargs)

    return asyncio.run(send())


def test_dotenv_loads_fake_values_without_returning_them(tmp_path, monkeypatch):
    fake_key = "fake-preflight-key-for-tests-only"
    dotenv = tmp_path / ".env"
    dotenv.write_text(
        "{}={}\n".format("GEMINI_API_KEY", fake_key)
        +
        "AI_CASE_EXTERNAL_CALLS_ENABLED=false\n"
        "AI_CASE_SUSPECT_PROVIDER=rules\n",
        encoding="utf-8",
    )
    for name in (
        "GEMINI_API_KEY",
        "AI_CASE_EXTERNAL_CALLS_ENABLED",
        "AI_CASE_SUSPECT_PROVIDER",
    ):
        monkeypatch.delenv(name, raising=False)

    result = load_dotenv_file(dotenv)
    public = json.dumps(result.public_status())

    assert result.exists is True
    assert set(result.loaded_names) == {
        "GEMINI_API_KEY",
        "AI_CASE_EXTERNAL_CALLS_ENABLED",
        "AI_CASE_SUSPECT_PROVIDER",
    }
    assert os.environ["GEMINI_API_KEY"] == fake_key
    assert fake_key not in public
    assert result.invalid_line_numbers == ()


def test_existing_process_environment_has_precedence(tmp_path, monkeypatch):
    dotenv = tmp_path / ".env"
    dotenv.write_text("AI_CASE_SUSPECT_PROVIDER=gemini\n", encoding="utf-8")
    monkeypatch.setenv("AI_CASE_SUSPECT_PROVIDER", "rules")

    result = load_dotenv_file(dotenv)

    assert os.environ["AI_CASE_SUSPECT_PROVIDER"] == "rules"
    assert result.loaded_names == ()
    assert result.skipped_existing_names == ("AI_CASE_SUSPECT_PROVIDER",)


def test_loader_does_not_expand_or_execute_values(tmp_path, monkeypatch):
    dotenv = tmp_path / ".env"
    dotenv.write_text(
        "SAFE_LITERAL=$(not-a-command)\n"
        "HASH_LITERAL=value#kept\n"
        "COMMENTED=value # removed\n",
        encoding="utf-8",
    )
    for name in ("SAFE_LITERAL", "HASH_LITERAL", "COMMENTED"):
        monkeypatch.delenv(name, raising=False)

    load_dotenv_file(dotenv)

    assert os.environ["SAFE_LITERAL"] == "$(not-a-command)"
    assert os.environ["HASH_LITERAL"] == "value#kept"
    assert os.environ["COMMENTED"] == "value"


def test_malformed_lines_are_counted_without_echoing_content(tmp_path):
    dotenv = tmp_path / ".env"
    dotenv.write_text("NOT VALID\n1BAD=value\nVALID=ok\n", encoding="utf-8")

    result = load_dotenv_file(dotenv)

    assert result.invalid_line_numbers == (1, 2)
    assert result.public_status()["invalid_line_count"] == 2


def test_rules_and_disabled_gate_remain_safe_with_key_present(
    tmp_path, monkeypatch
):
    fake_key = "fake-disabled-gate-key"
    dotenv = tmp_path / ".env"
    dotenv.write_text(
        "{}={}\n".format("GEMINI_API_KEY", fake_key)
        +
        "AI_CASE_EXTERNAL_CALLS_ENABLED=false\n"
        "AI_CASE_SUSPECT_PROVIDER=rules\n",
        encoding="utf-8",
    )
    for name in (
        "GEMINI_API_KEY",
        "AI_CASE_EXTERNAL_CALLS_ENABLED",
        "AI_CASE_SUSPECT_PROVIDER",
    ):
        monkeypatch.delenv(name, raising=False)
    load_dotenv_file(dotenv)

    service = SuspectDialogueService()
    gate = RemoteProviderGate.from_environment("gemini")
    visible = json.dumps(
        {"service": service.status(), "gate": gate.public_status()}
    )

    assert service.status()["provider"] == "rules"
    assert gate.external_calls_enabled is False
    assert gate.key_configured is True
    assert fake_key not in visible


def test_health_exposes_only_non_secret_environment_diagnostics():
    response = request("GET", "/api/health")
    serialized = response.text

    assert response.status_code == 200
    assert isinstance(response.json()["environment"]["exists"], bool)
    assert "loaded_count" in response.json()["environment"]
    assert "GEMINI_API_KEY" not in serialized
    assert "x-goog-api-key" not in serialized
