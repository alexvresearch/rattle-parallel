#!/bin/sh
# Run this from a checkout with Docker. Only Cargo needs network access.
set -eu
cd "$(dirname "$0")/.."
export COPYFILE_DISABLE=1

rust=rust:1.100.1-slim-bookworm@sha256:47145dcd375f5f2a29b245a79009b5a341c6001cf42e9bff5f5e5ab9f4abf16a
python=python:3.12-slim@sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14
. ./toolchain.sh
rattle=$image
compiler_sha256=
if test -n "${RATTLE_SOURCE-}"; then
    rattle=
    checksum=$(sha256sum < "$RATTLE_SOURCE/build/rattle")
    compiler_sha256=${checksum%% *}
fi
revision=$(git rev-parse --verify HEAD 2>/dev/null || echo unversioned)
if test -n "$(git status --porcelain -- run toolchain.sh ':(glob)**/src/**' benches/query.rt benches/search.rt \
        benches/compare.py benches/test_compare.py benches/local.sh benches/rayon 2>/dev/null)"; then
    revision="$revision-dirty"
fi
case "$(uname -s)" in
    Darwin) cpu=$(sysctl -n machdep.cpu.brand_string) ;;
    Linux) cpu=$(sed -n 's/^model name[[:space:]]*: //p' /proc/cpuinfo | head -n1) ;;
    *) cpu=$(uname -m) ;;
esac

baseline=
baseline_image=
for arg in "$@"; do
    if test "$arg" = --baseline; then
        ref=${RATTLE_SEARCH_BASELINE:-de9da4d6e3e18b424c800f2371b1c375282ea634}
        baseline=$(git rev-parse --verify --end-of-options "$ref^{commit}") || {
            echo 'The search baseline needs a commit in the local Git history.' >&2
            exit 2
        }
        break
    fi
done

./run build-benchmark >&2
./run build-search >&2
extra=
if test -n "$baseline"; then
    baseline_image=$(git show v0.1.1:run | sed -n 's/^image=//p')
    test -n "$baseline_image" || { echo 'Missing baseline compiler image' >&2; exit 1; }
    (
        old=$(mktemp -d .work/bench/baseline.XXXXXX)
        trap 'rm -rf "$old"' EXIT
        git archive "$baseline" src layout/src gather/src | tar -xf - -C "$old"
        # That version has the folders and dialect the 0.1.1 runner expects.
        git show v0.1.1:run > "$old/run"
        chmod +x "$old/run"
        mkdir "$old/benches"
        cp benches/search.rt "$old/benches/"
        "$old/run" build-search >&2
        mv "$old/.work/bench/search" .work/bench/before
    )
    extra=.work/bench/before
fi
mkdir -p .work/rayon
tmp=$(mktemp .work/rayon/rust.XXXXXX)
trap 'rm -f "$tmp"' EXIT
tar -C benches/rayon -cf - Cargo.toml Cargo.lock src |
    docker run --rm -i --platform linux/amd64 --cap-drop ALL -w /src \
        -e RUSTFLAGS="-C target-cpu=x86-64-v3" "$rust" sh -ec '
            tar --no-same-owner --warning=no-unknown-keyword -xf -
            cargo test --release --locked >&2
            cargo build --release --locked >&2
            cat target/release/rayon-bench
        ' > "$tmp"
chmod +x "$tmp"
mv "$tmp" .work/rayon/rayon-bench

# Send both binaries to the same container, including when Docker runs in a VM.
tar -cf - .work/rayon/rayon-bench .work/bench/query .work/bench/search $extra benches/compare.py benches/test_compare.py benches/rayon/Cargo.lock |
    docker run --rm -i --network none --cap-drop ALL --platform linux/amd64 -w /src \
        -e RUST_IMAGE="$rust" -e RATTLE_IMAGE="$rattle" -e PYTHON_IMAGE="$python" \
        -e RATTLE_COMPILER_SHA256="$compiler_sha256" \
        -e BASELINE_RATTLE_IMAGE="$baseline_image" \
        -e REVISION="$revision" -e BASELINE="$baseline" -e HOST_CPU="$cpu" "$python" sh -ec '
            tar --no-same-owner --warning=no-unknown-keyword -xf -
            python3 benches/test_compare.py >&2
            exec python3 benches/compare.py "$@"
        ' sh "$@"
