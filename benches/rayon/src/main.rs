use rayon::prelude::*;
use rayon::{ThreadPool, ThreadPoolBuilder};
use std::hint::black_box;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::time::Instant;

const MARKER: u64 = 1_000_003;

fn is_marker(&x: &u64) -> bool {
    x == MARKER
}

#[derive(Clone, Copy)]
enum Search {
    First,
    Last,
    LastReversed,
    Any,
}

impl Search {
    fn prepare(case: &str, data: &mut [u64]) -> Option<Self> {
        let n = data.len();
        let (search, index) = match case {
            "first_early" => (Self::First, Some(0)),
            "first_middle" => (Self::First, Some(n / 2)),
            "first_late" => (Self::First, n.checked_sub(1)),
            "first_miss" => (Self::First, None),
            "last_early" => (Self::Last, n.checked_sub(1)),
            "last_miss" => (Self::Last, None),
            "rev_last_early" => (Self::LastReversed, n.checked_sub(1)),
            "rev_last_miss" => (Self::LastReversed, None),
            "any_early" => (Self::Any, Some(0)),
            "any_miss" => (Self::Any, None),
            _ => return None,
        };
        if let Some(slot) = index.and_then(|i| data.get_mut(i)) {
            *slot = MARKER;
        }
        Some(search)
    }

    fn run(
        self,
        pool: Option<&ThreadPool>,
        input: &[u64],
        predicate: impl Fn(&u64) -> bool + Send + Sync,
    ) -> u64 {
        let n = input.len();
        match pool {
            Some(pool) => pool.install(|| match self {
                Self::First => input.par_iter().position_first(predicate).unwrap_or(n) as u64,
                Self::Last => input.par_iter().position_last(predicate).unwrap_or(n) as u64,
                Self::LastReversed => input
                    .par_iter()
                    .rev()
                    .position_first(predicate)
                    .map(|rank| n - 1 - rank)
                    .unwrap_or(n) as u64,
                Self::Any => input.par_iter().any(predicate) as u64,
            }),
            None => match self {
                Self::First => input.iter().position(predicate).unwrap_or(n) as u64,
                Self::Last | Self::LastReversed => {
                    input.iter().rposition(predicate).unwrap_or(n) as u64
                }
                Self::Any => input.iter().any(predicate) as u64,
            },
        }
    }

    fn counted(self, pool: Option<&ThreadPool>, input: &[u64]) -> (u64, usize) {
        let calls = AtomicUsize::new(0);
        let result = self.run(pool, input, |x| {
            calls.fetch_add(1, Ordering::Relaxed);
            is_marker(x)
        });
        (result, calls.into_inner())
    }

    fn sample(self, pool: Option<&ThreadPool>, input: &[u64], batch: u64, warmup: bool) {
        let start = Instant::now();
        let mut total = 0;
        for _ in 0..batch {
            total += black_box(self.run(pool, black_box(input), is_marker));
        }
        let elapsed = start.elapsed().as_nanos();
        assert_eq!(total % batch, 0);
        let nanos = if warmup { 0 } else { elapsed };
        println!("{nanos} 1 {}", total / batch);
    }
}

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
        "filter_into" => {
            scratch.clear();
            scratch.par_extend(input.par_iter().filter_map(|&x| select(x)));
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
        "filter_into" => {
            scratch.clear();
            scratch.extend(input.iter().copied().filter_map(select));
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
        ("map_into" | "filter_into", Output::Rows(rows)) => rows,
        _ => Vec::new(),
    }
}

fn main() {
    let args: Vec<_> = std::env::args().collect();
    assert!(
        args.len() == 7 || (args.len() == 8 && args[7] == "visits"),
        "expected THREADS LENGTH ROUNDS CASE SEED INPUT [visits]"
    );
    let visits = args.len() == 8;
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
    if let Some(search) = Search::prepare(case, &mut data) {
        if visits {
            for _ in 0..rounds {
                let (answer, count) = search.counted(pool.as_ref(), &data);
                println!("1 {answer} {count}");
            }
        } else {
            let batch = if case.ends_with("_early") { 64 } else { 1 };
            for i in 0..=rounds {
                search.sample(pool.as_ref(), &data, batch, i == 0);
            }
        }
        return;
    }
    assert!(!visits, "visits requires a search case");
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
    fn filter_into_clears_previous_rows_and_reuses_capacity() {
        for worker in [serial, parallel] {
            let mut output = Vec::new();
            let data = [9, 500_000, 499_999, 0, 2];
            let Output::Rows(rows) = worker("filter_into", &data, output) else {
                panic!("expected rows")
            };
            assert_eq!(rows, [34, 1_500_004, 7, 13]);
            let ptr = rows.as_ptr();
            output = rows;
            for input in [&[][..], &[500_000], &[1], &[2, 5, 6, 3]] {
                let Output::Rows(rows) = worker("filter_into", input, output) else {
                    panic!("expected rows")
                };
                assert_eq!(rows.as_ptr(), ptr);
                assert_eq!(
                    rows,
                    input.iter().copied().filter_map(select).collect::<Vec<_>>()
                );
                output = rows;
            }
        }
    }

    #[test]
    fn searches_report_positions_and_count_only_predicate_calls() {
        let pool = ThreadPoolBuilder::new().num_threads(3).build().unwrap();
        for n in [0_usize, 1, 2, 3, 8193] {
            let last = n.saturating_sub(1);
            for (case, position, answer, sequential_visits) in [
                ("first_early", Some(0), 0, 1),
                ("first_middle", Some(n / 2), n / 2, n / 2 + 1),
                ("first_late", Some(last), last, n),
                ("first_miss", None, n, n),
                ("last_early", Some(last), last, 1),
                ("last_miss", None, n, n),
                ("rev_last_early", Some(last), last, n.min(1)),
                ("rev_last_miss", None, n, n),
                ("any_early", Some(0), n.min(1), 1),
                ("any_miss", None, 0, n),
            ] {
                let mut data = vec![1_000_002; n];
                let search = Search::prepare(case, &mut data).unwrap();
                for (i, &x) in data.iter().enumerate() {
                    assert_eq!(x == 1_000_003, Some(i) == position);
                }
                for executor in [None, Some(&pool)] {
                    let result = search.run(executor, &data, is_marker);
                    assert_eq!(result, answer as u64, "{case}, n={n}");
                    let (counted, visits) = search.counted(executor, &data);
                    assert_eq!(counted, result);
                    assert!((sequential_visits.min(n)..=n).contains(&visits));
                    if executor.is_none() {
                        assert_eq!(visits, sequential_visits.min(n));
                    }
                }
            }
        }
    }

    #[test]
    fn reversed_search_returns_the_original_index_of_the_last_match() {
        let pool = ThreadPoolBuilder::new().num_threads(3).build().unwrap();
        let input = [1_000_003, 1, 1_000_003, 2, 3, 4];
        for method in [Search::Last, Search::LastReversed] {
            assert_eq!(method.run(Some(&pool), &input, is_marker), 2);
        }
    }

    #[test]
    fn rayon_matches_sequential_results_including_sort_ties() {
        let data: Vec<_> = (0..8193_u64).map(|i| (i * 48_271) % 1_000_003).collect();
        for case in ["map", "filter", "filter_into", "reduce", "sort", "pipeline"] {
            assert_eq!(
                parallel(case, &data, data.clone()),
                serial(case, &data, data.clone())
            );
        }
    }
}
