# Contributing to Rattle Parallel

## Run the checks

Use Docker with Linux x86-64 and AVX2. Run commands from the checkout root.
The [runner](run) pins the Rattle image. It streams the source into each
container, so the Docker daemon does not need a host directory mount.

| Command | What it checks |
| --- | --- |
| `./run tests/sort.rt` | One program, including assertions about stable ties and uneven splits |
| `./run test` | All runtime suites, including layout and gather |
| `./run prove` | AnTT contracts for layout and gather |
| `./run check` | Runtime suites, all examples, then both proof targets |
| `./run benchmark --smoke` | Cross-language result checks on 8,193 elements |

The compiler prints a notice for unproved builds. The runtime suites and
examples use this mode. Check the exit status of the proof command for the
component proofs.

## Change an operation

1. Add an assertion to the relevant [test program](tests), or add a new
   `tests/*.rt` file with a `main` function. Compare complete results with a
   sequential reference. Cover empty inputs, one worker and uneven splits.
2. For an ordered result, use repeated values with distinct original indices.
   For callbacks with side effects, check the number of invocations without
   assuming which thread ran first.
3. Update the [API reference](API.md) and run `./run check`. For changes to
   partitioning or collection, read the proof contracts below.
4. For performance changes, run the [benchmark protocol](benchmarks/protocol.md)
   on the old and new revisions. Keep the host, CPU budget and inputs fixed.
   Include sample ranges, worker counts and slower cases with the results.

## Proof coverage

- [Layout](layout/src/lib.rt) is total. Its contracts specify the endpoints
  and sizes of balanced partitions, including the remainder, empty input
  and invalid indices. See the [proof](layout/proofs/Lib.antt) and
  [boundary tests](layout/tests/main.rt).
- [Gather](gather/src/lib.rt) specifies that a returned vector equals the
  [ordered concatenation](gather/specs/Lib.antt) of its input vectors. See the
  [loop invariants](gather/proofs/Invariants.antt) and
  [four-way split tests](gather/tests/main.rt).

The public [library target](BUILD.bazel) is unproved. The two proofs rely on
the toolchain and upstream dependencies. The scheduler, callback behavior,
sorting and end-to-end parallel execution have runtime tests only.
