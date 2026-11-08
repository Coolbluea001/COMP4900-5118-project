"""Do setup clusters differ in outcome after adjusting for competition?

Logistic regression  outcome ~ C(cluster) + C(competition_season)  on the
eligible 360 setups, with a likelihood-ratio test for the cluster term and
cluster-robust (by match) standard errors. Descriptive, not causal.

usage: python scripts/cluster_outcomes.py corners_all360
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy.stats import chi2

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from p6a import load  # noqa: E402

tag = sys.argv[1].removeprefix("corners_") if len(sys.argv) > 1 else "all360"
c = pd.read_parquet(load.PROCESSED / f"corners_{tag}.parquet")
cl = pd.read_parquet(load.PROCESSED / f"setup_clusters_{tag}.parquet")
d = c.merge(cl, on="corner_id")
d["comp"] = d.competition + " " + d.season
d["cluster"] = d.cluster_id.astype(int)
d["shot"] = d.shot_in_window.astype(int)
d["goal_i"] = d.goal.astype(int)
d["fc_won"] = (d.fc_team == "attacking").astype(int)
print(f"{len(d)} setups, {d.comp.nunique()} competition-seasons, {d.cluster.nunique()} clusters")

rows = []
for y in ("shot", "goal_i", "fc_won"):
    full = smf.logit(f"{y} ~ C(cluster) + C(comp)", d).fit(disp=0, cov_type="cluster", cov_kwds={"groups": d.match_id})
    null = smf.logit(f"{y} ~ C(comp)", d).fit(disp=0)
    lr = 2 * (full.llf - null.llf); df = full.df_model - null.df_model
    p = chi2.sf(lr, df)
    ors = np.exp(full.params.filter(like="C(cluster)"))
    ci = np.exp(full.conf_int().filter(like="C(cluster)", axis=0))
    print(f"\n{y}: LR chi2={lr:.2f} df={df} p={p:.4f}  (cluster term, competition-adjusted)")
    for k, v in ors.items():
        lo, hi = ci.loc[k]
        print(f"   {k.replace('C(cluster)[T.', 'cluster ').rstrip(']')} vs cluster 0: OR {v:.2f} [{lo:.2f}, {hi:.2f}]")
    rows.append(dict(outcome=y, lr_chi2=lr, df=df, p=p, **{f"OR_{k.replace('C(cluster)[T.', '').rstrip(']')}": v for k, v in ors.items()}))
out = pd.DataFrame(rows); out.to_csv(load.REPORTS / f"cluster_outcomes_{tag}.csv", index=False)
print("->", load.REPORTS / f"cluster_outcomes_{tag}.csv")
