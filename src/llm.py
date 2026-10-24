"""
Provider interface for language-model calls.

Every module in the prototype must work with provider="rules" (no model, no key, no network).
The other providers exist so that the same call sites can be upgraded without code changes:

    rules      default — returns None for every completion; callers fall back to deterministic rules
    ollama     local open-weight model, auto-detected at http://localhost:11434 (override OLLAMA_URL /
               OLLAMA_MODEL); no key needed
    anthropic  placeholder — activates only when ANTHROPIC_API_KEY is present in the environment / .env
    openai     placeholder — activates only when OPENAI_API_KEY is present
    gemini     placeholder — activates only when GEMINI_API_KEY is present

Selection: UFIR_LLM_PROVIDER in .env or the environment ("rules" | "ollama" | "anthropic" | "openai" |
"gemini" | "auto").  "auto" picks ollama when it is reachable, otherwise rules.

No case text is ever sent anywhere unless a non-rules provider is explicitly configured.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parent.parent


def load_dotenv(path: Path | None = None) -> None:
    """Minimal .env loader (KEY=VALUE lines, # comments). Never overrides real environment variables."""
    p = path or ROOT / ".env"
    if not p.exists():
        return
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


class Provider:
    name = "base"

    def available(self) -> bool:
        return False

    def complete(self, prompt: str, system: Optional[str] = None, json_mode: bool = False,
                 max_tokens: int = 1024) -> Optional[str]:
        """Return model text, or None when this provider cannot answer (callers must handle None)."""
        raise NotImplementedError

    def describe(self) -> str:
        return f"{self.name} (available={self.available()})"


class RulesProvider(Provider):
    """No AI. complete() always returns None so every caller uses its deterministic path."""
    name = "rules"

    def available(self) -> bool:
        return True

    def complete(self, prompt, system=None, json_mode=False, max_tokens=1024):
        return None


class OllamaProvider(Provider):
    name = "ollama"

    def __init__(self, base_url: str | None = None, model: str | None = None, timeout: float = 120.0):
        self.base_url = (base_url or os.getenv("OLLAMA_URL") or "http://localhost:11434").rstrip("/")
        self.model = model or os.getenv("OLLAMA_MODEL") or "llama3.1"
        self.timeout = timeout
        self._models: list[str] | None = None

    def available(self) -> bool:
        if self._models is not None:
            return bool(self._models)
        try:
            with urllib.request.urlopen(self.base_url + "/api/tags", timeout=1.5) as r:
                data = json.loads(r.read().decode("utf-8"))
            self._models = [m.get("name", "") for m in data.get("models", [])]
        except Exception:
            self._models = []
        return bool(self._models)

    def complete(self, prompt, system=None, json_mode=False, max_tokens=1024):
        if not self.available():
            return None
        body = {"model": self.model, "prompt": prompt, "stream": False, "options": {"num_predict": max_tokens, "temperature": 0}}
        if system:
            body["system"] = system
        if json_mode:
            body["format"] = "json"
        req = urllib.request.Request(self.base_url + "/api/generate", data=json.dumps(body).encode("utf-8"),
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                return json.loads(r.read().decode("utf-8")).get("response")
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
            return None

    def describe(self) -> str:
        ok = self.available()
        return f"ollama at {self.base_url} (available={ok}; models={self._models or []}; selected={self.model})"


class _KeyedPlaceholder(Provider):
    """Activates only when its API key is configured. The client call is intentionally not implemented here:
    adding a hosted provider is a deliberate decision (data leaves the machine), taken in .env, not in code."""
    key_env = ""

    def available(self) -> bool:
        return bool(os.getenv(self.key_env))

    def complete(self, prompt, system=None, json_mode=False, max_tokens=1024):
        if not self.available():
            return None
        raise NotImplementedError(f"{self.name}: key found in {self.key_env} but the client is not wired in this prototype. "
                                  "Implement complete() here; nothing else in the codebase needs to change.")


class AnthropicProvider(_KeyedPlaceholder):
    name, key_env = "anthropic", "ANTHROPIC_API_KEY"


class OpenAIProvider(_KeyedPlaceholder):
    name, key_env = "openai", "OPENAI_API_KEY"


class GeminiProvider(_KeyedPlaceholder):
    name, key_env = "gemini", "GEMINI_API_KEY"


PROVIDERS = {"rules": RulesProvider, "ollama": OllamaProvider, "anthropic": AnthropicProvider,
             "openai": OpenAIProvider, "gemini": GeminiProvider}


def get_provider(name: str | None = None) -> Provider:
    load_dotenv()
    name = (name or os.getenv("UFIR_LLM_PROVIDER") or "rules").lower()
    if name == "auto":
        o = OllamaProvider()
        return o if o.available() else RulesProvider()
    if name not in PROVIDERS:
        raise ValueError(f"unknown provider {name!r}; choose from {sorted(PROVIDERS)} or 'auto'")
    p = PROVIDERS[name]()
    if not p.available():
        return RulesProvider()   # degrade silently to rules; callers can check provider.name
    return p


def status_report() -> dict:
    load_dotenv()
    return {"selected": get_provider().name, **{n: PROVIDERS[n]().describe() for n in PROVIDERS}}


if __name__ == "__main__":
    print(json.dumps(status_report(), indent=1))
