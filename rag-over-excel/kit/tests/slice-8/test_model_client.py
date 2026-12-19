"""Slice 8: the model client against a mocked HTTP transport (no network). Reused from the exposure kit."""

import json
from collections.abc import Callable

import httpx2
import pytest

from xlqa.model_client import (
    MistralClient,
    ModelAuthError,
    ModelConfig,
    ModelHTTPError,
    ModelOutputError,
    ModelTimeout,
    ScriptedModel,
    parse_json_object,
)

# A fake key: right length and characters for a Mistral key, clearly marked as fake.
FAKE_KEY = "q7Lm2xFAKEFAKEFAKEp9Rt4Vw8Zk3Nb1"
CONFIG = ModelConfig(model="test-model", api_key=FAKE_KEY, max_retries=2, backoff_s=0.0)
Handler = Callable[[httpx2.Request], httpx2.Response]


def ok_response(content: str) -> httpx2.Response:
    return httpx2.Response(
        200,
        json={
            "model": "test-model",
            "choices": [{"message": {"role": "assistant", "content": content}}],
            "usage": {"prompt_tokens": 12, "completion_tokens": 5},
        },
    )


def client_with(handler: Handler) -> MistralClient:
    return MistralClient(CONFIG, transport=httpx2.MockTransport(handler))


async def test_timeout_is_retried_within_budget_then_succeeds() -> None:
    calls = {"n": 0}

    def handler(request: httpx2.Request) -> httpx2.Response:
        calls["n"] += 1
        if calls["n"] == 1:
            raise httpx2.ReadTimeout("slow", request=request)
        return ok_response('{"tool": "none", "reason": "x"}')

    client = client_with(handler)
    result = await client.complete_json([{"role": "user", "content": "hi"}])
    assert result.retries == 1 and result.data["tool"] == "none"
    assert result.usage.prompt_tokens == 12 and result.usage.completion_tokens == 5
    await client.aclose()


async def test_persistent_timeout_stops_after_budget() -> None:
    calls = {"n": 0}

    def handler(request: httpx2.Request) -> httpx2.Response:
        calls["n"] += 1
        raise httpx2.ReadTimeout("slow", request=request)

    client = client_with(handler)
    with pytest.raises(ModelTimeout) as exc:
        await client.complete_json([{"role": "user", "content": "hi"}])
    assert calls["n"] == 3 and exc.value.retries == 2  # 1 try + 2 retries, then stop
    await client.aclose()


async def test_bad_credentials_are_never_retried() -> None:
    calls = {"n": 0}

    def handler(request: httpx2.Request) -> httpx2.Response:
        calls["n"] += 1
        return httpx2.Response(401, json={"message": "Unauthorized"})

    client = client_with(handler)
    with pytest.raises(ModelAuthError):
        await client.complete_json([{"role": "user", "content": "hi"}])
    assert calls["n"] == 1
    await client.aclose()


async def test_rate_limit_is_transient() -> None:
    responses = iter([httpx2.Response(429, json={}), ok_response('{"a": 1}')])
    client = client_with(lambda request: next(responses))
    assert (await client.complete_json([{"role": "user", "content": "hi"}])).retries == 1
    await client.aclose()


async def test_persistent_server_error_stops_after_budget() -> None:
    client = client_with(lambda request: httpx2.Response(503, json={}))
    with pytest.raises(ModelHTTPError) as exc:
        await client.complete_json([{"role": "user", "content": "hi"}])
    assert exc.value.retries == 2
    await client.aclose()


async def test_malformed_output_raises_with_raw_text() -> None:
    client = client_with(lambda request: ok_response("Sure! The answer is 42."))
    with pytest.raises(ModelOutputError) as exc:
        await client.complete_json([{"role": "user", "content": "hi"}])
    assert exc.value.raw_text == "Sure! The answer is 42."
    await client.aclose()


def test_code_fences_are_stripped_and_non_objects_rejected() -> None:
    assert parse_json_object('```json\n{"a": 1}\n```') == {"a": 1}
    with pytest.raises(ModelOutputError, match="not an object"):
        parse_json_object("[1, 2]")


async def test_request_shape_and_secret_handling() -> None:
    seen: dict[str, object] = {}

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen["body"] = json.loads(request.content)
        seen["auth"] = request.headers["authorization"]
        return ok_response('{"ok": true}')

    client = client_with(handler)
    await client.complete_json([{"role": "user", "content": "hi"}])
    body = seen["body"]
    assert isinstance(body, dict)
    assert body["model"] == "test-model"
    assert body["response_format"] == {"type": "json_object"}
    assert body["temperature"] == 0.0
    assert seen["auth"] == f"Bearer {FAKE_KEY}"
    assert FAKE_KEY not in repr(CONFIG)  # SecretStr hides it
    await client.aclose()


async def test_scripted_model_replays_dicts_strings_and_exceptions() -> None:
    model = ScriptedModel([{"a": 1}, '{"b": 2}', ModelTimeout("down")])
    assert (await model.complete_json([{"role": "user", "content": "1"}])).data == {"a": 1}
    assert (await model.complete_json([{"role": "user", "content": "2"}])).raw_text == '{"b": 2}'
    with pytest.raises(ModelTimeout):
        await model.complete_json([{"role": "user", "content": "3"}])
    assert len(model.calls) == 3
