"""Compare per-event errors from two policies, locally and without dependencies."""

import argparse
import csv
import math
from decimal import Decimal
from pathlib import Path
from statistics import mean
from typing import TextIO

HEADER = ["step", "fixed_error", "adaptive_error"]
LIMIT = 10_000
THRESHOLD = 0.05


def exact_mcnemar(improved: int, worsened: int) -> Decimal:
    """Two-sided exact binomial test on discordant pairs."""
    n = improved + worsened
    if n == 0:
        return Decimal(1)
    # Accumulate C(n,0) ... C(n,k) with integer arithmetic before dividing.
    # Decimal keeps very small p-values from rounding to zero.
    term = total = 1
    for i in range(1, min(improved, worsened) + 1):
        term = term * (n - i + 1) // i
        total += term
    return min(Decimal(1), Decimal(2 * total) / Decimal(2**n))


def read_error(value: str, line: int) -> float:
    try:
        number = float(value)
    except ValueError:
        raise ValueError(f"Line {line}: enter both errors as numbers.") from None
    if not math.isfinite(number) or number < 0:
        raise ValueError(f"Line {line}: errors must be finite and nonnegative.")
    return number


def analyze(file: TextIO) -> dict:
    rows = csv.reader(file, strict=True)
    if next(rows, None) != HEADER:
        raise ValueError("Expected header " + ",".join(HEADER))

    seen = set()
    fixed, adaptive = [], []
    improved = worsened = 0
    for row in rows:
        if len(seen) >= LIMIT:
            raise ValueError(f"Limit is {LIMIT} paired rows.")
        if len(row) != 3:
            raise ValueError(f"Line {rows.line_num}: expected three fields.")
        step = row[0].strip()
        if not step or step in seen:
            raise ValueError(f"Line {rows.line_num}: step must be nonempty and unique.")
        seen.add(step)
        f = read_error(row[1], rows.line_num)
        a = read_error(row[2], rows.line_num)
        fixed.append(f)
        adaptive.append(a)
        if f > THRESHOLD >= a:
            improved += 1
        elif a > THRESHOLD >= f:
            worsened += 1

    n = len(seen)
    if n == 0:
        raise ValueError("Include at least one paired row.")
    return {
        "n": n,
        "fixed_mean": mean(fixed),
        "adaptive_mean": mean(adaptive),
        "fixed_outage": sum(x > THRESHOLD for x in fixed) / n,
        "adaptive_outage": sum(x > THRESHOLD for x in adaptive) / n,
        "change_pp": 100 * (worsened - improved) / n,
        "improved": improved,
        "worsened": worsened,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_path", type=Path)
    parser.add_argument("--independent", action="store_true",
                        help="Show exact McNemar p-value for independent pairs only.")
    args = parser.parse_args()
    try:
        with args.csv_path.open(encoding="utf-8-sig", newline="") as file:
            results = analyze(file)
    except (OSError, csv.Error, ValueError) as error:
        parser.error(str(error))

    print(f"Paired events: {results['n']}  |  Outage if error > {THRESHOLD}")
    print("Policy       Mean error      Outage")
    for name in ("fixed", "adaptive"):
        print(f"{name.title():10} {results[name + '_mean']:12.6g} "
              f"{results[name + '_outage']:11.2%}")
    print(f"Adaptive minus fixed: {results['change_pp']:+.2f} percentage points")
    print(f"Absolute gap: {abs(results['change_pp']):.2f} percentage points")
    print(f"Fixed-only outages: {results['improved']}")
    print(f"Adaptive-only outages: {results['worsened']}")
    if args.independent:
        p = exact_mcnemar(results["improved"], results["worsened"])
        print(f"Exact two-sided McNemar p (assumes independent pairs): {p:.6g}")
    else:
        print("Descriptive only. Adjacent steps can be correlated. See docs/paired.md.")


if __name__ == "__main__":
    main()
