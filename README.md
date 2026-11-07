# P6-a — Set-piece mining on StatsBomb open data

Owner A deliverable for CARDS Project 6 (Set-Piece Intelligence), sub-project P6-a.
Builds the **corner corpus**: one row per corner, with delivery, first-contact, outcome
and 360 setup features. Everything downstream (clustering, team signatures, dossier)
reads `data/processed/corners_*.parquet`.

Data source: [hudl/open-data](https://github.com/hudl/open-data) (StatsBomb open data).
**Attribution required, non-commercial use only** — see their `LICENSE.pdf`.

## Quick start

```bash
pip install -r requirements.txt
make euro2024        # 51 matches, ~2 min first run (cached after)
make sanity          # counts + reports/sanity_corners_55_282.png
make all360          # all 12 competition-seasons that carry 360 frames
```

## Layout

```
data/raw/        untouched (optional git clone of hudl/open-data)        gitignored
data/interim/    per-match events/frames parquet, cached from the API     gitignored
data/processed/  corners_<tag>.parquet, corner_players_<tag>.parquet      ← B and C read these
reports/         sanity_<tag>.txt / .png
src/p6a/load.py     layer 1: fetch + cache, no interpretation
src/p6a/corners.py  layer 2: extraction + classification rules (all rules live here)
scripts/build.py    CLI: build one comp-season, --all-360, or --all
scripts/sanity.py   Week-1 sanity report
```

## Interface: `corners_<tag>.parquet` — one row per corner-type pass

| Group | Column | Type | Rule |
|---|---|---|---|
| Keys | `corner_id` | str | StatsBomb event id of the pass with `pass_type == "Corner"` |
| | `match_id`, `competition_id`, `season_id` | int | |
| | `competition`, `season` | str | |
| Context | `team`, `opponent`, `taker`, `taker_id` | str/int | |
| | `side` | enum | `left` if `location[1] < 40` else `right` |
| | `period`, `minute`, `second` | int | |
| | `score_for`, `score_against`, `score_diff_before` | int | goals (incl. own goals) before this corner |
| Delivery | `is_short` | bool | `pass_height == "Ground Pass"` |
| | `technique` | enum | `Short` if short; else `pass_technique` ∈ Inswinging/Outswinging/Straight; else `Unknown` |
| | `pass_technique_raw` | str | raw StatsBomb value, kept for audit |
| | `height`, `length`, `angle`, `body_part` | raw | |
| | `end_x`, `end_y` | float | raw `pass_end_location` |
| | `end_y_norm` | float | `end_y` mirrored for right-side corners → taker always at y≈0, **low y = near post** |
| | `end_zone` | enum | 3×3 grid, see below |
| | `recipient`, `pass_outcome`, `is_cross`, `aerial_won`, `shot_assist` | raw | |
| First contact | `fc_event_id`, `fc_type`, `fc_player` | | first event after the corner (same period) whose type is in `CONTACT_TYPES` |
| | `fc_team` | enum | `attacking` / `defending` / `none` |
| | `fc_x`, `fc_y` | float | side-normalised |
| | `fc_body_part` | str | null for `Ball Receipt*` (StatsBomb records none) |
| | `fc_dt` | float | seconds after delivery |
| Outcome | `n_events_in_window` | int | events in same possession within 10 s |
| | `shot_in_window` | bool | any Shot in that window |
| | `shot_xg` | float | max `shot_statsbomb_xg` in window; null if no shot |
| | `goal` | bool | any shot outcome == Goal in window |
| | `possession_retained` | bool | ≥ 3 attacking-team events in window after the corner |
| 360 | `has_360` | bool | freeze frame exists for this event. **B clusters only where true.** |
| | `n_att_in_box`, `n_def_in_box` | int | box = x ≥ 102, 18 ≤ y ≤ 62 (keeper excluded) |
| | `n_att_in_six`, `n_def_in_six` | int | six-yard box = x ≥ 114, 30 ≤ y ≤ 50 |
| | `n_def_on_posts` | int | defender with x ≥ 118 within 2.5 of y = 36 or y = 44 |
| | `keeper_x`, `keeper_y` | float | defending keeper, side-normalised |
| | `visible_frac` | float | fraction of penalty box inside `visible_area` polygon (0–1) |
| | `n_visible` | int | players in the frame |

### `end_zone` grid (after side normalisation)

```
depth : edge  102 ≤ x < 108 | box  108 ≤ x < 114 | six  114 ≤ x ≤ 120
width : near  y < 30        | central 30 ≤ y ≤ 50 | far  y > 50
plus  : outside_box (x < 102)
```
Central (30–50) is the width of the six-yard box and captures ~83 % of Euro 2024 deliveries.
If B/C need finer targets, re-bin from `end_x` / `end_y_norm` — the raw values are there for that.

## Interface: `corner_players_<tag>.parquet` — one row per player in a freeze frame

`corner_id, match_id, teammate, keeper, actor, x, y (side-normalised), in_box, in_six`.
Join to corners on `corner_id`. Build zone-occupancy histograms from this table.

## Enums (fixed — code against these, not against whatever strings appear)

```
technique : Inswinging | Outswinging | Straight | Short | Unknown
side      : left | right
end_zone  : outside_box | edge_near | edge_central | edge_far | box_near | box_central | box_far | six_near | six_central | six_far
fc_team   : attacking | defending | none
```

## Euro 2024 sanity numbers (51 matches)

```
corner-type passes 508 | deliveries 398 | short 110
deliveries per team-game 3.9  (5.0 if short corners counted → matches program doc "~5")
360 coverage of deliveries 63 % (251/398)
shot within 10 s 32.7 % | goals 8 (2.0 %) | mean xG per delivery 0.027
first contact attacking 61 % | median first-contact delay 1.47 s
per-team deliveries median 15, min 3, max 32
```

## Known limitations / open rules (decide as a group, then change `corners.py`)

- `possession_retained` threshold (3 events) is arbitrary; adjust or replace with "possession lasted ≥ N s".
- Short-corner **second ball**: the cross that follows a short corner is a plain pass, not `pass_type == Corner`, so it is currently not linked to its corner. Add if needed for delivery distributions.
- `n_def_on_posts` uses a 2.5-unit radius; untested against older seasons.
- Pre-2018 seasons may lack `pass_technique` → `Unknown`. Report its share per competition before using those seasons for technique mix.
- 360 `visible_area` sometimes cuts the far side of the box; use `visible_frac` to filter (Euro 2024: only 2 frames < 0.8).

## 360 competition-seasons (verified 2026-11-07)

| competition_id | season_id | competition | season |
|---|---|---|---|
| 55 | 282 | UEFA Euro | 2024 |
| 55 | 43 | UEFA Euro | 2020 |
| 43 | 106 | FIFA World Cup | 2022 |
| 72 | 107 | Women's World Cup | 2023 |
| 53 | 315 | UEFA Women's Euro | 2025 |
| 53 | 106 | UEFA Women's Euro | 2022 |
| 1267 | 107 | African Cup of Nations | 2023 |
| 9 | 281 | 1. Bundesliga | 2023/24 |
| 11 | 90 | La Liga | 2020/21 |
| 7 | 235 | Ligue 1 | 2022/23 |
| 7 | 108 | Ligue 1 | 2021/22 |
| 44 | 107 | Major League Soccer | 2023 |

## Week 2 (Owner B): static-setup clustering — `src/p6a/setups.py`, `scripts/cluster_setups.py`

```bash
python scripts/cluster_setups.py corners_55_282        # auto-k
python scripts/cluster_setups.py corners_all360 5      # fixed k
```
Eligibility: `has_360 & ~is_short & visible_frac >= 0.8`. Features: attacker counts in a 3×3 grid
over the box (depth edge/box/six × width near/central/far), sqrt-transformed, k-means.
Feature-set comparison on Euro 2024 (249 frames) that led to this choice:

| feature set | dims | silhouette (k=3..5) | split-half ARI |
|---|---|---|---|
| all 40 att+def cells, standardised | 40 | 0.07–0.09 | 0.16–0.40, clusters of size 2–5 |
| att 20 cells + def by depth, sqrt | 24 | 0.13 | 0.32–0.44 |
| **att 9 in-box cells, sqrt (default)** | 9 | **0.36–0.38** | **0.73–1.00** |
| att 20 cells, sqrt + PCA(6) | 6 | 0.21–0.23 | 0.47–0.95 |

Defender cells add noise, not structure. `k` = best silhouette subject to smallest cluster ≥ 5 % of setups.
Euro 2024 result: k = 4, silhouette 0.38, split-half ARI 0.70 / 0.73. Outputs: `setup_clusters_<tag>.parquet`
(`corner_id, cluster_id`), `reports/clusters_<tag>_{selection,summary,stability}.csv`, `reports/clusters_<tag>.png`.
With more than one competition in the tag, stability is hold-one-competition-out instead of split-half.

**These are setups at delivery, not routines** — the runs between delivery and first contact are not in the data.

## Week 3 (Owner C): team signatures with shrinkage — `src/p6a/teams.py`, `scripts/team_signatures.py`

```bash
python scripts/team_signatures.py corners_55_282 3    # table for all teams + figures for top-3 by n
```
Per-team estimates are shrunk toward the pool with prior strength `ALPHA = 15` pseudo-corners:
Dirichlet-multinomial for mixes (technique, end zone, setup cluster), Beta-binomial for rates
(shot within 10 s, goal, first contact won, possession retained), 90 % credible intervals from the posterior.
A **signature** is `shrunk − pool`, flagged only when it exceeds one posterior sd *and* the category is
informative (team count ≥ 3 or expected count under the pool ≥ 3), so rare zones don't flag on absence.
Outputs: `team_table_<tag>.parquet/.csv` (one row per team, with `*_signature` strings) and
`reports/signature_<tag>_<team>.png`.

Euro 2024 examples: Spain inswinging +20 %; Germany outswinging +13 %, box_central +13 %, first contact won 72 % vs 61 %;
Portugal (largest n) shows no signature on any axis — pool-like. Pool teams across competitions by building a multi-competition tag.

## Seven-tournament build (`tournaments7` tag) — results as of 2026-11-07

`corners_tournaments7` = Euro 2020 + 2024, WC 2022, Women's WC 2023, Women's Euro 2022 + 2025, AFCON 2023.
3,232 corner-type passes, 2,699 deliveries, 344 matches, 106 teams. Built with
`python scripts/build.py --comps 55:43,43:106,72:107,53:106,53:315,1267:107 tournaments` then concatenated with `55_282`.

| competition | deliveries | 360 coverage | goal rate | shot rate |
|---|---|---|---|---|
| UEFA Euro 2020 / 2024 | 378 / 398 | 64 % / 63 % | 2.4 % / 2.0 % | 36 % / 33 % |
| FIFA World Cup 2022 | 460 | 57 % | 2.2 % | 29 % |
| Women's World Cup 2023 | 514 | 71 % | 3.7 % | 42 % |
| Women's Euro 2022 / 2025 | 298 / 260 | 73 % / 68 % | 4.0 % / 4.2 % | 47 % / 37 % |
| African Cup of Nations 2023 | 391 | **0 %** | 3.3 % | 33 % |

- **AFCON 2023 has no 360 frames** in the open data even though `competitions.json` marks it 360-available. Useful for delivery/outcome stats only.
- **Women's tournaments convert corners at ~2× the men's rate.** Pooling across sexes needs a competition covariate or separate pools; the current team table pools everything and is biased accordingly for cross-sex comparisons.
- Clustering on 1,363 eligible frames: k = 4, silhouette 0.36, **hold-one-competition-out ARI 0.73–0.78** (Euro 0.78, WC 0.73, WWC 0.75, WEuro 0.73). Same four setup types as Euro 2024 alone.
- Team signatures with n ≈ 70–136: e.g. Sweden Women's inswinging +25 %, six_central +25 %, cluster 2 (six-yard overload) +36 %, goal rate 6.9 %.

## All-360 build (`all360` tag) — 2026-11-07

`make all360` after `python scripts/prefetch.py --all-360` (parallel fetch, ~0.7 s/match). All 12 competition-seasons
with 360: **477 matches, 4,477 corner-type passes, 3,552 deliveries, 173 teams, 2,143 deliveries with a 360 frame.**
The club "seasons" in the open set are single-team subsets (Bundesliga 23/24 = 34 matches, La Liga 20/21 = 35, Ligue 1 = 25 + 32, MLS = 6).

| competition | matches | deliveries | 360 | goal rate |
|---|---|---|---|---|
| Bundesliga 2023/24 | 34 | 266 | 83 % | 4.5 % |
| La Liga 2020/21 | 35 | 183 | 91 % | 2.7 % |
| Ligue 1 2021/22, 2022/23 | 25, 32 | 150, 209 | 68 %, 57 % | 2.7 %, 1.9 % |
| MLS 2023 | 6 | 45 | 47 % | 2.2 % |
| international (7 tournaments) | 344 | 2,699 | 56 % | 3.0 % |

Clustering on 1,975 eligible frames: **k = 4, silhouette 0.38, hold-one-competition-out ARI 0.69–0.89**
(Euro 0.78, Ligue 1 0.87, WC 0.72, La Liga 0.89, WWC 0.69, Bundesliga 0.78, WEuro 0.88). Same four setup types.
Largest-n teams: PSG 184 deliveries (cluster 2 +17 %), Bayer Leverkusen 160 (inswinging +10 %, six_central +6 %), Spain Women's 136.

## Full open corpus (`all` tag) — 2026-11-07

`python scripts/prefetch.py --all --workers 8` (~20 min) then `make all`.
**3,961 matches, 80 competition-seasons, 38,799 corner-type passes, 31,572 deliveries, 358 teams.**
Delivery/outcome statistics only for most of it: 360 covers 2,143 deliveries (7 %).

| | value |
|---|---|
| deliveries per team-game | 3.99 (5.0 incl. short) — matches the program doc's "~5" |
| shot within 10 s | 33.2 % |
| goal rate | 3.34 % (1,054 goals) |
| first contact won by attack | 57 % |
| largest team samples | Barcelona 2,102 (La Liga 2004–2020); Man City WFC 474; Chelsea FCW 443; Arsenal WFC 441 |

**Technique coverage gap:** `pass_technique` is absent for FIFA World Cup 2018 (100 %), NWSL 2018 (100 %),
FA WSL 2018/19 (74 %) and the small Champions League final files 2009–2017 → `technique = Unknown` for 44 % of
2018–19 deliveries. Exclude those competition-seasons from technique mixes (end zone and outcomes are fine).
