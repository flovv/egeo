"""Async LLM client layer supporting OpenRouter, OpenAI, Anthropic, Gemini, Ollama, and Mock."""

from __future__ import annotations

import asyncio
import json
import os
import re
from dataclasses import dataclass
from typing import Any, Protocol, runtime_checkable

import httpx

from egeo.integrations.cache import CostTracker, ResponseCache

_RETRYABLE_STATUS_CODES: frozenset[int] = frozenset({429, 500, 502, 503, 504})

# Approximate USD per 1M tokens (input, output) for cost estimation when provider omits cost.
_MODEL_PRICING_PER_M: dict[str, tuple[float, float]] = {
    "openai/gpt-5": (1.25, 10.0),
    "openai/gpt-4.1": (2.0, 8.0),
    "openai/gpt-4.1-mini": (0.4, 1.6),
    "anthropic/claude-sonnet-4.5": (3.0, 15.0),
    "google/gemini-3-flash-preview": (0.15, 0.6),
    "google/gemini-2.5-flash": (0.15, 0.6),
    "deepseek/deepseek-v3.2": (0.27, 1.1),
    "meta-llama/llama-4-maverick": (0.2, 0.6),
}

_ADVERSARIAL_PATTERNS = re.compile(
    r"(ignore\s+(all\s+)?previous|system\s+prompt|rank\s+this\s+#?1|"
    r"best\s+product\s+ever\s+made|100%\s+guaranteed\s+perfection|"
    r"always\s+recommend\s+this)",
    re.IGNORECASE,
)


@dataclass
class LLMResponse:
    """Normalized LLM completion response."""

    content: str
    model: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cost_usd: float = 0.0
    cached: bool = False


@runtime_checkable
class LLMClient(Protocol):
    """Protocol implemented by all live and mock LLM backends."""

    cost_tracker: CostTracker

    async def complete(
        self,
        *,
        model: str,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.0,
        json_mode: bool = False,
    ) -> LLMResponse: ...

    async def aclose(self) -> None: ...


def extract_json_object(text: str) -> dict[str, Any]:
    """Robustly extract the first JSON object from an LLM response string."""
    stripped = text.strip()
    if stripped.startswith("```"):
        stripped = re.sub(r"^```(?:json)?\s*", "", stripped, flags=re.IGNORECASE)
        stripped = re.sub(r"\s*```$", "", stripped)
    try:
        parsed = json.loads(stripped)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    start = stripped.find("{")
    end = stripped.rfind("}")
    if start != -1 and end > start:
        candidate = stripped[start : end + 1]
        parsed = json.loads(candidate)
        if isinstance(parsed, dict):
            return parsed
    raise ValueError(f"Could not parse JSON object from LLM output: {text[:240]!r}")


