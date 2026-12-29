import json
import logging
import re
import sys
import time
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

import typer
from rich import box
from rich.console import Console
from rich.table import Table
from typer import echo

from mgmt.aws import AwsStorageMgmt
from mgmt.config import Config, load_dotenv
from mgmt.files import FileManager
from mgmt.log import LOG_LEVELS, get_log_file_path, setup_logging
from mgmt.utils import check_selection, get_restore_status_short

# Load just the logging setting before initializing logging at application startup.
load_dotenv(Path("~/.config/mgmt/config").expanduser(), keys={"MGMT_LOG_LEVEL"})
setup_logging()

# Create module-level logger for app.py
logger = logging.getLogger(__name__)

app = typer.Typer(add_completion=False)

# Create AWS instance with logger (will be passed to Config and FileManager)
aws_logger = logging.getLogger("mgmt.aws")
aws = AwsStorageMgmt(logger=aws_logger)


def build_search_results_table(
    s3_matches: list[str],
) -> tuple[Table, dict[int, str]]:
    table = Table(title="AWS S3 Search Matches", box=box.SIMPLE)
    table.add_column("#", style="cyan")
    table.add_column("StorageClass", style="green")
    table.add_column("LastModified")
    table.add_column("Object Key", style="magenta")
    table.add_column("Restore")
    table.add_column("GBs")
    options_map: dict[int, str] = {}

    for i, file_name in enumerate(s3_matches):
        try:
            resp = aws.get_obj_head(file_name)
            storage_class = resp.get("StorageClass", "STANDARD")
            last_modified = resp.get("LastModified", "")
            restore_status = get_restore_status_short(resp.get("Restore"))
            content_length = resp.get("ContentLength")
            content_length_gb = round(int(content_length or 0) / (1024**3), 2)

            table.add_row(
                str(i),
                storage_class,
                str(last_modified).split(" ")[0],
                file_name,
                str(restore_status),
                str(content_length_gb),
            )
            options_map[i] = file_name
        except Exception as e:
            echo(f"An error occurred while getting metadata: {e}", err=True)

    return table, options_map


def display_action_menu() -> int:
    echo("\nWhat would you like to do?")
    echo("[1] Download file")
    echo("[2] Delete file")
    echo("[3] Check status")
    echo("[4] Exit")

    while True:
        try:
            choice = typer.prompt("Select action", type=int)
            if 1 <= choice <= 4:
                return choice
            echo("Invalid selection. Please choose 1-4.", err=True)
        except ValueError:
            echo("Invalid input. Please enter a number.", err=True)


def handle_download_action(options: dict[int, str]) -> None:
    file_idx = typer.prompt("Which file? [option #]", type=int)

    if not check_selection(file_idx, list(options.keys())):
        echo("Invalid selection.", err=True)
        return

    aws.download(object_name=options[file_idx])


def handle_status_action(options: dict[int, str]) -> None:
    file_idx = typer.prompt("Which file? [option #]", type=int)

    if not check_selection(file_idx, list(options.keys())):
        echo("Invalid selection.", err=True)
        return

    aws.get_obj_head(object_name=options[file_idx])
    echo(json.dumps(aws.obj_head, indent=4, sort_keys=True, default=str))


def handle_delete_action(options: dict[int, str]) -> None:
    file_idx = typer.prompt("Which file to delete? [option #]", type=int)

    if not check_selection(file_idx, list(options.keys())):
        echo("Invalid selection.", err=True)
        return

    filename = options[file_idx]
    try:
        metadata = aws.get_obj_head(filename)
        content_length = metadata.get("ContentLength", 0)
        size_gb = float(content_length or 0) / (1024**3)
        echo(f"\nFile: {filename}")
        echo(f"Size: {size_gb:.2f} GB")
        echo(f"Storage: {metadata.get('StorageClass', 'STANDARD')}")
        echo(f"Modified: {metadata.get('LastModified', 'Unknown')}")
    except Exception as e:
        echo(f"Warning: Could not fetch metadata: {e}", err=True)

    if not typer.confirm(f"\nConfirm deletion of '{filename}'?", default=False):
        echo("Deletion cancelled.")
        return

    delete_confirmed_file(filename)


