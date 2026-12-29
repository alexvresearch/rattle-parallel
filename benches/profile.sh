#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
case "$1" in
    filter|balance) target=$1 ;;
    *) exit 2 ;;
esac
export COPYFILE_DISABLE=1
python=python:3.12-slim@sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14
mkdir -p .work/bench
binary=$(mktemp ".work/bench/$target.XXXXXX")
trap 'rm -f "$binary"' EXIT
./run "build-$target" > "$binary"
chmod +x "$binary"
tar -cf - "$binary" "benches/$target.py" |
    docker run --rm -i --pull never --network none --cap-drop ALL --platform linux/amd64 \
        --cpuset-cpus 0-3 -w /src "$python" sh -ec '
            tar --no-same-owner --warning=no-unknown-keyword -xf -
            exec python3 "$2" "$1"
        ' sh "$binary" "benches/$target.py"
