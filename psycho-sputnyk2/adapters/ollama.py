"""Minimal Ollama HTTP client — only a `generate(system, prompt)` transport.

Pass `OllamaClient(cfg).generate` as the `generate=` argument to
core.llm_draft.draft_summary. This module has no knowledge of schemas,
scores, or crisis logic — it only sends text and returns text.
"""

from __future__ import annotations

import json
import urllib.request
from dataclasses import dataclass


@dataclass(frozen=True)
class OllamaConfig:
    base_url: str = "http://127.0.0.1:11434"
    model: str = "psycho-sputnyk"
    timeout: float = 60.0


class OllamaClient:
    def __init__(self, cfg: OllamaConfig | None = None) -> None:
        self.cfg = cfg or OllamaConfig()

    def generate(self, system: str, prompt: str, temperature: float = 0.2) -> str:
        url = f"{self.cfg.base_url.rstrip('/')}/api/generate"
        body = json.dumps(
            {
                "model": self.cfg.model,
                "system": system,
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": temperature},
            }
        ).encode("utf-8")
        req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=self.cfg.timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return (data.get("response") or "").strip()
