# Compare native and translated runs

Use [qualify.py](qualify.py) on two machines at the **same clean Git commit**.
Run it from the repository root with Python 3.9 or newer, Git, tar and
a local Docker engine. The Docker CLI and engine must support
`docker image inspect --platform linux/amd64` so the check can identify the
exact image inside a multi-platform index. Use fresh result directories
outside the checkout and keep competing builds off both machines.

Choose the mode from the physical host. Confirm Docker uses the local
machine and its socket is not forwarded. A guest can report x86-64 and
AVX2 under translation. Software checks alone cannot establish the
physical hardware behind a VM.

- `native` requires Linux x86-64, an x86-64 engine and AVX2 on every
  reported host and guest CPU.
- `translated` requires an arm64 Mac or Linux host and an arm64 Linux
  engine running the amd64 image. The guest's AVX2 flag is informational.

Both engines need CPUs 0–3 available, with a readable cgroup v2
`cpu.max` allowing at least four CPUs. Cache the two pinned amd64 images
before measuring. With Docker configured for the local context, run
these commands on both machines.

```sh
unset DOCKER_HOST RATTLE_SOURCE
docker pull --platform linux/amd64 "$(sed -n 's/^image=//p' toolchain.sh)"
docker pull --platform linux/amd64 "$(sed -n 's/^python=//p' benches/profile.sh)"
```

On the native machine run

```sh
python3 -B benches/qualify.py probe native
python3 -B benches/qualify.py record native ../native
```

On the arm64 machine run

```sh
python3 -B benches/qualify.py probe translated
python3 -B benches/qualify.py record translated ../translated
```

`probe` checks host, engine, guest and cached compiler identity only.
It flags edits so you can check the machine before committing.
`record` checks identities before and after the following jobs.

1. `./run prove-callers` builds the [total](../examples/total/BUILD.bazel),
   [triage](../examples/dispatch/triage/BUILD.bazel) and
   [intake](../examples/dispatch/intake/BUILD.bazel) proofs in one Bazel
   invocation. The [dispatch module](../examples/dispatch/MODULE.bazel)
   uses a copy of this checkout as its local dependency. The proof log
   must list each theorem and typing output.
2. Five `./run` programs check [shared workers](../tests/pooled.rt),
   split slices, parcel pricing, and the [dispatch queue, shipping and
   ledger fixtures](../examples/dispatch/README.md). These binaries use
   `--unproved`. Each must print the expected output exactly.
3. `sh benches/balance.sh --costs` checks the [mapping controls](balance.md#separate-cost-controls)
   with one, two and four workers. Keep all 72 samples in `costs.out`.

Copy both complete result directories beside one clean checkout of
that commit and compare offline.

```sh
python3 -B benches/qualify.py compare ../native ../translated
```

The comparison rechecks each command, exit status, raw output hash,
proof log, caller output and sample against the checkout. Both runs
must match on tracked file contents, image IDs, compiler and benchmark
binary. The compiler digest covers the executable on the image's PATH.
The [upstream revision](../docs/install.md#use-a-compiler-that-you-built)
is the documented source. Reproducing the bootstrap is a separate check.

A successful run leaves `run.json` and a pair of `.out` and `.err`
files for each command. On failure inspect `incomplete.json` and the
last command's logs if present. Retry in a new directory. Treat results
as records from trusted operators. Keep timings separate by host.
This check covers the listed targets and fixtures only. The
[shared-worker timing experiment](pooled.md) still needs its own runs.
