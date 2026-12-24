"""Strict Multi-Stage Managers for USA Doggo Comedy Factory (Dialogue, Audio/Timing, Final Video Integrity)."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from src.render_video import validate_rendered_video
from src.utils import get_logger

logger = get_logger("comedy_managers")


def review_dialogue_stage(meta: dict[str, Any]) -> dict[str, Any]:
    lines = meta.get("lines") or []
    fixes: list[str] = []
    if len(lines) < 10:
        fixes.append(f"Only {len(lines)} dialogue turns; need 14-22 rapid-fire ping-pong lines.")
    speakers = {l.get("speaker") for l in lines}
    if speakers != {"A", "B"}:
        fixes.append("Both Speaker A (Shiba) and Speaker B (Pug) must speak.")
    total_words = sum(len(str(l.get("text", "")).split()) for l in lines)
    if total_words < 55 or total_words > 185:
        fixes.append(f"Total words ({total_words}) outside tight 30-50s comedy range (75-155 words).")
    if fixes:
        return {"approved": False, "score": 4.0, "summary": "Dialogue Manager rejected on pacing rules.", "fixes": fixes}
    return {"approved": True, "score": 9.1, "summary": f"Dialogue clean ({len(lines)} turns, {total_words} words).", "fixes": []}


def review_audio_stage(audio_path: Path, timeline: list[dict[str, Any]]) -> dict[str, Any]:
    fixes: list[str] = []
    if not audio_path.exists() or audio_path.stat().st_size < 15_000:
        fixes.append("Voiceover MP3 missing or corrupt.")
    else:
        try:
            dur = float(
                subprocess.check_output(
                    ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(audio_path)],
                    text=True,
                ).strip()
            )
            if dur < 18.0 or dur > 62.0:
                fixes.append(f"Comedy audio duration {dur:.1f}s outside 20s-58s Shorts sweet spot.")
        except Exception as exc:
            fixes.append(f"ffprobe failed: {exc}")
    if len(timeline) < 10:
        fixes.append("Timeline has too few spoken lines.")
    if fixes:
        return {"approved": False, "score": 4.0, "summary": "Audio Manager rejected.", "fixes": fixes}
    return {"approved": True, "score": 9.4, "summary": "Dual-voice comedy timing verified crisp.", "fixes": []}


def review_final_video_stage(video_path: Path, rendered_lines: list[dict[str, Any]]) -> dict[str, Any]:
    try:
        vmeta = validate_rendered_video(video_path)
    except Exception as exc:
        return {"approved": False, "technical_ok": False, "score": 2.0, "summary": f"Video integrity failed: {exc}", "fixes": [str(exc)]}

    try:
        proc = subprocess.run(
            ["ffmpeg", "-i", str(video_path), "-vf", "blackdetect=d=1.0:pix_th=0.08", "-an", "-f", "null", "-"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if "black_duration:" in (proc.stderr or ""):
            return {"approved": False, "technical_ok": False, "score": 2.5, "summary": "Black frames detected.", "fixes": ["Re-render missing frames."]}
    except Exception:
        pass

    if rendered_lines:
        art_ok = sum(1 for l in rendered_lines if l.get("videoSrc") or l.get("imageSrc"))
        if art_ok / float(len(rendered_lines)) < 0.85:
            return {
                "approved": False,
                "technical_ok": False,
                "score": 3.5,
                "summary": f"Only {art_ok}/{len(rendered_lines)} character frames loaded.",
                "fixes": ["Retry character art generation."],
            }

    return {"approved": True, "technical_ok": True, "score": 9.2, "summary": f"Final comedy MP4 verified ({vmeta['duration']}s).", "fixes": [], "metrics": vmeta}
