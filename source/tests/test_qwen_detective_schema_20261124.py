import io
import json

from ai_case_file import local_qwen_detective_transport as module


def run_fake_qwen(monkeypatch, tmp_path, facts, discovered, generated):
    monkeypatch.setenv("AI_CASE_QWEN_PORT", "8767")
    transport = module.LocalQwenDetectiveTransport()

    key_file = tmp_path / "test_key.txt"
    key_file.write_text("test-only-key", encoding="utf-8")
    transport.key_path = key_file

    captured = {}

    def fake_urlopen(request, timeout):
        captured["payload"] = json.loads(request.data)
        response = {
            "choices": [{
                "message": {
                    "content": json.dumps(generated, ensure_ascii=False)
                },
                "finish_reason": "stop"
            }],
            "usage": {}
        }
        return io.BytesIO(json.dumps(response).encode())

    monkeypatch.setattr(
        module.urllib.request, "urlopen", fake_urlopen
    )

    system = {
        "allowed_evidence_facts": facts,
        "discovered_public_evidence": discovered
    }
    prompt = [
        {"role": "system", "content": json.dumps(system)},
        {"role": "user", "content": "USB 기록을 설명해 줘"}
    ]

    result = transport.generate_detective_reply(
        None, prompt, None
    )
    return result, captured["payload"]


def test_schema_limits_ids_and_removes_duplicates(
    monkeypatch, tmp_path
):
    result, payload = run_fake_qwen(
        monkeypatch,
        tmp_path,
        facts=[
            {
                "fact_id": "usb-log.account",
                "evidence_id": "ev_usb_log"
            }
        ],
        discovered=[{"id": "ev_usb_log"}],
        generated={
            "reply": "확인된 사실을 선택했어요.",
            "fact_ids": [
                "usb-log.account", "usb-log.account"
            ],
            "evidence_ids": [
                "ev_usb_log", "ev_usb_log"
            ]
        }
    )

    schema = payload["response_format"]["schema"]

    assert schema["properties"]["fact_ids"]["items"]["enum"] == [
        "usb-log.account"
    ]
    assert schema["properties"]["evidence_ids"]["items"]["enum"] == [
        "ev_usb_log"
    ]
    assert result.fact_ids == ["usb-log.account"]
    assert result.evidence_ids == ["ev_usb_log"]
    assert result.mode == "generative"


def test_unknown_id_is_not_silently_removed(
    monkeypatch, tmp_path
):
    result, _ = run_fake_qwen(
        monkeypatch,
        tmp_path,
        facts=[],
        discovered=[],
        generated={
            "reply": "확인했습니다.",
            "fact_ids": ["invented.fact"],
            "evidence_ids": []
        }
    )

    # The separate server validator must reject unknown IDs.
    assert result.fact_ids == ["invented.fact"]


def test_no_discovered_facts_allows_no_ids(
    monkeypatch, tmp_path
):
    result, payload = run_fake_qwen(
        monkeypatch,
        tmp_path,
        facts=[],
        discovered=[],
        generated={
            "reply": "아직 확인된 증거가 없어요.",
            "fact_ids": [],
            "evidence_ids": []
        }
    )

    schema = payload["response_format"]["schema"]
    assert schema["properties"]["fact_ids"]["maxItems"] == 0
    assert schema["properties"]["evidence_ids"]["maxItems"] == 0
    assert result.fact_ids == []
