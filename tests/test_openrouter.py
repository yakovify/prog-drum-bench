import json

import httpx
import pytest

from benchmark.paths import PASSAGES_DIR

needs_audio = pytest.mark.skipif(not (PASSAGES_DIR / "p01_44_basic" / "isolated_drums.wav").exists(),
                                 reason="WAVs not rendered")
FAKE_KEY = "sk-or-test-SECRET-do-not-leak"
OK = {"id": "gen-1", "model": "google/gemini-x-20261001", "provider": "Google", "created": 1,
      "choices": [{"message": {"content": "```json\n{\"tempo_bpm\": 120, \"bars\": [{\"start\": 0, \"time_signature\": \"4/4\"}], \"events\": []}\n```"},
                   "finish_reason": "stop"}],
      "usage": {"prompt_tokens": 700, "completion_tokens": 50, "cost": 0.0012}}


def _adapter(monkeypatch, responses):
    from models import openrouter
    monkeypatch.setenv("OPENROUTER_API_KEY", FAKE_KEY)
    monkeypatch.setattr(openrouter.time, "sleep", lambda s: None)
    seen = []

    def handler(req: httpx.Request):
        seen.append(req)
        status, body = responses.pop(0)
        return httpx.Response(status, json=body)
    ad = openrouter.OpenRouterAdapter("google/gemini-x", transport=httpx.MockTransport(handler))
    return ad, seen


@needs_audio
def test_success_retry_and_no_key_leak(monkeypatch, tmp_path):
    from benchmark.runner import load_items, run
    ad, seen = _adapter(monkeypatch, [(429, {"error": {"code": 429}}), (502, {"error": {}}), (200, OK)])
    out = run(ad, load_items(["p01_44_basic"], ["isolated_drums"]), tmp_path / "r")
    body = json.loads(seen[-1].content)
    assert body["temperature"] == 0.0 and body["model"] == "google/gemini-x"
    part = body["messages"][0]["content"][1]
    assert part["type"] == "input_audio" and part["input_audio"]["format"] == "wav"
    assert seen[-1].headers["authorization"] == f"Bearer {FAKE_KEY}"
    meta = json.loads((out / "items/p01_44_basic__isolated_drums/meta.json").read_text())
    assert meta["model_version"] == "google/gemini-x-20261001" and meta["response_meta"]["cost_usd"] == 0.0012
    assert [a["http_status"] for a in meta["response_meta"]["attempts"]] == [429, 502, 200]
    assert json.loads((out / "run.json").read_text())["total_cost_usd"] == 0.0012
    assert json.loads((out / "items/p01_44_basic__isolated_drums/scores.json").read_text())["parse_ok"]
    for f in out.rglob("*"):
        if f.is_file():
            assert FAKE_KEY not in f.read_text(errors="ignore"), f


@needs_audio
def test_non_retryable_and_error_in_200(monkeypatch, tmp_path):
    from benchmark.runner import load_items, run
    ad, seen = _adapter(monkeypatch, [(400, {"error": {"code": 400, "message": "bad"}}),
                                      (200, {"error": {"code": 502, "message": "upstream"}}), (200, OK)])
    items = load_items(["p01_44_basic"])
    out = run(ad, items, tmp_path / "r")
    s1 = json.loads((out / "items/p01_44_basic__isolated_drums/scores.json").read_text())
    s2 = json.loads((out / "items/p01_44_basic__full_mix/scores.json").read_text())
    assert not s1["parse_ok"] and s2["parse_ok"] and len(seen) == 3


@needs_audio
def test_key_in_provider_error_is_redacted(monkeypatch, tmp_path, capsys):
    from benchmark.runner import load_items, run
    ad, _ = _adapter(monkeypatch, [(401, {"error": {"code": 401, "message": f"bad key {FAKE_KEY}"}})])
    out = run(ad, load_items(["p01_44_basic"], ["isolated_drums"]), tmp_path / "r")
    assert "[REDACTED]" in (out / "items/p01_44_basic__isolated_drums/error.txt").read_text()
    for f in out.rglob("*"):
        if f.is_file():
            assert FAKE_KEY not in f.read_text(errors="ignore"), f
    assert FAKE_KEY not in capsys.readouterr().out


def test_redact(monkeypatch):
    from benchmark.redact import redact
    monkeypatch.setenv("OPENAI_API_KEY", "custom-format-key\n")
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    assert redact("x custom-format-key y") == "x [REDACTED] y"
    assert redact(f"cut short: {FAKE_KEY[:16]}") == "cut short: [REDACTED]"
    assert redact("HTTP 429: risk-adjusted task-based limit") == "HTTP 429: risk-adjusted task-based limit"


def test_missing_key(monkeypatch):
    from models.openrouter import MissingOpenRouterKey, OpenRouterAdapter
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    with pytest.raises(MissingOpenRouterKey):
        OpenRouterAdapter("google/gemini-x")


def test_local_server_needs_no_key(monkeypatch, tmp_path):
    from models.base import Item
    from models.local import LocalAdapter
    from models.registry import make_adapter
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    assert make_adapter("local", model_id="gemma4:e4b").describe()["base_url"] == "http://localhost:11434/v1"
    seen = []

    def handler(req: httpx.Request):
        seen.append(req)
        return httpx.Response(200, json={k: v for k, v in OK.items() if k != "usage"})
    ad = LocalAdapter("qwen3-omni", base_url="http://localhost:8080/v1/", transport=httpx.MockTransport(handler))
    wav = tmp_path / "a.wav"
    wav.write_bytes(b"RIFF")
    result = ad.predict(Item("p", "isolated_drums", "normal", wav, "sha", 1.0, "prompt"))
    assert str(seen[0].url) == "http://localhost:8080/v1/chat/completions"
    assert "authorization" not in seen[0].headers
    assert result.request["endpoint"] == "http://localhost:8080/v1/chat/completions"
    assert result.response_meta["cost_usd"] is None and '"tempo_bpm": 120' in result.raw_response
