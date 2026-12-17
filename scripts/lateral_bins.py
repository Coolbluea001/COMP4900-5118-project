"""Do finer width bins give stable setups? (the lateral-position test in README Reference G)

Rebuilds the attacker histogram over the penalty box with the central band split at the centre of the goal
(y = 40, a 3x4 grid) or at the posts (y = 36 and 44, a 3x5 grid) and reports, for k = 3..6, the minimum
hold-one-competition-out ARI next to the default 3x3 grid. It uses setups.holdout_stability unchanged, so
each ARI is the median over the same ten k-means seeds and competitions under 50 frames are not held out.
It also reports how many in-box attacker positions lie in the central band (30 <= y <= 50) over all
delivered corners with a freeze frame (keepers excluded, side-normalised).

usage: python scripts/lateral_bins.py corners_all360
Writes reports/lateral_bins_<tag>.csv and reports/lateral_bins_<tag>.txt
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from p6a import load, setups  # noqa: E402

tag = sys.argv[1].removeprefix("corners_") if len(sys.argv) > 1 else "all360"
KS = (3, 4, 5, 6)
GRIDS = {                       # width edges inside the box (y, side-normalised); depth bands as setups
    "3x3": [18, 30, 50, 62],
    "3x4": [18, 30, 40, 50, 62],
    "3x5": [18, 30, 36, 44, 50, 62],
}

elig, H = setups.setup_table(tag)
groups = elig.set_index("corner_id").loc[H.index, "competition"]
players = pd.read_parquet(load.PROCESSED / f"corner_players_{tag}.parquet")


def box_histogram(yedges: list[float]) -> pd.DataFrame:
    """Attackers per cell inside the box, same eligibility and exclusions as setups.zone_histograms."""
    p = players[players.corner_id.isin(H.index) & ~players.keeper & ~players.actor & players.teammate]
    p = p[(p.x >= 102) & (p.y >= 18) & (p.y < 62)].copy()
    p["xi"] = np.clip(np.digitize(p.x, [108, 114]), 0, 2)          # edge | box | six
    p["yi"] = np.digitize(p.y, yedges[1:-1])
    p["cell"] = "lat_" + p.xi.astype(str) + "_" + p.yi.astype(str)
    cols = [f"lat_{a}_{b}" for a in range(3) for b in range(len(yedges) - 1)]
    h = p.pivot_table(index="corner_id", columns="cell", values="x", aggfunc="size", fill_value=0)
    return h.reindex(index=H.index, columns=cols, fill_value=0)


# the rebuilt 3x3 grid must equal the features the clustering uses
base = box_histogram(GRIDS["3x3"]).to_numpy()
assert np.array_equal(base, H[setups.FEATURE_SETS["att_box"]].to_numpy()), "3x3 rebuild differs from setups features"

rows = []
for name, yedges in GRIDS.items():
    h = box_histogram(yedges)
    setups.FEATURE_SETS[f"lat_{name}"] = list(h.columns)       # sqrt scaling, as for att_box
    for k in KS:
        st = setups.holdout_stability(h, groups, k, features=f"lat_{name}")
        worst = st.loc[st.ari.idxmin()]
        rows.append(dict(grid=name, k=k, min_ari=float(st.ari.min()), worst_competition=worst.holdout,
                         mean_ari=float(st.ari.mean()), n_holdouts=len(st)))
out = pd.DataFrame(rows)
out.to_csv(load.REPORTS / f"lateral_bins_{tag}.csv", index=False)

c = pd.read_parquet(load.PROCESSED / f"corners_{tag}.parquet")
frames = c[c.has_360 & ~c.is_short].corner_id
a = players[players.corner_id.isin(frames) & ~players.keeper & players.teammate]
a = a[(a.x >= 102) & (a.y >= 18) & (a.y <= 62)]
central = int(a.y.between(30, 50).sum())

lines = [f"{tag}: {len(H)} clustered frames, {groups.nunique()} competitions ({(groups.value_counts() >= 50).sum()} held out)",
         f"in-box attacker positions, all {len(frames)} delivered frames with 360: {central:,} of {len(a):,} "
         f"({central / len(a):.1%}) have 30 <= y <= 50",
         "minimum hold-one-competition-out ARI (median over ten k-means seeds), k = " + ", ".join(map(str, KS)) + ":"]
for name in GRIDS:
    v = out[out.grid == name]
    lines.append(f"  {name}: " + ", ".join(f"{x:.2f}" for x in v.min_ari) +
                 f"  (range {v.min_ari.min():.2f} to {v.min_ari.max():.2f})")
txt = "\n".join(lines)
print(txt)
(load.REPORTS / f"lateral_bins_{tag}.txt").write_text(txt + "\n")
print("->", load.REPORTS / f"lateral_bins_{tag}.csv")
