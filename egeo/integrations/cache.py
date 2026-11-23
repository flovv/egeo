"""SQLite content-hash response cache and budget guard for LLM calls."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path
from typing import Any


class BudgetExceededError(RuntimeError):
    """Raised when accumulated LLM spend exceeds the configured `max_cost_usd`."""


class ResponseCache:
    """Lightweight local SQLite cache keyed by `(model, system, user, temperature, json_mode)`."""

    def __init__(self, path: str | Path | None = ".egeo_cache.db") -> None:
        self._path = Path(path) if path is not None else None
        self._conn: sqlite3.Connection | None = None
        if self._path is not None:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            self._conn = sqlite3.connect(str(self._path), check_same_thread=False)
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS llm_cache (
                    cache_key TEXT PRIMARY KEY,
                    model TEXT NOT NULL,
                    content TEXT NOT NULL,
                    prompt_tokens INTEGER DEFAULT 0,
                    completion_tokens INTEGER DEFAULT 0,
                    cost_usd REAL DEFAULT 0.0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            self._conn.commit()

    @staticmethod
    def make_key(
        model: str,
        system_prompt: str,
        user_prompt: str,
        temperature: float,
        json_mode: bool,
    ) -> str:
        payload = json.dumps(
            {
                "model": model,
                "system": system_prompt,
                "user": user_prompt,
                "temperature": round(temperature, 4),
                "json_mode": json_mode,
            },
            sort_keys=True,
            ensure_ascii=False,
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def get(self, key: str) -> dict[str, Any] | None:
        if self._conn is None:
            return None
        row = self._conn.execute(
            "SELECT content, prompt_tokens, completion_tokens, cost_usd "
            "FROM llm_cache WHERE cache_key = ?",
            (key,),
        ).fetchone()
        if row is None:
            return None
        return {
            "content": row[0],
            "prompt_tokens": int(row[1] or 0),
            "completion_tokens": int(row[2] or 0),
            "cost_usd": float(row[3] or 0.0),
        }

    def set(
        self,
        key: str,
        model: str,
        content: str,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        cost_usd: float = 0.0,
    ) -> None:
        if self._conn is None:
            return
        self._conn.execute(
            """
            INSERT OR REPLACE INTO llm_cache
                (cache_key, model, content, prompt_tokens, completion_tokens, cost_usd)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (key, model, content, prompt_tokens, completion_tokens, cost_usd),
        )
        self._conn.commit()

    def close(self) -> None:
        if self._conn is not None:
            self._conn.close()
            self._conn = None


class CostTracker:
    """Tracks accumulated LLM spend across a run and enforces an optional USD cap."""

    def __init__(self, max_cost_usd: float | None = 5.0) -> None:
        self.max_cost_usd = max_cost_usd
        self.total_cost_usd: float = 0.0
        self.total_prompt_tokens: int = 0
        self.total_completion_tokens: int = 0
        self.cache_hits: int = 0
        self.api_calls: int = 0

    def check_budget(self) -> None:
        if self.max_cost_usd is not None and self.total_cost_usd >= self.max_cost_usd:
            raise BudgetExceededError(
                f"LLM budget cap reached: ${self.total_cost_usd:.4f} >= ${self.max_cost_usd:.4f}"
            )

    def record(
        self,
        prompt_tokens: int,
        completion_tokens: int,
        cost_usd: float,
        cached: bool = False,
    ) -> None:
        if cached:
            self.cache_hits += 1
            return
        self.api_calls += 1
        self.total_prompt_tokens += prompt_tokens
        self.total_completion_tokens += completion_tokens
        self.total_cost_usd += cost_usd
