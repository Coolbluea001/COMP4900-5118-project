# Corner-kick setups from open data (CARDS Project 6, sub-project P6-a)

**COMP 4900 / 5118 group project, Carleton University, Fall 2026.** Project deadline Dec 7, paper Dec 18.
Team: Mohammed Akeef (Coolbluea001), Ryan Herzog (rherz48), Antony Ren (tonyren-card).

## What this project does, in plain words

Corner kicks are the most rehearsed moment in soccer. Teams practise them, scouts study them, and about one in
thirty produces a goal. This project asks a simple question: **how much can you learn about how a team takes
corners from free, public data alone?**

We use [StatsBomb open data](https://github.com/hudl/open-data) (3,961 matches, 80 competition-seasons). For 477
of those matches, we also have StatsBomb's "360" freeze frames, which are a snapshot of where every visible player
stands the moment the corner is taken. From that we:

1. **Build a corner table**, with one row per corner (38,799 of them). Each row records how the ball was delivered
   (in-swinging, out-swinging, straight, driven, short), where it landed, who touched it first, and what happened in
   the next 10 seconds (shot, goal, possession kept).
2. **Find recurring attacking setups** by clustering the freeze frames according to where the attackers stand. Four
   setup types turn up in every competition we checked, men's and women's, club and international.
3. **Profile each team**, comparing its delivery mix, target zones, setups and outcomes with comparable teams. The
   statistics are built to avoid over-reading a small sample.
4. **Produce a one-page dossier per team** and a descriptive paper.

It does *not* see the runs players make between the delivery and the first touch, since that needs tracking data
and the open set doesn't include it. It also doesn't claim that any setup *causes* better outcomes. Those questions
are the next sub-projects (P6-b, P6-c) in the lab's programme. This one builds the foundation they will stand on.

## Results in one paragraph

Across 32,567 corner deliveries, 33 % lead to a shot within 10 s and 3.3 % to a goal. The attacking side wins the
first touch only 34 % of the time. Women's competitions convert at 1.3–1.5× the men's rate, so teams are compared
only within their own sex. Four attacking setups recur everywhere. They differ in *depth*, meaning how attackers
stack between the edge of the box, the penalty spot and the six-yard box, not in lateral position, which doesn't
cluster reproducibly. The same four re-emerge when any one competition is held out (ARI 0.72–0.93). After adjusting
for competition, setup type is associated with first-touch and shot rates (p < 0.0001 and p = 0.011), but not
detectably with goals, because there are too few. Individual teams do show real, stable signatures once sample size
is handled. For example, Sweden Women's in-swing far more than their peers and overload the six-yard box.

## Quick start

```bash
git clone https://github.com/Coolbluea001/COMP4900-5118-project.git && cd COMP4900-5118-project
pip install -r requirements.txt
make euro2024          # fetch + build Euro 2024 (51 matches, ~2 min first time; cached afterwards)
make sanity            # counts + reports/sanity_corners_55_282.png
make test              # 5 tests incl. a regression test on one match
# bigger builds
python scripts/prefetch.py --all-360 --workers 8 && make all360     # all 12 competition-seasons with 360 (~1 min cached)
python scripts/prefetch.py --all --workers 8 && make all            # whole open corpus (~20 min fetch, ~15 min build)
make cluster TAG=all360 && make teams TAG=all360 && make dossier TAG=all360
python scripts/cluster_outcomes.py corners_all360
python scripts/dossier.py corners_all360 --min-n 30     # dossier for every team with >= 30 deliveries
make paper                                              # paper/draft.pdf
```
The `data/processed/*.parquet` outputs are committed, so you can skip every build step and go straight to analysis.

## Repository map — what each file is for

| Path | What it is | Who touches it |
|---|---|---|
| `src/p6a/load.py` | Fetches StatsBomb JSON (API or a local clone) and caches it as Parquet in `data/interim/`. No interpretation. | A |
| `src/p6a/corners.py` | **The rules.** Turns events + freeze frames into one row per corner. Every definition (short corner, first contact, outcome window, zones, on-post) lives here and in Reference E. | A, reviewed by all |
| `src/p6a/setups.py` | Freeze frame → attacker-occupancy histogram → k-means; k chosen by cross-competition stability. | B |
| `src/p6a/teams.py` | Per-team delivery/setup/outcome distributions with Bayesian shrinkage toward the pool of the team's sex. | C |
| `scripts/build.py` | CLI to build a corner table: `55 282`, `--all-360`, `--all`, or `--comps 55:43,43:106 <tag>`. | A |
| `scripts/prefetch.py` | Parallel download of many matches into the cache (8 workers ≈ 0.4 s/match). | A |
| `scripts/sanity.py` | Counts and four plots to eyeball a build. | A |
| `scripts/cluster_setups.py` | Runs the clustering, prints k-selection and hold-out stability, draws centroid heatmaps. | B |
| `scripts/cluster_outcomes.py` | Tests whether setup clusters differ in outcome after adjusting for competition (logistic regression). | B |
| `scripts/team_signatures.py` | Builds the all-teams table and per-team signature figures. | C |
| `scripts/dossier.py` | Renders a self-contained HTML dossier per team, with placeholders for P6-b/P6-c/P4. | C |
| `tests/test_rules.py` | Unit tests for the rules + a regression test on one cached match. | all |
| `paper/outline.md` | Section-by-section paper skeleton; every figure mapped to a report file. | C |
| `paper/draft.md`, `paper/draft.pdf`, `paper/figures/` | The paper (draft v0.2, 8 pages). `make paper` rebuilds the PDF (needs pandoc + wkhtmltopdf). | all |
| `LICENSE`, `NOTICE` | Code is MIT; data and figures are StatsBomb-derived, attribution + non-commercial. | — |
| `data/processed/corners_<tag>.parquet` | **The deliverable table.** One row per corner. Tags: `55_282` (Euro 2024), `all360` (12 comp-seasons with 360), `all` (whole corpus). | read by B, C |
| `data/processed/corner_players_<tag>.parquet` | One row per player in a freeze frame (keepers included, flagged). | read by B |
| `data/processed/setup_clusters_<tag>.parquet` | `corner_id → cluster_id`. | read by C |
| `data/processed/team_table_<tag>.parquet/.csv` | One row per team: shrunk rates with 90 % intervals, dominant technique/zone/cluster, signature strings. | read by C |
| `reports/` | Figures, CSVs and dossiers produced by the scripts (`sanity_*`, `clusters_*`, `signature_*`, `dossier_*`, `cluster_outcomes_*`). | all |
| `data/interim/`, `data/raw/` | Cache and optional raw clone. Git-ignored; rebuilt by the scripts. | — |
| `Makefile`, `requirements.txt` | Build targets and Python dependencies. | — |

## How the pieces fit

```
StatsBomb open data ──load.py──▶ data/interim (cached JSON→Parquet)
                                        │
                                   corners.py  (rules: Reference A, E)
                                        ▼
                     corners_<tag>.parquet + corner_players_<tag>.parquet
                          │                          │
                     teams.py                    setups.py
                          │                          │
               team_table_<tag>         setup_clusters_<tag> ──▶ cluster_outcomes.py
                          │                          │
                          └──────── dossier.py ──────┘ ──▶ reports/dossier_<tag>_<team>.html
                                                            paper/outline.md
```

## Data, rights, and honesty

- Source: StatsBomb open data via [hudl/open-data](https://github.com/hudl/open-data). **Attribution to StatsBomb is
  required, and use is non-commercial.** See their `LICENSE.pdf`. Our code is for the course project.
- Everything here is descriptive. We report associations between setups and outcomes with competition adjustment
  and confidence intervals, never as causes.
- Known gaps: 360 frames cover 60 % of deliveries in 360 competitions and 7 % overall. AFCON 2023 has none, even
  though it is catalogued as 360. `pass_technique` is missing for World Cup 2018, NWSL 2018 and FA WSL 2018/19. The
  runs between delivery and first touch are not observable.

## Working norms we follow (from the programme document)

- **Independence hygiene.** Clusters are validated by holding out whole competitions, and nothing is evaluated on
  the data that produced it.
- **Reproducibility.** `make all` rebuilds every table and figure from a fresh StatsBomb pull, and outputs are
  committed.
- **Rights.** Attribution and non-commercial use, stated above and in every dossier footer.

---

# Technical reference

Everything below is for people working on the code.

## Reference A — `corners_<tag>.parquet`: one row per corner-type pass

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
| First contact | `fc_event_id`, `fc_type`, `fc_player` | | first event after the corner (same period) whose type is in `CONTACT_TYPES`, **skipping incomplete `Ball Receipt*` (receiver never touched it) and `Aerial Lost` duels (StatsBomb logs those for the loser; the winner's touch is the next event)**; fouls are not contacts; none if the corner went out / offside / injury clearance |
| | `fc_team` | enum | `attacking` / `defending` / `none` |
| | `fc_x`, `fc_y` | float | side-normalised |
| | `fc_body_part` | str | null for `Ball Receipt*` (StatsBomb records none) |
| | `fc_dt` | float | seconds after delivery |
| Outcome | `n_events_in_window` | int | events in same possession within 10 s |
| | `shot_in_window` | bool | any attacking-team Shot in that window |
| | `shot_xg` | float | max `shot_statsbomb_xg` in window; null if no shot |
| | `goal` | bool | any attacking-team shot outcome == Goal in window, or an own goal for the attacking team |
| | `shot_in_possession`, `first_shot_dt`, `poss_duration` | | uncapped: any shot in the same possession, seconds to it, seconds the possession lasted — re-bin the window from these |
| | `outcome_chain` | str | event types in the window, attacking team UPPER-case, defending lower-case, e.g. `clearance>ball recovery>PASS>SHOT` |
| | `possession_retained` | bool | ≥ 3 attacking-team events in window after the corner |
| 360 | `has_360` | bool | freeze frame exists for this event. **B clusters only where true.** |
| | `n_att_in_box`, `n_def_in_box` | int | box = x ≥ 102, 18 ≤ y ≤ 62; keepers of either side excluded; x clipped to 120 (360 locations can sit past the goal line) |
| | `n_att_in_six`, `n_def_in_six` | int | six-yard box = x ≥ 114, 30 ≤ y ≤ 50 |
| | `n_def_on_posts` | int | defender with x ≥ 117 within 2.0 of a post (y = 36 or 44) |
| | `keeper_x`, `keeper_y` | float | defending keeper, side-normalised |
| | `visible_frac` | float | fraction of penalty box inside `visible_area` polygon (0–1) |
| | `n_visible` | int | players in the frame |

### `end_zone` grid (after side normalisation)

```
depth : edge  102 ≤ x < 108 | box  108 ≤ x < 114 | six  114 ≤ x ≤ 120
width : near  y < 30        | central 30 ≤ y ≤ 50 | far  y > 50
plus  : outside_box (x < 102, or y outside 18–62)
```
Central (30–50) is the width of the six-yard box and captures ~83 % of Euro 2024 deliveries.
If B/C need finer targets, re-bin from `end_x` / `end_y_norm`; the raw values are there for that.

## Reference B — `corner_players_<tag>.parquet`: one row per player in a freeze frame

`corner_id, match_id, teammate, keeper, actor, x, y (side-normalised), in_box, in_six`. Keepers of both sides are
included as rows (filter on `keeper`). Join to corners on `corner_id`. Build zone-occupancy histograms from this table.

## Reference C — enums (fixed; code against these, not against whatever strings appear)

```
technique : Inswinging | Outswinging | Straight | Driven | Short | Unknown
delivery_kind : direct | short | short_second_ball
sex       : men | women
side      : left | right
end_zone  : outside_box | edge_near | edge_central | edge_far | box_near | box_central | box_far | six_near | six_central | six_far
fc_team   : attacking | defending | none
```

## Reference D — Euro 2024 sanity numbers (51 matches)

```
corner-type passes 508 | deliveries 405 | short 103
deliveries per team-game 4.0  (5.0 if short corners counted → matches program doc "~5")
360 coverage of deliveries 62 % (253/405)
shot within 10 s 32.8 % | goals 9 (2.2 %, incl. own goals) | mean xG per delivery 0.027
first contact attacking 33 % | median first-contact delay 1.47 s
per-team deliveries median 15, min 3, max 32
```

## Reference E — rule decisions (2026-11-08) — each chosen on the all-360 data, each a one-line change in `corners.py`

| Rule | Decision | Evidence |
|---|---|---|
| Outcome window | **10 s**, same possession. Uncapped `shot_in_possession` / `first_shot_dt` stored for re-binning. | Time to first same-possession shot (all-360): median 2.3 s, p75 4.8 s, then a long open-play tail. 5 s captures 76 % of those shots, 10 s 85 %, 15 s 90 %, 20 s 93 %. 10 s sits past the knee without absorbing sustained possession. |
| First contact | Next `CONTACT_TYPES` event, **skipping incomplete `Ball Receipt*` and `Aerial Lost` duels**; fouls excluded; none when the corner goes out / offside. | 35 % of `Ball Receipt*` first contacts were incomplete (receiver never touched it); all 504 `Duel` first contacts (14 % of deliveries) were `Aerial Lost` by the attacker, each followed by a defending clearance with `aerial_won`. Together the fixes move first-contact-won from 58 % to **35 % on the 360 set (34 % men / 38 % women)**. Median first contact 1.7 s; 96 % within 5 s. |
| Short corner | Ground pass **ending outside the box**. Ground passes into the box = `Driven` deliveries. | 94 of 925 ground-pass corners ended inside the box (length up to 37); they are low deliveries, not short corners. |
| Second ball | First same-team pass into the box within 15 s of a short corner. | Links 79 % of short corners (Euro 2024); median 4.4 s after the corner. StatsBomb records no technique on them (`Unknown`/`Driven`). |
| On a post | x ≥ 117 and within **2.0** of y = 36 / 44. | Goal-line defenders cluster at y 34–38 (near post); radius 2.0 gives a median of 1 (mean 0.9) on-post defender per delivered frame. Far post (y = 44) is rarely manned. |
| Visible-area threshold | `visible_frac ≥ 0.8` for clustering. | 10th percentile 0.82; excludes 8 % of frames. |
| Possession retained | ≥ 3 attacking-team events in the window. | Convention; kept. `poss_duration` is stored for an alternative definition. |
| k (setups) | Among k within 0.02 silhouette of the best with smallest cluster ≥ 5 %, pick the highest **minimum** hold-one-competition-out ARI (hold-outs need ≥ 50 setups). | all-360: k=3 mean ARI 0.80 but min 0.39 (fails on women's competitions); k=4 mean 0.81, min 0.72; k=5 min 0.54. → k = 4. |
| Pools for team signatures | **Separate men's / women's pools.** | Women's shot rate 41.6 % vs men's 32.5 %, goal rate 4.1 % vs 2.8 % (all-360). A single pool flags every women's team as "above pool". |

Verification run with the rules above (all-360, 477 matches): full-time scores reconstructed from events match the
official `matches` table for 477/477 games; zero duplicate corner ids; corner start location at the arc for 99.98 %;
every `has_360` corner has freeze-frame rows; keeper located in 99 % of frames. An independent code review (Nov 8) found
seven defects (lost-aerial duels and fouls as first contact, zone width bound, goal-line players past x = 120, keepers
missing from the players table, attacking keeper counted as a box player, offside corners treated as live). All are
fixed and covered by tests.

**Still open:** StatsBomb does not record technique for 2018–19 seasons (see full-corpus section) and never flags
corners as crosses; `n_def_on_posts` is untested on club seasons' camera angles beyond `visible_frac`.

## Reference F — competition-seasons with 360 data (verified 2026-11-07)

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

## Reference G — static-setup clustering — `src/p6a/setups.py`, `scripts/cluster_setups.py`

```bash
python scripts/cluster_setups.py corners_55_282        # auto-k
python scripts/cluster_setups.py corners_all360 5      # fixed k
```
Eligibility: `has_360 & ~is_short & visible_frac >= 0.8`. Features: attacker counts in a 3×3 grid
over the box (depth edge/box/six × width near/central/far), sqrt-transformed, k-means.
Feature-set comparison on Euro 2024 (251 frames; ranges over k = 3–5) that led to this choice:

| feature set | dims | silhouette (k=3..5) | split-half ARI |
|---|---|---|---|
| all 40 att+def cells, standardised | 40 | 0.08–0.09 | 0.17–0.51, clusters of size 2–5 |
| att 20 cells + def by depth, sqrt | 24 | 0.13 | 0.32–0.44 |
| **att 9 in-box cells, sqrt (default)** | 9 | **0.37–0.38** | **0.77–1.00** |
| att 20 cells, sqrt + PCA(6) | 6 | 0.21–0.23 | 0.47–0.95 |

Defender cells add noise, not structure. `k`: among k within 0.02 silhouette of the best with smallest cluster ≥ 5 %,
the highest *minimum* hold-one-competition-out ARI (single competition: best silhouette). Euro 2024 alone: k = 4, silhouette 0.37, split-half ARI 0.90 / 0.93. Outputs: `setup_clusters_<tag>.parquet`
(`corner_id, cluster_id`), `reports/clusters_<tag>_{selection,summary,stability}.csv`, `reports/clusters_<tag>.png`.
With more than one competition in the tag, stability is hold-one-competition-out instead of split-half.

**These are setups at delivery, not routines.** The runs between delivery and first contact are not in the data.

`scripts/cluster_outcomes.py` tests whether clusters differ in outcome after adjusting for competition-season
(logistic regression, match-clustered SEs, LR test on the cluster term). all-360, 2,012 setups: shot within 10 s
p = 0.011; first contact won p < 0.0001; goal p = 0.46 (63 goals in those frames, underpowered). Cluster 2 (penalty-spot group plus a six-yard line, nobody at the edge of the box, 76 % inswingers) wins first
contact less often (OR 0.60 [0.47, 0.75]) and produces fewer shots (OR 0.77 [0.61, 0.99])
than the spread-column cluster. Descriptive, not causal.

**Cluster key (all-360, mean attackers per cell, central column edge / box / six):**

| id | n | edge | box | six | name | inswing | shot | first contact won |
|---|---|---|---|---|---|---|---|---|
| 0 | 778 | 1.6 | 2.5 | 1.5 | spread column | 53 % | 36 % | ref |
| 1 | 467 | 1.8 | 3.2 | 0.0 | penalty-spot block, empty six | 37 % | 38 % | **OR 1.28 [1.01, 1.63]** |
| 2 | 576 | 0.0 | 3.1 | 2.2 | penalty-spot group + six-yard line, nobody at the edge | 76 % | 29 % | **OR 0.60** |
| 3 | 191 | 1.5 | 0.3 | 3.6 | six-yard overload | 73 % | 37 % | OR 0.82 [0.57, 1.18] |

Lateral bins were tested and rejected: splitting the central band at y = 40 (3×4) or at the posts (3×5) drops the
minimum hold-out ARI (k = 3–6) to 0.26–0.42 and 0.10–0.16 respectively. Where attackers stand *across* the box is not a stable team-level pattern in this data;
how deep they stack is. The corner taker and both keepers are excluded from the histograms.

## Reference H — team signatures with shrinkage — `src/p6a/teams.py`, `scripts/team_signatures.py`

```bash
python scripts/team_signatures.py corners_55_282 3    # table for all teams + figures for top-3 by n
```
Per-team estimates are shrunk toward the pool of the team's sex with prior strength `ALPHA = 15` pseudo-corners
(sensitivity: at α = 5 / 15 / 30, 31 of 32 teams with n ≥ 30 keep the same leading *flagged* technique signature; shrunk
shot rates move ≤ 2.4 points, interval endpoints ≤ 3.8, under 0.7 for teams with n ≥ 100):
Dirichlet-multinomial for mixes (technique, end zone, setup cluster), Beta-binomial for rates
(shot within 10 s, goal, first contact won, possession retained), 90 % credible intervals from the posterior.
A **signature** is `shrunk − pool`, flagged only when it exceeds one posterior sd *and* the category is
informative (team count ≥ 3 or expected count under the pool ≥ 3), so rare zones don't flag on absence.
Outputs: `team_table_<tag>.parquet/.csv` (one row per team, with `*_signature` strings) and
`reports/signature_<tag>_<team>.png`.

Euro 2024 examples: Spain inswinging +21 %; Germany outswinging +12 %, box_central +12 %;
Portugal (largest n) shows no signature on any axis: pool-like. Pool teams across competitions by building a multi-competition tag.

## Reference I — all-360 build (`all360` tag)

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

Clustering on 2,012 eligible frames: **k = 4 (by minimum hold-out ARI), silhouette 0.38, hold-one-competition-out ARI 0.72–0.93**
(Euro 0.77, Ligue 1 0.87, WC 0.73, La Liga 0.89, WWC 0.72, Bundesliga 0.78, WEuro 0.93). Same four setup types.
Largest-n teams: PSG 186 deliveries (inswinging +7 %, cluster 1 +13 %), Bayer Leverkusen 168 (inswinging +11 %), Spain Women's 141 (outswinging +12 %).

## Reference J — full open corpus (`all` tag)

`python scripts/prefetch.py --all --workers 8` (~20 min) then `make all`.
**3,961 matches, 80 competition-seasons, 38,799 corner-type passes, 32,567 deliveries (6,232 short, of which 64 % have a linked second ball), 358 teams.**
Delivery/outcome statistics only for most of it: 360 covers 2,189 deliveries (7 %). Men's deliveries 24,684, women's 7,883.

| | value |
|---|---|
| deliveries per team-game | 4.11 (4.9 incl. short) — matches the program doc's "~5" |
| shot within 10 s | 33.1 % (men 31.6 %, women 37.6 %) |
| goal rate | 3.32 % (1,082 goals incl. own goals; men 3.1 %, women 3.9 %) |
| first contact won by attack | 34 % (men 33 %, women 37 %) |
| technique mix (deliveries) | inswinging 15,740 · outswinging 11,001 · straight 3,402 · driven 995 · unknown 1,429 |
| largest team samples | Barcelona 2,150 (La Liga 2004–2020); Man City WFC, Chelsea FCW, Arsenal WFC ≈ 440–480 |

**Technique coverage gap:** `pass_technique` is absent for FIFA World Cup 2018 (100 %), NWSL 2018 (100 %),
FA WSL 2018/19 (74 %) and the small Champions League final files 2009–2017 → `technique = Unknown` for 44 % of
2018–19 deliveries (1,429 deliveries overall). Exclude those competition-seasons from technique mixes (end zone and outcomes are fine).
