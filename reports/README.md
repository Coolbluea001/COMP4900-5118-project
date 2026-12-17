# reports/ — figures, tables and dossiers the scripts produce

| Pattern | What it is | Script |
|---|---|---|
| `sanity_corners_<tag>.txt` / `.png` | headline counts; technique mix, end points, zones, per-team counts | `sanity.py` |
| `definition_checks.txt` | evidence behind each definition and the final-score rebuild for every match | `definition_checks.py` |
| `audit_sample.csv` | 100 corners for the manual audit: labels, raw event sequence, reviewer columns | `audit_sample.py` |
| `clusters_<tag>.png` | centroid heatmaps, one column per setup cluster | `cluster_setups.py` |
| `clusters_<tag>_selection.csv` | silhouette / BIC / smallest-cluster size per k | `cluster_setups.py` |
| `clusters_<tag>_candidates.csv` | the near-best k values with mean and minimum hold-out ARI | `cluster_setups.py` |
| `clusters_<tag>_stability.csv` | hold-one-competition-out ARI per competition | `cluster_setups.py` |
| `clusters_<tag>_summary.csv` | per-cluster n, box counts, shot/goal rates, in-swing share | `cluster_setups.py` |
| `cluster_outcomes_<tag>.csv` | competition-adjusted LR tests and odds ratios | `cluster_outcomes.py` |
| `feature_sets_<tag>.csv` | silhouette and split-half ARI for four setup feature sets, k = 3–5 | `feature_sets.py` |
| `lateral_bins_<tag>.txt` / `.csv` | finer width bins vs the 3×3 grid: minimum hold-out ARI per k, central-band share | `lateral_bins.py` |
| `signature_<tag>_<team>.png` | one team's technique / zone / cluster / outcome signature vs pool | `team_signatures.py` |
| `team_holdout_<tag>.txt` / `.csv`, `team_holdout_<tag>_flags.csv` | later-match holdout: verdict per dimension, per-team gains, flag persistence | `team_holdout.py` |
| `dossier_<tag>_<team>.html` | one-page dossier per team (git-ignored; regenerate with `dossier.py`) | `dossier.py` |
| `build_*.log`, `prefetch_*.log` | logs of long builds | — |

Figures referenced by the paper are copied into `paper/figures/` so the PDF builds without this folder.
