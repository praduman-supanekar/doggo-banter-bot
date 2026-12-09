"""Generate cohesive 30-45s USA 2-Character Comedy Banter Scripts with Anti-Repetition Pillar Rotation (v3)."""

from __future__ import annotations

import os
import random
import re
from pathlib import Path
from typing import Any

from src.anti_repetition import HARD_COOLDOWN_TERMS, sanitize_title
from src.llm_router import call_llm_json
from src.utils import atomic_write_json, get_logger, safe_read_json

logger = get_logger("comedy_script")

COMEDY_PILLARS: dict[str, str] = {
    "circular_logic_trap": (
        "CIRCULAR LOGIC TRAP: Speaker A asks Speaker B an everyday either-or trap (e.g., splitting a restaurant bill, "
        "borrowing a streaming password, riding shotgun, waking up early for the gym), then traps B in absurd circular logic "
        "until B contradicts themselves. STRICTLY AVOID money vs friends or pizza jokes."
    ),
    "unhinged_life_coach": (
        "TOXIC-POSITIVE LIFE COACH: Speaker B confesses escalating everyday disasters (burning pasta, texting the wrong group chat, "
        "oversleeping a Zoom call, locking keys in the car), and Speaker A replies with absurdly cheerful corporate motivational buzzwords."
    ),
    "petty_bestie_argument": (
        "PETTY STUBBORN ARGUMENT: Speaker A and Speaker B escalate a ridiculously tiny everyday disagreement "
        "(left on read for 4 minutes, spoiling a show, eating the last slice of cake, turning off read receipts, sitting in the wrong seat) "
        "into full courtroom-level drama."
    ),
    "savage_bad_jokes": (
        "TERRIBLE DAD-JOKE ROAST BATTLE: Speaker A and B trade progressively worse 2-line puns and groan-worthy jokes "
        "while savagely roasting each other's terrible humor."
    ),
    "petty_revenge_twist": (
        "SWEET-TO-SAVAGE PLOT TWIST: Speaker A sounds super supportive and generous about a mundane favor "
        "(giving a ride, watering plants, sharing Wi-Fi, picking up coffee), then drops one casual petty twist that terrifies B."
    ),
}

ALLOWED_EMOTIONS = {"smug", "confused", "shocked", "angry", "crying", "deadpan"}


def load_used_topics(path: Path) -> list[str]:
    data = safe_read_json(path, {"topics": []})
    if isinstance(data, list):
        return list(data)
    return list((data or {}).get("topics", []))


def save_used_topic(path: Path, topic: str) -> None:
    topics = load_used_topics(path)
    if topic and topic not in topics:
        topics.append(topic)
    atomic_write_json(path, {"topics": topics[-200:]})


def choose_pillar_rotated(
    history: list[dict[str, Any]] | None = None,
    preferred_pillar: str | None = None,
    exclude_pillars: set[str] | None = None,
) -> str:
    """Balanced pillar rotation: NEVER repeats the immediately previous comedy pillar."""
    all_pillars = list(COMEDY_PILLARS.keys())
    blocked = set(exclude_pillars or set())
    recent: list[str] = []
    if history:
        for item in history[-4:]:
            if isinstance(item, dict) and item.get("pillar") in COMEDY_PILLARS:
                recent.append(str(item["pillar"]))
    if recent:
        blocked.add(recent[-1])
    for p in all_pillars:
        if recent.count(p) >= 2:
            blocked.add(p)

    if preferred_pillar in COMEDY_PILLARS and preferred_pillar not in blocked:
        return preferred_pillar

    eligible = [p for p in all_pillars if p not in blocked]
    if not eligible:
        eligible = [p for p in all_pillars if not recent or p != recent[-1]] or all_pillars

    non_recent = [p for p in eligible if p not in recent]
    chosen = random.choice(non_recent or eligible)
    logger.info("Rotated DoggoLogic pillar: %s (blocked=%s)", chosen, sorted(blocked))
    return chosen


