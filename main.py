"""@DoggoLogic v3 — Anti-Repetition + Anti-AI-Slop Real-Dog Comedy Banter Factory."""

from __future__ import annotations

import argparse
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.analyze_performance import analyze_channel_performance, load_history, save_history
from src.anti_repetition import load_ceo_directives, sanitize_title, validate_comedy_candidate
from src.anti_slop_engine import choose_voice_pair, inspect_frames_with_gemini_vision
from src.channel_ceo_agent import run_ceo_channel_audit
from src.fetch_trending import fetch_usa_comedy_trends, optimize_comedy_seo
from src.flaw_hunter_fixer_agents import run_comedy_hunter_and_fixer
from src.generate_script import generate_comedy_dialogue, load_used_topics, save_used_topic
from src.generate_voice import generate_dual_voiceover
from src.notify_telegram import send_failure_alert, send_telegram_report
from src.quality_manager import delete_rejected_artifacts
from src.render_video import render_banter_video
from src.reply_comments import auto_reply_recent_comments
from src.stage_managers import review_audio_stage, review_dialogue_stage, review_final_video_stage
from src.upload_youtube import get_authenticated_service, upload_short
from src.utils import atomic_write_json, cleanup_temp_outputs, get_logger, safe_read_json
from src.viral_growth_agent import optimize_viral_triggers
from src.visual_evolution_agents import evolve_visual_memory_after_run

logger = get_logger("main")


def _post_first_engagement_comment(video_id: str, comment_text: str) -> None:
    if not video_id or not comment_text.strip():
        return
    try:
        yt = get_authenticated_service()
        yt.commentThreads().insert(
            part="snippet",
            body={"snippet": {"videoId": video_id, "topLevelComment": {"snippet": {"textOriginal": comment_text.strip()}}}},
        ).execute()
        logger.info("Posted comedy first engagement comment on %s", video_id)
    except Exception as exc:
        logger.warning("First comment skipped: %s", exc)


def _generate_unique_comedy_script(
    used_topics: list[str],
    history: list[dict[str, Any]],
    preferred_pillar: str | None,
    feedback: str,
    directives: dict[str, Any],
    max_script_retries: int = 3,
) -> dict[str, Any]:
    """3x fast pre-render anti-repetition loop before spending any TTS or Remotion quota."""
    banned_stories: list[str] = []
    excluded_pillars: set[str] = set()
    last_meta: dict[str, Any] | None = None
    for idx in range(1, max_script_retries + 1):
        cand = generate_comedy_dialogue(
            used_topics=used_topics,
            pillar=preferred_pillar if idx == 1 else None,
            feedback=feedback,
            history=history,
            ceo_directives=directives,
            banned_stories=banned_stories,
            exclude_pillars=excluded_pillars,
        )
        cand["title"] = sanitize_title(cand.get("title", ""))
        ok, reason = validate_comedy_candidate(cand, history=history, used_topics=used_topics, directives=directives)
        last_meta = cand
        if ok:
            logger.info("Anti-repetition gate PASSED on script try %d/%d: %s", idx, max_script_retries, cand["title"])
            return cand
        logger.warning("Anti-repetition gate REJECTED script try %d/%d (%s): %s", idx, max_script_retries, reason, cand.get("title"))
        banned_stories.append(f"{cand.get('title')} ({reason})")
        if reason.startswith("burned_joke:") and cand.get("pillar"):
            excluded_pillars.add(str(cand["pillar"]))
    if last_meta is None:
        raise RuntimeError("Failed to generate comedy dialogue.")
    return last_meta


