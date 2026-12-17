# Corner-kick setups from open data (CARDS Project 6, sub-project P6-a)

**COMP 4900 / 5118 group project, Carleton University, Fall 2026.** Project deadline Dec 7, paper Dec 18.
Team: Mohammed Akeef (Coolbluea001), Ryan Herzog (rherz48), Antony Ren (tonyren-card).

## What this project does, in plain words

Corner kicks are the most rehearsed moment in soccer. Teams practise them, scouts study them, and about one in
thirty produces a goal. This project asks a simple question: **how much can you learn about how a team takes
corners from free, public data alone?**

We use [StatsBomb open data](https://github.com/hudl/open-data) (3,961 matches, 80 competition-seasons). For 12 of
those competition-seasons (477 matches) StatsBomb also publishes "360" freeze frames, which are a snapshot of where
every visible player stands the moment the corner is taken. About 60 % of the corner deliveries there have one.
From that we:

1. **Build a corner table**, with one row per corner (38,832 of them: 38,799 corner passes and 33 shots struck
   straight from the corner). Each row records how the ball was delivered (in-swinging, out-swinging, straight,
   driven, short or straight at goal), where it landed, who touched it first, what happened in the next 10 seconds
   (shot, goal, possession kept) and why that passage of play ended.
2. **Find recurring attacking setups** by clustering the freeze frames according to where the attackers stand. Four
   setup types turn up in every competition we checked, men's and women's, club and international.
3. **Profile each team**, comparing its delivery mix, target zones, setups and outcomes with teams of the same sex.
   The statistics are built to avoid over-reading a small sample, and a test on later matches checks which parts of
   a profile carry forward. So far only the setup mix does.
4. **Produce a one-page dossier per team** and a descriptive paper.

It does *not* see the runs players make between the delivery and the first touch, since that needs tracking data
and the open set doesn't include it. It also doesn't claim that any setup *causes* better outcomes. Those questions
are the next sub-projects (P6-b, P6-c) in the lab's programme. This one builds the foundation they will stand on.

The revised project proposal (our answers to the instructor's eight questions) is in `proposal/`.

## Results in one paragraph

Across 32,600 corner deliveries, 33 % lead to a shot within 10 s and 3.4 % to a goal. The attacking side wins the
first touch only 33 % of the time. Women's competitions convert at 1.3–1.5× the men's rate, so teams are compared
only within their own sex. Four attacking setups recur everywhere. They differ in *depth*, meaning how attackers
stack between the edge of the box, the penalty spot and the six-yard box, not in lateral position, which doesn't
cluster reproducibly. The same four re-emerge when any one competition is held out (median ARI 0.72–0.89 over 10
seeds). After adjusting for competition, setup type is associated with first-touch and shot rates (p < 0.0001 and
p = 0.0145), but not detectably with goals, because there are too few. Team profiles need care. In a test on later
matches, a team's setup mix predicted its later corners better than the pool of all teams, but its delivery
technique, target zone and shot rate did not. Those parts describe what a team did rather than what it will do.
For example, Sweden Women's lined up in the six-yard overload 26 points more often than the women's pool.

## Quick start

```bash
git clone https://github.com/Coolbluea001/COMP4900-5118-project.git && cd COMP4900-5118-project
pip install -r requirements.txt
make euro2024          # fetch + build Euro 2024 (51 matches, ~2 min first time; cached afterwards)
make sanity            # counts -> reports/sanity_corners_55_282.txt, plots -> .png
make test              # 6 tests incl. a regression test on one match
# bigger builds (add --workers N to scripts/build.py to use N processes)
python scripts/prefetch.py --all-360 --workers 8 && make all360     # all 12 competition-seasons with 360 (~1 min cached)
python scripts/prefetch.py --all --workers 8 && make all            # whole open corpus (~20 min fetch, ~15 min build)
make cluster TAG=all360
python scripts/team_signatures.py corners_all360 6      # team table + signature figures for the 6 largest teams
python scripts/cluster_outcomes.py corners_all360
python scripts/dossier.py corners_all360 --min-n 30     # dossier for every team with >= 30 deliveries
make holdout           # later-match test of team profiles (all360)
make checks            # definition checks + final-score rebuild over every match (needs `make all`)
make audit             # draw the 100-corner manual-audit sheet (needs `make all`)
make audit_score       # score the sheet once the reviewer columns are marked
make features          # feature-set comparison behind the clustering (Euro 2024)
make lateral           # finer width bins vs the 3x3 grid (all360)
make paper             # paper/draft.pdf
```
The `data/processed/*.parquet` outputs are committed, so you can skip every build step and go straight to analysis.

**Reproducibility check on a second machine:** in a fresh clone run `make euro2024 && make sanity && make test`, then
`git diff reports/sanity_corners_55_282.txt`. It should print nothing (512 corners, 409 deliveries, 5,649 player rows).

**Platform note.** A rerun on Linux x86_64 with Python 3.13 reproduces the Section 5 numbers in the committed reports exactly, with either scikit-learn 1.9.1, NumPy 2.5.3 and pandas 3.0.5 or scikit-learn 1.10.0, NumPy 2.5.5 and pandas 3.1.2. On macOS with Apple silicon (Python 3.14.4, scikit-learn 1.10.0) the frames, cluster sizes, choice of k and outcome tests match, but a few median held out ARI values move by 0.01 or 0.02 (for example 1. Bundesliga gives 0.752 instead of 0.758), most likely because the math libraries differ on that platform. No conclusion changes.

## Repository map — what each file is for

| Path | What it is | Who touches it |
|---|---|---|
| `src/p6a/load.py` | Fetches StatsBomb JSON (API or a local clone) and caches it as Parquet in `data/interim/`. No interpretation. | A |
| `src/p6a/corners.py` | **The rules.** Turns events + freeze frames into one row per corner. Every definition (corner, short corner, first contact, outcome window, chain end, zones, on-post) lives here and in Reference E. | A, reviewed by all |
| `src/p6a/setups.py` | Freeze frame → attacker-occupancy histogram → k-means; k chosen by cross-competition stability. | B |
| `src/p6a/teams.py` | Per-team delivery/setup/outcome distributions with Bayesian shrinkage toward the pool of the team's sex. | C |
| `scripts/build.py` | CLI to build a corner table: `55 282`, `--all-360`, `--all`, or `--comps 55:43,43:106 <tag>`; `--workers N` runs in parallel. Stops on a duplicate corner id or a 360 frame without player rows. | A |
| `scripts/prefetch.py` | Parallel download of many matches into the cache (8 workers ≈ 0.4 s/match). | A |
| `scripts/sanity.py` | Counts and four plots to eyeball a build. | A |
| `scripts/definition_checks.py` | The evidence behind each definition (corner identification, chain end, delivery classes, corners per team) and a final-score rebuild for every match → `reports/definition_checks.txt`. | all |
| `scripts/audit_sample.py` | Draws the 100-corner manual-audit sheet: each corner's labels next to its raw event sequence. | all |
| `scripts/audit_score.py` | Scores the marked audit sheet: per-field accuracy on the random 85 with a Wilson 90 % interval, Cohen's kappa between reviewers, edge cases separately. | all |
| `scripts/cluster_setups.py` | Runs the clustering, prints k-selection and hold-out stability, draws centroid heatmaps. | B |
| `scripts/cluster_outcomes.py` | Tests whether setup clusters differ in outcome after adjusting for competition (logistic regression). | B |
| `scripts/feature_sets.py` | Compares four feature sets for the setup clustering on Euro 2024 (silhouette, split-half ARI) → `reports/feature_sets_55_282.csv`. | B |
| `scripts/lateral_bins.py` | Tests finer width bins (3×4, 3×5) against the 3×3 grid by hold-out ARI and counts attackers in the central band → `reports/lateral_bins_all360.{txt,csv}`. | B |
| `scripts/team_signatures.py` | Builds the all-teams table and per-team signature figures. | C |
| `scripts/team_holdout.py` | Later-match holdout: does a profile from a team's earlier matches predict its later corners better than the pool? Committed before its first run. | C |
| `scripts/dossier.py` | Renders a self-contained HTML dossier per team, with placeholders for P6-b/P6-c/P4. | C |
| `tests/test_rules.py` | Unit tests for the rules + a regression test on one cached match. | all |
| `proposal/` | The revised two-page proposal in ACM format (`p6a-proposal-revised.tex` → `.pdf`); `make proposal` rebuilds it. | all |
| `paper/draft.md`, `paper/draft.pdf`, `paper/figures/` | The paper (draft v0.6). `make paper` rebuilds the PDF (needs pandoc + wkhtmltopdf). | all |
| `paper/outline.md` | The original paper plan (superseded by `draft.md`; its numbers come from an earlier build). | — |
| `LICENSE`, `NOTICE` | Code is MIT; data and figures are StatsBomb-derived, attribution + non-commercial. | — |
| `data/processed/corners_<tag>.parquet` | **The deliverable table.** One row per corner. Tags: `55_282` (Euro 2024), `all360` (12 comp-seasons with 360), `all` (whole corpus). | read by B, C |
| `data/processed/corner_players_<tag>.parquet` | One row per player in a freeze frame (keepers included, flagged). | read by B |
| `data/processed/setup_clusters_<tag>.parquet` | `corner_id → cluster_id`. | read by C |
| `data/processed/team_table_<tag>.parquet/.csv` | One row per team: shrunk rates with 90 % intervals, dominant technique/zone/cluster, signature strings. | read by C |
| `reports/` | Figures, tables and dossiers produced by the scripts (`sanity_*`, `clusters_*`, `feature_sets_*`, `lateral_bins_*`, `signature_*`, `dossier_*`, `cluster_outcomes_*`, `team_holdout_*`, `definition_checks.txt`, `audit_sample.csv`). | all |
| `data/interim/`, `data/raw/` | Cache and optional raw clone. Git-ignored; rebuilt by the scripts. | — |
| `Makefile`, `requirements.txt` | Build targets and Python dependencies. | — |

## How the pieces fit

```
StatsBomb open data ──load.py──▶ data/interim (cached JSON→Parquet)
                                        │
                                   corners.py  (rules: Reference A, E)
                                        ▼
                     corners_<tag>.parquet + corner_players_<tag>.parquet ──▶ definition_checks.py, audit_sample.py
                          │                          │
                     teams.py                    setups.py
                          │                          │
               team_table_<tag>         setup_clusters_<tag> ──▶ cluster_outcomes.py
                          │                          │
                          ├──── team_holdout.py ◀────┤
                          └──────── dossier.py ──────┘ ──▶ reports/dossier_<tag>_<team>.html
                                                            paper/draft.md
```

## Data, rights, and honesty

- Source: StatsBomb open data via [hudl/open-data](https://github.com/hudl/open-data). **Attribution to StatsBomb is
  required, and use is non-commercial.** See their `LICENSE.pdf`. Our code is for the course project.
- Everything here is descriptive. We report associations between setups and outcomes with competition adjustment
  and confidence intervals, never as causes. Team technique and zone profiles failed the later-match holdout, so
  the dossiers present them as a record of past corners, not a forecast.
- Known gaps: 360 frames cover 60 % of deliveries in the 360 competitions and 7 % overall. AFCON 2023 has none, even
  though it is catalogued as 360. `pass_technique` is missing for World Cup 2018, NWSL 2018 and most of FA WSL
  2018/19. The runs between delivery and first touch are not observable.

## Working norms we follow (from the programme document)

- **Independence hygiene.** Clusters are validated by holding out whole competitions, team profiles by predicting
  each team's later matches from its earlier ones (the test was committed before it was first run), and nothing is
  evaluated on the data that produced it.
- **Reproducibility.** `make all` rebuilds every table and figure from a fresh StatsBomb pull, and outputs are
  committed.
- **Rights.** Attribution and non-commercial use, stated above and in every dossier header.

---

# Technical reference

Everything below is for people working on the code.

## Reference A — `corners_<tag>.parquet`: one row per corner

| Group | Column | Type | Rule |
|---|---|---|---|
| Keys | `corner_id` | str | StatsBomb event id of the Pass with `pass_type == "Corner"`, or of the Shot with `shot_type == "Corner"` (a direct attempt) |
| | `match_id`, `competition_id`, `season_id` | int | |
| | `competition`, `season` | str | |
| Context | `team_id` | int | attacking team's StatsBomb id (from the match table) |
| | `team`, `opponent` | str | names from the match table by team id. A women's side whose name carries no women's marker gets " W" (`Villarreal W`); a men's fixture that StatsBomb filed under a women's id loses the " W" |
| | `taker`, `taker_id` | str/int | |
| | `sex` | enum | StatsBomb `competition_gender` of the competition; pools in `teams.py` are per sex |
| | `side` | enum | `left` if `location[1] < 40` else `right` |
| | `period`, `minute`, `second` | int | |
| | `score_for`, `score_against`, `score_diff_before` | int | goals (incl. own goals) before this corner |
| Delivery | `is_short` | bool | `pass_height == "Ground Pass"` **and** end location outside the penalty box |
| | `delivery_kind` | enum | `direct` / `short` / `short_second_ball` (short corner whose follow-up pass into the box was found) / `direct_shot` |
| | `technique` | enum | `Direct` for a shot from the corner; `Short` if short; `pass_technique` ∈ Inswinging/Outswinging/Straight; `Driven` for a ground pass into the box (StatsBomb records no technique for it); else `Unknown` |
| | `pass_technique_raw` | str | raw StatsBomb value, kept for audit |
| | `height`, `length`, `angle`, `body_part` | raw | |
| | `end_x`, `end_y` | float | raw `pass_end_location` (`shot_end_location` for a direct shot) |
| | `end_y_norm` | float | `end_y` mirrored for right-side corners → taker always at y≈0, **low y = near post** |
| | `end_zone` | enum | 3×3 grid, see below |
| | `recipient`, `pass_outcome`, `shot_assist`, `goal_assist` | raw | (`pass_cross` / `pass_aerial_won` are never set on corners by StatsBomb, so not kept) |
| | `shot_outcome` | str | direct shots only: StatsBomb outcome (Goal, Saved, Post, Off T) |
| Second ball | `sb_event_id`, `sb_player`, `sb_dt`, `sb_height`, `sb_technique`, `sb_end_x`, `sb_end_y_norm`, `sb_end_zone` | | short corners only: first pass by the same team, same possession, ≤ 15 s, ending in the box |
| First contact | `fc_event_id`, `fc_type`, `fc_player` | | first event after the corner, **before the next restart** in the same period, whose type is in `CONTACT_TYPES`, **skipping incomplete `Ball Receipt*` (receiver never touched it) and `Aerial Lost` duels (StatsBomb logs those for the loser; the winner's touch is the next event)**; fouls are not contacts; none if the corner went out / offside / injury clearance |
| | `fc_team` | enum | `attacking` / `defending` / `none` |
| | `fc_x`, `fc_y` | float | side-normalised |
| | `fc_body_part` | str | null for `Ball Receipt*` (StatsBomb records none) |
| | `fc_dt` | float | seconds after delivery |
| Outcome | `n_events_in_window` | int | events in the same possession within 10 s, before any restart |
| | `shot_in_window` | bool | any attacking-team Shot in that window (a direct shot counts) |
| | `shot_xg` | float | max `shot_statsbomb_xg` in window; null if no shot |
| | `goal`, `own_goal_for` | bool | attacking-team shot outcome == Goal in window, or an own goal for the attacking team (`own_goal_for` flags the latter) |
| | `shot_in_possession`, `first_shot_dt`, `poss_duration` | | uncapped: any shot in the same possession, seconds to it, seconds the possession stayed in play (events logged while the ball is dead are ignored) — re-bin the window from these |
| | `outcome_chain` | str | event types in the window, attacking team UPPER-case, defending lower-case, e.g. `clearance>ball recovery>PASS>SHOT` |
| | `possession_retained` | bool | ≥ 3 attacking-team events of play in the window after the corner (fouls, cards, substitutions not counted) |
| Chain end | `chain_end` | enum | why the chain ended, first of: `possession_change` (defending team wins the ball in play: new possession id), `stoppage` (ball dead, play restarts), `period_end` (no restart before the period ends), `time_cap` (10 s passed first), `corner_out` (the corner itself went out of play). Cards, substitutions and injury stoppages logged while the ball is dead do not extend a chain |
| | `chain_dt` | float | seconds from the kick to that end (at most 10) |
| | `restart_type`, `restart_team`, `restart_dt` | | first restart after the corner in the same period (Goal Kick, Throw-in, Corner, Free Kick, Kick Off, Penalty, `Free Kick shot`, Referee Ball-Drop, …), who took it (`attacking`/`defending`) and when |
| | `penalty_won`, `free_kick_won` | bool | chain ended by a stoppage and the attacking team restarted with a penalty / a free kick (free kicks shot directly included) |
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
Central (30–50) is the width of the six-yard box; ~85 % of Euro 2024 deliveries end within it (`end_y_norm` 30–50).
If B/C need finer targets, re-bin from `end_x` / `end_y_norm`; the raw values are there for that.

## Reference B — `corner_players_<tag>.parquet`: one row per player in a freeze frame

`corner_id, match_id, teammate, keeper, actor, x, y (side-normalised), in_box, in_six`. Keepers of both sides are
included as rows (filter on `keeper`). Join to corners on `corner_id`. Build zone-occupancy histograms from this table.

## Reference C — enums (fixed; code against these, not against whatever strings appear)

```
technique     : Inswinging | Outswinging | Straight | Driven | Direct | Short | Unknown
delivery_kind : direct | direct_shot | short | short_second_ball
chain_end     : possession_change | stoppage | time_cap | corner_out | period_end
sex           : men | women
side          : left | right
end_zone      : outside_box | edge_near | edge_central | edge_far | box_near | box_central | box_far | six_near | six_central | six_far
fc_team       : attacking | defending | none
```

## Reference D — Euro 2024 sanity numbers (51 matches)

```
corners 512 (4 direct shots) | deliveries 409 | short 103
deliveries per team-game 4.0  (5.0 if short corners counted → matches program doc "~5")
360 coverage of deliveries 62 % (255/409)
shot within 10 s 33.5 % | goals 9 (2.2 %, incl. own goals) | mean xG per delivery 0.027
first contact attacking 32 % | median first-contact delay 1.46 s
per-team deliveries median 15, min 3, max 32
```

## Reference E — rule decisions — each a one-line change in `corners.py`

Decided on the all-360 data on Nov 8 and extended on Nov 10 while answering the instructor's questions.
`reports/definition_checks.txt` (`make checks`) regenerates the full-corpus evidence.

| Rule | Decision | Evidence |
|---|---|---|
| What counts as a corner | A Pass with `pass_type` Corner **or** a Shot with `shot_type` Corner (a direct attempt). | 38,799 passes + 33 direct shots (18 goals) in the full corpus; 99.4 % of the 38,832 start within 1 unit of a corner arc. |
| Outcome window | **10 s**, same possession, before any restart. Uncapped `shot_in_possession` / `first_shot_dt` stored for re-binning. | Time to first same-possession shot (all-360): median 2.3 s, p75 4.8 s, then a long open-play tail. 5 s captures 76 % of those shots, 10 s 85 %, 15 s 90 %, 20 s 93 %. 10 s sits past the knee without absorbing sustained possession. |
| Chain end | First of: the defending team wins the ball in play, the ball goes dead (next restart), 10 s. Events logged while the ball is dead (cards, substitutions, injury stoppages) are not play. | All 422,060 restarts in the corpus open a new possession id, so the possession bound already stops a chain at a stoppage; the restart bound is kept explicit anyway. Ignoring dead-ball bookkeeping moved 1,496 chains off the cap (a booking after a foul used to push them past 10 s) and raised penalties won from 96 to 118. Deliveries now end: stoppage 43.2 %, cap 34.5 %, possession change 18.3 %, corner out 2.9 %, period end 1.0 %. |
| First contact | Next `CONTACT_TYPES` event **before the next restart**, **skipping incomplete `Ball Receipt*` and `Aerial Lost` duels**; fouls excluded; none when the corner goes out / offside. | Before the fix (Nov 8, 360 set): 35 % of `Ball Receipt*` first contacts were incomplete (receiver never touched it) and all 504 `Duel` first contacts (14 % of deliveries) were `Aerial Lost` by the attacker, each followed by a defending clearance with `aerial_won`. Together those fixes moved first-contact-won from 58 % to **35 % on the 360 set (34 % men / 38 % women)**. The restart bound (Nov 10) changed 852 corners in the full corpus to "none" (816 defending, 36 attacking): 843 of them restarted with a free kick or penalty, i.e. a foul before anyone touched the ball. Median first contact 1.6 s; 99 % within 5 s. |
| Short corner | Ground pass **ending outside the box**. Ground passes into the box = `Driven` deliveries. | 94 of 925 ground-pass corners in the 360 set end inside the box (length up to 39); they are low deliveries, not short corners. High or low corners landing outside the box (1,289 in the full corpus) stay deliveries: median length 66, only 10 are completed passes shorter than 25 units. |
| Second ball | First same-team pass into the box within 15 s of a short corner, same possession. | Links 79 % of short corners at Euro 2024 (66 % across the 360 set, 64 % in the full corpus); median 4.4 s after the corner at Euro 2024. StatsBomb records no technique on almost all of them (`Unknown`/`Driven`). |
| On a post | x ≥ 117 and within **2.0** of y = 36 / 44. | Goal-line defenders (x ≥ 117) cluster around the near post (y interquartile range 34–39); radius 2.0 gives a median of 1 (mean 0.9) on-post defender per delivered frame. Only 17 % of on-post defenders stand at the far post (y = 44). |
| Visible-area threshold | `visible_frac ≥ 0.8` for clustering. | 10th percentile 0.82; excludes 8 % of frames. |
| Possession retained | ≥ 3 attacking-team events of play in the window. | Convention; kept. `poss_duration` is stored for an alternative definition. |
| Team identity | Team id from the match table; display names labelled by sex. | Event files call some women's sides by the men's club name (Manchester United W appears as "Manchester United" in 22 FA WSL matches, Aston Villa W in 21). Keyed by id, every one of the 3,961 final scores rebuilds exactly. Villarreal's men's and women's sides share a name, and Juventus W's id appears in a 1988/89 Europa League men's match; the label rule handles both. |
| Sex | StatsBomb `competition_gender`. | The earlier name-based rule filed Liga F and Frauen Bundesliga (3,398 corners) as men's. |
| k (setups) | Among k within 0.02 silhouette of the best with smallest cluster ≥ 5 %, pick the highest **minimum** hold-one-competition-out ARI (hold-outs need ≥ 50 setups; each ARI is the median over 10 k-means seeds). | all-360: k=3 mean ARI 0.80 but min 0.39 (fails on women's competitions); k=4 mean 0.80, min 0.72; k=5 mean 0.70, min 0.58. → k = 4. |
| Pools for team signatures | **Separate men's / women's pools.** | Women's shot rate 41.6 % vs men's 32.6 %, goal rate 4.2 % vs 2.8 % (all-360). A single pool flags most women's teams as "above pool". |

Verification (full corpus, Nov 10): final scores rebuilt from events match the official `matches` table for
3,961/3,961 games; corner ids are unique and every `has_360` corner has freeze-frame rows (the build stops
otherwise); the keeper is located in 99 % of frames. An independent code review (Nov 8) found seven defects
(lost-aerial duels and fouls as first contact, zone width bound, goal-line players past x = 120, keepers missing from
the players table, attacking keeper counted as a box player, offside corners treated as live). All are fixed and
covered by tests. A manual audit of 100 sampled corners is due Nov 20 (Reference L).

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
Feature-set comparison on Euro 2024 that led to this choice (`make features` → `reports/feature_sets_55_282.csv`;
252 frames; silhouette at seed 0, split-half ARI = median over 10 k-means seeds, both halves; ranges over k = 3–5):

| feature set | dims | silhouette (k=3..5) | split-half ARI |
|---|---|---|---|
| all 40 att+def cells, standardised | 40 | 0.07–0.09 | 0.24–0.45 |
| att 20 cells + def by depth, sqrt | 24 | 0.13–0.14 | 0.35–0.57 |
| **att 9 in-box cells, sqrt (default)** | 9 | **0.37–0.38** | **0.69–1.00** |
| att 20 cells, sqrt + PCA(6) | 6 | 0.21–0.23 | 0.58–0.98 |

Defender cells add noise, not structure. `k`: among k within 0.02 silhouette of the best with smallest cluster ≥ 5 %,
the highest *minimum* hold-one-competition-out ARI (single competition: best silhouette). Stability ARIs are medians
over 10 k-means seeds, and cluster ids are numbered by size (0 = largest), so they don't shuffle between runs.
Euro 2024 alone (252 frames): k = 5, silhouette 0.38, split-half ARI 0.78 / 0.79. Outputs: `setup_clusters_<tag>.parquet`
(`corner_id, cluster_id`), `reports/clusters_<tag>_{selection,candidates,summary,stability}.csv`, `reports/clusters_<tag>.png`.
With more than one competition in the tag, stability is hold-one-competition-out instead of split-half.

**These are setups at delivery, not routines.** The runs between delivery and first contact are not in the data.

`scripts/cluster_outcomes.py` tests whether clusters differ in outcome after adjusting for competition-season
(logistic regression, match-clustered SEs, LR test on the cluster term). all-360, 2,016 setups in 11
competition-seasons: shot within 10 s p = 0.0145; first contact won p < 0.0001; goal p = 0.46 (64 goals in those
frames, underpowered). Cluster 1 (penalty-spot group plus a six-yard line, nobody at the edge of the box, 76 %
inswingers) wins first contact less often (OR 0.61 [0.48, 0.77]) and produces fewer shots (OR 0.78 [0.61, 0.99])
than the spread-column cluster. Descriptive, not causal.

**Cluster key (all-360, mean attackers per cell, central column edge / box / six):**

| id | n | edge | box | six | name | inswing | shot | first contact won (OR vs 0) |
|---|---|---|---|---|---|---|---|---|
| 0 | 780 | 1.6 | 2.5 | 1.5 | spread column | 53 % | 36 % | ref |
| 1 | 578 | 0.0 | 3.1 | 2.2 | penalty-spot group + six-yard line, nobody at the edge | 76 % | 30 % | **OR 0.61 [0.48, 0.77]** |
| 2 | 467 | 1.8 | 3.2 | 0.0 | penalty-spot block, empty six | 37 % | 38 % | **OR 1.30 [1.02, 1.65]** |
| 3 | 191 | 1.5 | 0.3 | 3.6 | six-yard overload | 73 % | 37 % | OR 0.84 [0.58, 1.22] |

Lateral bins were tested and rejected (`make lateral` → `reports/lateral_bins_all360.{txt,csv}`, median over 10 k-means
seeds): splitting the central band at y = 40 (3×4) or at the posts (3×5) drops the minimum hold-out ARI (k = 3–6) to
0.27–0.44 and 0.12–0.26 respectively, against 0.72 for the 3×3 grid at k = 4. 96 % of in-box attacker positions
(11,515 of 11,958 over all 2,194 delivered frames with 360) stand between y = 30 and 50. Where attackers stand
*across* the box is not a stable team-level pattern in this data; how deep they stack is. The corner taker and both
keepers are excluded from the histograms.

## Reference H — team signatures with shrinkage — `src/p6a/teams.py`, `scripts/team_signatures.py`

```bash
python scripts/team_signatures.py corners_55_282 3    # table for all teams + figures for top-3 by n
```
Per-team estimates are shrunk toward the pool of the team's sex with prior strength `ALPHA = 15` pseudo-corners:
Dirichlet-multinomial for mixes (technique, end zone, setup cluster), Beta-binomial for rates
(shot within 10 s, goal, first contact won, possession retained), 90 % credible intervals from the posterior.
A **signature** is `shrunk − pool`, flagged only when it exceeds one posterior sd *and* the category is
informative (team count ≥ 3 or expected count under the pool ≥ 3), so rare zones don't flag on absence.
Outputs: `team_table_<tag>.parquet/.csv` (one row per team, with `*_signature` strings) and
`reports/signature_<tag>_<team>.png`.

Sensitivity (all-360, the 32 teams with n ≥ 30): at α = 5 / 15 / 30, 31 keep the same leading flagged technique
signature (Czech Republic's in-swing flag disappears at α = 30). A team's shrunk shot rate spans at most 4.4 points
across the three values and its interval endpoints at most 7.5; for the four teams with n ≥ 100, at most 1.2.

Euro 2024 examples: Spain inswinging +21 %; Germany outswinging +13 %, box_central +12 %;
Portugal (largest n, 32) shows no signature on any axis: pool-like. Pool teams across competitions by building a
multi-competition tag. Whether a signature carries forward to later matches is Reference K.

## Reference I — all-360 build (`all360` tag)

`make all360` after `python scripts/prefetch.py --all-360` (parallel fetch, ~0.7 s/match). All 12 competition-seasons
with 360: **477 matches, 4,484 corners (7 direct shots), 3,653 deliveries, 172 teams, 2,194 deliveries with a 360 frame.**
The club "seasons" in the open set are single-team subsets (Bundesliga 23/24 = 34 matches of Leverkusen, La Liga 20/21 =
35 of Barcelona, Ligue 1 = 26 + 32 of PSG, MLS = 6 of Inter Miami), so the focal club is deep and its opponents
appear one to four times (most twice).

| competition | matches | deliveries | with 360 frame | goal rate |
|---|---|---|---|---|
| Bundesliga 2023/24 | 34 | 275 | 81 % | 5.1 % |
| La Liga 2020/21 | 35 | 186 | 91 % | 2.7 % |
| Ligue 1 2021/22, 2022/23 | 26, 32 | 152, 211 | 68 %, 57 % | 2.6 %, 1.9 % |
| MLS 2023 | 6 | 47 | 47 % | 2.1 % |
| international (7 tournaments) | 344 | 2,782 | 56 % | 3.2 % |

Clustering on 2,016 eligible frames: **k = 4 (by minimum hold-out ARI), silhouette 0.37, hold-one-competition-out
ARI 0.72–0.89, median over 10 seeds** (Euro 0.77, Ligue 1 0.85, WC 0.72, La Liga 0.88, WWC 0.72, Bundesliga 0.76,
WEuro 0.89). Same four setup types.
Largest-n teams: PSG 186 deliveries (inswinging +7 %, cluster 2 +13 %), Bayer Leverkusen 168 (inswinging +11 %,
outswinging −14 %), Spain Women's 141 (outswinging +12 %).

## Reference J — full open corpus (`all` tag)

`python scripts/prefetch.py --all --workers 8` (~20 min) then `make all`.
**3,961 matches, 80 competition-seasons, 38,832 corners (38,799 passes + 33 direct shots), 32,600 deliveries (6,232
short, of which 64 % have a linked second ball), 353 teams with a delivery.** Delivery/outcome statistics only for
most of it: 360 covers 2,194 deliveries (7 %). Men's deliveries 21,715, women's 10,885.

| | value |
|---|---|
| deliveries per team-game | 4.12 (4.9 incl. short) — matches the program doc's "~5" |
| shot within 10 s | 33.1 % (men 31.0 %, women 37.4 %) |
| goal rate | 3.37 % (1,100 goals incl. own goals; men 3.0 %, women 4.1 %) |
| first contact won by attack | 33 % (men 33 %, women 35 %) |
| chain end (deliveries) | stoppage 43.2 % · cap 34.5 % · possession change 18.3 % · corner out 2.9 % · period end 1.0 % |
| restarts won | 118 penalties, 287 attacking free kicks |
| technique mix (all corners) | inswinging 15,740 · outswinging 11,001 · straight 3,402 · driven 995 · direct 33 · short 6,232 · unknown 1,429 |
| largest team samples | Barcelona 2,151 (2,129 in La Liga, mostly 2004/05–2020/21); Manchester City WFC 496, Chelsea FCW 459, Arsenal WFC 454 |

**Technique coverage gap:** `pass_technique` is absent for every corner at FIFA World Cup 2018 and NWSL 2018, for 78 %
of FA WSL 2018/19 corners and for the small Champions League files from 2009/10 to 2016/17. Those competition-seasons
supply 1,349 of the 1,429 `Unknown` deliveries (FA WSL 2018/19 593, World Cup 2018 472, NWSL 2018 284). Exclude them
from technique mixes (end zone and outcomes are fine).

## Reference K — later-match holdout — `scripts/team_holdout.py` (`make holdout`)

Do a team's profiles carry forward? Each of the 32 teams with ≥ 30 deliveries in `all360` is split by match date:
its earliest matches until they hold half its deliveries, then the rest. Profiles fit on the early half are scored on
the later corners by mean log-likelihood gain over the same-sex pool (which excludes the team's later matches). A
dimension passes if the 90 % bootstrap interval over teams (10,000 draws, seed 0) lies above zero. The script and
this criterion were committed (550cd6a) before the first run.

| dimension | teams | shrunk gain, nats/corner [90 % CI] | teams improving | result | no pooling |
|---|---|---|---|---|---|
| setup cluster | 24 | +0.043 [+0.009, +0.080] | 16 | **pass** | +0.004 [−0.054, +0.063] |
| technique | 32 | +0.004 [−0.021, +0.029] | 17 | fail | −0.045 [−0.087, −0.004] |
| end zone | 32 | −0.052 [−0.088, −0.015] | 6 | fail | −0.077 [−0.115, −0.037] |
| shot rate (Brier gain) | 32 | −0.004 [−0.009, −0.0001] | 16 | fail | — |

Shrinkage beats no pooling on every mix, but only the setup mix beats the pool. The dossiers therefore present
technique and zone as a record of past corners, not as a forecast. Setup clusters are tested on the 24 teams with at
least 10 clustered corners in each half. Outputs: `reports/team_holdout_all360.{txt,csv}` and `_flags.csv`
(whether each early-half flag stays on the same side of the pool later).

## Reference L — checks and manual audit

`make checks` → `reports/definition_checks.txt`: corner identification (A), chain end, restarts and first contact (B),
delivery classes (C), corners per team for each tag (D), and a final-score rebuild from events for every match (E).
It reads every cached event file, so it needs `make all` first.

`make audit` → `reports/audit_sample.csv`: 100 corners from the full corpus drawn with seed 0. 85 are uniformly random
(to estimate the error rate); 15 target edge cases (5 Driven, 5 Unknown, 5 direct shots). Each row shows the derived
labels (class, zone, first contact, chain end, outcome) next to the raw StatsBomb event sequence from the kick to 3
events past the 10 s window. Two reviewers mark each field ok/wrong independently in the `r1_*` / `r2_*` columns, then
reconcile. We report per-field accuracy on the random 85 with a Wilson 90 % interval and agreement as Cohen's kappa.
A field passes at ≥ 95 %; a failing field means a rule fix and a fresh sample. `make audit_score` prints these numbers
once the `r1_*` (and `r2_*`) columns are filled with ok / wrong; reconciled marks can go in optional `final_*_ok` columns.
