"""Opt-in clients for supported model providers."""

import ipaddress
import json
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from dotenv import dotenv_values


ENV_PATH = Path(__file__).resolve().parents[2] / ".env"


class LLMUnavailable(Exception):
    """The model is disabled, unconfigured, or temporarily unavailable."""


class LLMResponseError(Exception):
    """The model endpoint returned an invalid response."""


def _settings():
    try:
        config = {**dotenv_values(ENV_PATH), **os.environ}
    except OSError as exc:
        raise LLMUnavailable("Ortam dosyası okunamadı; manuel mod kullanılabilir.") from exc
    if (config.get("LLM_ENABLED") or "").lower() not in ("1", "true", "yes"):
        raise LLMUnavailable("Dil modeli kapalı; manuel mod kullanılabilir.")
    return config


def _validate_endpoint(endpoint, local=False):
    try:
        parts = urlsplit(endpoint)
        hostname = parts.hostname
        _ = parts.port
        if not hostname or parts.username is not None or parts.password is not None:
            raise ValueError
        if local:
            if parts.scheme not in ("http", "https"):
                raise ValueError
            if hostname != "localhost":
                try:
                    if not ipaddress.ip_address(hostname).is_loopback:
                        raise ValueError
                except ValueError as exc:
                    raise ValueError("Yerel model adresi localhost veya loopback olmalıdır.") from exc
        elif parts.scheme != "https":
            raise ValueError
    except (TypeError, ValueError) as exc:
        raise ValueError("Model adresi geçersiz veya güvenli değil.") from exc


def _post_json(endpoint, body, headers, timeout):
    request = Request(
        endpoint,
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json", **headers},
        method="POST",
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            return json.load(response)
    except HTTPError as exc:
        raise LLMUnavailable(f"Dil modeli isteği başarısız oldu (HTTP {exc.code}); manuel mod kullanılabilir.") from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise LLMUnavailable("Dil modeline ulaşılamadı; manuel mod kullanılabilir.") from exc
    except (ValueError, UnicodeDecodeError) as exc:
        raise LLMResponseError("Dil modeli geçersiz bir yanıt döndürdü.") from exc


class OpenAIClient:
    def __init__(self, api_key, model, endpoint="https://api.openai.com/v1/chat/completions", timeout=30, *, local=False, deepseek=False):
        if not model or (not local and not api_key):
            raise LLMUnavailable("API anahtarı ve model adı gereklidir.")
        _validate_endpoint(endpoint, local)
        self.api_key = api_key
        self.model = model
        self.endpoint = endpoint
        self.timeout = timeout
        self.local = local
        self.deepseek = deepseek

    @classmethod
    def from_env(cls):
        config = _settings()
        try:
            return cls(
                config.get("OPENAI_API_KEY"),
                config.get("OPENAI_MODEL"),
                config.get("OPENAI_CHAT_COMPLETIONS_URL", "https://api.openai.com/v1/chat/completions") or "",
            )
        except ValueError as exc:
            raise LLMUnavailable("Dil modeli yapılandırması geçersiz; manuel mod kullanılabilir.") from exc

    def complete(self, system_prompt, payload):
        body = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0,
        }
        if self.deepseek:
            body["thinking"] = {"type": "disabled"}
            body["max_tokens"] = 2048
        headers = {} if self.local else {"Authorization": "Bearer " + self.api_key}
        data = _post_json(self.endpoint, body, headers, self.timeout)
        try:
            content = data["choices"][0]["message"]["content"]
            if not isinstance(content, str):
                raise TypeError("Yanıt metin olmalıdır.")
            return content
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMResponseError("Dil modeli yanıtı beklenen biçimde değil.") from exc


class AnthropicClient:
    def __init__(self, api_key, model, endpoint="https://api.anthropic.com/v1/messages", timeout=30):
        if not api_key or not model:
            raise LLMUnavailable("API anahtarı ve model adı gereklidir.")
        _validate_endpoint(endpoint)
        self.api_key = api_key
        self.model = model
        self.endpoint = endpoint
        self.timeout = timeout

    def complete(self, system_prompt, payload):
        body = {
            "model": self.model,
            "max_tokens": 2048,
            "system": system_prompt,
            "messages": [{"role": "user", "content": json.dumps(payload, ensure_ascii=False)}],
        }
        data = _post_json(self.endpoint, body, {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
        }, self.timeout)
        try:
            blocks = data["content"]
            if not isinstance(blocks, list):
                raise TypeError
            texts = [block["text"] for block in blocks if isinstance(block, dict) and block.get("type") == "text"]
            if not texts or any(not isinstance(text, str) for text in texts):
                raise TypeError
            return "".join(texts)
        except (KeyError, TypeError) as exc:
            raise LLMResponseError("Dil modeli yanıtı beklenen biçimde değil.") from exc


def client_from_env():
    config = _settings()
    provider = (config.get("LLM_PROVIDER") or "openai").strip().lower()
    try:
        if provider == "openai":
            return OpenAIClient(
                config.get("OPENAI_API_KEY"), config.get("OPENAI_MODEL"),
                config.get("OPENAI_CHAT_COMPLETIONS_URL", "https://api.openai.com/v1/chat/completions") or "",
            )
        if provider == "deepseek":
            return OpenAIClient(
                config.get("DEEPSEEK_API_KEY"), config.get("DEEPSEEK_MODEL") or "deepseek-flash",
                config.get("DEEPSEEK_CHAT_COMPLETIONS_URL", "https://api.deepseek.com/chat/completions") or "",
                deepseek=True,
            )
        if provider in ("claude", "anthropic"):
            return AnthropicClient(
                config.get("ANTHROPIC_API_KEY"), config.get("ANTHROPIC_MODEL"),
                config.get("ANTHROPIC_MESSAGES_URL", "https://api.anthropic.com/v1/messages") or "",
            )
        if provider == "local":
            return OpenAIClient(
                None, config.get("LOCAL_LLM_MODEL"),
                config.get("LOCAL_LLM_URL", "http://127.0.0.1:11434/v1/chat/completions") or "",
                local=True,
            )
    except ValueError as exc:
        raise LLMUnavailable("Dil modeli yapılandırması geçersiz; manuel mod kullanılabilir.") from exc
    raise LLMUnavailable("Dil modeli sağlayıcısı desteklenmiyor; manuel mod kullanılabilir.")