# data/processed/ — the tables everyone else reads

Committed so nobody has to rebuild to start analysing. Column definitions are in the root README, Reference A.

| File pattern | One row per | Built by |
|---|---|---|
| `corners_<tag>.parquet` | corner: a corner pass (delivered, short, or short with a linked second ball) or a shot straight from the corner | `scripts/build.py` |
| `corner_players_<tag>.parquet` | player visible in a 360 freeze frame (keepers included, flagged) | `scripts/build.py` |
| `setup_clusters_<tag>.parquet` | corner with a usable freeze frame → `cluster_id` | `scripts/cluster_setups.py` |
| `team_table_<tag>.parquet` / `.csv` | team: shrunk rates with 90 % intervals, dominant technique/zone/cluster, signature strings | `scripts/team_signatures.py` |

Tags: `55_282` (Euro 2024, 51 matches), `all360` (477 matches in the 12 competition-seasons flagged as having 360 frames),
`all` (3,961 matches, the whole open corpus).

Deliveries = rows where `is_short` is False. Filter on `sex` before comparing men's and women's competitions.
