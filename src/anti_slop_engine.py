"""Anti-AI-Slop Engine for @DoggoLogic: rotating dual-voice banter pairs + optional Gemini Vision QA."""

from __future__ import annotations

import base64
import json
import os
import random
import urllib.request
from pathlib import Path
from typing import Any

from src.utils import get_logger

logger = get_logger("doggo_antislop")

# 3 snappy dual-voice comedy pairs so @DoggoLogic never sounds monotonous while keeping real dog photos intact
DOGGO_VOICE_PAIRS: list[dict[str, str]] = [
    {
        "id": "ava_brian_classic",
        "voice_a": "en-US-AvaMultilingualNeural",
        "voice_a_rate": "+10%",
        "voice_a_pitch": "+8Hz",
        "voice_b": "en-US-BrianMultilingualNeural",
        "voice_b_rate": "+8%",
        "voice_b_pitch": "+4Hz",
    },
    {
        "id": "jenny_guy_snappy",
        "voice_a": "en-US-JennyNeural",
        "voice_a_rate": "+11%",
        "voice_a_pitch": "+6Hz",
        "voice_b": "en-US-GuyNeural",
        "voice_b_rate": "+9%",
        "voice_b_pitch": "+3Hz",
    },
    {
        "id": "aria_eric_sarcastic",
        "voice_a": "en-US-AriaNeural",
        "voice_a_rate": "+10%",
        "voice_a_pitch": "+7Hz",
        "voice_b": "en-US-EricNeural",
        "voice_b_rate": "+8%",
        "voice_b_pitch": "+4Hz",
    },
]


def choose_voice_pair(history: list[dict[str, Any]] | None = None) -> dict[str, str]:
    """Rotate dual-voice comedy pair, never repeating the immediately previous pair."""
    last_id = ""
    if history:
        for item in reversed(history):
            if isinstance(item, dict) and item.get("voice_pair"):
                last_id = str(item["voice_pair"]).strip()
                break
    candidates = [v for v in DOGGO_VOICE_PAIRS if v["id"] != last_id]
    chosen = random.choice(candidates or DOGGO_VOICE_PAIRS)
    logger.info("Selected DoggoLogic voice pair: %s", chosen["id"])
    return chosen


def inspect_frames_with_gemini_vision(
    frame_paths: list[Path],
    title: str,
    max_frames: int = 2,
) -> dict[str, Any]:
    """Optional Gemini Vision QA on selected real dog portraits (gracefully skips offline/no key)."""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key or api_key.startswith("gsk_"):
        return {"status": "skipped", "reason": "no_valid_gemini_key", "slop_risk": "unknown"}

    valid_files = [p for p in frame_paths if p.exists() and p.is_file()][:max_frames]
    if not valid_files:
        return {"status": "skipped", "reason": "no_frames", "slop_risk": "unknown"}

    parts: list[dict[str, Any]] = [
        {
            "text": (
                f"You are a YouTube Shorts visual auditor for a real-dog comedy channel (@DoggoLogic). "
                f"Title: '{title}'. Check if these real dog photos look crisp, clear, and free of watermarks. "
                'Return STRICT JSON: {"slop_risk": "low|medium|high", "notes": "short 1-sentence verdict"}.'
            )
        }
    ]
    for fp in valid_files:
        b64 = base64.b64encode(fp.read_bytes()).decode("ascii")
        mime = "image/png" if fp.suffix.lower() == ".png" else "image/jpeg"
        parts.append({"inline_data": {"mime_type": mime, "data": b64}})

    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
    payload = {
        "contents": [{"parts": parts}],
        "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json"},
    }
    try:
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=25) as resp:
            raw = json.loads(resp.read().decode("utf-8"))
        text = (
            (((raw.get("candidates") or [{}])[0].get("content") or {}).get("parts") or [{}])[0].get("text") or "{}"
        )
        parsed = json.loads(text)
        result = {
            "status": "checked",
            "slop_risk": str(parsed.get("slop_risk") or "low").lower(),
            "notes": str(parsed.get("notes") or "").strip()[:180],
        }
        logger.info("Gemini Vision QA: risk=%s — %s", result["slop_risk"], result["notes"])
        return result
    except Exception as exc:
        logger.warning("Gemini Vision QA skipped gracefully: %s", exc)
        return {"status": "skipped", "reason": str(exc)[:120], "slop_risk": "unknown"}
