# scripts/ — command-line entry points

Run them from the repo root. Each prints what it wrote.

| Script | What it does | Typical call |
|---|---|---|
| `prefetch.py` | Downloads many matches into the cache in parallel (8 workers ≈ 0.4 s/match). Run before a big build. | `python scripts/prefetch.py --all-360 --workers 8` |
| `build.py` | Builds `corners_<tag>.parquet` and `corner_players_<tag>.parquet`; stops on a duplicate corner id or a 360 frame without player rows. Add `--workers N` to run N processes. | `python scripts/build.py 55 282` · `--all-360` · `--all` · `--comps 55:43,43:106 mytag` |
| `sanity.py` | Prints headline counts and draws four overview plots for a tag. | `python scripts/sanity.py corners_all360` |
| `definition_checks.py` | Evidence behind each definition (corner identification, chain end, delivery classes, corners per team) and a final-score rebuild for every match. Needs the full event cache. | `python scripts/definition_checks.py --workers 2` |
| `audit_sample.py` | Draws the 100-corner manual-audit sheet: labels next to the raw event sequence, with empty reviewer columns. | `python scripts/audit_sample.py` |
| `audit_score.py` | Scores the marked sheet: accuracy with Wilson 90 % intervals, Cohen's kappa, edge cases. | `python scripts/audit_score.py` |
| `cluster_setups.py` | Clusters setups, prints k-selection and stability tables, draws centroid heatmaps. | `python scripts/cluster_setups.py corners_all360` (optional fixed k as 2nd arg) |
| `cluster_outcomes.py` | Competition-adjusted logistic test of cluster vs outcome. | `python scripts/cluster_outcomes.py corners_all360` |
| `feature_sets.py` | Compares four feature sets for the setup clustering (silhouette and split-half ARI). | `python scripts/feature_sets.py corners_55_282` |
| `lateral_bins.py` | Tests finer width bins against the 3×3 grid by hold-one-competition-out ARI. | `python scripts/lateral_bins.py corners_all360` |
| `team_signatures.py` | All-teams table plus signature figures for the N largest teams. | `python scripts/team_signatures.py corners_all360 6` |
| `team_holdout.py` | Later-match holdout: do profiles from a team's earlier matches predict its later corners better than the pool? | `python scripts/team_holdout.py` |
| `dossier.py` | One HTML dossier per team. | `python scripts/dossier.py corners_all360 --min-n 30` |

Tags: `55_282` = Euro 2024, `all360` = every competition-season with 360 frames, `all` = the whole open corpus.
