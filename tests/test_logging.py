import os
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.mark.parametrize(
    ("config_level", "env_level", "expected"),
    [
        (None, None, ["INFO", "WARNING", "ERROR", "CRITICAL"]),
        ("DEBUG", None, ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]),
        ("warning", None, ["WARNING", "ERROR", "CRITICAL"]),
        ("DEBUG", "ERROR", ["ERROR", "CRITICAL"]),
        ("invalid", None, ["INFO", "WARNING", "ERROR", "CRITICAL"]),
    ],
)
def test_startup_log_level(
    tmp_path: Path,
    config_level: str | None,
    env_level: str | None,
    expected: list[str],
) -> None:
    config_dir = tmp_path / ".config" / "mgmt"
    config_dir.mkdir(parents=True)
    if config_level is not None:
        (config_dir / "config").write_text(
            f"MGMT_LOG_LEVEL={config_level}\n", encoding="utf-8"
        )
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(("AWS_", "MGMT_"))
    }
    env.update(
        HOME=str(tmp_path),
        USERPROFILE=str(tmp_path),
        AWS_ACCESS_KEY_ID="test",
        AWS_SECRET_ACCESS_KEY="test",
        AWS_DEFAULT_REGION="us-east-1",
        AWS_EC2_METADATA_DISABLED="true",
    )
    if env_level is not None:
        env["MGMT_LOG_LEVEL"] = env_level
    subprocess.run(
        [
            sys.executable,
            "-c",
            "import logging, mgmt; "
            "logger = logging.getLogger('mgmt.test'); "
            "[logger.log(level, 'level-test-' + logging.getLevelName(level)) "
            "for level in (10, 20, 30, 40, 50)]",
        ],
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )
    lines = (config_dir / "mgmt.log").read_text(encoding="utf-8").splitlines()
    assert [
        line.rsplit("level-test-", 1)[-1] for line in lines if "level-test-" in line
    ] == expected


@pytest.mark.parametrize(
    ("level_input", "stored"),
    [("\n", "INFO"), ("bad\ndebug\n", "DEBUG")],
)
def test_config_prompt_log_level(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    mocker,
    level_input: str,
    stored: str,
) -> None:
    from typer.testing import CliRunner

    from mgmt.app import app

    for key in list(os.environ):
        if key.startswith("MGMT_"):
            monkeypatch.delenv(key)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    mocker.patch("mgmt.app.aws.get_bucket_list", return_value=["test"])
    result = CliRunner().invoke(
        app, ["config"], input=f"test\nprefix\n{tmp_path}\ncompleted\n{level_input}"
    )
    assert result.exit_code == 0, result.output
    config = tmp_path / ".config" / "mgmt" / "config"
    assert f"MGMT_LOG_LEVEL={stored}\n" in config.read_text(encoding="utf-8")
