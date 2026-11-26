"""Stage: music.

Phase 1 uses a PLACEHOLDER: a quiet, slowly pulsing drone synthesised locally by FFmpeg from sine tones
(an A-minor chord, 220-440 Hz). No AI model and no third-party recording, so there is nothing to license. The original
AI-generated score (ACE-Step) replaces it in Phase 2.

The output is cached by its recipe and duration.
"""

from __future__ import annotations

from pathlib import Path

from pipeline.cache import is_fresh, stable_hash, write_meta
from pipeline.config import ROOT
from pipeline.media import run_ffmpeg

MUSIC_DIR = ROOT / "outputs" / "music"
PLACEHOLDER_RECIPE = {
    "kind": "placeholder_drone",
    # A-minor chord in the mid range (A3, C4, E4, A4). The first version used 110-220 Hz, which laptop
    # speakers and earbuds barely reproduce, so the bed sounded silent although it measured -19 dBFS.
    "tones_hz": [220.0, 261.63, 329.63, 440.0],
    "tremolo_hz": 0.15,
    "level": 1.0,  # FFmpeg's sine source is generated at low amplitude; 0.12 left the bed at about -49 dBFS
    "fade_s": 3.0,
    "sample_rate": 48000,
    "channels": 2,
}


def placeholder_music(duration_s: float, out_dir: Path = MUSIC_DIR, ffmpeg: str | None = None) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / "placeholder_drone.wav"
    key = stable_hash({**PLACEHOLDER_RECIPE, "duration_s": round(duration_s, 3)})
    if is_fresh(target, key):
        return target
    r = PLACEHOLDER_RECIPE
    inputs = []
    for f in r["tones_hz"]:
        inputs += ["-f", "lavfi", "-i", f"sine=frequency={f}:sample_rate={r['sample_rate']}:duration={duration_s}"]
    n = len(r["tones_hz"])
    fade_out_start = max(0.0, duration_s - r["fade_s"])
    graph = (
        "".join(f"[{i}:a]" for i in range(n))
        + f"amix=inputs={n}:normalize=1,tremolo=f={r['tremolo_hz']}:d=0.4,"
        f"volume={r['level']},afade=t=in:d={r['fade_s']},afade=t=out:st={fade_out_start}:d={r['fade_s']},"
        f"aformat=sample_rates={r['sample_rate']}:channel_layouts=stereo[out]"
    )
    run_ffmpeg([*inputs, "-filter_complex", graph, "-map", "[out]", "-y", str(target)], ffmpeg)
    write_meta(target, key, {"recipe": r, "duration_s": duration_s, "ai_generated": False,
                             "note": "Phase 1 placeholder; replaced by the ACE-Step score in Phase 2"})
    return target
