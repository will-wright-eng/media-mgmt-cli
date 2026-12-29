import logging
import os
import re
from pathlib import Path
from typing import Any

from mgmt.log import parse_log_level

CONFIG_PATH = "~/.config/mgmt/config"


def read_dotenv(dotenv_path: Path) -> dict[str, str]:
    """Parse a .env file without modifying the environment."""
    values: dict[str, str] = {}
    if not dotenv_path.exists():
        return values

    with dotenv_path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            # Skip empty lines and comments
            if not line or line.startswith("#"):
                continue

            # Parse KEY=VALUE format
            # Handle quoted values (single or double quotes)
            match = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$", line)
            if match:
                key = match.group(1)
                value = match.group(2).strip()

                # Remove surrounding quotes if present
                if (value.startswith('"') and value.endswith('"')) or (
                    value.startswith("'") and value.endswith("'")
                ):
                    value = value[1:-1]

                values.setdefault(key, value)

    return values


def load_dotenv(dotenv_path: Path) -> None:
    """Load a .env file into the environment, keeping variables already set."""
    for key, value in read_dotenv(dotenv_path).items():
        os.environ.setdefault(key, value)


def get_log_level() -> str:
    saved = read_dotenv(Path(CONFIG_PATH).expanduser())
    return os.getenv("MGMT_LOG_LEVEL") or saved.get("MGMT_LOG_LEVEL") or "INFO"


def set_key(dotenv_path: Path, key: str, value: str) -> None:
    """Set or update a key-value pair in a .env file.

    This is a pure Python implementation that replaces python-dotenv.

    Args:
        dotenv_path: Path to the .env file
        key: The key to set
        value: The value to set
    """
    lines: list[str] = []
    key_found = False

    # Read existing file if it exists
    if dotenv_path.exists():
        with dotenv_path.open(encoding="utf-8") as f:
            for line in f:
                # Check if this line contains the key we're updating
                match = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$", line.strip())
                if match and match.group(1) == key:
                    # Replace the existing line
                    lines.append(f"{key}={value}\n")
                    key_found = True
                else:
                    # Keep the original line
                    lines.append(line)

    # If key wasn't found, append it
    if not key_found:
        lines.append(f"{key}={value}\n")

    # Write back to file
    with dotenv_path.open("w", encoding="utf-8") as f:
        f.writelines(lines)


class Config:
    def __init__(self, logger: logging.Logger | None = None) -> None:
        """Initialize the Config class.

        Args:
            logger: Optional logger instance. If None, uses module-level logger.
                   Allows dependency injection for testing.
        """
        self.logger = logger or logging.getLogger(__name__)
        self.dotenv_path = Path(CONFIG_PATH).expanduser()
        self.path = self.dotenv_path.parent
        self.path.mkdir(parents=True, exist_ok=True)
        self.keys_dict: dict[str, dict[str, Any]] = {
            "aws_bucket": {"name": "MGMT_BUCKET", "note": "storage bucket in aws"},
            "object_prefix": {
                "name": "MGMT_OBJECT_PREFIX",
                "note": "prefix added to storage blob",
            },
            "local_dir": {
                "name": "MGMT_LOCAL_DIR",
                "note": "full path to media dir on local machine",
            },
            "completed_dir": {
                "name": "MGMT_COMPLETED_DIR",
                "note": "directory to move files after successful upload (optional, defaults to ./completed)",
            },
            "log_level": {
                "name": "MGMT_LOG_LEVEL",
                "note": "file logging level: DEBUG, INFO, WARNING, ERROR, CRITICAL",
                "default": "INFO",
                "parse": parse_log_level,
            },
        }
        self.keys: list[str] = [
            ele.get("name") or "" for key, ele in self.keys_dict.items()
        ]
        if not self.check_exists():
            self.logger.error("config file not found")
            self.logger.info(f"check config file exists: {self.check_exists()!s}")
            self.logger.info(f"dotenv_path: {self.dotenv_path!s}")
            self.configs = None
        else:
            self.configs = self.get_configs()

    def load_env(self) -> None:
        """Load environment variables from the config file."""
        load_dotenv(dotenv_path=self.dotenv_path)

    def log_current_config(self) -> None:
        """Log the current configuration to the logger."""
        if self.dotenv_path.is_file():
            with self.dotenv_path.open() as f:
                self.logger.info(f"Current configuration:\n{f.read()}")

    def print_current_config(self) -> None:
        """Print the current configuration to stdout."""
        if self.dotenv_path.is_file():
            with self.dotenv_path.open() as f:
                print(f"Current configuration:\n{f.read()}")

    def get_configs(self) -> dict[str, str | None] | None:
        """Get the current configuration as a dictionary"""
        if self.dotenv_path.is_file():
            self.load_env()
            configs = {key: os.getenv(key) for key in self.keys}
        return configs

    def set_key(self, key: str, value: str) -> None:
        """Set a configuration key-value pair"""
        set_key(self.dotenv_path, key, value)

    def update_config(self, atts_dict: dict[str, str]) -> None:
        """Update multiple configuration values"""
        for key, value in atts_dict.items():
            self.set_key(key, value)

    def check_exists(self) -> bool:
        """Check if the configuration file exists"""
        return self.dotenv_path.is_file()

    def write_env_vars(self, env_vars: dict[str, str]) -> None:
        """Write environment variables to the config file"""
        with self.dotenv_path.open(mode="w") as f:
            for key, value in env_vars.items():
                f.write(f"{key}={value}\n")
