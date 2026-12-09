"""Anti-Repetition & CEO Directives Guard for @DoggoLogic (v3)."""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

# Hard 30-day cooldown on burned jokes & repeated titles seen in YT Studio audit
HARD_COOLDOWN_TERMS: tuple[str, ...] = (
    "money or friends",
    "money vs friends",
    "money or pizza",
    "steal fries",
    "no fries",
    "ate yours",
    "forgive you",
    "forgiveness turns savage",
    "borrowed your hoodie",
    "charger with tape",
    "3-second countdown",
    "are you mad",
    "ai therapist",
    "growth opportunity",
)

STOPWORDS: set[str] = {
    "when", "your", "that", "this", "with", "from", "into", "over", "under",
    "about", "after", "before", "could", "would", "should", "there", "their",
    "they", "them", "then", "than", "just", "only", "even", "more", "most",
    "very", "here", "where", "which", "while", "shorts", "short", "funny",
    "comedy", "bestie", "friend", "friends", "said", "then", "choose", "fast",
    "turns", "gets", "ruins", "everything", "only", "reply", "traps",
}

SNAKE_CASE_RE = re.compile(r"\b[a-z0-9]+(?:_[a-z0-9]+)+\b")


def load_ceo_directives(repo_root: Path) -> dict[str, Any]:
    """Read optional config/ceo_directives.json pushed by youtube-empire-ceo."""
    path = repo_root / "config" / "ceo_directives.json"
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def sanitize_title(raw_title: str, fallback: str = "Bestie Logic Makes Zero Sense 😂 #Shorts") -> str:
    """Strip snake_case pillar/slug leaks, normalize spacing, and enforce #Shorts."""
    txt = str(raw_title or "").strip()
    txt = SNAKE_CASE_RE.sub("", txt)
    txt = re.sub(r"\s{2,}", " ", txt).strip(" -|:,")
    if len(txt) < 6:
        txt = fallback
    if "#shorts" not in txt.lower():
        txt = f"{txt[:62].rstrip()} #Shorts"
    if len(txt) > 78:
        base = re.sub(r"#shorts\b", "", txt, flags=re.IGNORECASE).strip()
        txt = f"{base[:68].rstrip()} #Shorts"
    return txt


def extract_comedy_entities(text: str) -> set[str]:
    tokens = re.findall(r"[a-z0-9]{3,}", str(text or "").lower())
    return {t for t in tokens if t not in STOPWORDS}


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    union = a | b
    return len(a & b) / len(union) if union else 0.0


def _recent_history_items(history: list[dict[str, Any]], lookback_days: int = 30) -> list[dict[str, Any]]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=lookback_days)
    recent: list[dict[str, Any]] = []
    for item in history[-60:]:
        if not isinstance(item, dict):
            continue
        pub = str(item.get("uploaded_at") or item.get("published_at") or "").strip()
        if pub:
            try:
                dt = datetime.fromisoformat(pub.replace("Z", "+00:00"))
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                if dt < cutoff:
                    continue
            except Exception:
                pass
        recent.append(item)
    return recent


def validate_comedy_candidate(
    candidate: dict[str, Any],
    history: list[dict[str, Any]],
    used_topics: list[str],
    directives: dict[str, Any] | None = None,
    lookback_days: int = 30,
) -> tuple[bool, str]:
    """Validate candidate DoggoLogic comedy script against burned jokes, CEO bans, snake_case leaks, and 30-day history."""
    title = str(candidate.get("title") or "")
    topic = str(candidate.get("topic") or "")
    lines = candidate.get("lines") or []
    dialogue = " ".join(str(l.get("text") or "") for l in lines if isinstance(l, dict))
    combined_lower = f"{title} {topic} {dialogue}".lower()

    for term in HARD_COOLDOWN_TERMS:
        if term in combined_lower:
            return False, f"burned_joke:{term}"

    ceo = directives or {}
    for banned in ceo.get("banned_topics") or []:
        b_clean = str(banned or "").strip().lower()
        if len(b_clean) >= 3 and b_clean in combined_lower:
            return False, f"ceo_banned:{b_clean}"

    if SNAKE_CASE_RE.search(title):
        return False, "snake_case_title_leak"

    cand_entities = extract_comedy_entities(f"{title} {topic}")
    for item in _recent_history_items(history, lookback_days=lookback_days):
        past_entities = extract_comedy_entities(f"{item.get('title', '')} {item.get('topic', '')}")
        overlap = cand_entities & past_entities
        jac = _jaccard(cand_entities, past_entities)
        if len(overlap) >= 2 and jac >= 0.30:
            return False, f"history_entity_overlap:{','.join(sorted(overlap)[:4])}"
        if jac >= 0.42:
            return False, f"history_jaccard:{jac:.2f}"

    for past_topic in used_topics[-30:]:
        past_entities = extract_comedy_entities(str(past_topic).replace("-", " ").replace("_", " "))
        overlap = cand_entities & past_entities
        jac = _jaccard(cand_entities, past_entities)
        if len(overlap) >= 2 and jac >= 0.35:
            return False, f"used_topic_overlap:{past_topic}"

    return True, "ok"
