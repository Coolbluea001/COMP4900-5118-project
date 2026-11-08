# src/p6a/ — the library

Three modules, in the order data flows through them:

| Module | Job | Key functions |
|---|---|---|
| `load.py` | Get StatsBomb JSON and cache it as Parquet under `data/interim/`. Reads from a local clone of hudl/open-data if one exists at `data/raw/open-data`, otherwise from the GitHub raw API. | `competitions()`, `matches()`, `events()`, `frames()` |
| `corners.py` | Turn one match's events and freeze frames into one row per corner. Every rule (short corner, first contact, outcome window, zones, on-post) is here, with constants at the top. | `extract_match()`, `build()`, `end_zone()`, `ENUMS` |
| `setups.py` | Freeze frame → attacker-occupancy histogram → k-means. Chooses k by cross-competition stability. | `setup_table()`, `fit()`, `predict()`, `choose_k()`, `holdout_stability()` |
| `teams.py` | Per-team mixes and rates with Bayesian shrinkage toward the pool of the team's sex. | `load_table()`, `pooled_by_sex()`, `team_profile()`, `all_teams_table()` |

Change a rule in `corners.py`, then rebuild with `make all360` (and `make all` for the full corpus). The README at the repo root, Reference E, documents why each rule is set the way it is.
