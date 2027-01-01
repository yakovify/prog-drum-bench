import json
from datetime import datetime, timezone

from scripts.find_new_models import scan, models_with_runs, to_markdown

NOW = datetime(2027, 1, 1, tzinfo=timezone.utc)
CHAT = ["/api/v1/chat/completions"]


def _hosted(model_id, day="2026-12-20", inputs=("text", "audio"), outputs=("text",), price="0.000001", **extra):
    created = int(datetime.fromisoformat(day).replace(tzinfo=timezone.utc).timestamp())
    return {"id": model_id, "created": created, "endpoints": CHAT,
            "architecture": {"input_modalities": list(inputs), "output_modalities": list(outputs)},
            "pricing": {"prompt": price, "completion": price}} | extra


def _weights(model_id, day="2026-12-20", likes=500, tags=()):
    return {"id": model_id, "createdAt": f"{day}T00:00:00.000Z", "likes": likes, "tags": list(tags),
            "pipeline_tag": "any-to-any"}


def _ids(rows):
    return [row["id"] for row in rows]


def test_keeps_only_untested_models_the_adapter_can_call():
    models = [_hosted("a/new"), _hosted("a/tested"), _hosted("a/no-audio", inputs=("text",)),
              _hosted("a/no-text", inputs=("audio",)),
              _hosted("a/image-maker", outputs=("image",)), _hosted("a/new:batch", endpoints=["/api/v1/batches"]),
              _hosted("~a/latest"), _hosted("openrouter/auto", price="-1"), _hosted("google/lyria-4"),
              _hosted("a/old", day="2026-10-01")]
    report = scan(models, [], ({"a/tested"}, set()), 30, NOW)
    assert _ids(report["openrouter"]) == ["a/new"] and report["openrouter_older"] == 1
    assert _ids(scan(models, [], (set(), set()), None, NOW)["openrouter"]) == ["a/new", "a/tested", "a/old"]


def test_notes_name_the_flags_a_run_needs():
    model = _hosted("a/small", top_provider={"max_completion_tokens": 8192}, supported_parameters=["max_tokens"])
    text = to_markdown(scan([model], [], (set(), set()), 30, NOW))
    assert "--max-tokens 8192" in text and "--no-temperature" in text


def test_open_weights_skip_copies_and_known_models():
    models = [_weights("b/real"), _weights("b/real"), _weights("b/unnoticed", likes=3),
              _weights("b/real-gguf", tags=["gguf"]), _weights("b/real-awq", tags=["base_model:quantized:b/real"]),
              _weights("google/gemma-4-E4B-it"), _weights("google/gemma-4-E4B-it-v2"),
              _weights("b/hosted"), _weights("b/tested"), _weights("b/old", day="2026-10-01")]
    hosted = [_hosted("b/hosted-id", hugging_face_id="b/hosted"),
              _hosted("b/real-id:batch", hugging_face_id="b/real", endpoints=["/api/v1/batches"]),
              _hosted("b/tested-id", hugging_face_id="b/tested", endpoints=["/api/v1/batches"])]
    report = scan(hosted, models, ({"b/tested-id"}, {"gemma4:e4b"}), 30, NOW)
    assert _ids(report["open_weights"]) == ["b/real", "google/gemma-4-E4B-it-v2"]


def test_partial_and_failed_runs_do_not_count_as_tested(tmp_path):
    for name, adapter, model, done in [("1", "openrouter", "a/full", 20), ("2", "openrouter", "a/partial", 2),
                                       ("3", "openai", "gpt-audio-1.5", 20), ("4", "local", "gemma4:e4b", 20),
                                       ("5", "openrouter", "a/failed", 20)]:
        (tmp_path / name).mkdir()
        (tmp_path / name / "run.json").write_text(json.dumps(
            {"adapter": {"adapter": adapter, "model": model}, "n_items": 20, "n_items_completed": done}))
    (tmp_path / "5/items/p01__full_mix").mkdir(parents=True)
    (tmp_path / "5/items/p01__full_mix/error.txt").write_text("HTTP 404")
    assert models_with_runs(tmp_path) == ({"a/full", "openai/gpt-audio-1.5"}, {"gemma4:e4b"})
