import json
import os
import subprocess
from pathlib import Path

versions = ["3.10", "3.11", "3.12", "3.13", "3.14", "3.15"]
suite = "tests"
base = os.environ.get("BASE_SHA")
if base and base != "0" * 40:
    diff = subprocess.check_output(
        ["git", "diff", "--name-only", "--no-renames", "-z", base, "HEAD"]
    )
    paths = set(os.fsdecode(diff).split("\0")) - {""}
    relevant = {
        path
        for path in paths
        if not path.startswith(("docs/", ".github/ISSUE_TEMPLATE/"))
        and path not in {"README.md", "LICENSE", ".github/PULL_REQUEST_TEMPLATE.md"}
    }
    if not relevant:
        suite = ""
    elif os.environ["GITHUB_EVENT_NAME"] == "pull_request":
        if relevant == {"tests/test_boto.py"} and Path("tests/test_boto.py").is_file():
            suite = "tests/test_boto.py"
        elif (
            "mgmt/aws.py" not in relevant
            and all(
                path.startswith("mgmt/") or path == "tests/test_commands.py"
                for path in relevant
            )
            and Path("tests/test_commands.py").is_file()
        ):
            suite = "tests/test_commands.py"
        if suite != "tests":
            versions = [Path(".python-version").read_text().strip()]

print(f"suite={suite}")
print(f"versions={json.dumps(versions)}")
