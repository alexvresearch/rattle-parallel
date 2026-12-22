# Contributing to Rattle Parallel

## Run the checks

Use Docker with Linux x86-64 and AVX2. Run commands from the checkout root.
The [runner](run) pins the Rattle image. It streams the source into each
container, so the Docker daemon does not need a host directory mount.

| Command | What it checks |
| --- | --- |
| `./run tests/sort.rt` | One program, including assertions about stable ties and uneven splits |
| `./run test` | All runtime suites, including layout and gather |
| `./run prove` | AnTT contracts for the whole library |
| `./run check` | Runtime suites, all examples, then the proofs |
| `./run benchmark --smoke` | Cross-language result checks on 8,193 elements |

The compiler prints a notice for unproved builds. The runtime suites and
examples use this mode. Check the exit status of the proof command for the
library itself.

## Change an operation

1. Add an assertion to the relevant [test program](tests), or add a new
   `tests/*.rt` file with a `main` function. Compare complete results with a
   sequential reference. Cover empty inputs, one worker and uneven splits.
2. For an ordered result, use repeated values with distinct original indices.
   For callbacks with side effects, check the number of invocations without
   assuming which thread ran first.
3. Update the [API reference](API.md) and run `./run check`. For changes to
   partitioning or collection, read the proof contracts below.
4. For performance changes, run the [benchmark protocol](benches/protocol.md)
   on the old and new revisions. Keep the host, CPU budget and inputs fixed.
   Include sample ranges, worker counts and slower cases with the results.

## Proof coverage

The library is plain Rattle and every target is proved, including the
public [library target](BUILD.bazel). The proofs rule out bad indices and
arithmetic overflow in the library's own code. Its contracts also describe
the results.

| Part | What its contracts say |
| --- | --- |
| [Layout](layout/src/lib.rt) | Endpoints and sizes of balanced partitions, search block endpoints and reverse indices |
| [Gather](gather/src/lib.rt) | Worker vectors joined in order, into a new or an existing vector |
| [Mapping](mapping/src/lib.rt) | Maps, filters, partitions, counts, folds, reductions, scans and the first failure of `try_map` |
| [In place](inplace/src/lib.rt) | Chunks, windows, mutable access and writes into existing slices |
| [Owning](owning/src/lib.rt) | `map_owned` and `join` |
| [Searching](searching/src/lib.rt) | First and last matches, `any` and `all` |
| [Sorting](sorting/src/lib.rt) | The result is a permutation in sorted order, and equal items keep their order |

Some contracts depend on the callback. Reductions and scans need an
associative operator. Searches and filters need a predicate that gives the
same answer for the same item. Sorts need a total order. Results that clone
items need clones equal to the originals.

These operations have no contract for their result, and runtime tests cover
them instead: `sum`, `min`, `max`, `flat_map`, `try_for_each`, the iterator's
`for_each`, `for_each_range`, and the adapters `map`, `filter` and
`filter_map` on an iterator. The terminal operations state what a whole
pipeline returns. How often callbacks run, retained capacity and speed
also have runtime coverage only.

The proofs rely on the toolchain, its standard library and the compiler's
worker pool. The tests, examples and benchmarks are plain Rattle too, but
they are built without proofs.
