# Contributing to mgmt

Run `make setup` to install the development environment and prek hooks.
Make targets and hooks use the uv version in `.uv-version`. If your installed
version differs, `scripts/uv.sh` runs the pinned version through `uvx`.
Use `make build` to build the source distribution and wheel.
Run `make check` for linting, formatting checks, type checking, and unit tests.
Use `make lint-fix` to apply automatic fixes.

The default `dev` group includes the `test` group. For a test-only environment,
run `sh scripts/uv.sh sync --locked --no-dev --group test`.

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

## References

- [prek](https://prek.j178.dev/)
- [Release Please](https://github.com/googleapis/release-please-action)
- [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/)
- [uv Documentation](https://docs.astral.sh/uv/)
- [Ruff Documentation](https://docs.astral.sh/ruff/)
- [ty Documentation](https://docs.astral.sh/ty/)
