"""Phase 1 radio-cut pipeline: timeline, narration caching, subtitles, and a real FFmpeg assembly."""

import copy
import io
import json
import wave

import numpy as np
import pytest

from pipeline import narration as narr
from pipeline.assemble import build_timeline, radio_cut, radio_cut_filter, srt_time, subtitle_cues
from pipeline.media import FFmpegNotFound, find_ffmpeg, measure_loudness, wav_duration
from pipeline.providers.tts_provider import SpeechResult
from pipeline.timeline import end_card_window, film_duration, scene_windows
from pipeline.validate import ROOT, load_json


@pytest.fixture
def storyboard():
    return load_json(ROOT / "storyboard.json")


def tone_wav(path, seconds=3.0, rate=24000, freq=220.0):
    t = np.arange(int(seconds * rate)) / rate
    pcm = (0.3 * np.sin(2 * np.pi * freq * t) * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(pcm.tobytes())
    return path


def test_scene_windows_are_contiguous_and_end_before_the_end_card(storyboard):
    windows = scene_windows(storyboard)
    assert [w.scene_id for w in windows] == [s["id"] for s in storyboard["scenes"]]
    for a, b in zip(windows, windows[1:]):
        assert a.end_s == pytest.approx(b.start_s)
    card_start, card_end = end_card_window(storyboard)
    assert windows[-1].end_s == pytest.approx(card_start)
    assert card_end == pytest.approx(film_duration(storyboard))


def test_editing_one_scene_changes_only_that_scenes_cache_key(storyboard, tmp_path):
    before = {p.scene_id: p.input_hash for p in narr.plan(storyboard, out_dir=tmp_path)}
    edited = copy.deepcopy(storyboard)
    edited["scenes"][2]["narration_am"] += " "
    after = {p.scene_id: p.input_hash for p in narr.plan(edited, out_dir=tmp_path)}
    changed = [sid for sid in before if before[sid] != after[sid]]
    assert changed == [storyboard["scenes"][2]["id"]]


def test_voice_change_invalidates_every_scene(storyboard, tmp_path):
    a = {p.scene_id: p.input_hash for p in narr.plan(storyboard, voice="Charon", out_dir=tmp_path)}
    b = {p.scene_id: p.input_hash for p in narr.plan(storyboard, voice="Gacrux", out_dir=tmp_path)}
    assert all(a[s] != b[s] for s in a)


class FakeTTS:
    def __init__(self):
        self.calls = []

    def synthesize(self, text, voice):
        self.calls.append(text)
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(b"\x00\x00" * 48000)
        return SpeechResult(buf.getvalue(), 2.0, 24000, 1, 2, 0.5, 200, {"promptTokenCount": 10}, True, {})


def test_plan_mode_never_calls_the_provider(storyboard, tmp_path):
    client = FakeTTS()
    rows = narr.run(storyboard, client, generate=False, out_dir=tmp_path, runs_path=tmp_path / "runs.jsonl")
    assert client.calls == []
    assert {r["status"] for r in rows} == {"would_generate"}


def test_generate_then_rerun_reuses_cache_and_only_regenerates_the_edited_scene(storyboard, tmp_path):
    runs = tmp_path / "runs.jsonl"
    client = FakeTTS()
    first = narr.run(storyboard, client, generate=True, out_dir=tmp_path, runs_path=runs, sleep=lambda s: None)
    assert {r["status"] for r in first} == {"generated"}
    assert len(client.calls) == len(storyboard["scenes"])

    client2 = FakeTTS()
    second = narr.run(storyboard, client2, generate=True, out_dir=tmp_path, runs_path=runs, sleep=lambda s: None)
    assert {r["status"] for r in second} == {"reused"} and client2.calls == []

    edited = copy.deepcopy(storyboard)
    edited["scenes"][3]["narration_am"] += " "
    client3 = FakeTTS()
    third = narr.run(edited, client3, generate=True, out_dir=tmp_path, runs_path=runs, sleep=lambda s: None)
    assert [r["scene_id"] for r in third if r["status"] == "generated"] == [edited["scenes"][3]["id"]]
    assert len(client3.calls) == 1
    records = [json.loads(l) for l in runs.read_text(encoding="utf-8").splitlines()]
    assert len(records) == len(storyboard["scenes"]) + 1  # one log line per real call, none for reuse


def test_adopted_wav_counts_as_fresh_for_identical_inputs(storyboard, tmp_path):
    scene = storyboard["scenes"][0]
    src = tone_wav(tmp_path / "src.wav", seconds=1.0)
    narr.adopt_existing(scene["id"], scene["narration_am"], src, "Charon", "test", out_dir=tmp_path / "n")
    found = narr.available_narration(storyboard, out_dir=tmp_path / "n")
    assert list(found) == [scene["id"]]
    assert found[scene["id"]]["human_review"] == "pending"


def test_srt_time_format():
    assert srt_time(0) == "00:00:00,000"
    assert srt_time(83.4567) == "00:01:23,457"


def test_subtitles_follow_narration_and_never_overrun_the_scene(storyboard, tmp_path):
    first = storyboard["scenes"][0]["id"]
    entries = build_timeline(storyboard, {first: {"path": tmp_path / "x.wav", "duration_s": 6.0,
                                                  "human_review": "pending"}})
    cues = subtitle_cues(entries)
    assert len(cues) == len(storyboard["scenes"])
    start, end, text = cues[0]
    assert start == pytest.approx(0.4) and end == pytest.approx(0.4 + 6.0 + 0.3)
    for (a, b, _), e in zip(cues, entries):
        assert a < b <= e.scene_end_s


def test_filter_graph_ducks_and_normalises():
    graph = radio_cut_filter([400, 15000], 90.0)
    assert "sidechaincompress" in graph
    assert "apad=whole_dur=90.0" in graph  # regression: keeps the music going after the narration ends
    assert "adelay=400:all=1" in graph and "adelay=15000:all=1" in graph
    assert "amix=inputs=2" in graph


def test_filter_graph_without_narration_is_music_only():
    graph = radio_cut_filter([], 90.0)
    assert "sidechaincompress" not in graph and "atrim=0:90.0" in graph


def _ffmpeg_available():
    try:
        find_ffmpeg()
        return True
    except FFmpegNotFound:
        return False


@pytest.mark.skipif(not _ffmpeg_available(), reason="FFmpeg not installed")
def test_real_radio_cut_has_film_length_target_loudness_and_preview_status(storyboard, tmp_path):
    from pipeline.music import placeholder_music
    scenes = storyboard["scenes"]
    narration = {
        scenes[0]["id"]: {"path": tone_wav(tmp_path / "a.wav", 5.0), "duration_s": 5.0, "human_review": "pending"},
        scenes[1]["id"]: {"path": tone_wav(tmp_path / "b.wav", 4.0, freq=330), "duration_s": 4.0,
                          "human_review": "approved"},
    }
    music = placeholder_music(film_duration(storyboard), out_dir=tmp_path / "music")
    report = radio_cut(storyboard, narration, music, out_dir=tmp_path / "cut")
    wav = tmp_path / "cut" / "radio_cut.wav"
    assert wav_duration(wav) == pytest.approx(film_duration(storyboard), abs=0.1)
    loud = measure_loudness(wav)
    assert loud["integrated_lufs"] == pytest.approx(-16.0, abs=1.5)
    assert loud["true_peak_dbtp"] <= -1.0
    assert report["status"] == "preview"  # scenes missing, and one narration still pending review
    assert report["narration_not_approved"] == [scenes[0]["id"]]
    assert report["loudness_normalisation"]["normalization_type"] == "constant_gain_with_limiter"
    # Regression: the music must continue after the narration ends (it was silent before the apad fix),
    # and it must sit below the narration.
    voiced = _rms_db(wav, 1.0, 5.0)
    music_only = _rms_db(wav, 40.0, 50.0)
    assert music_only > -45.0, f"music missing in a music-only stretch ({music_only:.1f} dBFS)"
    assert music_only < voiced - 6.0, "music should sit clearly below the narration"


def _rms_db(path, a, b):
    with wave.open(str(path), "rb") as w:
        r = w.getframerate(); w.setpos(int(a * r))
        x = np.frombuffer(w.readframes(int((b - a) * r)), dtype=np.int16).astype(np.float32) / 32768
    return 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-9)
    assert (tmp_path / "cut" / "subtitles_en.srt").read_text(encoding="utf-8").startswith("1\n00:00:00,400")


@pytest.mark.skipif(not _ffmpeg_available(), reason="FFmpeg not installed")
def test_placeholder_music_is_in_the_range_small_speakers_reproduce(tmp_path):
    # Regression: a 110 Hz drone measured -19 dBFS but sounded silent on laptop speakers.
    from pipeline.music import placeholder_music
    path = placeholder_music(10.0, out_dir=tmp_path)
    with wave.open(str(path), "rb") as w:
        r, ch = w.getframerate(), w.getnchannels()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32).reshape(-1, ch).mean(axis=1)
    seg = x[int(4 * r):int(6 * r)]
    spec = np.abs(np.fft.rfft(seg * np.hanning(len(seg)))) ** 2
    freqs = np.fft.rfftfreq(len(seg), 1 / r)
    share_audible = spec[freqs >= 200].sum() / spec.sum()
    assert share_audible > 0.9, f"only {share_audible:.0%} of the energy is at 200 Hz or above"
