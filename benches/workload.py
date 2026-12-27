"""Four-worker installment loan forecast checked against Rust Rayon."""

from pathlib import Path
import re
import subprocess

FIELDS = ("active", "paid_off", "cash_cents", "interest_cents", "balance_cents")
# Independent serial calculation using divmod for rounding and principal
# conservation to recover cash from opening principal, interest and balance.
REFERENCE = (399_979, 364_949, 1_062_283_448_870, 73_649_856_660, 30_913_793_224)


def describe():
    return {
        "peer": "Rust Rayon",
        "version": "1.12.0",
        "workers": 4,
        "loans": 500_000,
        "months": 60,
        "seed": 71,
        "options": "map and reduce, default partitioning, exact integer cents",
    }


def setup():
    pass


def _parse(lines):
    if len(lines) != 1 or not re.fullmatch(r"[0-9]+(?: [0-9]+){4}", lines[0]):
        raise ValueError("expected five unsigned integer portfolio totals")
    return tuple(map(int, lines[0].split()))


def peer():
    lines = subprocess.run(
        [Path(__file__).resolve().parents[1] / ".work/bench/peer"], check=True, text=True, stdout=subprocess.PIPE, timeout=120
    ).stdout.splitlines()
    if not lines or not re.fullmatch(r"[1-9][0-9]*", lines[0]):
        raise ValueError("invalid Rayon elapsed nanoseconds")
    totals = _parse(lines[1:])
    if totals != REFERENCE:
        raise ValueError(f"Rayon disagrees with serial forecast: {totals}")
    return int(lines[0]), totals


def check(lines, expected):
    totals = _parse(lines)
    if totals != expected or totals != REFERENCE:
        raise ValueError(f"portfolio totals differ: {totals} versus {expected}")
    return dict(zip(FIELDS, totals, strict=True))
