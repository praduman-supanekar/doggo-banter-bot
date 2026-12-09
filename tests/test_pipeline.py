"""Automated unit tests for USA Doggo Comedy Banter Factory v3 (Anti-Repetition & Anti-Slop)."""

import os
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

from src.anti_repetition import sanitize_title, validate_comedy_candidate
from src.anti_slop_engine import DOGGO_VOICE_PAIRS, choose_voice_pair, inspect_frames_with_gemini_vision
from src.generate_art import CHARACTER_PROMPTS
from src.generate_script import COMEDY_PILLARS, choose_pillar_rotated
from src.render_video import build_comedy_pizzicato_bgm


class TestDoggoBanterBot(unittest.TestCase):
    def test_five_comedy_pillars_and_character_emotions_ready(self) -> None:
        self.assertEqual(len(COMEDY_PILLARS), 5)
        self.assertIn("circular_logic_trap", COMEDY_PILLARS)
        self.assertIn(("A", "smug"), CHARACTER_PROMPTS)
        self.assertIn(("B", "confused"), CHARACTER_PROMPTS)

    def test_comedy_pizzicato_bgm_synthesizes_valid_wav(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            wav = build_comedy_pizzicato_bgm(5.0, Path(td) / "bgm.wav")
            self.assertTrue(wav.exists())
            self.assertGreater(wav.stat().st_size, 50_000)

    def test_burned_money_fries_forgiveness_jokes_blocked(self) -> None:
        bad = [
            {"title": "Choose Money or Friends? 🤔 #Shorts", "topic": "money-or-friends", "lines": []},
            {"title": "Money vs Friends? Choose Fast! 😂 #Shorts", "topic": "money-vs-friends", "lines": []},
            {"title": "When you steal fries AND leave the box #Shorts", "topic": "steal-fries", "lines": []},
            {"title": "When Forgiveness Turns Savage 😈 #Shorts", "topic": "savage-forgiveness", "lines": []},
        ]
        for cand in bad:
            ok, reason = validate_comedy_candidate(cand, history=[], used_topics=[])
            self.assertFalse(ok)
            self.assertTrue(reason.startswith("burned_joke:"), reason)

    def test_history_overlap_and_ceo_ban(self) -> None:
        now_iso = datetime.now(timezone.utc).isoformat()
        hist = [{"title": "Splitting the Dinner Bill Equally After Ordering Steak #Shorts", "topic": "splitting-dinner-bill-steak", "uploaded_at": now_iso}]
        dup = {
            "title": "Splitting Dinner Bill After Ordering Steak 😂 #Shorts",
            "topic": "dinner-bill-steak-split",
            "lines": [{"text": "You ordered lobster and want to split evenly?"}],
        }
        ok, reason = validate_comedy_candidate(dup, history=hist, used_topics=[])
        self.assertFalse(ok)
        self.assertIn("history_", reason)

        fresh = {
            "title": "Left on Read for 4 Minutes Courtroom Trial 😂 #Shorts",
            "topic": "left-on-read-trial",
            "lines": [{"text": "You saw my meme at 2:04 and laughed in real life without replying."}],
        }
        ok_fresh, _ = validate_comedy_candidate(fresh, history=hist, used_topics=[])
        self.assertTrue(ok_fresh)

        ok_ceo, ceo_reason = validate_comedy_candidate(fresh, history=[], used_topics=[], directives={"banned_topics": ["left on read"]})
        self.assertFalse(ok_ceo)
        self.assertTrue(ceo_reason.startswith("ceo_banned:"))

    def test_title_sanitizer_and_pillar_rotation(self) -> None:
        cleaned = sanitize_title("Hilarious circular_logic_trap Debate")
        self.assertNotIn("circular_logic_trap", cleaned)
        self.assertIn("#Shorts", cleaned)

        hist = [{"pillar": "circular_logic_trap"}, {"pillar": "petty_bestie_argument"}]
        for _ in range(20):
            p = choose_pillar_rotated(history=hist, preferred_pillar="petty_bestie_argument")
            self.assertNotEqual(p, "petty_bestie_argument")

    def test_voice_pair_rotation_and_vision_skip(self) -> None:
        self.assertEqual(len(DOGGO_VOICE_PAIRS), 3)
        hist = [{"voice_pair": "ava_brian_classic"}]
        for _ in range(15):
            vp = choose_voice_pair(hist)
            self.assertNotEqual(vp["id"], "ava_brian_classic")
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": ""}, clear=False):
            res = inspect_frames_with_gemini_vision([], title="Test")
            self.assertEqual(res["status"], "skipped")


if __name__ == "__main__":
    unittest.main()