def main() -> None:
    parser = argparse.ArgumentParser(description="USA Doggo Comedy Banter Factory v3 (Anti-Slop)")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--config", default="config.json")
    args = parser.parse_args()

    root = Path(__file__).resolve().parent
    config = safe_read_json(root / args.config, {})
    used_topics_path = root / "used_topics.json"
    history_path = root / "video_history.json"
    report_path = root / "performance_report.json"
    strategy_path = root / "strategy_memory.json"
    replied_path = root / "replied_comments.json"
    ceo_log_path = root / "ceo_decisions.json"
    visual_mem_path = root / "visual_memory.json"
    trending_ideas_path = root / "trending_ideas.json"
    out_dir = root / "output"
    out_dir.mkdir(parents=True, exist_ok=True)
    directives = load_ceo_directives(root)

    qc_cfg = config.get("quality_manager", {})
    max_attempts = int(os.environ.get("MAX_QC_ATTEMPTS", str(qc_cfg.get("max_attempts", 2))))
    min_score = float(qc_cfg.get("min_score", 8.6))

    stage = "init"
    try:
        stage = "comments"
        past_videos = load_history(history_path)
        logger.info("[1/7] Moderating viewer comments & mining comedy ideas...")
        viewer_questions = auto_reply_recent_comments(
            past_videos,
            replied_path,
            max_replies_per_run=int(config.get("comment_moderation", {}).get("max_replies_per_run", 8)),
            enabled=bool(config.get("comment_moderation", {}).get("enabled", True)),
        )

        stage = "analytics_and_ceo"
        logger.info("[2/7] Running YouTube Analytics + AI Channel CEO Agent...")
        strategy = analyze_channel_performance(
            history_path=history_path,
            report_path=report_path,
            strategy_path=strategy_path,
            viewer_questions=viewer_questions,
        )
        live_hist = load_history(history_path)
        ceo_res = run_ceo_channel_audit(live_hist, ceo_log_path, config.get("ceo_agent", {}), dry_run=args.dry_run)
        if ceo_res["actions"] and not args.dry_run:
            save_history(history_path, live_hist)
        logger.info("CEO Agent: %s", ceo_res["summary"])

        stage = "usa_trends"
        logger.info("[2b/7] Fetching live USA Trends pulse...")
        trending_context = fetch_usa_comedy_trends(ideas_save_path=trending_ideas_path)

        used_topics = load_used_topics(used_topics_path)
        chosen_pillar = strategy["chosen_type"]
        part2_target = strategy["part2_target"]
        voice_pair = choose_voice_pair(live_hist)

        manager_feedback = ""
        approved_meta = None
        approved_video: Path | None = None
        final_scores: dict[str, float] = {}
        best_candidate: dict[str, Any] | None = None
        vision_report: dict[str, Any] = {"status": "skipped", "slop_risk": "unknown"}

        for attempt in range(1, max_attempts + 1):
            if attempt > 1:
                time.sleep(15.0)
            logger.info("=== COMEDY PRODUCTION ATTEMPT %d/%d ===", attempt, max_attempts)
            combined_fb = f"{strategy['feedback_text']}\n{trending_context}\n{manager_feedback}".strip()

            stage = f"comedy_script_a{attempt}"
            meta = _generate_unique_comedy_script(
                used_topics=used_topics,
                history=live_hist,
                preferred_pillar=chosen_pillar if attempt == 1 else None,
                feedback=combined_fb,
                directives=directives,
                max_script_retries=3,
            )

            hf = run_comedy_hunter_and_fixer(meta, min_score=min_score)
            m1 = review_dialogue_stage(meta)
            logger.info("MANAGER 1 (Comedy Dialogue): approved=%s | hunter=%.1f/10 | %s", m1["approved"], hf["score"], m1["summary"])
            if not m1["approved"] and attempt < max_attempts:
                manager_feedback = f"FIX: {m1['fixes']}"
                continue

            stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
            mp3_path = out_dir / f"voice_{stamp}_a{attempt}.mp3"
            tl_path = out_dir / f"timeline_{stamp}_a{attempt}.json"
            mp4_path = out_dir / f"short_{stamp}_a{attempt}.mp4"

            stage = f"dual_voice_a{attempt}"
            timeline = generate_dual_voiceover(
                lines=meta["lines"],
                mp3_path=mp3_path,
                timeline_json_path=tl_path,
                voice_a=voice_pair["voice_a"],
                voice_a_rate=voice_pair["voice_a_rate"],
                voice_a_pitch=voice_pair["voice_a_pitch"],
                voice_b=voice_pair["voice_b"],
                voice_b_rate=voice_pair["voice_b_rate"],
                voice_b_pitch=voice_pair["voice_b_pitch"],
            )
            m2 = review_audio_stage(mp3_path, timeline)
            logger.info("MANAGER 2 (Dual Audio): approved=%s | %.1f/10 | %s", m2["approved"], m2["score"], m2["summary"])
            if not m2["approved"] and attempt < max_attempts:
                delete_rejected_artifacts(mp3_path, tl_path)
                manager_feedback = f"AUDIO FIX: {m2['fixes']}"
                continue

            stage = f"render_video_a{attempt}"
            vcfg = config.get("video", {})
            render_banter_video(
                audio_path=mp3_path,
                timeline=timeline,
                output_mp4=mp4_path,
                brand_tag=vcfg.get("brand_tag", config.get("channel_handle", "@DoggoLogic")),
                bgm_volume=float(vcfg.get("bgm_volume", 0.14)),
                gl_renderer=str(vcfg.get("gl_renderer", "swangle")),
            )

            art_dir = root / "remotion" / "public" / "art"
            sample_dogs = sorted(art_dir.glob("real_*.jpg"))[:2]
            vision_report = inspect_frames_with_gemini_vision(sample_dogs, title=meta["title"])

            rendered_lines = safe_read_json(root / "remotion" / "render_props.json", {}).get("lines", [])
            m3 = review_final_video_stage(mp4_path, rendered_lines)
            logger.info("MANAGER 3 (Final MP4): approved=%s | %.1f/10 | %s", m3["approved"], m3["score"], m3["summary"])
            cur_scores = {"comedy": hf["score"], "audio": m2["score"], "video": m3["score"]}

            if m3["approved"]:
                approved_meta, approved_video, final_scores = meta, mp4_path, cur_scores
                evolve_visual_memory_after_run(visual_mem_path, meta["topic"], hf["score"], hf["verdict"])
                break

            if m3.get("technical_ok"):
                best_candidate = {"meta": meta, "video": mp4_path, "scores": cur_scores, "hf": hf}
            else:
                delete_rejected_artifacts(mp4_path, mp3_path, tl_path)
                manager_feedback = f"VIDEO FIX: {m3['fixes']}"

        if (not approved_video or not approved_meta) and best_candidate:
            approved_meta = best_candidate["meta"]
            approved_video = best_candidate["video"]
            final_scores = best_candidate["scores"]

        if not approved_video or not approved_meta:
            raise RuntimeError(f"All attempts failed technical integrity: {manager_feedback}")

        stage = "usa_comedy_seo"
        logger.info("[5b/7] USA Comedy SEO Agent optimizing Title, 15 Tags & 12 Hashtags...")
        approved_meta = optimize_comedy_seo(approved_meta, trending_context=trending_context)
        approved_meta["title"] = sanitize_title(approved_meta.get("title", ""))

        if args.dry_run:
            logger.info("[6/7] Dry-run complete -> %s (%s, voice=%s, vision=%s)", approved_video.name, final_scores, voice_pair["id"], vision_report.get("slop_risk"))
            cleanup_temp_outputs(out_dir, keep_latest=2)
            return

        stage = "youtube_upload"
        wait_mins = int(os.environ.get("UNLISTED_WAIT_MINUTES", str(config.get("unlisted_wait_minutes", 12))))
        tags = list(dict.fromkeys(list(approved_meta.get("tags", [])) + list(config.get("default_tags", []))))[:15]
        history = load_history(history_path)
        result = upload_short(
            video_path=approved_video,
            title=approved_meta["title"],
            description=approved_meta["description"],
            tags=tags,
            privacy_status=config.get("privacy_status", "public"),
            category_id=str(config.get("category_id", "23")),
            made_for_kids=bool(config.get("made_for_kids", False)),
            unlisted_wait_minutes=wait_mins,
            schedule_ist_hour=config.get("publish_ist_hour", 6),
            history=history,
            topic=approved_meta["topic"],
        )
        pin_txt = str(approved_meta.get("pinned_comment", "")).strip()
        if not pin_txt:
            pin_txt = optimize_viral_triggers("comedy", approved_meta["title"], approved_meta["title"], " ".join(l.get("text", "") for l in approved_meta.get("lines", []))).get("pinned_comment", "")
        _post_first_engagement_comment(str(result.get("video_id", "")), pin_txt)
        save_used_topic(used_topics_path, approved_meta["topic"])
        if part2_target:
            for it in history:
                if it.get("video_id") == part2_target.get("video_id"):
                    it["part2_done"] = True
        history.append(
            {
                "video_id": result.get("video_id", ""),
                "url": result.get("url", ""),
                "topic": approved_meta["topic"],
                "title": approved_meta["title"],
                "pillar": approved_meta.get("pillar", chosen_pillar),
                "voice_pair": voice_pair["id"],
                "vision_slop_risk": vision_report.get("slop_risk", "unknown"),
                "uploaded_at": datetime.now(timezone.utc).isoformat(),
                "privacy_status": result.get("privacy_status", "public"),
                "manager_scores": final_scores,
                "metrics_status": "pending",
                "views": None,
                "likes": None,
                "comments": None,
                "score": 0,
            }
        )
        save_history(history_path, history[-200:])

        stage = "telegram_report"
        avg_s = round(sum(final_scores.values()) / max(1, len(final_scores)), 1)
        send_telegram_report(
            title=f"[DOGGO v3 {avg_s}/10] {approved_meta['title']}",
            topic=f"[{approved_meta.get('pillar')}|{voice_pair['id']}|QA:{vision_report.get('slop_risk')}] {approved_meta['topic']}",
            url=result.get("url", ""),
            hook_style=strategy["chosen_hook"],
            is_part2=bool(part2_target),
            best_hook=strategy["best_type"],
            totals=strategy["totals"],
            privacy_status=result.get("processing_status", "public"),
        )
        cleanup_temp_outputs(out_dir, keep_latest=2)
    except Exception as exc:
        logger.error("Pipeline failed at '%s': %s", stage, exc)
        send_failure_alert(stage, str(exc))
        sys.exit(1)


if __name__ == "__main__":
    main()
