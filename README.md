# Parallel collections for Rattle

**rattle-parallel** distributes work on slices across CPU threads in
[Rattle](https://github.com/anthropics/rattle). Create a pool once and reuse
its workers across calls. Results follow input order.

## Quick start

Run the [example](examples/quickstart.rt) with Docker on Linux x86-64 with AVX2.

```sh
git clone https://github.com/alexvresearch/rattle-parallel.git
cd rattle-parallel
./run
```

```rust
#![dialect(Rust)]

use parallel::Pool;

fn main() {
    let pool = Pool::new(4);
    let values: Vec<i64> = (0..100_000).collect();
    let squares = pool.map(&values, |x| x * x);
    println!("{:?}", &squares[..5]);
}
```

```text
[0, 1, 4, 9, 16]
```

The caller counts toward the thread budget. Callbacks may run in any order.
Use `./run test` for runtime checks. These programs compile without proofs.
