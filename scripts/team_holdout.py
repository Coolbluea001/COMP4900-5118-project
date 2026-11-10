"""Later-match holdout for team profiles.

Question: does a team's corner profile, estimated from its earlier matches, predict its
later corners better than simply assuming the team is average?

Population  teams with >= 30 deliveries in the tag (default all360, the dossier set).
Split       each team's matches sorted by date (match_id breaks ties); the earliest
            matches go to the "early" half until it holds at least half of the team's
            deliveries, the rest are "later". A team needs >= 10 deliveries in each half.
Pool        same-sex pool built from every delivery except the team's later matches,
            so nothing being predicted is used to build the prediction.
Models      scored on the later corners:
              pool    p = pool share
              shrunk  p = (early counts + ALPHA * pool) / (n_early + ALPHA)   (dossier model)
              raw     p = (early counts + 0.5) / (n_early + 0.5 K)            (no pooling)
Score       mean log-likelihood per later corner; gain = model - pool, in nats per corner.
Dimensions  technique, end_zone, cluster_id (setups: corners with a cluster label only,
            >= 10 per half).

Pass criterion, fixed before the first run: a dimension of the profile is reliable if
the mean shrunk gain across teams is > 0 and its 90 % bootstrap interval (resampling
teams, 10,000 draws, seed 0) lies entirely above 0.

Also reported: the share of teams with a positive gain; for every category flagged in the
early half (|shrunk - pool| > 1 posterior sd and informative, as in the dossiers) whether
the later raw share lands on the same side of the pool; and for the shot rate, the Brier
score of the later corners under the shrunk rate vs the pool rate (gain = pool - shrunk).

usage: python scripts/team_holdout.py [tag]     (default all360)
writes reports/team_holdout_<tag>.csv (per team and dimension) and .txt (summary)
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from p6a import load, teams  # noqa: E402

TAG = sys.argv[1].removeprefix("corners_") if len(sys.argv) > 1 else "all360"
MIN_N, MIN_HALF, MIN_HALF_CLUSTER = 30, 10, 10
DIMS = ["technique", "end_zone", "cluster_id"]
B, SEED, EPS = 10_000, 0, 1e-6

c = teams.load_table(TAG)
dates = pd.concat([pd.read_parquet(p)[["match_id", "match_date"]] for p in load.INTERIM.glob("matches_*.parquet")])
dates = dates.drop_duplicates("match_id").set_index("match_id")["match_date"]
c["match_date"] = c.match_id.map(dates)
assert c.match_date.notna().all(), "missing match dates"

n_by_team = c.groupby("team").size()
rows, flag_rows = [], []
for team in n_by_team[n_by_team >= MIN_N].index:
    t = c[c.team == team]
    order = t.groupby("match_id").agg(date=("match_date", "first"), n=("corner_id", "size")).sort_values(["date"]).reset_index()
    order = order.sort_values(["date", "match_id"]).reset_index(drop=True)
    cum = order.n.cumsum()
    k = int((cum < len(t) / 2).sum()) + 1                  # first k matches reach half the deliveries
    early_m, later_m = set(order.match_id[:k]), set(order.match_id[k:])
    early, later = t[t.match_id.isin(early_m)], t[t.match_id.isin(later_m)]
    if len(early) < MIN_HALF or len(later) < MIN_HALF:
        continue
    sex = teams.team_sex(c, team)
    pool_df = c[(c.sex == sex) & ~((c.team == team) & c.match_id.isin(later_m))]
    base = dict(team=team, sex=sex, n=len(t), n_early=len(early), n_later=len(later),
                early_from=order.date.iloc[0], early_to=order.date.iloc[k - 1],
                later_from=order.date.iloc[k], later_to=order.date.iloc[-1])

    for dim in DIMS:
        e, l = early[dim].dropna().astype(str), later[dim].dropna().astype(str)
        if dim == "cluster_id" and (len(e) < MIN_HALF_CLUSTER or len(l) < MIN_HALF_CLUSTER):
            continue
        p_pool = pool_df[dim].dropna().astype(str).value_counts(normalize=True)
        cats = p_pool.index.union(e.unique()).union(l.unique())
        p_pool = p_pool.reindex(cats, fill_value=0.0).clip(lower=EPS)
        p_pool = p_pool / p_pool.sum()
        prof = teams.shrink_categorical(e.value_counts(), p_pool, teams.ALPHA)
        shrunk = prof.shrunk
        raw = (e.value_counts().reindex(cats, fill_value=0) + 0.5) / (len(e) + 0.5 * len(cats))
        ll = {name: float(np.log(p.loc[l.values]).mean()) for name, p in
              (("pool", p_pool), ("shrunk", shrunk), ("raw", raw))}
        rows.append(dict(base, dimension=dim, n_early_dim=len(e), n_later_dim=len(l),
                         ll_pool=ll["pool"], ll_shrunk=ll["shrunk"], ll_raw=ll["raw"],
                         gain_shrunk=ll["shrunk"] - ll["pool"], gain_raw=ll["raw"] - ll["pool"]))
        later_share = l.value_counts(normalize=True).reindex(cats, fill_value=0.0)
        for cat, r in prof[prof.flag != 0].iterrows():
            flag_rows.append(dict(team=team, dimension=dim, category=cat, flag=int(r.flag),
                                  early_shrunk=r.shrunk, pool=r.pool, later_share=later_share[cat],
                                  same_side=bool(np.sign(later_share[cat] - r.pool) == r.flag)))

    y = later.shot_in_window.astype(float).to_numpy()
    r_pool = float(pool_df.shot_in_window.mean())
    r_shrunk = (early.shot_in_window.sum() + teams.ALPHA * r_pool) / (len(early) + teams.ALPHA)
    brier_pool, brier_shrunk = float(((y - r_pool) ** 2).mean()), float(((y - r_shrunk) ** 2).mean())
    rows.append(dict(base, dimension="shot_rate", n_early_dim=len(early), n_later_dim=len(later),
                     brier_pool=brier_pool, brier_shrunk=brier_shrunk, gain_shrunk=brier_pool - brier_shrunk))

res = pd.DataFrame(rows)
flags = pd.DataFrame(flag_rows)
res.to_csv(load.REPORTS / f"team_holdout_{TAG}.csv", index=False)
flags.to_csv(load.REPORTS / f"team_holdout_{TAG}_flags.csv", index=False)

rng = np.random.default_rng(SEED)


def boot_ci(x: np.ndarray) -> tuple[float, float]:
    idx = rng.integers(0, len(x), size=(B, len(x)))
    m = x[idx].mean(axis=1)
    return float(np.percentile(m, 5)), float(np.percentile(m, 95))


lines = [f"Later-match holdout, tag {TAG}: teams with >= {MIN_N} deliveries split by match date",
         f"teams evaluated: {res.team.nunique()}  (alpha = {teams.ALPHA:g}; criterion: mean shrunk gain > 0 with 90 % CI above 0)", ""]
for dim in DIMS + ["shot_rate"]:
    d = res[res.dimension == dim]
    if not len(d):
        continue
    g = d.gain_shrunk.to_numpy()
    lo, hi = boot_ci(g)
    unit = "Brier points" if dim == "shot_rate" else "nats/corner"
    verdict = "PASS" if (g.mean() > 0 and lo > 0) else "FAIL"
    line = (f"{dim:10s} teams {len(d):3d} | shrunk gain {g.mean():+.4f} {unit} [90% CI {lo:+.4f}, {hi:+.4f}] "
            f"| teams with gain > 0: {(g > 0).sum()}/{len(d)} | {verdict}")
    if dim != "shot_rate":
        gr = d.gain_raw.to_numpy(); rlo, rhi = boot_ci(gr)
        line += f"\n{'':10s} raw (no pooling) gain {gr.mean():+.4f} [{rlo:+.4f}, {rhi:+.4f}] | teams > 0: {(gr > 0).sum()}/{len(d)}"
        f = flags[flags.dimension == dim] if len(flags) else flags
        if len(f):
            line += f"\n{'':10s} flagged in early half: {len(f)}; later share on the same side of the pool: {int(f.same_side.sum())}/{len(f)} ({f.same_side.mean():.0%})"
    lines.append(line)
report = "\n".join(lines)
print(report)
(load.REPORTS / f"team_holdout_{TAG}.txt").write_text(report + "\n")
