"""Local .env configuration: parsing, precedence over real environment variables, and secret handling."""

from pipeline.config import FREE_NEURONS_PER_DAY, load_settings, merged_environment, parse_env_file


def test_parse_env_file_handles_comments_blanks_and_quotes(tmp_path):
    env = tmp_path / ".env"
    env.write_text(
        "# a comment\n"
        "\n"
        "CLOUDFLARE_ACCOUNT_ID=abc123\n"
        'CLOUDFLARE_API_TOKEN="quoted-token"\n'
        "SPACED = value with spaces \n"
        "NO_EQUALS_LINE\n",
        encoding="utf-8",
    )
    values = parse_env_file(env)
    assert values == {
        "CLOUDFLARE_ACCOUNT_ID": "abc123",
        "CLOUDFLARE_API_TOKEN": "quoted-token",
        "SPACED": "value with spaces",
    }


def test_missing_env_file_yields_no_values(tmp_path):
    assert parse_env_file(tmp_path / "absent.env") == {}


def test_real_environment_overrides_the_env_file(tmp_path):
    env = tmp_path / ".env"
    env.write_text("DAILY_NEURON_LIMIT=500\n", encoding="utf-8")
    merged = merged_environment(env_file=env, env={"DAILY_NEURON_LIMIT": "2000"})
    assert merged["DAILY_NEURON_LIMIT"] == "2000"


def test_defaults_when_nothing_is_set(tmp_path):
    settings = load_settings(env={}, env_file=tmp_path / "absent.env")
    assert settings.daily_neuron_limit == FREE_NEURONS_PER_DAY == 10_000
    assert settings.max_retries == 3
    assert not settings.has_cloudflare_credentials()


def test_credentials_are_read_from_the_env_file(tmp_path):
    env = tmp_path / ".env"
    env.write_text("CLOUDFLARE_ACCOUNT_ID=acct\nCLOUDFLARE_API_TOKEN=tok\n", encoding="utf-8")
    settings = load_settings(env={}, env_file=env)
    assert settings.has_cloudflare_credentials()
    assert settings.cloudflare_account_id == "acct"


def test_repr_never_shows_the_token(tmp_path):
    settings = load_settings(env={"CLOUDFLARE_API_TOKEN": "super-secret-value", "CLOUDFLARE_ACCOUNT_ID": "acct"},
                             env_file=tmp_path / "absent.env")
    text = repr(settings)
    assert "super-secret-value" not in text
    assert "<set>" in text


def test_invalid_daily_limit_is_rejected(tmp_path):
    import pytest
    with pytest.raises(ValueError, match="DAILY_NEURON_LIMIT"):
        load_settings(env={"DAILY_NEURON_LIMIT": "0"}, env_file=tmp_path / "absent.env")


def test_env_file_is_git_ignored():
    from pathlib import Path
    gitignore = (Path(__file__).resolve().parent.parent / ".gitignore").read_text(encoding="utf-8")
    assert ".env" in gitignore.splitlines()
    assert "!.env.example" in gitignore.splitlines()


def test_config_check_prints_presence_but_never_the_secret(monkeypatch, capsys, tmp_path):
    from pipeline import config

    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "SECRET-TOKEN-SHOULD-NOT-PRINT")
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "ACCOUNT-ID-SHOULD-NOT-PRINT")
    monkeypatch.setattr(config, "DEFAULT_ENV_FILE", tmp_path / "absent.env")
    code = config.main()
    out = capsys.readouterr().out
    assert code == 0
    assert "SECRET-TOKEN-SHOULD-NOT-PRINT" not in out
    assert "ACCOUNT-ID-SHOULD-NOT-PRINT" not in out
    assert "Cloudflare API token:  set" in out
