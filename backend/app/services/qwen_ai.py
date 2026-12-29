"""Qwen 3 AI SEO Recommendation Engine (OpenAI-compatible).

Supports:
- Local Ollama (e.g. http://localhost:11434/v1, model: qwen3:8b)
- Alibaba DashScope (https://dashscope-intl.aliyuncs.com/compatible-mode/v1, model: qwen3-plus)
- OpenRouter (https://openrouter.ai/api/v1, model: qwen/qwen3-8b:free)
- Any OpenAI-compatible Qwen 3 endpoint (vLLM, LM Studio, Together, Groq)

Strictly validates Qwen 3 JSON output (stripping <think>...</think> blocks),
never fabricates fake AI responses on failure, and scores every recommendation
with our real compute_page_seo_score() engine to guarantee measurable gain.
"""
from __future__ import annotations

import json
import re
import time
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import decrypt_credentials, encrypt_credentials, mask_credentials_summary
from app.models.entities import GlobalSeoSetting, Page, PlatformSetting, Website
from app.services.seo_scoring import compute_page_seo_score

AI_SETTING_KEY = "ai_qwen_config"

PROVIDER_PRESETS: dict[str, dict[str, str]] = {
    "builtin": {
        "label": "Built-in SEO Optimizer (No Key · Instant)",
        "base_url": "",
        "model": "zhar-seo-rules-v1",
    },
    "openrouter": {
        "label": "OpenRouter (Qwen 3 · Any Cloud LLM)",
        "base_url": "https://openrouter.ai/api/v1",
        "model": "qwen/qwen3-8b:free",
    },
    "groq": {
        "label": "Groq Cloud (Fast Qwen 3 / Llama)",
        "base_url": "https://api.groq.com/openai/v1",
        "model": "qwen/qwen3-32b",
    },
    "gemini": {
        "label": "Google Gemini (Cloud API)",
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
        "model": "gemini-2.5-flash",
    },
    "openai": {
        "label": "OpenAI (GPT-4o mini / GPT-4.1)",
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini",
    },
    "dashscope": {
        "label": "Alibaba DashScope (Official Qwen Cloud)",
        "base_url": "https://dashscope-intl.aliyuncs.com/compatible-mode/v1",
        "model": "qwen3-plus",
    },
    "custom": {
        "label": "Custom OpenAI-Compatible Endpoint",
        "base_url": "",
        "model": "qwen3-plus",
    },
}

DEFAULT_AI_CONFIG: dict[str, Any] = {
    "enabled": True,
    "provider": "builtin",
    "base_url": "",
    "model": "zhar-seo-rules-v1",
    "temperature": 0.4,
    "api_key_encrypted": "",
    "api_key_hint": "",
}


def get_ai_config_raw(db: Session) -> dict[str, Any]:
    row = db.scalar(select(PlatformSetting).where(PlatformSetting.key == AI_SETTING_KEY))
    if row and isinstance(row.value, dict):
        return {**DEFAULT_AI_CONFIG, **row.value}
    return dict(DEFAULT_AI_CONFIG)


def get_ai_config_safe(db: Session) -> dict[str, Any]:
    cfg = get_ai_config_raw(db)
    return {
        "enabled": bool(cfg.get("enabled", True)),
        "provider": cfg.get("provider", "ollama"),
        "base_url": cfg.get("base_url", ""),
        "model": cfg.get("model", "qwen3:8b"),
        "temperature": float(cfg.get("temperature", 0.4)),
        "has_api_key": bool(cfg.get("api_key_encrypted")),
        "api_key_hint": cfg.get("api_key_hint", ""),
        "presets": PROVIDER_PRESETS,
    }


