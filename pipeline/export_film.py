"""Provisional film export: licensed stills + Ken Burns motion over the radio-cut audio.

This is NOT the finished cinematic production. It delivers watchable 16:9 and 9:16
exports from assets already in the repository, so reviewers can see the story timed
to narration. Final Stage 3 keyframes replace these stills when approved.

Run:  python -m pipeline.export_film
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from pipeline.config import ROOT
from pipeline.media import run_ffmpeg
from pipeline.timeline import end_card_window, film_duration, scene_windows
from pipeline.validate import load_json

WINDOWS_FONT = Path(r"C:\Windows\Fonts\arial.ttf")

STORYBOARD = ROOT / "storyboard.json"
RADIO = ROOT / "outputs" / "radio_cut" / "radio_cut.wav"
SRT = ROOT / "outputs" / "radio_cut" / "subtitles_en.srt"
OUT = ROOT / "outputs" / "film"
PROTO = ROOT / "outputs" / "prototype"
SOURCES = PROTO / "sources"

# Project-owned / licensed stills. Scene 6 has separate PC and social plates.
SCENE_STILLS = {
    "scene_01": PROTO / "composite_shot8_lake_hashenge.png",
    "scene_02": SOURCES / "gira_kahsu_film_adjusted.jpg",
    "scene_03": SOURCES / "ofla_candidates" / "hashenge_lake_haimanotmitiku_cc_by_sa_4.0.jpg",
    "scene_04": PROTO / "composite_shot8_lake_hashenge.png",
    "scene_05": {
        "16x9": SOURCES / "gragn_ahmed_film_16x9.jpg",
        "9x16": SOURCES / "gragn_ahmed_film_9x16.jpg",
    },
    "scene_06": {
        "16x9": SOURCES / "hashenge_finale_film_16x9.jpg",
        "9x16": SOURCES / "hashenge_finale_film_9x16.jpg",
    },
}


def _still_for(scene_id: str, label: str) -> Path:
    still = SCENE_STILLS[scene_id]
    if isinstance(still, dict):
        return still[label]
    return still


def _parse_srt(path: Path) -> list[tuple[float, float, str]]:
    """Return (start_s, end_s, text) cues from a simple SRT file."""
    raw = path.read_text(encoding="utf-8")
    cues: list[tuple[float, float, str]] = []
    for block in re.split(r"\n\s*\n", raw.strip()):
        lines = [ln for ln in block.splitlines() if ln.strip()]
        if len(lines) < 2:
            continue
        # Find the timing line (contains -->)
        timing = next((ln for ln in lines if "-->" in ln), None)
        if not timing:
            continue
        left, right = [p.strip() for p in timing.split("-->")]
        text = " ".join(lines[lines.index(timing) + 1 :])

        def _ts(s: str) -> float:
            h, m, rest = s.replace(",", ".").split(":")
            return int(h) * 3600 + int(m) * 60 + float(rest)

        cues.append((_ts(left), _ts(right), text))
    return cues


def _wrap_subtitle(text: str, width: int = 70) -> str:
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = f"{cur} {w}".strip()
        if len(trial) > width and cur:
            lines.append(cur)
            cur = w
        else:
            cur = trial
    if cur:
        lines.append(cur)
    return "\n".join(lines) if lines else text


def _burn_subtitles_filter(
    cues: list[tuple[float, float, str]], fontsize: int, text_dir: Path
) -> str:
    """Build a drawtext chain that burns English subtitles (Windows-safe via fontfile + textfile)."""
    font = WINDOWS_FONT.as_posix().replace(":", "\\:")
    text_dir.mkdir(parents=True, exist_ok=True)
    parts: list[str] = []
    for i, (start, end, text) in enumerate(cues):
        # textfile avoids Windows eating \\n inside text='...'
        tf = text_dir / f"cue_{i:02d}.txt"
        tf.write_text(_wrap_subtitle(text), encoding="utf-8")
        tpath = tf.resolve().as_posix().replace(":", "\\:")
        parts.append(
            "drawtext="
            f"fontfile='{font}':"
            f"textfile='{tpath}':"
            f"fontsize={fontsize}:"
            "fontcolor=0xe8d5a3:"
            "borderw=3:bordercolor=0x000000@0.75:"
            "line_spacing=8:"
            "x=(w-text_w)/2:y=h-text_h-56:"
            f"enable='between(t\\,{start:.3f}\\,{end:.3f})'"
        )
    return ",".join(parts)


def _font(size: int) -> ImageFont.ImageFont:
    for name in (
        r"C:\Windows\Fonts\georgia.ttf",
        r"C:\Windows\Fonts\Georgia.ttf",
        r"C:\Windows\Fonts\arial.ttf",
        r"C:\Windows\Fonts\segoeui.ttf",
    ):
        if Path(name).exists():
            return ImageFont.truetype(name, size)
    return ImageFont.load_default()


def _card(path: Path, width: int, height: int, lines: list[tuple[str, int, tuple[int, int, int]]]) -> None:
    img = Image.new("RGB", (width, height), (13, 10, 6))
    draw = ImageDraw.Draw(img)
    # Soft vignette band
    band = Image.new("RGB", (width, height // 3), (26, 18, 8))
    img.paste(band, (0, height // 3))
    y = height // 2 - 80
    for text, size, color in lines:
        font = _font(size)
        bbox = draw.textbbox((0, 0), text, font=font)
        tw = bbox[2] - bbox[0]
        draw.text(((width - tw) // 2, y), text, fill=color, font=font)
        y += size + 24
    img.save(path)


def _still_clip(
    still: Path,
    out: Path,
    seconds: float,
    width: int,
    height: int,
    *,
    darken: float = 0.0,
    zoom: bool = True,
) -> None:
    frames = max(int(round(seconds * 25)), 1)
    if zoom:
        motion = (
            f"scale={width * 2}:{height * 2}:force_original_aspect_ratio=increase,"
            f"crop={width * 2}:{height * 2},"
            f"zoompan=z='min(zoom+0.00045,1.09)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
            f":d={frames}:s={width}x{height}:fps=25"
        )
    else:
        # Exact aspect plates (Scene 5 / 6): fill the frame without cropping the portrait.
        motion = (
            f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=0x0c0906,"
            f"fps=25,trim=duration={seconds:.3f},setpts=PTS-STARTPTS"
        )
    vf = motion
    if darken > 0:
        vf += f",eq=brightness=-{darken}:saturation={max(0.5, 1.0 - darken)}"
    vf += ",format=yuv420p"
    run_ffmpeg([
        "-loop", "1", "-i", str(still), "-vf", vf, "-t", f"{seconds:.3f}",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-y", str(out),
    ])


def export_aspect(storyboard: dict, width: int, height: int, label: str) -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    windows = scene_windows(storyboard)
    end_start, end_end = end_card_window(storyboard)
    total = film_duration(storyboard)
    work = OUT / f"_work_{label}"
    work.mkdir(parents=True, exist_ok=True)
    clip_paths: list[Path] = []

    # Opening title (first 3 s of scene 1).
    s1 = windows[0]
    title_dur = min(3.0, s1.duration_s)
    rest = s1.duration_s - title_dur
    title_png = work / "title.png"
    _card(title_png, width, height, [
        ("THE SACRIFICE OF HASHENGE", max(40, width // 28), (232, 213, 163)),
        ("1541-1543  |  Ethiopia", max(22, width // 50), (196, 184, 150)),
        ("Crossroads of Courage", max(20, width // 55), (154, 139, 110)),
    ])
    title_mp4 = work / "title.mp4"
    _still_clip(title_png, title_mp4, title_dur, width, height)
    clip_paths.append(title_mp4)

    if rest > 0.05:
        p = work / "scene_01_rest.mp4"
        _still_clip(_still_for("scene_01", label), p, rest, width, height, darken=0.12)
        clip_paths.append(p)

    for w in windows[1:]:
        still = _still_for(w.scene_id, label)
        if not still.exists():
            raise FileNotFoundError(still)
        p = work / f"{w.scene_id}.mp4"
        exact = w.scene_id in {"scene_05", "scene_06"}
        _still_clip(still, p, w.duration_s, width, height, zoom=not exact)
        clip_paths.append(p)

    end_png = work / "end.png"
    end = storyboard["end_card"]
    lines_en = end["text_en"].split("\n")
    _card(end_png, width, height, [
        (lines_en[0], max(36, width // 30), (232, 213, 163)),
        (lines_en[1] if len(lines_en) > 1 else "", max(18, width // 55), (196, 184, 150)),
        (end["disclosure_en"], max(16, width // 60), (154, 139, 110)),
    ])
    end_mp4 = work / "end.mp4"
    _still_clip(end_png, end_mp4, end_end - end_start, width, height)
    clip_paths.append(end_mp4)

    list_file = work / "list.txt"
    list_file.write_text("".join(f"file '{p.resolve().as_posix()}'\n" for p in clip_paths), encoding="utf-8")
    silent = work / "video_silent.mp4"
    try:
        run_ffmpeg(["-f", "concat", "-safe", "0", "-i", str(list_file), "-c", "copy", "-y", str(silent)])
    except Exception:
        run_ffmpeg(["-f", "concat", "-safe", "0", "-i", str(list_file),
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-y", str(silent)])

    out = OUT / f"heritage_short_{label}.mp4"
    cues = _parse_srt(SRT)
    fontsize = 28 if width >= 1600 else 36  # larger type on vertical for readability
    if height > width:
        fontsize = 34
    burn = _burn_subtitles_filter(cues, fontsize, work / "subs")
    # Burn English subtitles into the picture so every player shows them.
    run_ffmpeg([
        "-i", str(silent), "-i", str(RADIO),
        "-vf", burn,
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
        "-t", f"{total:.3f}",
        "-movflags", "+faststart", "-y", str(out),
    ])
    (OUT / f"heritage_short_{label}.srt").write_bytes(SRT.read_bytes())

    meta = {
        "status": "provisional",
        "label": label,
        "width": width,
        "height": height,
        "duration_s": total,
        "audio": str(RADIO),
        "subtitles": str(SRT),
        "subtitles_burned_in": True,
        "stills": {
            k: ({sk: str(sv) for sk, sv in v.items()} if isinstance(v, dict) else str(v))
            for k, v in SCENE_STILLS.items()
        },
        "responsive": {"pc": "16x9", "social": "9x16"},
        "note": "Provisional export from licensed stills. Not the final Stage 3 cinematic film.",
        "human_reviews_pending": ["amharic_narration", "original_score", "character_keyframes"],
    }
    (OUT / f"heritage_short_{label}.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return out


def main() -> int:
    if not RADIO.exists():
        print("Missing radio cut. Run: python -m pipeline radio-cut")
        return 1
    storyboard = load_json(STORYBOARD)
    paths = []
    for label, w, h in (("16x9", 1920, 1080), ("9x16", 1080, 1920)):
        print(f"Exporting {label}...")
        paths.append(export_aspect(storyboard, w, h, label))
        print(f"  -> {paths[-1]}")
    print(json.dumps({"status": "provisional", "outputs": [str(p) for p in paths]}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
