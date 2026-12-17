"""Week-3 (Owner C): per-team distributions with shrinkage + signature figures.

usage: python scripts/team_signatures.py <tag> [n_example_teams]
Writes:
  data/processed/team_table_<tag>.parquet / .csv   one row per team
  reports/signature_<tag>_<team>.png               one figure per example team (largest n)
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from p6a import load, teams  # noqa: E402

tag = sys.argv[1].removeprefix("corners_") if len(sys.argv) > 1 else "55_282"
n_ex = int(sys.argv[2]) if len(sys.argv) > 2 else 3

c = teams.load_table(tag)
pool = teams.pooled_by_sex(c)
print(f"deliveries: {len(c)} | teams: {c.team.nunique()} | alpha = {teams.ALPHA}")
for sx, pl in pool.items():
    print(f"pool[{sx}] rates:", {k: round(pl[k], 3) for k in teams.RATES}, "| xG/corner", round(pl["xg_per_corner"], 3))

tbl = teams.all_teams_table(c, pool)
tbl.to_parquet(load.PROCESSED / f"team_table_{tag}.parquet", index=False)
tbl.to_csv(load.PROCESSED / f"team_table_{tag}.csv", index=False)
cols = ["team", "n", "shot_rate", "shot_rate_lo", "shot_rate_hi", "goal_rate", "first_contact_won", "top_technique", "top_end_zone", "top_cluster_id"]
print(tbl[cols].head(10).round(3).to_string(index=False))

def bar_sig(ax, d: pd.DataFrame, title: str):
    y = np.arange(len(d))
    ax.barh(y, d.pool, color="#d0d0d0", label="pool")
    ax.barh(y, d.shrunk, height=0.5, color=np.where(d.flag > 0, "#c44e52", np.where(d.flag < 0, "#4c72b0", "#888")), label="team (shrunk)")
    ax.errorbar(d.shrunk, y, xerr=d.sd, fmt="none", ecolor="k", capsize=2, lw=0.8)
    ax.set_yticks(y); ax.set_yticklabels([f"{i} (n={int(n)})" for i, n in zip(d.index, d.n)], fontsize=8)
    ax.set_title(title, fontsize=10); ax.invert_yaxis(); ax.set_xlim(0, max(0.05, d[["pool", "shrunk"]].max().max() * 1.25))

for team in tbl.team.head(n_ex):
    p = teams.team_profile(c, team, pool)
    fig, axes = plt.subplots(1, 4, figsize=(17, 4.2))
    bar_sig(axes[0], p["technique"], "Delivery technique")
    bar_sig(axes[1], p["end_zone"], "End zone")
    bar_sig(axes[2], p["cluster_id"], "Setup cluster")
    ax = axes[3]
    names = list(teams.RATES)
    vals = [p[n]["shrunk"] for n in names]; lo = [p[n]["lo"] for n in names]; hi = [p[n]["hi"] for n in names]
    pools = [p[n]["pool"] for n in names]
    y = np.arange(len(names))
    ax.barh(y, pools, color="#d0d0d0", label="pool"); ax.barh(y, vals, height=0.5, color="#55a868", label="team (shrunk)")
    ax.errorbar(vals, y, xerr=[np.array(vals) - lo, np.array(hi) - vals], fmt="none", ecolor="k", capsize=2, lw=0.8)
    ax.set_yticks(y); ax.set_yticklabels(names, fontsize=8); ax.invert_yaxis(); ax.set_title("Outcome rates (90% CI)", fontsize=10)
    ax.legend(fontsize=7, loc="lower right")
    fig.suptitle(f"{team}: {p['n_deliveries']} deliveries ({p['n_360']} with 360), {', '.join(p['competitions'])}. "
                 f"Red and blue mean above and below the pool by more than one sd", fontsize=10)
    fig.tight_layout()
    out = load.REPORTS / f"signature_{tag}_{team.replace(' ', '_')}.png"
    fig.savefig(out, dpi=120); plt.close(fig)
    print("->", out)
