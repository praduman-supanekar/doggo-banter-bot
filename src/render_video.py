"""Render viral White-Frame 2-Character Comedy Short with Character-Locked Real Dog Videos, lively quirky BGM, funny SFX & dynamic zoom."""

from __future__ import annotations

import json
import subprocess
import tempfile
import wave
from pathlib import Path
from typing import Any

import numpy as np

from src.generate_art import generate_character_reaction_pack
from src.utils import atomic_write_json, get_logger

logger = get_logger("render_banter")


def _probe_duration(path: Path) -> float:
    return max(
        3.0,
        float(
            subprocess.check_output(
                ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
                text=True,
            ).strip()
        ),
    )


def select_locked_character_clips(repo_root: Path) -> tuple[Path, Path] | None:
    """Pick 1 locked clip from assets/clips/A and 1 locked clip from assets/clips/B, rotating pairs across episodes."""
    dir_a = repo_root / "assets" / "clips" / "A"
    dir_b = repo_root / "assets" / "clips" / "B"
    clips_a = sorted(p for p in dir_a.glob("*.mp4") if p.is_file()) if dir_a.exists() else []
    clips_b = sorted(p for p in dir_b.glob("*.mp4") if p.is_file()) if dir_b.exists() else []
    if not clips_a or not clips_b:
        return None

    ep_idx = 0
    hist_path = repo_root / "video_history.json"
    if hist_path.exists():
        try:
            hist = json.loads(hist_path.read_text(encoding="utf-8"))
            if isinstance(hist, list):
                ep_idx = len(hist)
        except Exception:
            ep_idx = 0

    a_idx = ep_idx % len(clips_a)
    b_idx = (ep_idx + (ep_idx // len(clips_a))) % len(clips_b)
    return clips_a[a_idx], clips_b[b_idx]


def _normalize_character_clip(src_mp4: Path, dst_mp4: Path, target_duration: float) -> Path:
    """Normalize & seamlessly loop a dog clip to 920x1180 30fps muted H.264 with fastseek keyframes."""
    need_dur = max(15.0, round(target_duration + 4.0, 2))
    vf = "scale=920:1180:force_original_aspect_ratio=increase,crop=920:1180,fps=30,format=yuv420p"
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-stream_loop", "-1",
            "-i", str(src_mp4),
            "-t", str(need_dur),
            "-an",
            "-vf", vf,
            "-c:v", "libx264",
            "-preset", "fast",
            "-crf", "23",
            "-g", "15",
            "-movflags", "+faststart",
            str(dst_mp4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return dst_mp4


def prepare_character_video_pack(
    timeline: list[dict[str, Any]],
    public_dir: Path,
    repo_root: Path,
    total_duration: float,
) -> list[dict[str, Any]] | None:
    """Lock 1 video for Speaker A and 1 video for Speaker B for the entire Short; return None if clips are missing."""
    pair = select_locked_character_clips(repo_root)
    if pair is None:
        return None

    clip_a_src, clip_b_src = pair
    logger.info("Character-Locked Video Mode: Speaker A=%s | Speaker B=%s", clip_a_src.name, clip_b_src.name)

    _normalize_character_clip(clip_a_src, public_dir / "char_a.mp4", total_duration)
    _normalize_character_clip(clip_b_src, public_dir / "char_b.mp4", total_duration)

    cursor = {"A": 0.0, "B": 0.0}
    enriched: list[dict[str, Any]] = []
    for line in timeline:
        item = dict(line)
        spk = "A" if str(item.get("speaker", "A")).upper() == "A" else "B"
        start_s = float(item.get("startSec", 0.0))
        end_s = float(item.get("endSec", start_s + 1.5))
        seg_dur = max(0.5, end_s - start_s)

        item["videoSrc"] = "char_a.mp4" if spk == "A" else "char_b.mp4"
        item["clipStartSec"] = round(cursor[spk], 2)
        cursor[spk] += seg_dur
        enriched.append(item)
    return enriched


def build_comedy_pizzicato_bgm(duration: float, out_wav: Path, sr: int = 22050) -> Path:
    """Lively, cheeky cartoon-comedy pizzicato + bouncy bass loop (100% original & copyright-free)."""
    n = int((duration + 1.0) * sr)
    buf = np.zeros(n, dtype=np.float32)
    step_sec = 0.22
    melody = [329.63, 392.00, 440.00, 392.00, 349.23, 392.00, 523.25, 440.00]
    bass = [130.81, 0.0, 164.81, 0.0, 146.83, 0.0, 196.00, 0.0]

    pluck_n = int(0.16 * sr)
    pt = np.linspace(0.0, 0.16, pluck_n, endpoint=False, dtype=np.float32)
    bass_n = int(0.20 * sr)
    bt = np.linspace(0.0, 0.20, bass_n, endpoint=False, dtype=np.float32)

    t_cur = 0.0
    idx = 0
    while t_cur < duration + 0.5:
        pos = int(t_cur * sr)
        f = melody[idx % len(melody)]
        pluck = (0.60 * np.sin(2.0 * np.pi * f * pt) + 0.28 * np.sin(2.0 * np.pi * (f * 2.0) * pt)) * np.exp(-15.0 * pt)
        end = min(n, pos + pluck_n)
        buf[pos:end] += pluck[: end - pos] * 0.42

        bf = bass[idx % len(bass)]
        if bf > 0:
            bwave = np.sin(2.0 * np.pi * bf * bt) * np.exp(-11.0 * bt)
            bend = min(n, pos + bass_n)
            buf[pos:bend] += bwave[: bend - pos] * 0.36

        t_cur += step_sec
        idx += 1

    buf = np.clip(buf, -0.92, 0.92)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes((buf * 32767).astype(np.int16).tobytes())
    return out_wav


def build_funny_sfx_wav(duration: float, timeline: list[dict[str, Any]], out_wav: Path, sr: int = 22050) -> Path:
    """Synthesize funny cartoon comedy SFX: Pop on cuts, Boing on confused/crying, Vine-Boom on savage twists."""
    n = int((duration + 1.0) * sr)
    buf = np.zeros(n, dtype=np.float32)

    pn = int(0.09 * sr)
    pt = np.linspace(0.0, 0.09, pn, endpoint=False, dtype=np.float32)
    pop = np.sin(2.0 * np.pi * np.cumsum(380.0 + 750.0 * (pt / 0.09)) / float(sr)).astype(np.float32) * np.exp(-22.0 * pt)

    bn = int(0.28 * sr)
    bt = np.linspace(0.0, 0.28, bn, endpoint=False, dtype=np.float32)
    boing_f = 240.0 + 180.0 * (bt / 0.28) + 45.0 * np.sin(2.0 * np.pi * 24.0 * bt)
    boing = np.sin(2.0 * np.pi * np.cumsum(boing_f) / float(sr)).astype(np.float32) * np.exp(-7.5 * bt)

    vn = int(0.42 * sr)
    vt = np.linspace(0.0, 0.42, vn, endpoint=False, dtype=np.float32)
    boom = np.sin(2.0 * np.pi * np.cumsum(115.0 * np.exp(-9.0 * vt) + 38.0) / float(sr)).astype(np.float32) * np.exp(-6.2 * vt)

    def _place(sec: float, clip: np.ndarray, gain: float) -> None:
        pos = int(max(0.0, sec) * sr)
        if pos < n:
            end = min(n, pos + len(clip))
            buf[pos:end] += clip[: end - pos] * gain

    for i, ln in enumerate(timeline):
        ts = float(ln.get("startSec", 0.0))
        emo = str(ln.get("emotion", "")).lower()
        is_last = i == len(timeline) - 1
        if is_last or emo in ("shocked", "angry"):
            _place(ts, boom, 0.78 if is_last else 0.52)
        elif emo in ("confused", "crying") and i % 2 == 1:
            _place(ts, boing, 0.36)
        elif i > 0 and i % 2 == 0:
            _place(ts, pop, 0.32)

    buf = np.clip(buf, -0.95, 0.95)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes((buf * 32767).astype(np.int16).tobytes())
    return out_wav


def validate_rendered_video(video_path: Path) -> dict[str, Any]:
    if not video_path.exists() or video_path.stat().st_size < 40_000:
        raise ValueError(f"Rendered video missing or too small: {video_path}")
    info = json.loads(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type", "-of", "json", str(video_path)],
            text=True,
        )
    )
    streams = info.get("streams", [])
    dur = float(info.get("format", {}).get("duration", 0.0))
    if not any(s.get("codec_type") == "video" for s in streams) or not any(s.get("codec_type") == "audio" for s in streams):
        raise ValueError("Missing video or audio stream")
    return {"duration": round(dur, 2), "size_bytes": video_path.stat().st_size}


def render_banter_video(
    audio_path: Path,
    timeline: list[dict[str, Any]],
    output_mp4: Path,
    brand_tag: str = "@DoggoLogic",
    bgm_volume: float = 0.16,
    gl_renderer: str = "swangle",
) -> Path:
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    repo_root = Path(__file__).resolve().parent.parent
    remotion_dir = repo_root / "remotion"
    public_dir = remotion_dir / "public"
    public_dir.mkdir(parents=True, exist_ok=True)

    duration = round(_probe_duration(audio_path) + 0.45, 2)

    enriched_lines = prepare_character_video_pack(timeline, public_dir, repo_root, duration)
    if enriched_lines is None:
        logger.warning("No clips in assets/clips/A & B; falling back to Wikimedia reaction photo pack.")
        enriched_lines = generate_character_reaction_pack(timeline, public_dir / "art")

    tmp_bgm = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    tmp_sfx = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    tmp_bgm.close()
    tmp_sfx.close()
    mixed_audio = public_dir / "mixed_audio.mp3"
    try:
        build_comedy_pizzicato_bgm(duration, Path(tmp_bgm.name))
        build_funny_sfx_wav(duration, enriched_lines, Path(tmp_sfx.name))
        fc = (
            f"[0:a]apad=pad_dur=0.45,asplit=2[vo][sc];"
            f"[1:a]volume={bgm_volume}[bg];"
            f"[bg][sc]sidechaincompress=threshold=0.04:ratio=5:attack=20:release=200[bgd];"
            f"[2:a]volume=0.52[fx];"
            f"[vo][bgd][fx]amix=inputs=3:duration=first:dropout_transition=2[aout]"
        )
        subprocess.run(
            [
                "ffmpeg", "-y",
                "-i", str(audio_path),
                "-stream_loop", "-1", "-i", tmp_bgm.name,
                "-i", tmp_sfx.name,
                "-filter_complex", fc,
                "-map", "[aout]",
                "-c:a", "libmp3lame", "-b:a", "192k",
                str(mixed_audio),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    finally:
        Path(tmp_bgm.name).unlink(missing_ok=True)
        Path(tmp_sfx.name).unlink(missing_ok=True)

    props_file = remotion_dir / "render_props.json"
    atomic_write_json(
        props_file,
        {"durationSec": duration, "audioUrl": "mixed_audio.mp3", "brandTag": brand_tag, "lines": enriched_lines},
        create_backup=False,
    )

    subprocess.run(
        ["npx", "remotion", "render", "src/index.ts", "BanterShort", str(output_mp4.resolve()), f"--props={props_file.resolve()}", f"--gl={gl_renderer}"],
        cwd=str(remotion_dir),
        check=True,
    )
    meta = validate_rendered_video(output_mp4)
    logger.info("Rendered V5 Character-Locked Video Comedy Short: %.2fs (%.2f MB)", meta["duration"], meta["size_bytes"] / (1024 * 1024))
    return output_mp4
