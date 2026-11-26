"""Shared media helpers: locating FFmpeg, running it, and reading WAV durations.

FFmpeg is located in this order: the FFMPEG environment variable, the PATH, then the winget links folder
(where `winget install Gyan.FFmpeg` puts it on Windows, which an already-open shell may not have on PATH).
"""

from __future__ import annotations

import os
import shutil
import subprocess
import wave
from pathlib import Path


class FFmpegNotFound(RuntimeError):
    pass


class FFmpegFailed(RuntimeError):
    pass


def find_ffmpeg() -> str:
    candidates = [os.environ.get("FFMPEG"), shutil.which("ffmpeg")]
    local = os.environ.get("LOCALAPPDATA")
    if local:
        candidates.append(str(Path(local) / "Microsoft" / "WinGet" / "Links" / "ffmpeg.exe"))
    for c in candidates:
        if c and Path(c).exists():
            return c
    raise FFmpegNotFound("FFmpeg not found. Install it (e.g. `winget install Gyan.FFmpeg`) or set FFMPEG.")


def run_ffmpeg(args: list[str], ffmpeg: str | None = None) -> str:
    """Run FFmpeg with the given arguments. Returns stderr (FFmpeg reports there). Raises FFmpegFailed."""
    exe = ffmpeg or find_ffmpeg()
    proc = subprocess.run([exe, "-hide_banner", "-nostdin", *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        raise FFmpegFailed(f"ffmpeg exited {proc.returncode}: {proc.stderr[-1500:]}")
    return proc.stderr


def wav_duration(path: Path) -> float:
    with wave.open(str(path), "rb") as w:
        return w.getnframes() / float(w.getframerate())


def measure_loudness(path: Path, ffmpeg: str | None = None) -> dict:
    """Integrated loudness (LUFS) and true peak (dBTP) from FFmpeg's ebur128 filter."""
    err = run_ffmpeg(["-i", str(path), "-af", "ebur128=peak=true", "-f", "null", "-"], ffmpeg)
    summary = err[err.rfind("Summary:"):] if "Summary:" in err else err
    result = {}
    for line in summary.splitlines():
        line = line.strip()
        if line.startswith("I:"):
            result["integrated_lufs"] = float(line.split()[1])
        elif line.startswith("Peak:"):
            result["true_peak_dbtp"] = float(line.split()[1])
    return result
