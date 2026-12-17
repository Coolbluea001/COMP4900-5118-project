"""Layer 3 (Owner B): static-setup features and clustering from 360 freeze frames.

A setup is described by a zone-occupancy histogram — how many attackers and
defenders stand in each cell of a grid over the attacking end — which is
permutation-invariant by construction (player order in a frame is arbitrary).

Caveat the paper must state: these are *setups at delivery*, not routines.
The runs between delivery and first contact are not in the data.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import linear_sum_assignment
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.mixture import GaussianMixture
from sklearn.preprocessing import StandardScaler

from . import load

# Grid over the attacking end, after side normalisation (taker at y≈0).
X_EDGES = [90.0, 102.0, 108.0, 114.0, 120.0]   # outside-box strip | edge | box | six
Y_EDGES = [0.0, 18.0, 30.0, 50.0, 62.0, 80.0]  # near-wide | near | central | far | far-wide
X_LABELS = ["out", "edge", "box", "six"]
Y_LABELS = ["nwide", "near", "cen", "far", "fwide"]
MIN_VISIBLE_FRAC = 0.8
MIN_HOLDOUT_N = 50       # a hold-out competition needs at least this many setups to count


def feature_names() -> list[str]:
    return [f"{side}_{xl}_{yl}" for side in ("att", "def") for xl in X_LABELS for yl in Y_LABELS]


def zone_histograms(players: pd.DataFrame) -> pd.DataFrame:
    """One row per corner_id; columns = att_/def_ counts per grid cell."""
    p = players[~players.keeper & ~players.actor].copy()   # no keepers, no taker
    p["xi"] = np.clip(np.digitize(p.x, X_EDGES) - 1, 0, len(X_LABELS) - 1)
    p["yi"] = np.clip(np.digitize(p.y, Y_EDGES) - 1, 0, len(Y_LABELS) - 1)
    p["cell"] = np.where(p.teammate, "att", "def") + "_" + \
        np.array(X_LABELS)[p.xi] + "_" + np.array(Y_LABELS)[p.yi]
    h = p.pivot_table(index="corner_id", columns="cell", values="x", aggfunc="size", fill_value=0)
    h = h.reindex(columns=feature_names(), fill_value=0)
    return h.astype(int)


def setup_table(tag: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Corners eligible for clustering + their feature matrix."""
    c = pd.read_parquet(load.PROCESSED / f"corners_{tag}.parquet")
    p = pd.read_parquet(load.PROCESSED / f"corner_players_{tag}.parquet")
    elig = c[c.has_360 & ~c.is_short & (c.visible_frac >= MIN_VISIBLE_FRAC)]
    h = zone_histograms(p[p.corner_id.isin(elig.corner_id)])
    elig = elig.set_index("corner_id").loc[h.index].reset_index()
    return elig, h


# Feature sets. Compared on Euro 2024 by scripts/feature_sets.py (252 frames, k = 3-5, split-half ARI as the
# median over STABILITY_SEEDS; reports/feature_sets_55_282.csv):
#   full   : all 40 att+def cells, standardised  -> silhouette 0.07-0.09, split-half ARI 0.24-0.45
#   att_box: attackers only, 9 in-box cells, sqrt -> silhouette 0.37-0.38, split-half ARI 0.69-1.00
# Both sets that include defenders score lowest on both measures.
FEATURE_SETS = {
    "att_box": [f"att_{x}_{y}" for x in ("edge", "box", "six") for y in ("near", "cen", "far")],
    "full": None,  # all columns
}
DEFAULT_FEATURES = "att_box"


class _Sqrt:
    """sqrt transform for counts: tames the 0/1/2 jumps without blowing up rare cells."""
    def fit(self, X): return self
    def transform(self, X): return np.sqrt(np.asarray(X, float))
    def fit_transform(self, X): return self.transform(X)


def select_features(h: pd.DataFrame, features: str = DEFAULT_FEATURES) -> pd.DataFrame:
    cols = FEATURE_SETS[features]
    return h if cols is None else h[cols]


def _scaler(features: str):
    return StandardScaler() if features == "full" else _Sqrt()


def fit(h: pd.DataFrame, k: int, method: str = "kmeans", seed: int = 0, features: str = DEFAULT_FEATURES):
    X = select_features(h, features)
    scaler = _scaler(features).fit(X)
    Z = scaler.transform(X)
    if method == "kmeans":
        model = KMeans(n_clusters=k, n_init=20, random_state=seed).fit(Z)
    else:
        model = GaussianMixture(n_components=k, covariance_type="diag", n_init=5, random_state=seed).fit(Z)
    model._features = features
    return scaler, model


def predict(scaler, model, h: pd.DataFrame) -> np.ndarray:
    return model.predict(scaler.transform(select_features(h, model._features)))


