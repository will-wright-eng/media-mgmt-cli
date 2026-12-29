import pytest
from typer.testing import CliRunner

from mgmt.app import app
from mgmt.config import get_log_level


@pytest.fixture
def config_file(tmp_path, monkeypatch, mocker):
    path = tmp_path / "config"
    mocker.patch("mgmt.config.CONFIG_PATH", str(path))
    mocker.patch("mgmt.app.aws.get_bucket_list", return_value=["bucket"])
    mocker.patch.dict("os.environ")
    for key in ("BUCKET", "OBJECT_PREFIX", "LOCAL_DIR", "COMPLETED_DIR", "LOG_LEVEL"):
        monkeypatch.delenv(f"MGMT_{key}", raising=False)
    return path


def test_log_level_precedence(config_file, monkeypatch) -> None:
    assert get_log_level() == "INFO"
    config_file.write_text("MGMT_LOG_LEVEL=ERROR\n")
    assert get_log_level() == "ERROR"
    monkeypatch.setenv("MGMT_LOG_LEVEL", "DEBUG")
    assert get_log_level() == "DEBUG"


def test_config_replaces_invalid_level_and_survives_abort(config_file) -> None:
    original = "MGMT_BUCKET=bucket\nMGMT_LOG_LEVEL=bogus\n"
    config_file.write_text(original)

    aborted = CliRunner().invoke(app, ["config"], input="y\nbucket\n")
    assert aborted.exit_code == 1
    assert config_file.read_text() == original

    saved = CliRunner().invoke(app, ["config"], input="y\n\nprefix\n/media\ndone\n\n")
    assert saved.exit_code == 0, saved.output
    assert "MGMT_LOG_LEVEL=INFO\n" in config_file.read_text()
