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
| | `sex` | enum | `women` if the competition name matches Women/WSL/NWSL, else `men`; pools in `teams.py` are per sex |
| | `side` | enum | `left` if `location[1] < 40` else `right` |
| | `period`, `minute`, `second` | int | |
| | `score_for`, `score_against`, `score_diff_before` | int | goals (incl. own goals) before this corner |
| Delivery | `is_short` | bool | `pass_height == "Ground Pass"` **and** end location outside the penalty box |
| | `delivery_kind` | enum | `direct` / `short` / `short_second_ball` (short corner whose follow-up pass into the box was found) |
| | `technique` | enum | `Short` if short; `pass_technique` ∈ Inswinging/Outswinging/Straight; `Driven` for a ground pass into the box (StatsBomb records no technique); else `Unknown` |
| | `pass_technique_raw` | str | raw StatsBomb value, kept for audit |
| | `height`, `length`, `angle`, `body_part` | raw | |
| | `end_x`, `end_y` | float | raw `pass_end_location` |
| | `end_y_norm` | float | `end_y` mirrored for right-side corners → taker always at y≈0, **low y = near post** |
| | `end_zone` | enum | 3×3 grid, see below |
| | `recipient`, `pass_outcome`, `shot_assist`, `goal_assist` | raw | (`pass_cross` / `pass_aerial_won` are never set on corners by StatsBomb, so not kept) |
| Second ball | `sb_event_id`, `sb_player`, `sb_dt`, `sb_height`, `sb_technique`, `sb_end_x`, `sb_end_y_norm`, `sb_end_zone` | | short corners only: first pass by the same team, same possession, ≤ 15 s, ending in the box |
| First contact | `fc_event_id`, `fc_type`, `fc_player` | | first event after the corner (same period) whose type is in `CONTACT_TYPES`, **skipping `Ball Receipt*` events with an outcome (incomplete = receiver never touched it)**; none if the corner went straight out |
| | `fc_team` | enum | `attacking` / `defending` / `none` |
| | `fc_x`, `fc_y` | float | side-normalised |
| | `fc_body_part` | str | null for `Ball Receipt*` (StatsBomb records none) |
| | `fc_dt` | float | seconds after delivery |
| Outcome | `n_events_in_window` | int | events in same possession within 10 s |
| | `shot_in_window` | bool | any Shot in that window |
| | `shot_xg` | float | max `shot_statsbomb_xg` in window; null if no shot |
| | `goal` | bool | any shot outcome == Goal in window, or an own goal for the attacking team |
| | `shot_in_possession`, `first_shot_dt`, `poss_duration` | | uncapped: any shot in the same possession, seconds to it, seconds the possession lasted — re-bin the window from these |
| | `outcome_chain` | str | event types in the window, attacking team UPPER-case, defending lower-case, e.g. `clearance>ball recovery>PASS>SHOT` |
| | `possession_retained` | bool | ≥ 3 attacking-team events in window after the corner |
| 360 | `has_360` | bool | freeze frame exists for this event. **B clusters only where true.** |
| | `n_att_in_box`, `n_def_in_box` | int | box = x ≥ 102, 18 ≤ y ≤ 62 (keeper excluded) |
| | `n_att_in_six`, `n_def_in_six` | int | six-yard box = x ≥ 114, 30 ≤ y ≤ 50 |
| | `n_def_on_posts` | int | defender with x ≥ 117 within 2.0 of a post (y = 36 or 44) |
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
technique : Inswinging | Outswinging | Straight | Driven | Short | Unknown
delivery_kind : direct | short | short_second_ball
sex       : men | women
side      : left | right
end_zone  : outside_box | edge_near | edge_central | edge_far | box_near | box_central | box_far | six_near | six_central | six_far
fc_team   : attacking | defending | none
```

## Euro 2024 sanity numbers (51 matches)

```
corner-type passes 508 | deliveries 405 | short 103
deliveries per team-game 4.0  (5.0 if short corners counted → matches program doc "~5")
360 coverage of deliveries 62 % (253/405)
shot within 10 s 32.8 % | goals 9 (2.2 %, incl. own goals) | mean xG per delivery 0.027
first contact attacking 52 % | median first-contact delay 1.47 s
per-team deliveries median 15, min 3, max 32
```

## Rule decisions (2026-11-08) — each chosen on the all-360 data, each a one-line change in `corners.py`

| Rule | Decision | Evidence |
|---|---|---|
| Outcome window | **10 s**, same possession. Uncapped `shot_in_possession` / `first_shot_dt` stored for re-binning. | Time to first same-possession shot: median 2.3 s, p75 4.7 s, then a long open-play tail. 5 s captures 76 % of those shots, 10 s 85 %, 15 s 90 %, 20 s 93 %. 10 s sits past the knee without absorbing sustained possession. |
| First contact | Next `CONTACT_TYPES` event, **skipping incomplete `Ball Receipt*`**; none when the corner goes out. | 37 % of `Ball Receipt*` first contacts had `ball_receipt_outcome = Incomplete` — the receiver never touched the ball. Fix moved first-contact-won from 58 % to 51 %. 99 % of first contacts occur within 5.1 s. |
| Short corner | Ground pass **ending outside the box**. Ground passes into the box = `Driven` deliveries. | 94 of 925 ground-pass corners ended inside the box (length up to 37); they are low deliveries, not short corners. |
| Second ball | First same-team pass into the box within 15 s of a short corner. | Links 79 % of short corners (Euro 2024); median 4.4 s after the corner. StatsBomb records no technique on them (`Unknown`/`Driven`). |
| On a post | x ≥ 117 and within **2.0** of y = 36 / 44. | Goal-line defenders cluster at y 34–38 (near post); radius 2.0 gives 1.0 on-post defender per frame; 1.5 → 0.8, 2.5 → 1.15. Far post (y = 44) is rarely manned. |
| Visible-area threshold | `visible_frac ≥ 0.8` for clustering. | 10th percentile 0.82; excludes 8 % of frames. |
| Possession retained | ≥ 3 attacking-team events in the window. | Convention; kept. `poss_duration` is stored for an alternative definition. |
| k (setups) | Among k within 0.02 silhouette of the best with smallest cluster ≥ 5 %, pick the highest **minimum** hold-one-competition-out ARI (hold-outs need ≥ 50 setups). | all-360: k=3 mean ARI 0.80 but min 0.39 (fails on women's competitions); k=4 mean 0.81, min 0.72; k=5 min 0.54. → k = 4. |
| Pools for team signatures | **Separate men's / women's pools.** | Women's shot rate 41.6 % vs men's 32.5 %, goal rate 4.1 % vs 2.8 % (all-360). A single pool flags every women's team as "above pool". |

Verification run with the rules above (all-360, 477 matches): full-time scores reconstructed from events match the
official `matches` table for 477/477 games; zero duplicate corner ids; corner start location at the arc for 99.98 %;
every `has_360` corner has freeze-frame rows; keeper located in 99 % of frames.

**Still open:** StatsBomb does not record technique for 2018–19 seasons (see full-corpus section) and never flags
corners as crosses; `n_def_on_posts` is untested on club seasons' camera angles beyond `visible_frac`.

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

`scripts/cluster_outcomes.py` tests whether clusters differ in outcome after adjusting for competition-season
(logistic regression, match-clustered SEs, LR test on the cluster term). all-360, 2,012 setups: shot within 10 s
p = 0.011; first contact won p < 0.0001; goal p = 0.46 (≈ 70 goals, underpowered). The six-yard-overload cluster
(76 % inswingers) wins first contact less often (OR 0.59 [0.47, 0.75]) and produces fewer shots (OR 0.77 [0.61, 0.99])
than the spread-column cluster. Descriptive, not causal.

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

Euro 2024 examples: Spain inswinging +21 %; Germany outswinging +12 %, box_central +12 %;
Portugal (largest n) shows no signature on any axis — pool-like. Pool teams across competitions by building a multi-competition tag.

## Seven-tournament build (`tournaments7` tag) — 2026-11-07, superseded by `all360` below (numbers predate the Nov 8 rule changes)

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
with 360: **477 matches, 4,477 corner-type passes, 3,646 deliveries, 173 teams, 2,189 deliveries with a 360 frame.**
The club "seasons" in the open set are single-team subsets (Bundesliga 23/24 = 34 matches, La Liga 20/21 = 35, Ligue 1 = 25 + 32, MLS = 6).

| competition | matches | deliveries | 360 | goal rate |
|---|---|---|---|---|
| Bundesliga 2023/24 | 34 | 266 | 83 % | 4.5 % |
| La Liga 2020/21 | 35 | 183 | 91 % | 2.7 % |
| Ligue 1 2021/22, 2022/23 | 25, 32 | 150, 209 | 68 %, 57 % | 2.7 %, 1.9 % |
| MLS 2023 | 6 | 45 | 47 % | 2.2 % |
| international (7 tournaments) | 344 | 2,699 | 56 % | 3.0 % |

Clustering on 2,012 eligible frames: **k = 4 (by minimum hold-out ARI), silhouette 0.38, hold-one-competition-out ARI 0.72–0.94**
(Euro 0.78, Ligue 1 0.87, WC 0.73, La Liga 0.89, WWC 0.72, Bundesliga 0.78, WEuro 0.94). Same four setup types.
Largest-n teams: PSG 186 deliveries (inswinging +7 %, cluster 1 +13 %), Bayer Leverkusen 168 (inswinging +11 %), Spain Women's 141 (outswinging +12 %).

## Full open corpus (`all` tag) — 2026-11-07

`python scripts/prefetch.py --all --workers 8` (~20 min) then `make all`.
**3,961 matches, 80 competition-seasons, 38,799 corner-type passes, 32,567 deliveries (6,232 short, of which 64 % have a linked second ball), 358 teams.**
Delivery/outcome statistics only for most of it: 360 covers 2,189 deliveries (7 %). Men's deliveries 24,684, women's 7,883.

| | value |
|---|---|
| deliveries per team-game | 4.11 (4.9 incl. short) — matches the program doc's "~5" |
| shot within 10 s | 33.1 % |
| goal rate | 3.32 % (1,082 goals incl. own goals) |
| first contact won by attack | 49 % (after excluding incomplete receipts) |
| technique mix (deliveries) | inswinging 15,740 · outswinging 11,001 · straight 3,402 · driven 995 · unknown 1,429 |
| largest team samples | Barcelona 2,150 (La Liga 2004–2020); Man City WFC, Chelsea FCW, Arsenal WFC ≈ 440–480 |

**Technique coverage gap:** `pass_technique` is absent for FIFA World Cup 2018 (100 %), NWSL 2018 (100 %),
FA WSL 2018/19 (74 %) and the small Champions League final files 2009–2017 → `technique = Unknown` for 44 % of
2018–19 deliveries (1,429 deliveries overall). Exclude those competition-seasons from technique mixes (end zone and outcomes are fine).
