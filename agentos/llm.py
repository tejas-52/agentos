"""Minimal client for Nebius Token Factory (OpenAI-compatible chat API).

Stdlib only. Reads NEBIUS_API_KEY / NEBIUS_MODEL / NEBIUS_BASE_URL from the
environment or a local .env file. Nothing here is needed to run the
scripted demo; it powers `agentos crew --live`.
"""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

DEFAULT_BASE = "https://api.tokenfactory.nebius.com/v1/"
DEFAULT_MODEL = "deepseek-ai/DeepSeek-V4.1-Flash-1017"


def load_env(path: str | os.PathLike | None = None):
    p = Path(path) if path else Path.cwd() / ".env"
    if not p.exists():
        p = Path(__file__).resolve().parent.parent / ".env"
    if not p.exists():
        return
    for line in p.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


class LLM:
    def __init__(self, model: str | None = None):
        load_env()
        self.key = os.environ.get("NEBIUS_API_KEY", "")
        self.base = os.environ.get("NEBIUS_BASE_URL", DEFAULT_BASE).rstrip("/") + "/"
        self.model = model or os.environ.get("NEBIUS_MODEL", DEFAULT_MODEL)

    @property
    def available(self) -> bool:
        return bool(self.key)

    def _post(self, path: str, body: dict, timeout: int = 90) -> dict:
        req = urllib.request.Request(
            self.base + path,
            data=json.dumps(body).encode(),
            headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            detail = e.read().decode(errors="replace")[:400].replace(self.key, "***")
            raise RuntimeError(f"Nebius API {e.code}: {detail}") from None

    def models(self) -> list[str]:
        req = urllib.request.Request(self.base + "models", headers={"Authorization": f"Bearer {self.key}"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return [m["id"] for m in json.loads(r.read()).get("data", [])]

    def chat(self, system: str, user: str, temperature: float = 0.3, max_tokens: int = 1200) -> str:
        body = {"model": self.model, "temperature": temperature, "max_tokens": max_tokens,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        last = None
        for attempt in range(3):
            try:
                out = self._post("chat/completions", body)
                return out["choices"][0]["message"]["content"] or ""
            except RuntimeError as e:          # 429 / 5xx: back off and retry
                last = e
                if not any(code in str(e) for code in ("429", "500", "502", "503", "504", "529")):  # 529: provider overloaded
                    raise
            except (urllib.error.URLError, TimeoutError) as e:
                last = e
            time.sleep(2 * (attempt + 1))
        raise RuntimeError(f"Nebius request failed after retries: {last}")

    def chat_json(self, system: str, user: str, **kw) -> dict:
        sys_prompt = system + "\nRespond with ONE JSON object and nothing else."
        # Room for a full reply: models that reason first can spend 1200 tokens
        # before the JSON starts, which cut replies off mid-object (seen live).
        kw.setdefault("max_tokens", 4000)
        for attempt in range(2):
            text = self.chat(sys_prompt, user, **kw)
            text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
            text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M)
            m = re.search(r"\{.*\}", text, flags=re.S)
            if m:
                try:
                    return json.loads(m.group(0))
                except json.JSONDecodeError:
                    pass
            user = user + "\n\nYour last reply was not valid JSON. Reply with the JSON object only."
        raise ValueError(f"model returned no valid JSON: {text[:200]}")

    def check(self) -> dict:
        """Preflight: key present, model listed, one tiny call works."""
        out = {"key_set": self.available, "base_url": self.base, "model": self.model}
        if not self.available:
            return {**out, "ok": False, "error": "NEBIUS_API_KEY is not set (.env)"}
        try:
            models = self.models()
            out["model_listed"] = self.model in models
            if not out["model_listed"]:
                out["suggestions"] = [m for m in models if "instruct" in m.lower() or "chat" in m.lower()][:8] or models[:8]
            reply = self.chat("You reply with one word.", "Say OK.", max_tokens=5)
            out["reply"] = reply.strip()[:20]
            out["ok"] = True
        except Exception as e:  # report, never leak the key
            out["ok"] = False
            out["error"] = str(e).replace(self.key, "***")[:300]
        return out
