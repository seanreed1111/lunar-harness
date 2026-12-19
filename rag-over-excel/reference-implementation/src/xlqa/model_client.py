"""The only module that talks to the model API."""

import asyncio
import json
import os
import re
import time
from typing import Any, Protocol

import httpx2
from pydantic import BaseModel, SecretStr

FENCE = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.DOTALL)
TRANSIENT = (429, 500, 502, 503, 504)


class ModelConfig(BaseModel):
    model: str
    api_key: SecretStr
    base_url: str = "https://api.mistral.ai/v1"
    timeout_s: float = 30.0
    max_retries: int = 2
    backoff_s: float = 0.5
    temperature: float = 0.0
    random_seed: int = 7
    max_tokens: int = 800

    @classmethod
    def from_env(cls) -> "ModelConfig":
        return cls(model=os.environ["MISTRAL_MODEL"], api_key=SecretStr(os.environ["MISTRAL_API_KEY"]))


class Usage(BaseModel):
    prompt_tokens: int = 0
    completion_tokens: int = 0


class ModelResult(BaseModel):
    data: dict[str, Any]
    raw_text: str
    usage: Usage
    latency_ms: float
    retries: int
    model: str


class ModelError(Exception):
    retries: int = 0


class ModelTimeout(ModelError):
    pass


class ModelAuthError(ModelError):
    pass


class ModelHTTPError(ModelError):
    pass


class ModelOutputError(ModelError):
    def __init__(self, message: str, raw_text: str) -> None:
        super().__init__(message)
        self.raw_text = raw_text


def parse_json_object(raw: str) -> dict[str, Any]:
    m = FENCE.match(raw)
    text = m.group(1) if m else raw
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ModelOutputError(f"not JSON: {exc}", raw) from exc
    if not isinstance(data, dict):
        raise ModelOutputError("JSON is not an object", raw)
    return data


class ChatModel(Protocol):
    model_id: str

    async def complete_json(self, messages: list[dict[str, str]]) -> ModelResult: ...


class MistralClient:
    def __init__(self, config: ModelConfig, transport: httpx2.AsyncBaseTransport | None = None) -> None:
        self.config = config
        self.model_id = config.model
        self._client = httpx2.AsyncClient(
            base_url=config.base_url,
            timeout=config.timeout_s,
            headers={"Authorization": f"Bearer {config.api_key.get_secret_value()}"},
            transport=transport,
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    async def complete_json(self, messages: list[dict[str, str]]) -> ModelResult:
        cfg = self.config
        payload = {
            "model": cfg.model,
            "messages": messages,
            "temperature": cfg.temperature,
            "random_seed": cfg.random_seed,
            "max_tokens": cfg.max_tokens,
            "response_format": {"type": "json_object"},
        }
        attempt = 0
        start = time.perf_counter()
        while True:
            try:
                response = await self._client.post("/chat/completions", json=payload)
            except httpx2.TimeoutException as exc:
                if attempt >= cfg.max_retries:
                    err = ModelTimeout(f"timed out after {attempt} retries")
                    err.retries = attempt
                    raise err from exc
                attempt += 1
                await asyncio.sleep(cfg.backoff_s * 2 ** (attempt - 1))
                continue
            status = response.status_code
            if status in (401, 403):
                raise ModelAuthError(f"HTTP {status}")
            if status in TRANSIENT:
                if attempt >= cfg.max_retries:
                    err = ModelHTTPError(f"HTTP {status} after {attempt} retries")
                    err.retries = attempt
                    raise err
                attempt += 1
                await asyncio.sleep(cfg.backoff_s * 2 ** (attempt - 1))
                continue
            if status >= 400:
                raise ModelHTTPError(f"HTTP {status}")
            break
        body = response.json()
        content = body["choices"][0]["message"]["content"]
        if isinstance(content, list):
            content = "".join(str(part.get("text", "")) for part in content)
        raw = str(content)
        usage = body.get("usage") or {}
        return ModelResult(
            data=parse_json_object(raw),
            raw_text=raw,
            usage=Usage(prompt_tokens=int(usage.get("prompt_tokens", 0)),
                        completion_tokens=int(usage.get("completion_tokens", 0))),
            latency_ms=(time.perf_counter() - start) * 1000,
            retries=attempt,
            model=str(body.get("model", cfg.model)),
        )


class ScriptedModel:
    """A test stand-in. Exceptions are raised, strings are raw replies, anything else is JSON-encoded."""

    def __init__(self, script: list[Any], model_id: str = "scripted-model") -> None:
        self.script = list(script)
        self.model_id = model_id
        self.calls: list[list[dict[str, str]]] = []

    async def complete_json(self, messages: list[dict[str, str]]) -> ModelResult:
        self.calls.append(messages)
        assert self.script, "ScriptedModel ran out of replies"
        item = self.script.pop(0)
        if isinstance(item, Exception):
            raise item
        raw = item if isinstance(item, str) else json.dumps(item)
        return ModelResult(data=parse_json_object(raw), raw_text=raw, usage=Usage(), latency_ms=0.0, retries=0,
                           model=self.model_id)
