use rayon::{ThreadPool as Pool, ThreadPoolBuilder, prelude::*};
use std::time::Instant;

struct Loan {
    active: bool,
    principal: u64,
    rate_bps: u64,
    payment: u64,
}

fn portfolio() -> Vec<Loan> {
    let mut loans = Vec::with_capacity(500_000);
    let mut state = 71u64;
    for _ in 0..500_000 {
        state = state * 48_271 % 2_147_483_647;
        let principal = 100_000 + state % 4_900_001;
        state = state * 48_271 % 2_147_483_647;
        let rate_bps = 300 + state % 700;
        state = state * 48_271 % 2_147_483_647;
        let payment = principal * (100 + state % 1101) / 10_000;
        state = state * 48_271 % 2_147_483_647;
        loans.push(Loan {
            active: state % 5 != 0,
            principal,
            rate_bps,
            payment,
        });
    }
    loans
}

struct Totals {
    active: u64,
    paid_off: u64,
    cash: u64,
    interest: u64,
    balance: u64,
}

fn zero() -> Totals {
    Totals {
        active: 0,
        paid_off: 0,
        cash: 0,
        interest: 0,
        balance: 0,
    }
}

fn project(loan: &Loan) -> Totals {
    if !loan.active {
        return zero();
    }
    let mut balance = loan.principal;
    let mut interest = 0u64;
    let mut cash = 0u64;
    for _ in 0..60 {
        let charge = (balance * loan.rate_bps + 60_000) / 120_000;
        interest += charge;
        let due = balance + charge;
        if due <= loan.payment {
            cash += due;
            balance = 0;
            break;
        }
        cash += loan.payment;
        balance = due - loan.payment;
    }
    Totals {
        active: 1,
        paid_off: if balance == 0 { 1 } else { 0 },
        cash,
        interest,
        balance,
    }
}

fn combine(a: Totals, b: Totals) -> Totals {
    Totals {
        active: a.active + b.active,
        paid_off: a.paid_off + b.paid_off,
        cash: a.cash + b.cash,
        interest: a.interest + b.interest,
        balance: a.balance + b.balance,
    }
}

fn forecast(pool: &Pool, loans: &[Loan]) -> Totals {
    pool.install(|| loans.par_iter().map(project).reduce(zero, combine))
}

fn main() {
    let pool = ThreadPoolBuilder::new().num_threads(4).build().unwrap();
    assert_eq!(pool.current_num_threads(), 4);
    let loans = portfolio();
    let warm = forecast(&pool, &loans);
    let start = Instant::now();
    let result = forecast(&pool, &loans);
    let ns = start.elapsed().as_nanos();
    assert_eq!(result.active, warm.active);
    assert_eq!(result.paid_off, warm.paid_off);
    assert_eq!(result.cash, warm.cash);
    assert_eq!(result.interest, warm.interest);
    assert_eq!(result.balance, warm.balance);
    println!("{}", ns);
    println!(
        "{} {} {} {} {}",
        result.active, result.paid_off, result.cash, result.interest, result.balance
    );
}