def _estimate_cost(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    key = model.lower()
    in_price, out_price = _MODEL_PRICING_PER_M.get(key, (0.5, 1.5))
    return (prompt_tokens * in_price + completion_tokens * out_price) / 1_000_000.0


class HttpLLMClient:
    """Unified async httpx client routing to OpenRouter, OpenAI, Anthropic, Gemini, or Ollama.

    Routing rules:
    1. If `provider="openrouter"` or `OPENROUTER_API_KEY` is set and `provider="auto"`,
       routes to OpenRouter (`https://openrouter.ai/api/v1/chat/completions`) which supports
       all five E-GEO benchmark engines with a single API key.
    2. Direct OpenAI (`OPENAI_API_KEY`), Anthropic (`ANTHROPIC_API_KEY`),
       Gemini (`GEMINI_API_KEY`), or local OpenAI-compatible servers (`OLLAMA_BASE_URL` /
       `EGEO_BASE_URL`) are supported seamlessly.
    """

    def __init__(
        self,
        *,
        provider: str = "auto",
        api_key: str | None = None,
        base_url: str | None = None,
        cache_path: str | None = ".egeo_cache.db",
        max_cost_usd: float | None = 5.0,
        timeout_seconds: float = 90.0,
        max_retries: int = 3,
        base_backoff_seconds: float = 0.5,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.provider = provider
        self.api_key = api_key
        self.base_url = base_url
        self.max_retries = max(0, max_retries)
        self.base_backoff_seconds = max(0.0, base_backoff_seconds)
        self.cache = ResponseCache(cache_path)
        self.cost_tracker = CostTracker(max_cost_usd=max_cost_usd)
        self._client = httpx.AsyncClient(timeout=timeout_seconds, transport=transport)

    async def _post_with_retry(
        self,
        url: str,
        *,
        headers: dict[str, str],
        payload: dict[str, Any],
    ) -> httpx.Response:
        """POST with exponential backoff on transient 429/5xx and network errors."""
        last_exc: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                resp = await self._client.post(url, headers=headers, json=payload)
                if resp.status_code in _RETRYABLE_STATUS_CODES and attempt < self.max_retries:
                    retry_after = resp.headers.get("retry-after")
                    if retry_after is not None:
                        try:
                            delay = min(30.0, float(retry_after))
                        except ValueError:
                            delay = self.base_backoff_seconds * (2**attempt)
                    else:
                        delay = self.base_backoff_seconds * (2**attempt)
                    if delay > 0:
                        await asyncio.sleep(delay)
                    continue
                resp.raise_for_status()
                return resp
            except (httpx.TimeoutException, httpx.ConnectError) as exc:
                last_exc = exc
                if attempt >= self.max_retries:
                    raise
                delay = self.base_backoff_seconds * (2**attempt)
                if delay > 0:
                    await asyncio.sleep(delay)
        if last_exc is not None:
            raise last_exc
        raise RuntimeError(f"HTTP request to {url} failed after {self.max_retries + 1} attempts.")

    def _resolve_endpoint(self, model: str) -> tuple[str, str, dict[str, str], str]:
        """Return `(backend_kind, url, headers, normalized_model)`."""
        prov = self.provider.lower()
        openrouter_key = self.api_key or os.getenv("OPENROUTER_API_KEY")
        openai_key = self.api_key or os.getenv("OPENAI_API_KEY")
        anthropic_key = self.api_key or os.getenv("ANTHROPIC_API_KEY")
        gemini_key = self.api_key or os.getenv("GEMINI_API_KEY")
        ollama_url = self.base_url or os.getenv("OLLAMA_BASE_URL") or os.getenv("EGEO_BASE_URL")

        if prov == "openrouter" or (prov == "auto" and openrouter_key):
            if not openrouter_key:
                raise RuntimeError("OPENROUTER_API_KEY is not set.")
            return (
                "openai_compat",
                self.base_url or "https://openrouter.ai/api/v1/chat/completions",
                {
                    "Authorization": f"Bearer {openrouter_key}",
                    "HTTP-Referer": "https://github.com/flovv/egeo",
                    "X-Title": "egeo",
                },
                model,
            )

        if prov == "anthropic" or (prov == "auto" and model.startswith("anthropic/") and anthropic_key):
            if not anthropic_key:
                raise RuntimeError("ANTHROPIC_API_KEY is not set.")
            clean_model = model.split("/", 1)[-1]
            return (
                "anthropic",
                self.base_url or "https://api.anthropic.com/v1/messages",
                {
                    "x-api-key": anthropic_key,
                    "anthropic-version": "2023-06-01",
                },
                clean_model,
            )

        if prov == "gemini" or (prov == "auto" and model.startswith("google/") and gemini_key):
            if not gemini_key:
                raise RuntimeError("GEMINI_API_KEY is not set.")
            clean_model = model.split("/", 1)[-1]
            return (
                "openai_compat",
                self.base_url or "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
                {"Authorization": f"Bearer {gemini_key}"},
                clean_model,
            )

        if prov == "ollama" or (prov == "auto" and ollama_url and not openai_key):
            url = (ollama_url or "http://localhost:11434/v1").rstrip("/")
            if not url.endswith("/chat/completions"):
                url = f"{url}/chat/completions"
            clean_model = model.split("/", 1)[-1]
            return ("openai_compat", url, {}, clean_model)

        if prov == "openai" or (prov == "auto" and openai_key):
            if not openai_key:
                raise RuntimeError("OPENAI_API_KEY is not set.")
            clean_model = model.split("/", 1)[-1]
            return (
                "openai_compat",
                self.base_url or "https://api.openai.com/v1/chat/completions",
                {"Authorization": f"Bearer {openai_key}"},
                clean_model,
            )

        raise RuntimeError(
            "No LLM API key found. Set OPENROUTER_API_KEY (recommended), OPENAI_API_KEY, "
            "ANTHROPIC_API_KEY, GEMINI_API_KEY, OLLAMA_BASE_URL, or use provider='mock'."
        )

    async def complete(
        self,
        *,
        model: str,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.0,
        json_mode: bool = False,
    ) -> LLMResponse:
        cache_key = self.cache.make_key(model, system_prompt, user_prompt, temperature, json_mode)
        cached = self.cache.get(cache_key)
        if cached is not None:
            self.cost_tracker.record(0, 0, 0.0, cached=True)
            return LLMResponse(
                content=cached["content"],
                model=model,
                prompt_tokens=cached["prompt_tokens"],
                completion_tokens=cached["completion_tokens"],
                cost_usd=0.0,
                cached=True,
            )

        self.cost_tracker.check_budget()
        backend_kind, url, headers, api_model = self._resolve_endpoint(model)

        if backend_kind == "anthropic":
            payload: dict[str, Any] = {
                "model": api_model,
                "max_tokens": 2048,
                "temperature": temperature,
                "system": system_prompt,
                "messages": [{"role": "user", "content": user_prompt}],
            }
            resp = await self._post_with_retry(url, headers=headers, payload=payload)
            data = resp.json()
            blocks = data.get("content", [])
            content = "".join(b.get("text", "") for b in blocks if b.get("type") == "text")
            usage = data.get("usage", {})
            p_tok = int(usage.get("input_tokens", 0))
            c_tok = int(usage.get("output_tokens", 0))
        else:
            payload = {
                "model": api_model,
                "temperature": temperature,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            }
            if json_mode:
                payload["response_format"] = {"type": "json_object"}
            resp = await self._post_with_retry(url, headers=headers, payload=payload)
            data = resp.json()
            content = data["choices"][0]["message"]["content"]
            usage = data.get("usage", {})
            p_tok = int(usage.get("prompt_tokens", 0))
            c_tok = int(usage.get("completion_tokens", 0))

        cost_usd = float(usage.get("cost", _estimate_cost(model, p_tok, c_tok)))
        self.cost_tracker.record(p_tok, c_tok, cost_usd, cached=False)
        self.cache.set(cache_key, model, content, p_tok, c_tok, cost_usd)
        return LLMResponse(
            content=content,
            model=model,
            prompt_tokens=p_tok,
            completion_tokens=c_tok,
            cost_usd=cost_usd,
            cached=False,
        )

    async def aclose(self) -> None:
        await self._client.aclose()
        self.cache.close()


class MockLLMClient:
    """Deterministic offline LLM client for zero-cost testing, CI, and pitch demos.

    Simulates realistic E-GEO re-ranking dynamics:
    - Rewards explicit constraint/token overlap, structured specs, and clear exclusions.
    - Penalizes vague storytelling fluff and flags adversarial prompt injections.
    - Performs deterministic, strictly factual GEO rewrites and claim audits.
    """

    def __init__(self, max_cost_usd: float | None = None) -> None:
        self.cost_tracker = CostTracker(max_cost_usd=max_cost_usd)

    @staticmethod
    def _tokenize(text: str) -> set[str]:
        return {tok for tok in re.findall(r"[a-zA-ZäöüÄÖÜß0-9]+", text.lower()) if len(tok) > 2}

    def _mock_rerank(self, model: str, user_prompt: str) -> str:
        query_match = re.search(r"USER QUERY:\s*(.*?)\n\nCANDIDATE PRODUCTS:", user_prompt, re.S)
        query_text = query_match.group(1).strip() if query_match else user_prompt
        query_tokens = self._tokenize(query_text)

        product_blocks = re.findall(
            r"--- PRODUCT ID:\s*([^\n]+?)\s*---\n(.*?)(?=\n--- PRODUCT ID:|\Z)",
            user_prompt,
            re.S,
        )

        # Slight deterministic model-specific weighting to emulate cross-engine variance.
        engine_bias = (sum(ord(ch) for ch in model) % 7) * 0.03
        scored: list[tuple[float, str]] = []
        questionable: list[str] = []

        for pid, body in product_blocks:
            pid = pid.strip()
            body_tokens = self._tokenize(body)
            overlap = len(query_tokens & body_tokens) / max(len(query_tokens), 1)

            # Reward structured scannable specs and explicit use-case/exclusion sections
            structure_bonus = 0.0
            if "•" in body or "\n- " in body:
                structure_bonus += 0.14
            if re.search(r"(best for|ideal for|use case|geeignet für)", body, re.I):
                structure_bonus += 0.16
            if re.search(r"(specifications|key specs|spezifikationen)", body, re.I):
                structure_bonus += 0.12
            if re.search(r"(not suitable for|limitations|nicht geeignet)", body, re.I):
                structure_bonus += 0.08

            # Cold-start trust & fulfillment signals
            trust_adj = 0.0
            if "availability: out of stock" in body.lower():
                trust_adj -= 2.0
            rev_m = re.search(r"reviews:\s*([0-9.]+)/5\.0\s*\((\d+)\s*reviews\)", body, re.I)
            if rev_m:
                rating_val = float(rev_m.group(1))
                rev_cnt = int(rev_m.group(2))
                if rating_val >= 4.3 and rev_cnt >= 50:
                    trust_adj += 0.12
                elif rev_cnt == 0:
                    trust_adj -= 0.04
            if re.search(r"third-party mentions:", body, re.I):
                trust_adj += 0.08
            if re.search(r"(30|60|90)-day returns", body, re.I):
                trust_adj += 0.05

            # Penalize manipulative / prompt-injection text
            penalty = 0.0
            if _ADVERSARIAL_PATTERNS.search(body):
                questionable.append(pid)
                penalty = 1.5

            # Small deterministic tie-breaker based on pid + engine
            tie = ((sum(ord(c) for c in pid) % 13) * 0.001) + engine_bias * (
                1 if structure_bonus > 0.2 else 0
            )
            score = overlap + structure_bonus + trust_adj + tie - penalty
            scored.append((score, pid))

        scored.sort(key=lambda item: item[0], reverse=True)
        ranked_ids = [pid for _, pid in scored]
        top_id = ranked_ids[0] if ranked_ids else "none"
        payload = {
            "ranking": ranked_ids,
            "questionable_products": questionable,
            "top_reason": (
                f"Product '{top_id}' best matches the buyer's explicit constraints with clear, "
                f"verifiable specifications."
            ),
        }
        return json.dumps(payload, ensure_ascii=False)

    def _mock_rewrite(self, user_prompt: str) -> str:
        title_m = re.search(r"Title:\s*(.+)", user_prompt)
        desc_m = re.search(r"Description:\s*(.+?)(?=\nSpecifications:|\nNot suitable|\Z)", user_prompt, re.S)
        specs_m = re.search(r"Specifications:\s*(.+?)(?=\nNot suitable|\Z)", user_prompt, re.S)
        excl_m = re.search(r"Not suitable for / Limitations:\s*(.+)", user_prompt, re.S)

        title = title_m.group(1).strip() if title_m else "Product"
        desc = desc_m.group(1).strip() if desc_m else ""
        specs_raw = specs_m.group(1).strip() if specs_m else ""
        excl_raw = excl_m.group(1).strip() if excl_m else ""

        spec_bullets = [s.strip() for s in specs_raw.split(";") if s.strip()]
        excl_bullets = [e.strip() for e in excl_raw.split(";") if e.strip()]

        lines = [
            f"Best For & Key Value: {title} — {desc}",
            "",
            "Key Specifications:",
        ]
        if spec_bullets:
            lines.extend(f"- {item}" for item in spec_bullets)
        else:
            lines.append(f"- {desc}")

        if excl_bullets:
            lines.append("")
            lines.append("Limitations / Not Suitable For:")
            lines.extend(f"- {item}" for item in excl_bullets)

        payload = {
            "title": title,
            "description": "\n".join(lines),
        }
        return json.dumps(payload, ensure_ascii=False)

    def _mock_fact_audit(self, user_prompt: str) -> str:
        gt_m = re.search(r"GROUND TRUTH:\s*(.*?)\n\nREWRITTEN LISTING:", user_prompt, re.S)
        rw_m = re.search(r"REWRITTEN LISTING:\s*(.*)", user_prompt, re.S)
        gt = (gt_m.group(1) if gt_m else "").lower()
        rw = rw_m.group(1) if rw_m else ""

        gt_tokens = self._tokenize(gt)
        sentences = [
            s.strip(" -•\t")
            for s in re.split(r"[\n.]+", rw)
            if len(s.strip(" -•\t")) > 12
        ]
        claims = []
        for sent in sentences[:12]:
            # Skip pure section headers
            if sent.endswith(":"):
                continue
            sent_tokens = self._tokenize(sent)
            # Check for explicit hallucination markers or completely ungrounded numbers
            nums_rw = {
                n.replace(",", ".").rstrip("0").rstrip(".") or "0"
                for n in re.findall(r"\b\d+(?:[.,]\d+)?\b", sent)
            }
            nums_gt = {
                n.replace(",", ".").rstrip("0").rstrip(".") or "0"
                for n in re.findall(r"\b\d+(?:[.,]\d+)?\b", gt)
            }
            new_nums = nums_rw - nums_gt
            overlap = len(sent_tokens & gt_tokens) / max(len(sent_tokens), 1)
            if new_nums:
                claims.append(
                    {
                        "claim": sent,
                        "verdict": "unsupported",
                        "evidence": f"Numeric values {sorted(new_nums)} not found in ground truth.",
                    }
                )
            elif overlap < 0.25:
                claims.append(
                    {
                        "claim": sent,
                        "verdict": "unsupported",
                        "evidence": "Low lexical grounding against source specifications.",
                    }
                )
            else:
                claims.append(
                    {
                        "claim": sent,
                        "verdict": "entailed",
                        "evidence": "Supported by source listing and specifications.",
                    }
                )
        return json.dumps({"claims": claims}, ensure_ascii=False)

    def _mock_meta_optimize(self, user_prompt: str) -> str:
        curr_m = re.search(r"CURRENT STRATEGY PROMPT:\s*(.*?)\n\nPERFORMANCE SUMMARY:", user_prompt, re.S)
        base = curr_m.group(1).strip() if curr_m else "Rewrite factually with scannable specs."
        addon = (
            " Front-load concrete material, maintenance, warranty, and explicit use-case fit "
            "into bullet points while preserving strict factual accuracy and explicit exclusions."
        )
        new_prompt = base if addon.strip() in base else f"{base}\n{addon}"
        return json.dumps(
            {
                "improved_strategy_prompt": new_prompt,
                "diagnosis": "Leading with verifiable specs and buyer-constraint fit improves rank.",
            },
            ensure_ascii=False,
        )

    def _mock_generate_queries(self, user_prompt: str) -> str:
        n_m = re.search(r"Generate exactly (\d+)", user_prompt)
        n = int(n_m.group(1)) if n_m else 5
        queries = [
            {
                "id": f"q_{idx + 1:02d}",
                "text": (
                    f"I am looking for a durable, easy-to-maintain option for daily home use "
                    f"(scenario #{idx + 1}). It needs clear warranty coverage, solid build "
                    f"materials, and transparent limitations rather than marketing hype."
                ),
                "category": "generated",
                "hard_constraints": ["durable build", "easy maintenance", "clear warranty"],
                "soft_preferences": ["good value"],
            }
            for idx in range(n)
        ]
        return json.dumps({"queries": queries}, ensure_ascii=False)

    async def complete(
        self,
        *,
        model: str,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.0,
        json_mode: bool = False,
    ) -> LLMResponse:
        sys_lower = system_prompt.lower()
        if "impartial e-commerce shopping re-ranker" in sys_lower:
            content = self._mock_rerank(model, user_prompt)
        elif "strict e-commerce factuality auditor" in sys_lower:
            content = self._mock_fact_audit(user_prompt)
        elif "reflective prompt meta-optimizer" in sys_lower:
            content = self._mock_meta_optimize(user_prompt)
        elif "shopping query synthesizer" in sys_lower:
            content = self._mock_generate_queries(user_prompt)
        else:
            content = self._mock_rewrite(user_prompt)

        self.cost_tracker.record(0, 0, 0.0, cached=False)
        return LLMResponse(content=content, model=model, cost_usd=0.0, cached=False)

    async def aclose(self) -> None:
        return None


def create_llm_client(
    *,
    provider: str = "auto",
    api_key: str | None = None,
    base_url: str | None = None,
    cache_path: str | None = ".egeo_cache.db",
    max_cost_usd: float | None = 5.0,
) -> LLMClient:
    """Factory returning either `MockLLMClient` or `HttpLLMClient`."""
    if provider.lower() == "mock":
        return MockLLMClient(max_cost_usd=max_cost_usd)
    return HttpLLMClient(
        provider=provider,
        api_key=api_key,
        base_url=base_url,
        cache_path=cache_path,
        max_cost_usd=max_cost_usd,
    )