def delete_confirmed_file(filename: str) -> None:
    try:
        deleted = aws.delete_file(filename)
    except Exception as e:
        echo(f"An error occurred while deleting {filename}: {e}", err=True)
        raise typer.Exit(1) from e
    if deleted is False:
        echo(f"Failed to delete {filename} from S3", err=True)
        raise typer.Exit(1)
    echo(f"{filename} successfully deleted from S3")


def handle_action(action: int, options: dict[int, str]) -> None:
    if action == 1:
        handle_download_action(options)
    elif action == 2:
        handle_delete_action(options)
    elif action == 3:
        handle_status_action(options)
    else:
        echo("Invalid selection.", err=True)


def get_version() -> str:
    """Get the version from installed package or pyproject.toml"""
    try:
        # Try to get version from installed package
        return version("mgmt")
    except PackageNotFoundError:
        # Fallback: parse version from pyproject.toml
        pyproject_path = Path("pyproject.toml")
        if pyproject_path.exists():
            with pyproject_path.open(encoding="utf-8") as f:
                content = f.read()
                # Match version = "x.y.z" pattern
                match = re.search(
                    r'^version\s*=\s*["\']([^"\']+)["\']', content, re.MULTILINE
                )
                if match:
                    return match.group(1)
        return "unknown"


def version_callback(value: bool) -> None:
    """Callback function for version option"""
    if value:
        print(f"Media MGMT CLI Version: {get_version()}")
        raise typer.Exit()


@app.callback()
def common(
    ctx: typer.Context,
    version: bool = typer.Option(
        None,
        "--version",
        callback=version_callback,
        help="Show the version and exit.",
        is_eager=True,
    ),
) -> None:
    """Common callback for all commands."""


@app.command()
def upload(
    filename: str | None = typer.Argument(
        None, help="File or directory path to upload"
    ),
    all: bool = typer.Option(
        False, "--all", "-a", help="Upload all files in the current directory"
    ),
) -> None:
    """
    Uploads the specified file or directory to S3 with gzip compression.

    Either provide a filename/path as an argument, or use --all to upload all files in the current directory.
    """
    cwd = Path().resolve()
    files_created = []  # Compressed files created
    files_uploaded_successfully = []  # Compressed files successfully uploaded
    original_files_uploaded = []  # Original files/directories successfully uploaded
    skip_files = [".DS_Store"]

    try:
        if all:
            if filename:
                echo("Error: Cannot specify both filename and --all option", err=True)
                return
            echo("uploading all media objects to S3")
            for _file_or_dir in cwd.iterdir():
                if _file_or_dir.name not in skip_files:
                    echo()
                    echo("compressing...")
                    echo(str(_file_or_dir))
                    try:
                        file_created = aws.upload_target(_file_or_dir)
                        files_created.append(file_created)
                        files_uploaded_successfully.append(file_created)
                        original_files_uploaded.append(_file_or_dir)
                    except Exception as e:
                        echo(
                            f"An error occurred while uploading {_file_or_dir}: {e}",
                            err=True,
                        )
                        # Keep the compressed file for potential retry
        elif filename:
            target_path = cwd / filename
            if target_path.exists():
                echo()
                echo("file found, compressing...")
                echo(str(filename))
                try:
                    file_created = aws.upload_target(target_path)
                    files_created.append(file_created)
                    files_uploaded_successfully.append(file_created)
                    original_files_uploaded.append(target_path)
                except Exception as e:
                    echo(f"An error occurred while uploading {filename}: {e}", err=True)
                    # Keep the compressed file for potential retry
            else:
                echo("invalid file or directory")
                return
        else:
            echo(
                "Error: Must specify either a filename/path or use --all option",
                err=True,
            )
            return
    except Exception as e:
        echo(f"An error occurred while uploading: {e}", err=True)
    finally:
        # Move original files to completed directory after successful upload
        if original_files_uploaded:
            for original_file in original_files_uploaded:
                try:
                    completed_path = aws.move_to_completed(original_file)
                    if completed_path:
                        echo(f"Moved {original_file.name} to completed directory")
                    else:
                        echo(
                            f"Warning: Could not move {original_file.name} to completed directory",
                            err=True,
                        )
                except Exception as e:
                    echo(
                        f"Warning: Error moving {original_file.name} to completed directory: {e}",
                        err=True,
                    )
        # Only delete compressed files that were successfully uploaded
        if files_uploaded_successfully:
            for file in files_uploaded_successfully:
                try:
                    Path(file).unlink()
                except Exception as e:
                    echo(f"Warning: Could not delete {file}: {e}", err=True)
        # Log files that failed to upload (kept for retry)
        failed_files = [
            f for f in files_created if f not in files_uploaded_successfully
        ]
        if failed_files:
            echo(
                f"Note: Compressed files kept for retry: {', '.join(failed_files)}",
                err=True,
            )
    return