def model_selection(h: pd.DataFrame, ks=range(2, 9), seed: int = 0, features: str = DEFAULT_FEATURES) -> pd.DataFrame:
    rows = []
    Z = _scaler(features).fit_transform(select_features(h, features))
    for k in ks:
        km = KMeans(n_clusters=k, n_init=20, random_state=seed).fit(Z)
        gm = GaussianMixture(n_components=k, covariance_type="diag", n_init=5, random_state=seed).fit(Z)
        rows.append(dict(k=k, kmeans_silhouette=silhouette_score(Z, km.labels_),
                         min_cluster=int(np.bincount(km.labels_).min()),
                         gmm_bic=gm.bic(Z), kmeans_inertia=km.inertia_))
    return pd.DataFrame(rows)


def choose_k(sel: pd.DataFrame, n: int, min_frac: float = 0.05, h: pd.DataFrame | None = None,
             groups: pd.Series | None = None, sil_tol: float = 0.02) -> tuple[int, pd.DataFrame]:
    """k = highest MINIMUM hold-out ARI among the k whose silhouette is within sil_tol of
    the best and whose smallest cluster holds >= min_frac of setups. Without groups
    (single competition) falls back to best silhouette. Returns (k, candidates table)."""
    ok = sel[sel.min_cluster >= min_frac * n]
    ok = ok if len(ok) else sel
    best = ok.kmeans_silhouette.max()
    cand = ok[ok.kmeans_silhouette >= best - sil_tol].copy()
    if groups is None or h is None or groups.nunique() < 2 or len(cand) == 1:
        cand["mean_ari"] = np.nan; cand["min_ari"] = np.nan
        return int(cand.sort_values("kmeans_silhouette", ascending=False).iloc[0].k), cand
    stabs = {int(k): holdout_stability(h, groups, int(k)) for k in cand.k}   # medians over seeds
    if any(len(v) == 0 for v in stabs.values()):   # no hold-out group large enough
        cand["mean_ari"] = np.nan; cand["min_ari"] = np.nan
        return int(cand.sort_values("kmeans_silhouette", ascending=False).iloc[0].k), cand
    cand["mean_ari"] = [stabs[int(k)].ari.mean() for k in cand.k]
    cand["min_ari"] = [stabs[int(k)].ari.min() for k in cand.k]
    # worst-case transfer across competitions is the criterion (independence hygiene)
    return int(cand.sort_values(["min_ari", "kmeans_silhouette"], ascending=False).iloc[0].k), cand


STABILITY_SEEDS = tuple(range(10))   # k-means restarts behind every hold-out ARI


def holdout_stability(h: pd.DataFrame, groups: pd.Series, k: int, seeds=STABILITY_SEEDS,
                      features: str = DEFAULT_FEATURES) -> pd.DataFrame:
    """For each group g: fit on all other groups, predict g; fit on g alone, predict g; the
    adjusted Rand index between the two labelings says whether the clusters found elsewhere
    are the clusters found in g (1 = identical). A single k-means seed is noisy for the
    smaller competitions (one competition ranged 0.54-1.00 across seeds), so each ARI is the
    median over `seeds`, with the min and max kept."""
    rows = []
    for g in groups.unique():
        test = (groups == g).to_numpy()
        if test.sum() < max(5 * k, MIN_HOLDOUT_N) or (~test).sum() < 5 * k:
            continue
        aris = []
        for seed in seeds:
            s_tr, m_tr = fit(h[~test], k, seed=seed, features=features)
            s_te, m_te = fit(h[test], k, seed=seed, features=features)
            aris.append(adjusted_rand_score(predict(s_tr, m_tr, h[test]), predict(s_te, m_te, h[test])))
        rows.append(dict(holdout=g, n=int(test.sum()), ari=float(np.median(aris)),
                         ari_min=float(np.min(aris)), ari_max=float(np.max(aris))))
    return pd.DataFrame(rows)


def relabel_by_size(labels: np.ndarray) -> np.ndarray:
    """Number clusters by size, largest first (ties by original id), so ids are reproducible."""
    sizes = pd.Series(labels).value_counts()
    order = sorted(sizes.index, key=lambda l: (-sizes[l], l))
    remap = {old: new for new, old in enumerate(order)}
    return np.array([remap[l] for l in labels])


def centroid_grids(h: pd.DataFrame, labels: np.ndarray) -> dict[int, dict[str, np.ndarray]]:
    """Mean occupancy per cell per cluster, as (len(X_LABELS) x len(Y_LABELS)) grids."""
    out = {}
    for cl in sorted(set(labels)):
        m = h[labels == cl].mean()
        out[cl] = {side: m[[f"{side}_{x}_{y}" for x in X_LABELS for y in Y_LABELS]]
                   .to_numpy().reshape(len(X_LABELS), len(Y_LABELS)) for side in ("att", "def")}
    return out


def match_labels(ref: np.ndarray, other: np.ndarray, k: int) -> np.ndarray:
    """Relabel `other` so cluster ids agree with `ref` as far as possible (Hungarian)."""
    cm = np.zeros((k, k))
    for a, b in zip(ref, other):
        cm[a, b] += 1
    r, c = linear_sum_assignment(-cm)
    remap = dict(zip(c, r))
    return np.array([remap[x] for x in other])
