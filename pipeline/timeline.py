"""Scene timeline derived from storyboard.json: the single source of timing for audio, subtitles and video.

Each scene's window is the sum of its shots' durations, in shot order. The end card follows the last shot.
"""

from __future__ import annotations

from dataclasses import dataclass

NARRATION_LEAD_IN_S = 0.4  # narration starts slightly after the scene cut


@dataclass(frozen=True)
class SceneWindow:
    scene_id: str
    start_s: float
    end_s: float

    @property
    def duration_s(self) -> float:
        return self.end_s - self.start_s

    @property
    def narration_start_s(self) -> float:
        return self.start_s + NARRATION_LEAD_IN_S


def scene_windows(storyboard: dict) -> list[SceneWindow]:
    """Windows in the order the shots appear. Scenes must be contiguous runs of shots."""
    windows: list[SceneWindow] = []
    t = 0.0
    current, start = None, 0.0
    seen = set()
    for shot in storyboard["shots"]:
        sid = shot["scene_id"]
        if sid != current:
            if current is not None:
                windows.append(SceneWindow(current, start, t))
            if sid in seen:
                raise ValueError(f"scene {sid} is split across non-adjacent shots")
            seen.add(sid)
            current, start = sid, t
        t += float(shot["duration_seconds"])
    if current is not None:
        windows.append(SceneWindow(current, start, t))
    return windows


def film_duration(storyboard: dict) -> float:
    return float(storyboard["project"]["duration_seconds"])


def end_card_window(storyboard: dict) -> tuple[float, float]:
    shots_end = sum(float(s["duration_seconds"]) for s in storyboard["shots"])
    return shots_end, shots_end + float(storyboard["end_card"]["duration_seconds"])