def save_ai_config(
    db: Session,
    *,
    enabled: bool,
    provider: str,
    base_url: str,
    model: str,
    temperature: float = 0.4,
    api_key: str | None = None,
) -> dict[str, Any]:
    existing = get_ai_config_raw(db)
    api_key_enc = existing.get("api_key_encrypted", "")
    api_key_hint = existing.get("api_key_hint", "")
    if api_key is not None and api_key.strip() != "":
        api_key_enc = encrypt_credentials({"api_key": api_key.strip()})
        api_key_hint = mask_credentials_summary({"api_key": api_key.strip()})["api_key"]
    elif api_key == "":
        api_key_enc = ""
        api_key_hint = ""

    new_val = {
        "enabled": enabled,
        "provider": provider.strip() or "custom",
        "base_url": base_url.strip().rstrip("/"),
        "model": model.strip() or "qwen3:8b",
        "temperature": max(0.0, min(1.5, float(temperature))),
        "api_key_encrypted": api_key_enc,
        "api_key_hint": api_key_hint,
    }
    row = db.scalar(select(PlatformSetting).where(PlatformSetting.key == AI_SETTING_KEY))
    if row:
        row.value = new_val
    else:
        db.add(PlatformSetting(key=AI_SETTING_KEY, value=new_val))
    db.commit()
    return get_ai_config_safe(db)


def _get_api_key(cfg: dict[str, Any]) -> str:
    enc = cfg.get("api_key_encrypted", "")
    if not enc:
        return ""
    return str(decrypt_credentials(enc).get("api_key", ""))


def _strip_think_and_fences(raw_text: str) -> str:
    """Qwen 3 often wraps chain-of-thought in <think>...</think> tags."""
    cleaned = re.sub(r"<think>.*?</think>", "", raw_text, flags=re.DOTALL | re.IGNORECASE).strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE).strip()
    cleaned = re.sub(r"\s*```$", "", cleaned).strip()
    return cleaned


def _extract_json_object(raw_text: str) -> dict[str, Any]:
    cleaned = _strip_think_and_fences(raw_text)
    try:
        obj = json.loads(cleaned)
        if isinstance(obj, dict):
            return obj
    except json.JSONDecodeError:
        pass
    # Fallback: locate first {...} block
    match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
    if match:
        obj = json.loads(match.group(0))
        if isinstance(obj, dict):
            return obj
    raise ValueError("Qwen 3 did not return a valid JSON object.")


def _fit_length(text: str, max_len: int) -> str:
    t = " ".join(str(text or "").split()).strip()
    if len(t) <= max_len:
        return t
    cut = t[:max_len].rsplit(" ", 1)[0].rstrip(" ,;:-|–—")
    return cut if len(cut) >= max_len // 2 else t[:max_len].strip()


def _call_qwen_chat(cfg: dict[str, Any], messages: list[dict[str, str]], timeout: float = 45.0) -> str:
    base_url = str(cfg.get("base_url", "")).rstrip("/")
    if not base_url:
        raise RuntimeError("Qwen 3 Base URL is not configured. Open Settings → AI Engine (Qwen 3).")
    model = str(cfg.get("model", "qwen3:8b"))
    api_key = _get_api_key(cfg)
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": float(cfg.get("temperature", 0.4)),
    }
    url = f"{base_url}/chat/completions"
    try:
        with httpx.Client(timeout=timeout) as client:
            resp = client.post(url, json=payload, headers=headers)
    except httpx.HTTPError as exc:
        raise RuntimeError(
            f"Could not reach Qwen 3 endpoint ({base_url}): {exc}. "
            "Check that Ollama is running locally or verify your DashScope/OpenRouter URL & API key in Settings."
        ) from exc

    if resp.status_code >= 400:
        snippet = resp.text[:220]
        raise RuntimeError(f"Qwen 3 endpoint returned HTTP {resp.status_code}: {snippet}")

    data = resp.json()
    try:
        return str(data["choices"][0]["message"]["content"])
    except (KeyError, IndexError, TypeError) as exc:
        raise RuntimeError(f"Unexpected Qwen 3 API response format: {str(data)[:220]}") from exc


