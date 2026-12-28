# Use Rattle Parallel in a project

## Try a program with Docker

Use Git, tar and Docker with Linux x86-64 and AVX2 support. On Apple silicon
the Linux container runs under translation. The community macOS port is untested.

```sh
git clone --branch v0.3.1 https://github.com/alexvresearch/rattle-parallel.git
cd rattle-parallel
./run examples/pipeline.rt
```

The [pipeline](../examples/pipeline.rt) prints `166661666700000`. The
[runner](../run) streams sources to a pinned container and compiles the
program with `--unproved`. You can put another program under `examples/`
and pass its path to `./run`.

## Use a compiler that you built

By default `./run` uses a [container image](https://github.com/rattle-tools/rattle-toolchain)
that the Rattle community built from
[anthropics/rattle at 3237c14](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56).
You don't have to trust that build. Bootstrap the compiler from the same
revision and point `RATTLE_SOURCE` at the checkout. Programs, tests and proofs
then run without Docker. The [benchmark comparison](../benches/protocol.md)
still needs Docker for Rust and Python.

This needs x86-64 Linux with AVX2. The [bootstrap](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/README.md#building-from-source)
takes four to six hours on 12 cores and needs 32 GiB of memory, rustup, gcc
and Bazelisk installed as `bazel`.

```sh
git clone https://github.com/anthropics/rattle.git
git -C rattle checkout 3237c1496bb7566637d2bacf51c67d8c984d4e56
(cd rattle/antt && rustup target add x86_64-unknown-linux-musl)
(cd rattle/rattle && ./bootstrap.sh)
export RATTLE_SOURCE=$PWD/rattle
```

This path was tested with the official source at that revision and the compiler
binary from the image. The full bootstrap has not been run for this library.

From this repository, run a program and check the proofs.

```sh
./run examples/pipeline.rt
./run prove
```

`RATTLE_SOURCE` is newer than v0.3.1. Use the `main` branch until the next
release. The first run also compiles the standard library, and the
first proof check covers the logic and the standard library too.

## Import the Bazel library

For a complete application, follow the [Rayon migration example](../examples/dispatch/README.md)
on main. It checks stable ticket ordering and fallible batch loading on main
and includes a separate compatibility recipe for v0.3.1.

Use an environment that can [build Rattle from source](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/README.md#building-from-source).
The following example assumes three sibling directories.

```text
work/
  upstream/           # anthropics/rattle checkout
    antt/
    rattle/
    x86-model/
  rattle-parallel/    # this repository
  sample/             # your application
    MODULE.bazel
    BUILD.bazel
    src/main.rt
```

Use [upstream revision 3237c14](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56)
for the tested toolchain. Keep the full checkout. Rattle Parallel uses the
[compiler worker pool](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/compiler/pool/BUILD.bazel).
Its Bazel target loads `//tests:defs.bzl`. The image used by `./run` omits
the upstream tests package. Point the module override at
`upstream/rattle` when importing the library.

In `sample/MODULE.bazel`, declare the local library.

```starlark
module(name = "sample")

bazel_dep(name = "rattle")
bazel_dep(name = "rattle_parallel", version = "0.3.1")
local_path_override(
    module_name = "rattle_parallel",
    path = "../rattle-parallel",
)
```

In `sample/BUILD.bazel`, add the public target to your binary.

```starlark
load("@rattle//bazel:rules.bzl", "rattle_binary")

rattle_binary(
    name = "sample",
    proved = False,
    deps = [
        "@rattle_parallel//:parallel",
        "@rattle//library/std",
    ],
)
```

From `sample/`, build the same pipeline as a separate application.

```sh
mkdir -p src
cp ../rattle-parallel/examples/pipeline.rt src/main.rt
bazel build --override_module=rattle="$PWD/../upstream/rattle" //:sample
./bazel-bin/sample
```

Check that the output is `166661666700000`. The module name is
`rattle_parallel`, the target is `@rattle_parallel//:parallel`, and the
import in a Rattle file is `use parallel::Pool;`.

The sample application uses `proved = False`. The library itself is proved.
Run `./run prove` in the library checkout to check it.

## Call the library from proved code

Set `logic = "@rattle//compiler:front_logic"` on your own target too. Without
it the contracts check fails, since the library is checked in that logic. The [exact total](../examples/total/BUILD.bazel) is a small proved
target to copy from.

To build your own target with proofs, meet the `requires` clauses in the
[source](../src). Most operations ask that callbacks accept every item and
never panic. The sorts, `sum` and `flat_map` allow panics. Without proofs,
nothing checks the callback clauses. Eager chunk and window operations
assert that the width is positive. The lazy [chunk and window sources](../API.md#mutable-slices-windows-and-sorting)
on main return `Err(ZeroWidth)` for width zero.

A type you store in results needs `Drop`. In plain Rattle, add
`#[derive(Drop)]` to it.
