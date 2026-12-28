#!/bin/sh
set -eu

version=$(cat "$(dirname "$0")/../.uv-version")
case "$(uv --version)" in
    "uv $version"|"uv $version "*) exec uv "$@" ;;
    *) exec uvx --from "uv==$version" uv "$@" ;;
esac
