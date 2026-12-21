#!/bin/sh
# Run this from a checkout with Docker. Only Cargo needs network access.
set -eu
cd "$(dirname "$0")/.."
export COPYFILE_DISABLE=1

rust=rust:1.100.1-slim-bookworm@sha256:47145dcd375f5f2a29b245a79009b5a341c6001cf42e9bff5f5e5ab9f4abf16a
python=python:3.12-slim@sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14
rattle=$(sed -n 's/^image=//p' run)
revision=$(git rev-parse --verify HEAD 2>/dev/null || echo unversioned)
if test -n "$(git status --porcelain -- run ':(glob)**/src/**' benchmarks/query.rt benchmarks/search.rt \
        benchmarks/compare.py benchmarks/test_compare.py benchmarks/local.sh benchmarks/rayon 2>/dev/null)"; then
    revision="$revision-dirty"
fi
case "$(uname -s)" in
    Darwin) cpu=$(sysctl -n machdep.cpu.brand_string) ;;
    Linux) cpu=$(sed -n 's/^model name[[:space:]]*: //p' /proc/cpuinfo | head -n1) ;;
    *) cpu=$(uname -m) ;;
esac

./run build-benchmark >&2
./run build-search >&2
baseline=
extra=
for arg in "$@"; do
    if test "$arg" = --baseline; then
        # Build the same search program with the library just before cutoffs.
        baseline=de9da4d6e3e18b424c800f2371b1c375282ea634
        git cat-file -e "$baseline^{commit}" || {
            echo 'The search baseline needs the full Git history.' >&2
            exit 2
        }
        (
            old=$(mktemp -d .work/bench/baseline.XXXXXX)
            trap 'rm -rf "$old"' EXIT
            git archive "$baseline" src layout/src gather/src | tar -xf - -C "$old"
            cp run "$old/"
            mkdir "$old/benchmarks"
            cp benchmarks/search.rt "$old/benchmarks/"
            "$old/run" build-search >&2
            mv "$old/.work/bench/search" .work/bench/before
        )
        extra=.work/bench/before
        break
    fi
done
mkdir -p .work/rayon
tmp=$(mktemp .work/rayon/rust.XXXXXX)
trap 'rm -f "$tmp"' EXIT
tar -C benchmarks/rayon -cf - Cargo.toml Cargo.lock src |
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
tar -cf - .work/rayon/rayon-bench .work/bench/query .work/bench/search $extra benchmarks/compare.py benchmarks/test_compare.py benchmarks/rayon/Cargo.lock |
    docker run --rm -i --network none --cap-drop ALL --platform linux/amd64 -w /src \
        -e RUST_IMAGE="$rust" -e RATTLE_IMAGE="$rattle" -e PYTHON_IMAGE="$python" \
        -e REVISION="$revision" -e BASELINE="$baseline" -e HOST_CPU="$cpu" "$python" sh -ec '
            tar --no-same-owner --warning=no-unknown-keyword -xf -
            python3 benchmarks/test_compare.py >&2
            exec python3 benchmarks/compare.py "$@"
        ' sh "$@"
