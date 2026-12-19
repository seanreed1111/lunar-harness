"""One place that knows how to talk to the model: ID, config, timeouts, retries, usage, parsing."""

from __future__ import annotations

import asyncio
import json
import os
import re
import time
from typing import Any, Protocol

import httpx2
from pydantic import BaseModel, SecretStr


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
    def from_env(cls) -> ModelConfig:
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


class ModelTimeout(ModelError): ...


class ModelAuthError(ModelError): ...


class ModelHTTPError(ModelError): ...


class ModelOutputError(ModelError):
    def __init__(self, message: str, raw_text: str) -> None:
        super().__init__(message)
        self.raw_text = raw_text


TRANSIENT_STATUS = {429, 500, 502, 503, 504}
_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$")


def parse_json_object(raw: str) -> dict[str, Any]:
    text = _FENCE.sub("", raw.strip())
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ModelOutputError(f"not JSON: {exc.msg}", raw) from exc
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
        self._http = httpx2.AsyncClient(
            base_url=config.base_url,
            timeout=httpx2.Timeout(config.timeout_s),
            transport=transport,
            headers={"Authorization": f"Bearer {config.api_key.get_secret_value()}"},
        )

    async def aclose(self) -> None:
        await self._http.aclose()

    async def _backoff(self, attempt: int) -> None:
        await asyncio.sleep(self.config.backoff_s * 2 ** (attempt - 1))

    async def complete_json(self, messages: list[dict[str, str]]) -> ModelResult:
        payload = {
            "model": self.config.model,
            "messages": messages,
            "temperature": self.config.temperature,
            "random_seed": self.config.random_seed,
            "max_tokens": self.config.max_tokens,
            "response_format": {"type": "json_object"},
        }
        retries = 0
        started = time.perf_counter()
        while True:
            try:
                resp = await self._http.post("/chat/completions", json=payload)
            except httpx2.TimeoutException as exc:
                if retries >= self.config.max_retries:
                    err = ModelTimeout(f"timed out after {retries + 1} attempts")
                    err.retries = retries
                    raise err from exc
                retries += 1
                await self._backoff(retries)
                continue
            if resp.status_code in (401, 403):
                raise ModelAuthError(f"HTTP {resp.status_code} from model API")
            if resp.status_code in TRANSIENT_STATUS:
                if retries >= self.config.max_retries:
                    err = ModelHTTPError(f"HTTP {resp.status_code} after {retries + 1} attempts")
                    err.retries = retries
                    raise err
                retries += 1
                await self._backoff(retries)
                continue
            if resp.status_code >= 400:
                raise ModelHTTPError(f"HTTP {resp.status_code} from model API")
            break

        body = resp.json()
        content = body["choices"][0]["message"]["content"]
        if isinstance(content, list):
            content = "".join(c.get("text", "") for c in content if isinstance(c, dict))
        data = parse_json_object(content)
        usage = body.get("usage", {})
        return ModelResult(
            data=data,
            raw_text=content,
            usage=Usage(
                prompt_tokens=usage.get("prompt_tokens", 0),
                completion_tokens=usage.get("completion_tokens", 0),
            ),
            latency_ms=(time.perf_counter() - started) * 1000,
            retries=retries,
            model=body.get("model", self.config.model),
        )


class ScriptedModel:
    """Deterministic stand-in for tests and replay. Each script item is a dict, a raw string,
    or an exception to raise. Same interface as MistralClient."""

    def __init__(self, script: list[Any], model_id: str = "scripted-model") -> None:
        self._script = list(script)
        self.model_id = model_id
        self.calls: list[list[dict[str, str]]] = []

    async def complete_json(self, messages: list[dict[str, str]]) -> ModelResult:
        self.calls.append(list(messages))
        if not self._script:
            raise AssertionError("ScriptedModel ran out of scripted outputs")
        item = self._script.pop(0)
        if isinstance(item, Exception):
            raise item
        raw = item if isinstance(item, str) else json.dumps(item)
        return ModelResult(
            data=parse_json_object(raw),
            raw_text=raw,
            usage=Usage(),
            latency_ms=0.0,
            retries=0,
            model=self.model_id,
        )
