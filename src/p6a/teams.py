"""Layer 4 (Owner C): per-team delivery / setup / outcome distributions with shrinkage.

Per-team n is small (median 15 deliveries at Euro 2024, 11 in the 360 subset), so
every team-level estimate is shrunk toward the pooled distribution:

  categorical mix (technique, end_zone, cluster):  Dirichlet-multinomial
      p_team = (counts + alpha * p_pool) / (n + alpha)
  rates (shot, goal, first-contact win):           Beta-binomial
      r_team = (successes + alpha * r_pool) / (n + alpha)

alpha is the prior strength in "pseudo-corners". alpha = 15 means a team needs
~15 corners before its own data outweighs the pool. Credible intervals come
from the posterior Beta / Dirichlet directly.

A team "signature" is p_team - p_pool per category (positive = does this more
than the pool), reported only where |signature| exceeds its posterior sd.

Pools are computed SEPARATELY for men's and women's competitions (in the 360
subset women's deliveries lead to a shot 41.6 % of the time against 32.6 % for
men, and a goal 4.2 % against 2.8 %; one pool would flag most women's teams as
"above pool" on outcomes). A team is always compared to the pool of its own sex.

Later-match holdout (scripts/team_holdout.py): the shrunk setup mix predicts a
team's later corners better than the pool; technique, end zone and the shot rate
do not, so those describe past corners rather than forecast future ones.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import beta as beta_dist

from . import load

ALPHA = 15.0
CATEGORICALS = ["technique", "end_zone", "cluster_id"]
RATES = {
    "shot_rate": "shot_in_window",
    "goal_rate": "goal",
    "first_contact_won": "_fc_att",
    "retained": "possession_retained",
}


def load_table(tag: str, with_clusters: bool = True) -> pd.DataFrame:
    c = pd.read_parquet(load.PROCESSED / f"corners_{tag}.parquet")
    c = c[~c.is_short].copy()
    c["_fc_att"] = c.fc_team == "attacking"
    if with_clusters:
        p = load.PROCESSED / f"setup_clusters_{tag}.parquet"
        if p.exists():
            cl = pd.read_parquet(p)
            c = c.merge(cl, on="corner_id", how="left")
    if "cluster_id" not in c:
        c["cluster_id"] = np.nan
    c["cluster_id"] = c.cluster_id.astype("Int64").astype(str).replace("<NA>", np.nan)
    return c


def pooled(c: pd.DataFrame) -> dict:
    """Pool for one group of corners (call per sex; see pooled_by_sex)."""
    out = {}
    for col in CATEGORICALS:
        s = c[col].dropna().astype(str)
        out[col] = s.value_counts(normalize=True)
    for name, col in RATES.items():
        out[name] = float(c[col].mean())
    out["xg_per_corner"] = float(c.shot_xg.fillna(0).mean())
    return out


def pooled_by_sex(c: pd.DataFrame) -> dict[str, dict]:
    return {sx: pooled(g) for sx, g in c.groupby("sex")}


def team_sex(c: pd.DataFrame, team: str) -> str:
    return c.loc[c.team == team, "sex"].mode().iloc[0]


def shrink_categorical(counts: pd.Series, p_pool: pd.Series, alpha: float = ALPHA) -> pd.DataFrame:
    counts = counts.reindex(p_pool.index, fill_value=0)
    n = counts.sum()
    a_post = counts + alpha * p_pool          # Dirichlet posterior params
    a0 = a_post.sum()
    mean = a_post / a0
    sd = np.sqrt(mean * (1 - mean) / (a0 + 1))
    sig = mean - p_pool
    # flag only where the evidence is real: beyond 1 posterior sd AND the
    # category is common enough that absence/presence is informative
    # (team count >= 3 or expected count under the pool >= 3)
    informative = (counts >= 3) | (n * p_pool >= 3)
    return pd.DataFrame({"n": counts, "raw": counts / n if n else np.nan, "pool": p_pool,
                         "shrunk": mean, "sd": sd, "signature": sig,
                         "flag": np.where((sig.abs() > sd) & informative, np.sign(sig), 0)})


def shrink_rate(k: int, n: int, r_pool: float, alpha: float = ALPHA) -> dict:
    a, b = k + alpha * r_pool, (n - k) + alpha * (1 - r_pool)
    lo, hi = beta_dist.ppf([0.05, 0.95], a, b)
    return dict(n=n, k=k, raw=k / n if n else np.nan, pool=r_pool, shrunk=a / (a + b), lo=lo, hi=hi)


def team_profile(c: pd.DataFrame, team: str, pools: dict, alpha: float = ALPHA) -> dict:
    """pools = output of pooled_by_sex (keyed by sex) or a single pool dict."""
    t = c[c.team == team]
    sx = team_sex(c, team)
    pool = pools[sx] if sx in pools else pools
    prof = {"team": team, "sex": sx, "n_deliveries": len(t), "n_360": int(t.has_360.sum()),
            "competitions": sorted(t.competition.unique().tolist())}
    for col in CATEGORICALS:
        s = t[col].dropna().astype(str)
        prof[col] = shrink_categorical(s.value_counts(), pool[col], alpha)
    for name, col in RATES.items():
        prof[name] = shrink_rate(int(t[col].sum()), len(t), pool[name], alpha)
    prof["xg_per_corner"] = dict(raw=float(t.shot_xg.fillna(0).mean()), pool=pool["xg_per_corner"], n=len(t))
    return prof


def all_teams_table(c: pd.DataFrame, pools: dict, alpha: float = ALPHA) -> pd.DataFrame:
    """One row per team: n, shrunk rates with 90 % CI, dominant technique/zone/cluster."""
    rows = []
    for team in sorted(c.team.unique()):
        p = team_profile(c, team, pools, alpha)
        row = dict(team=team, sex=p["sex"], n=p["n_deliveries"], n_360=p["n_360"])
        for name in RATES:
            row[name] = p[name]["shrunk"]; row[f"{name}_lo"] = p[name]["lo"]; row[f"{name}_hi"] = p[name]["hi"]
        row["xg_per_corner_raw"] = p["xg_per_corner"]["raw"]
        for col in CATEGORICALS:
            d = p[col]
            row[f"top_{col}"] = d.shrunk.idxmax()
            row[f"top_{col}_share"] = d.shrunk.max()
            sig = d[d.flag != 0].signature
            row[f"{col}_signature"] = "; ".join(f"{k} {v:+.0%}" for k, v in sig.sort_values(key=abs, ascending=False).items())
        rows.append(row)
    return pd.DataFrame(rows).sort_values("n", ascending=False).reset_index(drop=True)
