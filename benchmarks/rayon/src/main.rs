use rayon::prelude::*;
use rayon::{ThreadPool, ThreadPoolBuilder};
use std::hint::black_box;
use std::time::Instant;

fn project(x: u64) -> u64 {
    3 * x + 7
}

fn select(x: u64) -> Option<u64> {
    (x < 500_000).then(|| project(x))
}

fn compute(mut x: u64) -> u64 {
    for _ in 0..32 {
        x = x * 48_271 % 2_147_483_647;
    }
    x
}

#[derive(Debug, PartialEq)]
enum Output {
    Sum(u64),
    Rows(Vec<u64>),
}

impl Output {
    fn check(&self) -> (usize, u64) {
        match self {
            Self::Sum(x) => (1, *x),
            Self::Rows(rows) => {
                let mut digest = 0_u64;
                for (i, &x) in rows.iter().enumerate() {
                    digest = digest.wrapping_add((i as u64 + 1) * x);
                }
                (rows.len(), digest)
            }
        }
    }
}

fn parallel(case: &str, input: &[u64], mut scratch: Vec<u64>) -> Output {
    match case {
        "map" => Output::Rows(input.par_iter().map(|&x| project(x)).collect()),
        "map_into" => {
            scratch
                .par_iter_mut()
                .zip(input.par_iter())
                .for_each(|(dst, &x)| *dst = project(x));
            Output::Rows(scratch)
        }
        "reduce" => Output::Sum(input.par_iter().map(|&x| compute(x)).sum()),
        "sort" => {
            scratch.par_sort_by_key(|&x| x % 4096);
            Output::Rows(scratch)
        }
        "filter" | "pipeline" => {
            let mut rows: Vec<_> = input.par_iter().filter_map(|&x| select(x)).collect();
            if case == "pipeline" {
                rows.par_sort();
            }
            Output::Rows(rows)
        }
        _ => panic!("unknown case: {case}"),
    }
}

fn serial(case: &str, input: &[u64], mut scratch: Vec<u64>) -> Output {
    match case {
        "map" => Output::Rows(input.iter().copied().map(project).collect()),
        "map_into" => {
            for (dst, &x) in scratch.iter_mut().zip(input) {
                *dst = project(x);
            }
            Output::Rows(scratch)
        }
        "reduce" => Output::Sum(input.iter().copied().map(compute).sum()),
        "sort" => {
            scratch.sort_by_key(|&x| x % 4096);
            Output::Rows(scratch)
        }
        "filter" | "pipeline" => {
            let mut rows: Vec<_> = input.iter().copied().filter_map(select).collect();
            if case == "pipeline" {
                rows.sort();
            }
            Output::Rows(rows)
        }
        _ => panic!("unknown case: {case}"),
    }
}

fn sample(
    pool: Option<&ThreadPool>,
    case: &str,
    input: &[u64],
    warmup: bool,
    mut scratch: Vec<u64>,
) -> Vec<u64> {
    if case == "sort" {
        scratch = input.to_vec();
    }
    let start = Instant::now();
    let result = black_box(match pool {
        Some(pool) => pool.install(|| parallel(case, input, scratch)),
        None => serial(case, input, scratch),
    });
    let elapsed = start.elapsed().as_nanos();
    let (count, digest) = result.check();
    let nanos = if warmup { 0 } else { elapsed };
    println!("{nanos} {count} {digest}");
    match (case, result) {
        ("map_into", Output::Rows(rows)) => rows,
        _ => Vec::new(),
    }
}

fn main() {
    let args: Vec<_> = std::env::args().collect();
    assert_eq!(args.len(), 7, "expected THREADS LENGTH ROUNDS CASE SEED INPUT");
    let threads: usize = args[1].parse().unwrap();
    let n: usize = args[2].parse().unwrap();
    let rounds: usize = args[3].parse().unwrap();
    let case = &args[4];
    let seed: u64 = args[5].parse().unwrap();
    let pool = (threads > 0).then(|| {
        ThreadPoolBuilder::new()
            .num_threads(threads)
            .build()
            .unwrap()
    });
    let mut state = seed + 1;
    let mut data = Vec::with_capacity(n);
    assert!(args[6] == "regular" || args[6] == "random");
    for i in 0..n {
        if args[6] == "random" {
            state = state * 48_271 % 2_147_483_647;
            data.push(state % 1_000_003);
        } else {
            data.push((i as u64 + seed) * 2_654_435_761 % 1_000_003);
        }
    }
    let mut scratch = if case == "map_into" {
        vec![0; n]
    } else {
        Vec::new()
    };
    for i in 0..=rounds {
        scratch = sample(pool.as_ref(), case, black_box(&data), i == 0, scratch);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn map_preserves_input_order() {
        assert_eq!(
            parallel("map", &[0, 1, 9, 2], vec![]),
            Output::Rows(vec![7, 10, 34, 13])
        );
    }

    #[test]
    fn map_into_overwrites_the_same_buffer() {
        for worker in [serial, parallel] {
            let mut output = vec![u64::MAX; 8193];
            let ptr = output.as_ptr();
            for offset in [0, 3, 22] {
                let data: Vec<_> = (0..8193_u64).map(|i| i + offset).collect();
                let Output::Rows(rows) = worker("map_into", &data, output) else {
                    panic!("expected rows")
                };
                assert_eq!(rows.as_ptr(), ptr);
                assert_eq!(rows, data.iter().map(|&x| 3 * x + 7).collect::<Vec<_>>());
                output = rows;
            }
        }
    }

    #[test]
    fn rayon_matches_sequential_results_including_sort_ties() {
        let data: Vec<_> = (0..8193_u64).map(|i| (i * 48_271) % 1_000_003).collect();
        for case in ["map", "filter", "reduce", "sort", "pipeline"] {
            assert_eq!(
                parallel(case, &data, data.clone()),
                serial(case, &data, data.clone())
            );
        }
    }
}
