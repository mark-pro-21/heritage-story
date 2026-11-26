"""Stage: assembly. Phase 1 builds the RADIO CUT: narration over (placeholder) music, plus English subtitles.

All timing comes from storyboard.json via pipeline.timeline:
- each scene's narration starts NARRATION_LEAD_IN_S after its scene cut;
- the music is ducked under narration with sidechain compression;
- the mix is loudness-normalised (EBU R128 style, -16 LUFS integrated, -1.5 dBTP true peak), suitable for web video;
- subtitles (SRT) carry each scene's English subtitle, timed to the measured narration.

A cut is marked "preview" if any scene is missing narration or any narration is not yet approved by review.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from pipeline.config import ROOT
from pipeline.media import measure_loudness, run_ffmpeg
from pipeline.timeline import film_duration, scene_windows

RADIO_DIR = ROOT / "outputs" / "radio_cut"
LOUDNESS_I = -16.0
TRUE_PEAK = -1.5
LOUDNESS_TOLERANCE = 0.5  # LU
LRA = 20.0  # wide enough for speech over a quiet bed, so the two-pass correction stays linear
SUBTITLE_TAIL_S = 0.3  # keep a subtitle on screen briefly after the voice stops
DUCK = {"threshold": 0.03, "ratio": 10, "attack": 15, "release": 350}


@dataclass
class TimelineEntry:
    scene_id: str
    scene_start_s: float
    scene_end_s: float
    subtitle_en: str
    narration_path: str | None
    narration_start_s: float
    narration_duration_s: float | None
    fits_scene: bool | None
    human_review: str | None


def build_timeline(storyboard: dict, narration: dict) -> list[TimelineEntry]:
    scenes = {s["id"]: s for s in storyboard["scenes"]}
    entries = []
    for w in scene_windows(storyboard):
        n = narration.get(w.scene_id)
        dur = n["duration_s"] if n else None
        fits = None if dur is None else (w.narration_start_s + dur <= w.end_s)
        entries.append(TimelineEntry(
            scene_id=w.scene_id, scene_start_s=round(w.start_s, 3), scene_end_s=round(w.end_s, 3),
            subtitle_en=scenes[w.scene_id]["subtitle_en"],
            narration_path=str(n["path"]) if n else None,
            narration_start_s=round(w.narration_start_s, 3),
            narration_duration_s=round(dur, 3) if dur is not None else None,
            fits_scene=fits, human_review=n.get("human_review") if n else None,
        ))
    return entries


def srt_time(seconds: float) -> str:
    ms = int(round(seconds * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def subtitle_cues(entries: list[TimelineEntry]) -> list[tuple[float, float, str]]:
    """One cue per scene. With narration: timed to the voice. Without: the scene window (preview only)."""
    cues = []
    for e in entries:
        start = e.narration_start_s
        if e.narration_duration_s is not None:
            end = min(e.narration_start_s + e.narration_duration_s + SUBTITLE_TAIL_S, e.scene_end_s)
        else:
            end = e.scene_end_s - SUBTITLE_TAIL_S
        cues.append((start, max(end, start + 0.5), e.subtitle_en))
    return cues


def write_srt(cues: list[tuple[float, float, str]], path: Path) -> None:
    blocks = [f"{i}\n{srt_time(a)} --> {srt_time(b)}\n{text}\n" for i, (a, b, text) in enumerate(cues, 1)]
    path.write_text("\n".join(blocks), encoding="utf-8")


def radio_cut_filter(narration_delays_ms: list[int], duration_s: float) -> str:
    """FFmpeg filter graph. Input 0 is the music; inputs 1..n are the narration files."""
    parts = ["[0:a]aformat=sample_rates=48000:channel_layouts=stereo[m]"]
    n = len(narration_delays_ms)
    tail = f"apad,atrim=0:{duration_s},aresample=48000[out]"
    if n == 0:
        parts.append(f"[m]{tail}")
        return ";".join(parts)
    for i, delay in enumerate(narration_delays_ms, start=1):
        parts.append(f"[{i}:a]aformat=sample_rates=48000:channel_layouts=stereo,adelay={delay}:all=1[n{i}]")
    labels = "".join(f"[n{i}]" for i in range(1, n + 1))
    parts.append(f"{labels}amix=inputs={n}:normalize=0[narr]" if n > 1 else "[n1]anull[narr]")
    # Pad the narration to the full film length. Without this, sidechaincompress stops when the narration
    # ends and the music disappears for the rest of the cut (found by measurement, 2026-11-26).
    parts.append(f"[narr]apad=whole_dur={duration_s},asplit=2[nkey][nmix]")
    d = DUCK
    parts.append(f"[m][nkey]sidechaincompress=threshold={d['threshold']}:ratio={d['ratio']}:"
                 f"attack={d['attack']}:release={d['release']}[mduck]")
    parts.append(f"[mduck][nmix]amix=inputs=2:normalize=0:duration=longest,{tail}")
    return ";".join(parts)


def loudnorm_two_pass(src: Path, dst: Path, ffmpeg: str | None = None) -> dict:
    """Two passes: measure integrated loudness, then apply ONE constant gain to the target and a peak limiter.

    A constant gain keeps the mix's dynamics exactly as mixed (no pumping). The limiter only acts on the rare
    peaks that the gain would push over the true-peak ceiling. loudnorm's own linear mode refuses when the gain
    would exceed the ceiling and falls back to dynamic gain, which is why it is not used for the second pass.
    """
    err = run_ffmpeg(["-i", str(src), "-af", f"loudnorm=I={LOUDNESS_I}:TP={TRUE_PEAK}:LRA={LRA}:print_format=json",
                      "-f", "null", "-"], ffmpeg)
    measured = json.loads(err[err.rfind("{"): err.rfind("}") + 1])
    gain_db = LOUDNESS_I - float(measured["input_i"])
    ceiling = 10 ** ((TRUE_PEAK - 0.5) / 20)  # 0.5 dB margin: sample-peak limiting, true peak checked after
    # Limiting heavy peaks lowers the integrated loudness, so correct the gain from the measured output.
    # Converges in one or two extra passes; stops within LOUDNESS_TOLERANCE of the target.
    out = {}
    for iteration in range(1, 4):
        run_ffmpeg(["-i", str(src), "-af",
                    f"volume={gain_db:.2f}dB,alimiter=limit={ceiling:.4f}:level=disabled,aresample=48000",
                    "-ar", "48000", "-y", str(dst)], ffmpeg)
        out = measure_loudness(dst, ffmpeg)
        error = LOUDNESS_I - out["integrated_lufs"]
        if abs(error) <= LOUDNESS_TOLERANCE:
            break
        gain_db += error
    return {"measured_input_i": float(measured["input_i"]), "measured_input_tp": float(measured["input_tp"]),
            "measured_input_lra": float(measured["input_lra"]), "normalization_type": "constant_gain_with_limiter",
            "gain_db": round(gain_db, 2), "iterations": iteration, "output": out}


def radio_cut(storyboard: dict, narration: dict, music_path: Path, out_dir: Path = RADIO_DIR,
              ffmpeg: str | None = None) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    duration = film_duration(storyboard)
    entries = build_timeline(storyboard, narration)
    with_voice = [e for e in entries if e.narration_path]
    delays = [int(round(e.narration_start_s * 1000)) for e in with_voice]

    args = ["-i", str(music_path)]
    for e in with_voice:
        args += ["-i", e.narration_path]
    wav = out_dir / "radio_cut.wav"
    mp3 = out_dir / "radio_cut.mp3"
    raw = out_dir / "radio_cut_unnormalised.wav"
    run_ffmpeg([*args, "-filter_complex", radio_cut_filter(delays, duration), "-map", "[out]",
                "-ar", "48000", "-y", str(raw)], ffmpeg)
    loudness = loudnorm_two_pass(raw, wav, ffmpeg)
    raw.unlink(missing_ok=True)
    run_ffmpeg(["-i", str(wav), "-codec:a", "libmp3lame", "-b:a", "192k", "-y", str(mp3)], ffmpeg)

    srt = out_dir / "subtitles_en.srt"
    write_srt(subtitle_cues(entries), srt)

    missing = [e.scene_id for e in entries if not e.narration_path]
    unreviewed = [e.scene_id for e in with_voice if e.human_review != "approved"]
    overlong = [e.scene_id for e in with_voice if e.fits_scene is False]
    report = {
        "status": "preview" if (missing or unreviewed) else "candidate",
        "duration_s": duration,
        "outputs": {"wav": str(wav), "mp3": str(mp3), "srt": str(srt)},
        "scenes_with_narration": [e.scene_id for e in with_voice],
        "scenes_missing_narration": missing,
        "narration_not_approved": unreviewed,
        "narration_longer_than_scene": overlong,
        "loudness_target": {"integrated_lufs": LOUDNESS_I, "true_peak_dbtp": TRUE_PEAK, "lra": LRA},
        "loudness_normalisation": loudness,
        "ducking": DUCK,
        "music": str(music_path),
        "timeline": [asdict(e) for e in entries],
    }
    (out_dir / "radio_cut_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report