@app.command()
def search(keyword: str) -> None:
    """
    Searches for files that contain the specified keyword in their names

    Args:
        keyword (str): The keyword to search for in file names
    """
    location = "global"
    # FileManager will use module-level logger if not provided
    file_mgmt = FileManager()
    files_result = aws.get_files(location=location)
    if isinstance(files_result, tuple):
        local_files, s3_keys = files_result
    else:
        local_files = []
        s3_keys = []
    echo(f"\nSearching `{location}` for keyword `{keyword}`...")
    local_matches = [
        file for file in local_files if file_mgmt.keyword_in_string(keyword, file)
    ]
    s3_matches = [
        file for file in s3_keys if file_mgmt.keyword_in_string(keyword, file)
    ]

    echo(f"total matches found = {len(local_matches) + len(s3_matches)}")
    if len(local_matches + s3_matches) >= 1:
        echo("at least one match found\n")
        echo("Local File Matches")
        echo("\n".join(local_matches))
        echo()
        if not s3_matches:
            echo("No S3 matches found.")
            return

        console = Console()
        table, options_map = build_search_results_table(s3_matches)
        console.print(table)

        if not sys.stdin.isatty():
            return

        while True:
            action = display_action_menu()
            if action == 4:
                break
            handle_action(action, options_map)
    return


@app.command()
def download(filename: str) -> None:
    """
    Downloads the specified file from S3

    Args:
        filename (str): The name of the file to download.
    """
    # echo(f"Downloading {filename} from S3...")
    aws.download(object_name=filename)
    return


@app.command()
def status(filename: str) -> None:
    """
    Retrieves and prints the metadata of the specified file

    Args:
        filename (str): The name of the file to get the metadata for.
    """
    aws.get_obj_head(object_name=filename)
    echo(json.dumps(aws.obj_head, indent=4, sort_keys=True, default=str))
    return


@app.command()
def delete(filename: str) -> None:
    """
    Deletes the specified file from S3; requires confirmation

    Args:
        filename (str): The name of the file to delete.
    """
    aws.get_obj_head(object_name=filename)
    echo(json.dumps(aws.obj_head, indent=4, sort_keys=True, default=str))

    if not typer.confirm("Confirm deletion?", default=False):
        echo("Aborted.")
        return
    delete_confirmed_file(filename)


