"""Compare four feature sets for the setup clustering on one competition (Euro 2024 by default).

For each feature set and k = 3..5 it reports the k-means silhouette (seed 0) and the split-half ARI:
the matches are split into two random halves (seed 0); for each half, a model fitted on the other half
labels it and a model fitted on the half alone labels it again, and the ARI compares the two labelings.
Each split-half ARI is the median over the same ten k-means seeds that setups.holdout_stability uses.

Feature sets (counts per cell of the setups grid, keepers and the taker excluded):
  full40_std           attackers and defenders in all 20 cells (40 counts), standardised
  att20_defdepth_sqrt  attackers in all 20 cells plus defenders summed by depth band (24), sqrt
  att9_box_sqrt        attackers in the nine cells inside the box (the default), sqrt
  att20_sqrt_pca6      attackers in all 20 cells, sqrt, reduced to 6 principal components

usage: python scripts/feature_sets.py corners_55_282
Writes reports/feature_sets_<tag>.csv
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from p6a import load, setups  # noqa: E402

tag = sys.argv[1].removeprefix("corners_") if len(sys.argv) > 1 else "55_282"
KS = (3, 4, 5)

elig, H = setups.setup_table(tag)
X_L, Y_L = setups.X_LABELS, setups.Y_LABELS
ATT20 = [f"att_{x}_{y}" for x in X_L for y in Y_L]
ALL40 = ATT20 + [f"def_{x}_{y}" for x in X_L for y in Y_L]
ATT9 = [f"att_{x}_{y}" for x in ("edge", "box", "six") for y in ("near", "cen", "far")]


def raw(name: str, h: pd.DataFrame) -> np.ndarray:
    if name == "full40_std":
        return h[ALL40].to_numpy(float)
    if name == "att20_defdepth_sqrt":
        dep = np.column_stack([h[[f"def_{x}_{y}" for y in Y_L]].sum(axis=1) for x in X_L])
        return np.sqrt(np.column_stack([h[ATT20].to_numpy(float), dep]))
    if name == "att9_box_sqrt":
        return np.sqrt(h[ATT9].to_numpy(float))
    if name == "att20_sqrt_pca6":
        return np.sqrt(h[ATT20].to_numpy(float))
    raise ValueError(name)


def transformer(name: str):
    """Fitted on the rows a model is trained on, then applied to any rows (as setups.fit does)."""
    if name == "full40_std":
        return StandardScaler()
    if name == "att20_sqrt_pca6":
        return PCA(n_components=6, random_state=0)
    return None


def fit_transform(name, R_fit, R_apply):
    t = transformer(name)
    if t is None:
        return R_fit, R_apply
    t.fit(R_fit)
    return t.transform(R_fit), t.transform(R_apply)


rng = np.random.default_rng(0)
mids = elig.match_id.unique()
rng.shuffle(mids)
half_a = elig.set_index("corner_id").loc[H.index, "match_id"].isin(mids[: len(mids) // 2]).to_numpy()
print(f"{tag}: {len(H)} frames, halves of {half_a.sum()} and {(~half_a).sum()}")

rows = []
for name in ("full40_std", "att20_defdepth_sqrt", "att9_box_sqrt", "att20_sqrt_pca6"):
    R = raw(name, H)
    Z_all, _ = fit_transform(name, R, R)
    for k in KS:
        km = KMeans(n_clusters=k, n_init=20, random_state=0).fit(Z_all)
        row = dict(feature_set=name, dims=Z_all.shape[1], k=k, silhouette=silhouette_score(Z_all, km.labels_))
        for label, test in (("A", half_a), ("B", ~half_a)):
            aris = []
            for seed in setups.STABILITY_SEEDS:
                Z_other, Z_test_by_other = fit_transform(name, R[~test], R[test])
                Z_test, _ = fit_transform(name, R[test], R[test])
                m_other = KMeans(n_clusters=k, n_init=20, random_state=seed).fit(Z_other)
                m_test = KMeans(n_clusters=k, n_init=20, random_state=seed).fit(Z_test)
                aris.append(adjusted_rand_score(m_other.predict(Z_test_by_other), m_test.predict(Z_test)))
            row[f"splithalf_ari_{label}"] = float(np.median(aris))
        rows.append(row)

out = pd.DataFrame(rows)
out.to_csv(load.REPORTS / f"feature_sets_{tag}.csv", index=False)
summ = out.assign(ari_lo=out[["splithalf_ari_A", "splithalf_ari_B"]].min(axis=1),
                  ari_hi=out[["splithalf_ari_A", "splithalf_ari_B"]].max(axis=1)) \
          .groupby("feature_set", sort=False).agg(dims=("dims", "first"), sil_min=("silhouette", "min"),
                                                  sil_max=("silhouette", "max"), ari_min=("ari_lo", "min"),
                                                  ari_max=("ari_hi", "max"))
print(summ.round(3).to_string())
print("->", load.REPORTS / f"feature_sets_{tag}.csv")
