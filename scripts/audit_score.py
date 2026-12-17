"""Score the manual audit sheet (reports/audit_sample.csv) once it has been marked.

Each reviewer marks every field in their own columns (r1_* and r2_*): 1, ok, yes or y when the label is right,
0, wrong, no or n when it is wrong. Empty cells are left out and counted. For each of the five fields it prints:
  - accuracy on the random stratum (the error-rate estimate) with a Wilson 90 % interval, per reviewer;
  - if final_<field>_ok columns exist (the reconciled marks), the same for them;
  - Cohen's kappa between the two reviewers on the rows both have marked;
  - the edge-case stratum separately (it is not a random sample, so it gets no interval).
A field passes at 95 % or better on the random stratum (README Reference L).

usage: python scripts/audit_score.py [path to the marked csv]
"""
import math
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from p6a import load  # noqa: E402

FIELDS = ("class", "zone", "first_contact", "chain_end", "outcome")
Z90 = 1.6448536269514722          # two-sided 90 %
PASS = 0.95
OK = {"1", "ok", "yes", "y", "true", "1.0"}
WRONG = {"0", "wrong", "no", "n", "false", "0.0"}


def mark(v) -> float:
    s = str(v).strip().lower()
    if s in OK:
        return 1.0
    if s in WRONG:
        return 0.0
    return math.nan


def wilson(k: int, n: int, z: float = Z90) -> tuple[float, float]:
    if n == 0:
        return math.nan, math.nan
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return centre - half, centre + half


def kappa(a: pd.Series, b: pd.Series) -> float:
    both = a.notna() & b.notna()
    a, b = a[both], b[both]
    if len(a) == 0:
        return math.nan
    po = (a == b).mean()
    pe = a.mean() * b.mean() + (1 - a.mean()) * (1 - b.mean())
    return math.nan if pe == 1 else (po - pe) / (1 - pe)


path = Path(sys.argv[1]) if len(sys.argv) > 1 else load.REPORTS / "audit_sample.csv"
s = pd.read_csv(path, dtype=str, keep_default_na=False)
rand = s.stratum == "random"
print(f"{path.name}: {len(s)} rows, {rand.sum()} random, {(~rand).sum()} edge cases")

marked_any = False
for f in FIELDS:
    print(f"\n{f}")
    cols = {r: f"{r}_{f}_ok" for r in ("r1", "r2", "final") if f"{r}_{f}_ok" in s.columns}
    m = {r: s[c].map(mark) for r, c in cols.items()}
    for r, v in m.items():
        rv = v[rand]
        n, k = int(rv.notna().sum()), int(rv.sum(skipna=True))
        if n == 0:
            print(f"  {r}: not marked")
            continue
        marked_any = True
        lo, hi = wilson(k, n)
        ev = v[~rand]
        edge = f"{int(ev.sum(skipna=True))} of {int(ev.notna().sum())}" if ev.notna().any() else "not marked"
        print(f"  {r}: random {k} of {n} = {k / n:.1%} [90 % Wilson {lo:.1%}, {hi:.1%}] "
              f"{'pass' if k / n >= PASS else 'FAIL'} | unmarked {int(rv.isna().sum())} | edge cases {edge}")
    if "r1" in m and "r2" in m and m["r1"].notna().any() and m["r2"].notna().any():
        print(f"  Cohen's kappa r1 vs r2 (random stratum): {kappa(m['r1'][rand], m['r2'][rand]):.2f}")

if not marked_any:
    print("\nNo marks found yet: fill the r1_* (and r2_*) columns with ok or wrong and run again.")