@app.command()
def ls(
    location: str = "global",
    relative: bool = typer.Option(
        False,
        "--relative",
        help="Hide the configured S3 prefix for comparison. Use full keys for other commands.",
    ),
) -> None:
    """List local files, S3 objects, or both (global)."""
    if location not in ("global", "local", "s3"):
        raise typer.BadParameter("Choose local, s3, or global", param_hint="--location")

    files = aws.get_files(location=location)
    local_files: list[str] = []
    s3_keys: list[str] = []
    if isinstance(files, tuple):
        local_files, s3_keys = files
    elif isinstance(files, list):
        if location == "local":
            local_files = files
        else:
            s3_keys = files

    if location in ("global", "local"):
        echo("--- local ---")
        for name in local_files:
            if Path(name).name != ".DS_Store":
                echo(name)

    if location in ("global", "s3"):
        echo("--- cloud ---")
        prefix = aws.object_prefix or ""
        if prefix and not prefix.endswith("/"):
            prefix += "/"
        for key in s3_keys:
            name = key.removeprefix(prefix) if relative else key
            if name and name.rsplit("/", 1)[-1] != ".DS_Store":
                echo(name)


def write_config(config: Config) -> None:
    """Write configuration interactively.

    Args:
        config: Config object
    """
    echo("aws buckets...")
    echo("\n".join(aws.get_bucket_list()))
    config.dotenv_path.unlink(missing_ok=True)
    config.dotenv_path.touch()
    echo()
    env_vars = {}
    config_dict = config.configs

    for val in config.keys_dict.values():
        key = val["name"]

        res_default = config_dict.get(key) if config_dict else None

        if res_default is None:
            res_default = val.get("default")
        while True:
            res = typer.prompt(
                f"{key} ({val.get('note')})", type=str, default=res_default
            )
            if key != "MGMT_LOG_LEVEL":
                break
            res = res.strip().upper()
            if res in LOG_LEVELS:
                break
            echo("Choose DEBUG, INFO, WARNING, ERROR, or CRITICAL.", err=True)
        env_vars[key] = res

    config.write_env_vars(env_vars)
    config.print_current_config()


@app.command()
def config() -> None:
    """
    Configures the application
    """
    # Config will use module-level logger if not provided
    config_logger = logging.getLogger("mgmt.config")
    config = Config(logger=config_logger)

    if config.check_exists():
        config.load_env()
        config.print_current_config()

        if typer.confirm("Would you like to overwrite these settings?", default=False):
            echo("Overwriting")
            write_config(config)
    else:
        write_config(config)

    echo("Configuration complete.")


@app.command()
def log(
    tail: int = typer.Option(
        0,
        "--tail",
        "-n",
        help="Show only the last N lines of the log file",
    ),
    follow: bool = typer.Option(
        False,
        "--follow",
        "-f",
        help="Follow the log file (like tail -f)",
    ),
) -> None:
    """
    Display the log file contents.

    Args:
        tail: Show only the last N lines (0 = show all)
        follow: Follow the log file for new entries (like tail -f)
    """
    log_file = get_log_file_path()

    if not log_file.exists():
        echo(f"Log file not found: {log_file}", err=True)
        raise typer.Exit(1)

    try:
        if follow:
            # Follow mode - continuously read new lines
            echo(f"Following log file: {log_file}")
            echo("Press Ctrl+C to stop\n")
            try:
                with log_file.open(encoding="utf-8") as f:
                    # Go to end of file
                    f.seek(0, 2)
                    while True:
                        line = f.readline()
                        if line:
                            echo(line.rstrip())
                        else:
                            time.sleep(0.1)  # Small delay to avoid busy waiting
            except KeyboardInterrupt:
                echo("\nStopped following log file.")
        elif tail > 0:
            # Show last N lines
            with log_file.open(encoding="utf-8") as f:
                lines = f.readlines()
                for line in lines[-tail:]:
                    echo(line.rstrip())
        else:
            # Show entire file
            with log_file.open(encoding="utf-8") as f:
                echo(f.read().rstrip())
    except Exception as e:
        echo(f"Error reading log file: {e}", err=True)
        raise typer.Exit(1) from None


def entry_point() -> None:
    """Entry point for the CLI application."""
    app()


if __name__ == "__main__":
    entry_point()
