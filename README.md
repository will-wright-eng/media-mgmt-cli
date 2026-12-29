# mgmt

Search your local media library and Amazon S3 bucket from the terminal.
Pick a search result to check its storage class, download it, or delete it
without copying the full S3 key.

## Getting started

Install [mgmt from PyPI](https://pypi.org/project/mgmt/).

```bash
uv tool install mgmt
```

Or install with Homebrew.

```bash
brew tap will-wright-eng/tap
brew trust will-wright-eng/tap
brew install mgmt
```

With AWS credentials configured, run `mgmt config`. Choose your S3 bucket,
upload prefix, local media directory, and where to move completed uploads.
Run `mgmt config` again to review or change these settings. File logging defaults
to INFO. Choose DEBUG, INFO, WARNING, ERROR, or CRITICAL in the MGMT_LOG_LEVEL
setting (or edit `~/.config/mgmt/config`); an environment variable of the same
name overrides the saved setting. Changes apply the next time mgmt starts.

## Find media

```bash
mgmt ls
mgmt search coast
```

Search matches names regardless of case. In an interactive terminal, choose
an action and enter the number beside an S3 result. Deletion requires
confirmation.

Use `mgmt ls --location local` or `mgmt ls --location s3` to list one location.
Local listings and searches include `.mkv`, `.mp4`, and `.rar` files, skipping
paths that contain `sample` or `subs`. Use `mgmt ls --relative` to hide the
S3 prefix when comparing names.

## Upload a file or directory

```bash
mgmt upload coast.mp4
```

With the prefix `media`, this uploads `media/coast.mp4.tar.gz` to S3.
**After a successful upload, mgmt moves the original** to your completed
directory (default `./completed`). A directory uploads as a single archive.

Use `mgmt upload --all` to archive each item in the current directory
separately. This includes hidden files and directories except `.DS_Store`.

## Check status and download

Use the full S3 key, including the prefix, even if you listed files with
`--relative`.

```bash
mgmt status media/coast.mp4.tar.gz
mgmt download media/coast.mp4.tar.gz
```

Downloads save the archive in the current directory and overwrite any file
with the same name. For Glacier or Deep Archive objects, `mgmt download`
can start a restore. If the restore is still pending when the command exits,
check `mgmt status` and repeat the download once the object is ready.

## References

- Run `mgmt --help` or `mgmt <command> --help` for available options.
- Use `mgmt log --tail 20` for recent activity or `mgmt log --follow` for
  live updates.
- [Release history](CHANGELOG.md)
- [License (GPL-3.0-or-later)](LICENSE)