def generate_comedy_dialogue(
    used_topics: list[str],
    pillar: str | None = None,
    feedback: str = "",
    history: list[dict[str, Any]] | None = None,
    ceo_directives: dict[str, Any] | None = None,
    banned_stories: list[str] | None = None,
    exclude_pillars: set[str] | None = None,
) -> dict[str, Any]:
    if not (os.environ.get("GEMINI_API_KEY", "").strip() or os.environ.get("GROQ_API_KEY", "").strip()):
        raise RuntimeError("Both GEMINI_API_KEY and GROQ_API_KEY are missing.")

    chosen_pillar = choose_pillar_rotated(history=history, preferred_pillar=pillar, exclude_pillars=exclude_pillars)
    pillar_desc = COMEDY_PILLARS[chosen_pillar]
    avoid = "\n".join(f"- {t}" for t in used_topics[-60:]) if used_topics else "None yet."
    ceo = ceo_directives or {}

    extra_blocks: list[str] = [
        f"HARD COOLDOWN — STRICTLY FORBIDDEN REPEATED JOKES: {', '.join(HARD_COOLDOWN_TERMS)}.",
    ]
    if banned_stories:
        extra_blocks.append(f"REJECTED DRAFTS FROM THIS RUN (pick a 100% fresh comedy situation): {'; '.join(banned_stories)}")
    if ceo.get("banned_topics"):
        extra_blocks.append(f"CEO BANNED TOPICS: {', '.join(str(x) for x in ceo['banned_topics'][:10])}")
    if ceo.get("avoid_lessons"):
        extra_blocks.append(f"CEO AVOID LESSONS: {', '.join(str(x) for x in ceo['avoid_lessons'][:6])}")
    if ceo.get("radar_hint"):
        extra_blocks.append(f"CEO OPPORTUNITY RADAR HINT: {ceo['radar_hint']}")

    prompt = f"""Write ONE cohesive, laugh-out-loud 30-45 second USA/Global YouTube Short comedy dialogue!

COMEDY PILLAR:
{chosen_pillar}: {pillar_desc}

PREVIOUSLY COVERED (NEVER REPEAT):
{avoid}

{feedback}
{chr(10).join(extra_blocks)}

MANDATORY VIRAL COMEDY & HUMAN AUTHORSHIP RULES:
1. KALLAWAY COMEDY STRUCTURE (ZERO FLUFF):
   - Line 1 (FOUR S's HOOK — Subject, Stakes, Simple, Superclear): Drop straight into an absurdly relatable trap or everyday situation in 1 punchy sentence!
   - Lines 2-3 (LOCK-IN ZONE): Speaker B tries to escape the logic, and Speaker A doubles down with even pettier proof.
   - Lines 8-9 (MID-VIDEO REHOOK — Attention Reset): Drop an unexpected mid-banter plot twist or counter-trap so viewers stay glued!
   - Every single line MUST directly answer the previous line (tight logic flow, simple everyday words).
2. HUMAN-RELATABLE BEST-FRIEND BANTER ONLY: NEVER mention dog treats, bones, barking, or being dogs! Talk 100% like two hilarious Gen-Z/Millennial human best friends.
3. RAPID-FIRE PING-PONG: Write 14 to 18 snappy lines between Speaker "A" (Sassy Troll Shiba) and Speaker "B" (Confused Victim Pug). Total 90 to 135 spoken words.
4. FUNNY VISUAL GAG PER LINE ("visual_gag"): For EVERY line, write a vivid 6-12 word hilarious visual scene.
5. EMOTION & EMOJI: emotion in ["smug", "confused", "shocked", "angry", "crying", "deadpan"] and 1-2 expressive emojis.
6. HILARIOUS PLAYFUL ENDING CTA (LAST 1-2 LINES): End with a light-hearted, harmless meme comment/subscribe line (vary the joke every video — never copy the exact same charger/sock joke twice).

Return ONLY valid JSON:
{{
  "pillar": "{chosen_pillar}",
  "topic": "short-unique-topic-slug",
  "title": "short funny curiosity title + emoji + #Shorts (max 64 chars, zero snake_case)",
  "description": "1 hilarious extra punchline/context not said in video + tag your best friend CTA + 10 hashtags",
  "pinned_comment": "1 funny side-picking question with 1 emoji (e.g. Whose side are you on — Shiba or Pug? 😂👇)",
  "tags": ["funny shorts", "dog memes", "comedy", "... 12-15 USA tags"],
  "lines": [
    {{"speaker": "A", "text": "...", "emotion": "smug", "emoji": "😏", "visual_gag": "wearing tiny sunglasses smirking evil in cozy glowing room"}}
  ]
}}"""

    data = call_llm_json(
        system_prompt="You are a viral USA YouTube Shorts comedy writer. Return ONLY valid JSON.",
        user_prompt=prompt,
        temperature=0.90,
        max_tokens=4500,
        tag="DoggoComedyScript",
    )

    lines = data.get("lines") or []
    if len(lines) < 8:
        raise ValueError(f"Too few dialogue lines generated ({len(lines)})")

    clean_lines: list[dict[str, str]] = []
    for ln in lines:
        sp = "B" if str(ln.get("speaker", "A")).strip().upper() == "B" else "A"
        txt = re.sub(r"[—–]+", ", ", str(ln.get("text", "")).strip())
        if not txt:
            continue
        emo = str(ln.get("emotion", "smug" if sp == "A" else "confused")).strip().lower()
        if emo not in ALLOWED_EMOTIONS:
            emo = "smug" if sp == "A" else "confused"
        emoji = str(ln.get("emoji", "")).strip()[:6]
        gag = str(ln.get("visual_gag", "")).strip()[:110]
        clean_lines.append({"speaker": sp, "text": txt, "emotion": emo, "emoji": emoji, "visual_gag": gag})

    data["lines"] = clean_lines
    data["pillar"] = chosen_pillar
    data["title"] = sanitize_title(str(data.get("title", "")))
    return data
