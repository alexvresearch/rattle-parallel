#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
case "$1" in
    filter|balance) target=$1 ;;
    *) exit 2 ;;
esac
shift
if test "$#" -gt 0; then
    test "$target" = balance && test "$#" = 1 && test "$1" = --costs || exit 2
    revision=$(git rev-parse HEAD 2>/dev/null || echo unversioned)
    if test -n "$(git status --porcelain -- run toolchain.sh ':(glob)**/src/**' benches/balance.* benches/profile.sh 2>/dev/null)"; then
        revision="$revision-dirty"
    fi
    echo "host $(uname -sm), revision $revision" >&2
    case "$(uname -s)" in
        Darwin) sysctl -n machdep.cpu.brand_string >&2 ;;
        Linux) sed -n 's/^model name[[:space:]]*: //p' /proc/cpuinfo | head -n1 >&2 ;;
    esac
fi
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
            binary=$1 driver=$2
            shift 2
            exec python3 "$driver" "$binary" "$@"
        ' sh "$binary" "benches/$target.py" "$@"
