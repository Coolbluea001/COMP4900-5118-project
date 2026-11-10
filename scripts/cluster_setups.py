"""Week-2 (Owner B): cluster static corner setups.

usage: python scripts/cluster_setups.py <tag> [k]
  e.g. python scripts/cluster_setups.py corners_55_282
       python scripts/cluster_setups.py corners_all360 5

Writes:
  data/processed/setup_clusters_<tag>.parquet   corner_id, cluster_id
  reports/clusters_<tag>_selection.csv          silhouette / BIC per k
  reports/clusters_<tag>_stability.csv          hold-out ARI per competition (if >1)
  reports/clusters_<tag>.png                    centroid heatmaps
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from mplsoccer import VerticalPitch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from p6a import load, setups  # noqa: E402

tag = sys.argv[1].removeprefix("corners_") if len(sys.argv) > 1 else "55_282"
k_arg = int(sys.argv[2]) if len(sys.argv) > 2 else None

elig, H = setups.setup_table(tag)
print(f"eligible setups (360, delivered, visible_frac>={setups.MIN_VISIBLE_FRAC}): {len(H)}")
print(f"features: {H.shape[1]}  | mean attackers counted {H.filter(like='att_').sum(1).mean():.1f}, defenders {H.filter(like='def_').sum(1).mean():.1f}")

sel = setups.model_selection(H)
sel.to_csv(load.REPORTS / f"clusters_{tag}_selection.csv", index=False)
print(sel.round(3).to_string(index=False))
groups = elig.set_index("corner_id").loc[H.index, "competition"] if elig.competition_id.nunique() > 1 else None
if k_arg:
    k, cand = k_arg, None
else:
    k, cand = setups.choose_k(sel, len(H), h=H, groups=groups)
    print("candidates (silhouette within 0.02 of best, min cluster >= 5%):"); print(cand[["k", "kmeans_silhouette", "min_cluster", "mean_ari", "min_ari"]].round(3).to_string(index=False))
    cand.to_csv(load.REPORTS / f"clusters_{tag}_candidates.csv", index=False)
print(f"-> k = {k} ({'given' if k_arg else 'highest minimum hold-out ARI among near-best silhouettes'})  features={setups.DEFAULT_FEATURES}")

scaler, model = setups.fit(H, k)
labels = setups.relabel_by_size(setups.predict(scaler, model, H))   # cluster 0 = largest
out = pd.DataFrame({"corner_id": H.index, "cluster_id": labels})
out.to_parquet(load.PROCESSED / f"setup_clusters_{tag}.parquet", index=False)

# cluster summary joined to outcomes
j = elig.merge(out, on="corner_id")
summ = j.groupby("cluster_id").agg(n=("corner_id", "size"), att_in_box=("n_att_in_box", "mean"),
                                   def_in_box=("n_def_in_box", "mean"), shot_rate=("shot_in_window", "mean"),
                                   goal_rate=("goal", "mean"), xg=("shot_xg", lambda s: s.fillna(0).mean()),
                                   inswing_share=("technique", lambda s: (s == "Inswinging").mean()))
print(summ.round(3).to_string())
summ.to_csv(load.REPORTS / f"clusters_{tag}_summary.csv")

# hold-out stability by competition when there is more than one
if elig.competition_id.nunique() > 1:
    stab = setups.holdout_stability(H, elig.set_index("corner_id").loc[H.index, "competition"], k)
    stab.to_csv(load.REPORTS / f"clusters_{tag}_stability.csv", index=False)
    print(f"hold-out stability (ARI, median over {len(setups.STABILITY_SEEDS)} k-means seeds; min-max):")
    print(stab.round(3).to_string(index=False))
else:
    # single competition: split by match halves and compare
    rng = np.random.default_rng(0)
    mids = elig.match_id.unique(); rng.shuffle(mids)
    grp = elig.set_index("corner_id").loc[H.index, "match_id"].isin(mids[: len(mids) // 2]).map({True: "A", False: "B"})
    stab = setups.holdout_stability(H, grp, k)
    print(f"split-half stability (ARI, median over {len(setups.STABILITY_SEEDS)} k-means seeds; min-max):")
    print(stab.round(3).to_string(index=False))
    stab.to_csv(load.REPORTS / f"clusters_{tag}_stability.csv", index=False)

# centroid heatmaps
grids = setups.centroid_grids(H, labels)
pitch = VerticalPitch(pitch_type="statsbomb", half=True, line_color="grey", pitch_color="white")
fig, axes = plt.subplots(2, k, figsize=(3.2 * k, 5.2))
for cl in range(k):
    for r, side in enumerate(("att", "def")):
        ax = axes[r, cl]; pitch.draw(ax=ax)
        g = grids[cl][side]
        for xi in range(len(setups.X_LABELS)):
            for yi in range(len(setups.Y_LABELS)):
                x0, x1 = setups.X_EDGES[xi], setups.X_EDGES[xi + 1]
                y0, y1 = setups.Y_EDGES[yi], setups.Y_EDGES[yi + 1]
                v = g[xi, yi]
                ax.add_patch(plt.Rectangle((y0, x0), y1 - y0, x1 - x0, color="#c44e52" if side == "att" else "#4c72b0",
                                           alpha=min(0.85, v / 3.5), lw=0))
                if v >= 0.3:
                    ax.text((y0 + y1) / 2, (x0 + x1) / 2, f"{v:.1f}", ha="center", va="center", fontsize=7)
        if r == 0:
            ax.set_title(f"cluster {cl}  n={int((labels == cl).sum())}\nshot {summ.loc[cl, 'shot_rate']:.0%}  xG {summ.loc[cl, 'xg']:.3f}", fontsize=9)
        ax.set_ylim(92, 121); ax.set_xlim(-2, 82)
axes[0, 0].set_ylabel("attackers", fontsize=10); axes[1, 0].set_ylabel("defenders", fontsize=10)
fig.suptitle(f"Static setup clusters — {tag} (mean players per cell; taker at left/bottom, near post = left)", fontsize=10)
fig.tight_layout()
fig.savefig(load.REPORTS / f"clusters_{tag}.png", dpi=130)
print("->", load.REPORTS / f"clusters_{tag}.png")