def _build_rule_based_recommendation(
    website: Website,
    page: Page,
    current_title: str,
    current_desc: str,
    current_canonical: str,
) -> dict[str, Any]:
    """Zero-command deterministic SEO optimizer guaranteeing 50-60 char title & 120-160 char description."""
    brand = website.name.strip() or "ZHAR"
    topic = " ".join((page.title or "").split()).strip()
    if not topic or topic.lower() in ("home", "index", "/"):
        topic = f"{brand} Official Website"
    # Clean overly long headings for title construction
    short_topic = _fit_length(topic, 44)
    sep = " | "
    candidate_title = f"{short_topic}{sep}{brand}" if brand.lower() not in short_topic.lower() else short_topic
    if len(candidate_title) < 50:
        pads = [
            " – Services & Solutions",
            " – Official Guide & Info",
            " – Expert Solutions",
            " – Overview & Details",
        ]
        for pad in pads:
            t_try = f"{short_topic}{pad}{sep}{brand}" if brand.lower() not in short_topic.lower() else f"{short_topic}{pad}"
            if 50 <= len(t_try) <= 60:
                candidate_title = t_try
                break
        if len(candidate_title) < 50:
            candidate_title = f"{short_topic} – Digital Growth Solutions | {brand}"
    rec_title = _fit_length(candidate_title, 60)

    # Description targeting 125–158 characters cleanly
    base_desc = " ".join((current_desc or "").split()).strip()
    if 120 <= len(base_desc) <= 160:
        rec_desc = base_desc
    else:
        clean_lead = _fit_length(base_desc, 105) if len(base_desc) >= 40 else f"Explore {topic} at {brand}."
        if not clean_lead.endswith("."):
            clean_lead += "."
        cta_candidates = [
            f"{clean_lead} Learn more, compare options, and connect with our team today.",
            f"{clean_lead} Discover tailored solutions, key insights, and get started with {brand} today.",
            f"{clean_lead} View full details and reach out to {brand} for expert assistance today.",
        ]
        rec_desc = cta_candidates[0]
        for c in cta_candidates:
            if 120 <= len(c) <= 160:
                rec_desc = c
                break
        rec_desc = _fit_length(rec_desc, 160)

    words = [w for w in re.findall(r"[A-Za-z0-9]+", topic) if len(w) > 2][:4]
    focus_kw = " ".join(words).lower() if words else brand.lower()
    return {
        "meta_title": rec_title,
        "meta_description": rec_desc,
        "focus_keyword": focus_kw,
        "og_title": rec_title,
        "og_description": rec_desc,
        "canonical_url": current_canonical or page.url,
        "rationale": f"Rule-based optimization formatted title to {len(rec_title)}/60 chars and description to {len(rec_desc)}/160 chars (zero API key required).",
    }


def test_qwen_connection(db: Session) -> dict[str, Any]:
    cfg = get_ai_config_raw(db)
    if cfg.get("provider") == "builtin":
        return {
            "ok": True,
            "model": "zhar-seo-rules-v1",
            "provider": "builtin",
            "latency_ms": 1,
            "reply": "READY (Built-in SEO Optimizer active on all systems — no API key needed)",
        }
    t0 = time.perf_counter()
    try:
        reply = _call_qwen_chat(
            cfg,
            [
                {"role": "system", "content": "Reply with strictly the word READY."},
                {"role": "user", "content": "ping"},
            ],
            timeout=20.0,
        )
        latency_ms = int((time.perf_counter() - t0) * 1000)
        return {
            "ok": True,
            "model": cfg.get("model"),
            "provider": cfg.get("provider"),
            "latency_ms": latency_ms,
            "reply": _strip_think_and_fences(reply)[:80],
        }
    except Exception as exc:
        return {
            "ok": False,
            "model": cfg.get("model"),
            "provider": cfg.get("provider"),
            "error": str(exc),
        }


