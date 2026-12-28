# Media Management Command Line Interface

[![PyPI](https://img.shields.io/pypi/v/mgmt)](https://pypi.org/project/mgmt/)
[![Downloads](https://static.pepy.tech/badge/mgmt/month)](https://pepy.tech/project/mgmt)
[![Supported Versions](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12%20%7C%203.13%20%7C%203.14%20%7C%203.15-blue)](https://pypi.org/project/mgmt/)
[![Contributors](https://img.shields.io/github/contributors/will-wright-eng/media-mgmt-cli.svg)](https://github.com/will-wright-eng/media-mgmt-cli/graphs/contributors)
[![Tests](https://github.com/will-wright-eng/media-mgmt-cli/workflows/Test/badge.svg)](https://github.com/will-wright-eng/media-mgmt-cli/actions?query=workflow%3ATest)


## Summary

**An intuitive command line interface that wraps boto3 to search and manage media assets**

## Installing `mgmt` & Supported Versions

Via brew tap

```bash
brew tap will-wright-eng/tap
brew trust will-wright-eng/tap
brew install mgmt
```

`mgmt` is available on PyPI:

```bash
uv tool install mgmt
```

Media Management Command Line Interface officially supports Python 3.10, 3.11, 3.12, 3.13, 3.14, and 3.15.

## Quick Start

- setup global config file `~/.config/mgmt/config`

```bash
mgmt config
```

*fill out prompts*

```bash
mgmt config
```

*check configs are correct*

```bash
mgmt ls
```

## Supported Features & Usage

For help, run:

```bash
➜ mgmt --help

 Usage: mgmt [OPTIONS] COMMAND [ARGS]...

╭─ Options ───────────────────────────────────────────────────────────────────────────────────────────────────────╮
│ --version          Show the version and exit.                                                                   │
│ --help             Show this message and exit.                                                                  │
╰─────────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
╭─ Commands ──────────────────────────────────────────────────────────────────────────────────────────────────────╮
│ config        Configures the application                                                                        │
│ delete        Deletes the specified file from S3; requires confirmation                                         │
│ download      Downloads the specified file from S3                                                              │
│ ls            Lists the files in the specified location                                                         │
│ search        Searches for files that contain the specified keyword in their names                              │
│ status        Retrieves and prints the metadata of the specified file                                           │
│ upload        Uploads the specified file to S3                                                                  │
╰─────────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
```

Why not use `awscli`?

You can, and I do, in tandem with `mgmt` -- the purpose is to create an additional interface that minimized the lookup/copy/paste process I found myself frequently going through

## Development

To contribute to this tool, first checkout the code:

```bash
git clone https://github.com/will-wright-eng/media-mgmt-cli.git
cd media-mgmt-cli
```

### Prerequisites

This project uses `uv` for fast and reliable dependency management. Install `uv` if you haven't already:

```bash
# Install uv (recommended)
curl -LsSf https://astral.sh/uv/install.sh | sh

# Or via pip
pip install uv
```

### Development Setup

Run `make setup` to install the locked development environment and Git hooks.
The default `dev` group includes the `test` group. For a test-only environment,
run `uv sync --locked --no-dev --group test`.

```bash
# Complete project setup (installs dependencies and pre-commit hooks)
make setup

# Or manually:
uv sync --locked
uv run --locked pre-commit install
```

### Available Development Commands

```bash
# Run Ruff, ty, and the unit tests
make check

# Run type checking
make type-check

# Run tests with an isolated home directory and dummy AWS credentials
make test

# Run linting and formatting
make lint

# Fix linting issues
make lint-fix

# Show CLI help
make cli

# Clean up build artifacts
make clean

# Show project status
make status
```

### Code Quality

The project uses modern Python tooling for code quality:

- **Ruff**: Fast linting and formatting
- **ty**: Type checking
- **Pre-commit**: Automated quality checks
- **Codespell**: Spelling checks

The hooks run Ruff, ty, and Codespell through the project’s locked environment.
CI runs Ruff and ty once per code change and selects tests across Python 3.10–3.15.
Run `uv build` to create the source archive and wheel with `uv_build`.

### Why `uv`?

This project uses `uv` for dependency management because it offers:

- **🚀 Speed**: 10-100x faster than pip for dependency resolution
- **🔒 Reliability**: Deterministic builds with lock files
- **🛠️ Modern tooling**: Built-in support for virtual environments, project management, and publishing
- **📦 Better dependency resolution**: More reliable conflict resolution than traditional tools
- **🔄 Drop-in replacement**: Compatible with existing pip workflows

### Project Status

This project follows modern Python development practices:

- ✅ **Modern dependency management** with `uv`
- ✅ **Comprehensive CI/CD** with GitHub Actions
- ✅ **Automated code quality** with Ruff, ty, and pre-commit
- ✅ **Type safety** with comprehensive type hints
- ✅ **Testing** with pytest and coverage reporting
- ✅ **Documentation** with automated quality checks

## Modern Python Development

This project showcases modern Python development practices:

- **`uv`** for fast dependency management and project tooling
- **Ruff** for lightning-fast linting and formatting
- **ty** for static type checking
- **Pre-commit** for automated quality gates
- **GitHub Actions** for CI/CD automation
- **Hatchling** for modern Python packaging

## Releases

Use Conventional Commits on `main`. Release Please opens or updates a release
PR with the changelog and version changes in `pyproject.toml` and `uv.lock`.
Fixes bump the patch version. Features bump the minor version. Breaking changes
bump the minor version before 1.0 and the major version thereafter.

Review and merge the release PR to publish. The Release workflow creates the
GitHub release and tag, verifies the version, runs tests, and builds the wheel
and source archive once. It uploads both files to TestPyPI and then to PyPI.

If publishing fails, check the failed job in GitHub Actions. After resolving
the issue, select **Re-run failed jobs** on the original run to retry the
upload. The GitHub release may already exist.

## License

Copyright (C) 2022-2026 Will Wright

Licensed under the GNU General Public License, version 3 or (at your option) any
later version. See [LICENSE](LICENSE).

## References

- [Release Please](https://github.com/googleapis/release-please-action)
- [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/)
- [PyPI Package](https://pypi.org/project/mgmt)
- [uv Documentation](https://docs.astral.sh/uv/)
- [Ruff Documentation](https://docs.astral.sh/ruff/)
- [ty Documentation](https://docs.astral.sh/ty/)
- Based on cookiecutter template [will-wright-eng/click-app](https://github.com/will-wright-eng/click-app)
- Rewrite of original project [will-wright-eng/media_mgmt_cli](https://github.com/will-wright-eng/media_mgmt_cli)
