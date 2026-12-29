#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
export COPYFILE_DISABLE=1
python=python:3.12-slim@sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14
mkdir -p .work/bench
binary=$(mktemp .work/bench/filter.XXXXXX)
trap 'rm -f "$binary"' EXIT
./run build-filter > "$binary"
chmod +x "$binary"
tar -cf - "$binary" benches/filter.py |
    docker run --rm -i --pull never --network none --cap-drop ALL --platform linux/amd64 \
        --cpuset-cpus 0-3 -w /src "$python" sh -ec '
            tar --no-same-owner --warning=no-unknown-keyword -xf -
            exec python3 benches/filter.py "$1"
        ' sh "$binary"
