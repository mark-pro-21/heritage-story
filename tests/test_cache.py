"""Cache freshness: an output is reused only if its recorded input hash matches the current inputs."""

from pipeline.cache import is_fresh, meta_path, read_meta, stable_hash, write_meta


def test_hash_ignores_key_order():
    assert stable_hash({"a": 1, "b": 2}) == stable_hash({"b": 2, "a": 1})


def test_hash_changes_when_an_input_changes():
    base = {"prompt": "a ship on the sea", "seed": 1001}
    assert stable_hash(base) != stable_hash({**base, "seed": 1002})
    assert stable_hash(base) != stable_hash({**base, "prompt": "a ship on the sea."})


def test_amharic_text_hashes_consistently():
    # Amharic is hashed as UTF-8 without ASCII escaping, so the hash is stable across machines.
    text = {"narration_am": "ክርስቶፈር ዳ ጋማ"}
    assert stable_hash(text) == stable_hash({"narration_am": "ክርስቶፈር ዳ ጋማ"})
    assert stable_hash(text) != stable_hash({"narration_am": "ክርስቶፈር ዳ ጋማ "})


def test_missing_output_is_not_fresh(tmp_path):
    output = tmp_path / "shot_01.mp4"
    assert not is_fresh(output, "abc")


def test_output_with_matching_hash_is_fresh(tmp_path):
    output = tmp_path / "shot_01.mp4"
    output.write_bytes(b"video bytes")
    write_meta(output, "abc", {"seed": 1001})
    assert is_fresh(output, "abc")


def test_changed_input_hash_makes_output_stale(tmp_path):
    output = tmp_path / "shot_01.mp4"
    output.write_bytes(b"video bytes")
    write_meta(output, "abc")
    assert not is_fresh(output, "def")


def test_output_without_sidecar_is_not_fresh(tmp_path):
    output = tmp_path / "shot_01.mp4"
    output.write_bytes(b"video bytes")
    assert not is_fresh(output, "abc")


def test_empty_output_is_not_fresh(tmp_path):
    output = tmp_path / "shot_01.mp4"
    output.write_bytes(b"")
    write_meta(output, "abc")
    assert not is_fresh(output, "abc")


def test_corrupt_sidecar_is_treated_as_missing(tmp_path):
    output = tmp_path / "shot_01.mp4"
    output.write_bytes(b"video bytes")
    meta_path(output).write_text("{not json", encoding="utf-8")
    assert read_meta(output) is None
    assert not is_fresh(output, "abc")


def test_sidecar_name_is_next_to_output(tmp_path):
    output = tmp_path / "shot_01.mp4"
    assert meta_path(output) == tmp_path / "shot_01.mp4.meta.json"
