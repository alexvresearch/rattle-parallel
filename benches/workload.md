# Five-year loan portfolio forecast

A servicer wants projected collections, interest and remaining principal on
500,000 synthetic fixed-payment loans. Both programs use four workers
(including the caller in Rattle), default partitioning and one fused parallel
reduction. Rayon 1.12.0 is the existing Rust comparator. Its dedicated pool
runs parallel slice iteration, map and reduce, matching Rattle's
`Pool::map_reduce`. Both include dispatch and joining in elapsed nanoseconds.

Starting at 71, advance `state = state * 48271 % 2147483647` four times per
record. Successive draws determine opening cents (100000 + draw % 4900001),
annual rate in basis points (300 + draw % 700), monthly payment in basis
points of opening principal (100 + draw % 1101, amount truncated to cents)
and active status (draw % 5 differs from zero).

Inactive loans contribute zero. Each active loan accrues monthly interest
on its opening monthly balance at annual basis points divided by 120000,
rounded half up to cents. Collect the smaller of the fixed payment and the
amount owed. Stop at payoff or after 60 months. This variable number of
payments makes the work uneven. Sum active count, payoff count, collections,
interest and ending principal. All five integers must agree exactly with
Rayon and a serial reference. The serial calculation used quotient and
remainder for rounding and derived collections from opening principal
(1,019,547,385,434 cents for active loans) plus interest less ending principal.

Each process creates the pool and portfolio and runs one full warm-up
before timing one forecast. Validation and printing follow the timer.
This measures an in-memory scenario with synthetic independent draws,
fixed rates and scheduled payments. It omits servicing I/O, defaults,
prepayments and calendar effects.

## Local measurements

| Implementation | Median (ms) | Min–max (ms) |
| --- | ---: | ---: |
| Rattle | 7.242 | 7.198–7.348 |
| Rayon 1.12.0 | 7.691 | 7.486–8.246 |

Both matched the serial calculation for all five totals, including 399,979 active loans and 364,949 payoffs.

[All seven pairs and source hashes](workload.json) · [Rattle program](workload.rt) · [Reference and checks](workload.py) · [Timing driver](measure.py)

Measured on 27 December 2026 using [library revision 22a3328](https://github.com/alexvresearch/rattle-parallel/tree/22a332800968b2df873bc807c24aeb151adf690d).
An Apple M4 Pro ran Linux x86-64 containers under translation in an eight-vCPU
ARM Linux VM. These timings describe this workload and environment. Native
hardware, other inputs and different compiler settings can change the result.

The driver checks a preliminary pair and rejects missing, extra and malformed
output. It then runs seven pairs in fresh processes with one warm-up per side,
alternating which side goes first. Every pair must pass the output checks.
The library proof build ran separately. The timed program uses `-O3` and
`--unproved`. The timing harness and comparison are runtime checks.

## Reproduce the comparison

Use a Linux x86-64 environment with Python 3.12 and the repository’s usual build prerequisites. The Rust build used Rust 1.100.1. From the repository root run

```sh
set -e
mkdir -p .work/bench
./run build-workload > .work/bench/workload
chmod +x .work/bench/workload
cargo build --release --locked --manifest-path benches/rayon/Cargo.toml --bin workload
cp benches/rayon/target/release/workload .work/bench/peer
python3.12 -B benches/measure.py .work/bench/workload
```

Append `--smoke` to the last command for a single correctness check.