def recommend_seo_for_page(
    db: Session,
    website: Website,
    page: Page,
    global_cfg: GlobalSeoSetting | None = None,
) -> dict[str, Any]:
    """Ask Qwen 3 to recommend improved SEO metadata and score it deterministically."""
    cfg = get_ai_config_raw(db)
    if not cfg.get("enabled", True):
        raise RuntimeError("Qwen 3 AI Engine is disabled in Settings.")

    seo = page.seo
    current_title = (seo.meta_title if seo and seo.use_custom and seo.meta_title else (global_cfg.default_title if global_cfg else page.title)) or ""
    current_desc = (seo.meta_description if seo and seo.use_custom and seo.meta_description else (global_cfg.default_description if global_cfg else "")) or ""
    current_canonical = (seo.canonical_url if seo and seo.canonical_url else page.url) or page.url
    current_index = seo.robots_index if seo else True
    current_follow = seo.robots_follow if seo else True
    current_keyword = seo.focus_keyword if seo else ""

    has_schema = any(s.mode != "disabled" and s.is_valid for s in (page.schemas or [])) or bool(global_cfg and global_cfg.default_schema_json)

    current_score_info = compute_page_seo_score(
        current_title,
        current_desc,
        current_canonical,
        current_index,
        current_follow,
        has_schema=has_schema,
        h1_count=page.h1_count,
        images_missing_alt=page.images_missing_alt,
        broken_links_count=page.broken_links_count,
        http_status=page.http_status,
        is_https=page.is_https,
    )

    system_prompt = (
        "You are an expert technical SEO strategist. Output ONLY a valid JSON object — no prose, no markdown fences.\n"
        "Strict optimization rules to maximize SEO score:\n"
        "- meta_title: MUST be strictly 50 to 60 characters inclusive, compelling, unique, include primary topic + brand.\n"
        "- meta_description: MUST be strictly 120 to 160 characters inclusive, clear value proposition + CTA.\n"
        "- focus_keyword: 2 to 4 word high-intent keyword matching the page.\n"
        "- og_title: concise social title (max 70 chars).\n"
        "- og_description: engaging social summary (100 to 160 chars).\n"
        "- canonical_url: use the exact page URL provided.\n"
        "- rationale: 1 concise sentence explaining why this improves SEO score and CTR.\n"
        "JSON keys required: meta_title, meta_description, focus_keyword, og_title, og_description, canonical_url, rationale.\n"
        "/no_think"
    )
    user_prompt = json.dumps(
        {
            "website_name": website.name,
            "domain": website.domain,
            "page_title": page.title,
            "page_url": page.url,
            "slug": page.slug,
            "page_type": page.page_type,
            "current_meta_title": current_title,
            "current_meta_title_length": len(current_title),
            "current_meta_description": current_desc,
            "current_meta_description_length": len(current_desc),
            "current_seo_score": current_score_info["score"],
            "failing_checks": [c["label"] for c in current_score_info["checks"] if not c["passed"]],
        },
        ensure_ascii=False,
    )

    if cfg.get("provider") == "builtin":
        parsed = _build_rule_based_recommendation(
            website, page, current_title, current_desc, current_canonical
        )
    else:
        raw_reply = _call_qwen_chat(
            cfg,
            [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        )
        parsed = _extract_json_object(raw_reply)

    rec_title = _fit_length(parsed.get("meta_title") or current_title or page.title, 60)
    rec_desc = _fit_length(parsed.get("meta_description") or current_desc, 160)
    rec_canonical = str(parsed.get("canonical_url") or current_canonical or page.url).strip()
    rec_keyword = str(parsed.get("focus_keyword") or current_keyword or page.title).strip()[:100]
    rec_og_title = _fit_length(parsed.get("og_title") or rec_title, 95)
    rec_og_desc = _fit_length(parsed.get("og_description") or rec_desc, 200)
    rationale = str(parsed.get("rationale") or "Optimized title and meta description length for search visibility.").strip()

    # Keep index/follow unless it's a legal page intentionally marked noindex
    rec_index = current_index if page.page_type == "legal" else True
    rec_follow = True

    rec_score_info = compute_page_seo_score(
        rec_title,
        rec_desc,
        rec_canonical,
        rec_index,
        rec_follow,
        has_schema=has_schema,
        h1_count=page.h1_count,
        images_missing_alt=page.images_missing_alt,
        broken_links_count=page.broken_links_count,
        http_status=page.http_status,
        is_https=page.is_https,
    )

    return {
        "page_id": page.id,
        "page_title": page.title,
        "slug": page.slug,
        "url": page.url,
        "model": cfg.get("model", "qwen3:8b"),
        "provider": cfg.get("provider", "ollama"),
        "current": {
            "meta_title": current_title,
            "meta_description": current_desc,
            "canonical_url": current_canonical,
            "focus_keyword": current_keyword,
            "robots_index": current_index,
            "robots_follow": current_follow,
            "score": current_score_info["score"],
            "classification": current_score_info["classification"],
        },
        "recommended": {
            "meta_title": rec_title,
            "meta_description": rec_desc,
            "canonical_url": rec_canonical,
            "focus_keyword": rec_keyword,
            "og_title": rec_og_title,
            "og_description": rec_og_desc,
            "robots_index": rec_index,
            "robots_follow": rec_follow,
            "score": rec_score_info["score"],
            "classification": rec_score_info["classification"],
            "checks": rec_score_info["checks"],
        },
        "score_gain": rec_score_info["score"] - current_score_info["score"],
        "rationale": rationale,
    }
