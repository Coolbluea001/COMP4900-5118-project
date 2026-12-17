# Setups, not routines: what open event and 360 data can tell you about corner kicks

**Draft v0.6, 2026-12-17.** CARDS Project 6, sub-project P6-a. COMP 4900 / 5118, Carleton University.
Authors: Mohammed Akeef, Ryan Herzog, Antony Ren.
Every number below is produced by the pipeline in the project repository; the section headings name the file that
produces each table or figure.

## Abstract

Corner kicks are the most rehearsed phase of soccer, yet most set-piece analysis relies on tracking data or video
that is not publicly available. We ask how much of a team's corner-kick behaviour can be recovered from free, public
event data. Using StatsBomb open data (3,961 matches, 80 competition-seasons) and its 360 freeze frames (12
competition-seasons, 477 matches), we build a corpus of 38,832 corners: 38,799 corner passes and 33 shots struck
straight from the corner, of which 32,600 are deliveries and 6,232 are played short. Each corner carries delivery
technique, target zone, first contact, a ten-second outcome chain and the reason that chain ended. For 2,194
deliveries we also have a snapshot of where every visible player stands at the moment of delivery. Clustering
attacker positions yields four setup types that recur across men's and women's, club and international
competitions (hold-one-competition-out adjusted Rand index 0.72–0.89, median over ten k-means seeds). The types
differ in how deep attackers stack between the edge of the box and the six-yard line. They do not differ in lateral
position, which does not cluster reproducibly. After adjusting for competition, setup type is associated with the
probability of winning first contact (p < 0.0001) and of a shot within ten seconds (p = 0.0145), but not detectably
with goals. Per-team distributions are estimated with empirical-Bayes shrinkage and tested on each team's later
matches, with the test fixed before it was run. A team's setup mix predicts its later corners better than the pool;
its delivery technique, target zone and shot rate do not, so we present those as a record of past corners rather than
a forecast. We release the corpus, the rules that define it, and a dossier template with explicit placeholders for
what event data cannot see: the runs between delivery and first touch.

## 1. Introduction

Roughly one corner in thirty becomes a goal, and the variance across teams is large enough that clubs rehearse
routines, employ set-piece coaches, and scout opponents' corners from video [41]. The modelling frontier, including
TacticAI's receiver and shot prediction from tracking data [40] and the routine-vocabulary work of Shaw and
Gopaladesikan [41], assumes player tracking. Most of the people who would use such tools don't have it.

This paper asks a narrower, practical question: with only public event data, what can we say reliably about how a
team attacks corners? StatsBomb's open data records every corner with its delivery technique and end location. For a
subset of competitions it also adds "360" freeze frames, which give the positions of all visible players at the
moment of each event. We treat this as a scouting problem under data constraints, and we make four contributions.

1. **An open corner corpus and schema** (Section 3): one row per corner, with a documented, deterministic rule for
   every derived field. Each rule is chosen on evidence and reported with its sensitivity.
2. **Static setup types** (Section 4): a clustering of attacker positions at delivery, validated by holding out
   whole competitions. It also includes a negative result about lateral position, which marks the limits of what the
   data supports.
3. **Shrunk team profiles, tested forward** (Section 5): per-team distributions that compare each team to the pool
   of its own sex, flag only departures the sample can bear, and are checked against the team's later matches.
4. **A dossier skeleton** (Section 6) that separates what this data shows from what later sub-projects, such as run
   routines and defensive recommendations, will have to add.

We are explicit about the central limitation. Freeze frames show where players stand when the ball is kicked, not
the runs they make in the one to two seconds before first contact. These are setups, not routines.

## 2. Data

### 2.1 Source and coverage (`scripts/sanity.py`, README Reference F, I, J)

StatsBomb open data [1] is distributed under an attribution, non-commercial licence. We use all 80
competition-seasons available on 7 November 2026: 3,961 matches, of which 477 across 12 competition-seasons carry
360 freeze frames (Euro 2020 and 2024, World Cup 2022, Women's World Cup 2023, Women's Euro 2022 and 2025, AFCON 2023,
and single-club subsets of the Bundesliga 2023/24, La Liga 2020/21, Ligue 1 2021/22 and 2022/23, and MLS 2023).
Two coverage facts matter for everything that follows. AFCON 2023 is catalogued as 360-available but contains no
freeze frames. Coverage is also partial even within 360 competitions: 60 % of deliveries have a frame
(47–91 % by competition-season, AFCON aside), and 7 % of the whole corpus.

**Table 1 — Coverage by competition group** (`reports/sanity_corners_all360.txt`; full-corpus from `corners_all`)

| Group | Matches | Deliveries | With 360 | Shot ≤ 10 s | Goal |
|----------------------------------------|--------|----------|--------|----------|------|
| Men's international (Euro 20/24, WC 22, AFCON 23) | 218 | 1,672 | 46 % | 32 % | 2.6 % |
| Women's international (WWC 23, WEuro 22/25) | 126 | 1,110 | 71 % | 42 % | 4.2 % |
| Club subsets with 360 (Bundesliga, La Liga, Ligue 1, MLS) | 132 | 871 | 73 % | 33 % | 3.2 % |
| **All 360 competition-seasons** | **477**¹ | **3,653** | **60 %** | **35 %** | **3.2 %** |
| **Whole open corpus** | **3,961** | **32,600** | **7 %** | **33 %** | **3.4 %** |

¹ 476 of the 477 matches contain at least one delivery (one Ligue 1 2021/22 match has only short corners), so the group rows sum to 476.

### 2.2 What a corner looks like in the data

A corner is a `Pass` event with `pass_type = Corner`, taken from one of the corner arcs (x = 120, y ≈ 0 or 80 on
StatsBomb's 120 × 80 pitch). When the taker shoots straight at goal, the event is instead a `Shot` with
`shot_type = Corner`; there are 33 such attempts (18 goals), and a pipeline that reads passes alone misses them.
99.4 % of the 38,832 corners start within one unit of a corner arc. StatsBomb records the delivery technique
(in-swinging, out-swinging, straight) on 92.5 % of deliveries; a further 3 % are ground deliveries into the box, which
we label `Driven`; 4.4 % have none, nearly all from World Cup 2018, NWSL 2018 and FA WSL 2018/19, which we exclude
from technique mixes. Freeze frames give each visible player's position, whether they are a teammate of the taker,
and the camera's visible-area polygon; a median frame shows 19 players.

## 3. The corner table (`src/p6a/corners.py`; README Reference A, E)

Every derived field is a deterministic rule on StatsBomb columns. The raw value is stored beside the label, so
changing a rule is one line and a rebuild. Below are the rules that required a decision, with the evidence for each.
`scripts/definition_checks.py` regenerates the full-corpus evidence.

**Side normalisation.** Right-side corners are mirrored (y → 80 − y) so every corner is taken from y ≈ 0 and low y
means the near post. All zones, first-contact locations and freeze-frame positions use the normalised frame.

**Short vs delivered.** A ground pass that ends outside the penalty area is a short corner (16 % of corners). A
ground pass that ends inside the box is not short: it is a low, driven delivery (995 cases, 3 % of deliveries), for
which StatsBomb records no technique; we label it `Driven`. Corners in the air that land outside the box (1,289) stay
deliveries: their median length is 66 units and only 10 are completed passes shorter than 25 units. For short corners
we link the first subsequent pass by the same team into the box, in the same possession and within 15 s (found for
64 %); the second ball almost never carries a technique either. A shot straight from the corner is its own class,
`Direct`.

**Target zone.** A 3 × 3 grid over the penalty area, plus an outside-box cell. Depth runs edge (102–108), box
(108–114), six (114–120); width runs near (< 30), central (30–50), far (> 50). 80 % of deliveries land in the two
central cells (`box_central` 41 %, `six_central` 39 %). The grid is deliberately coarse, and the raw end location is
stored for anyone who wants finer bins.

**First contact.** The next ball-contact event after the corner, with four rules that each turned out to matter. A
`Ball Receipt*` with an outcome is an *incomplete* receipt: the receiver never touched the ball. 35 % of receipt
first-contacts were of this kind. An `Aerial Lost` duel is logged for the *loser*, and the winner's touch is the
clearance that follows; every one of the 504 duel first-contacts (14 % of deliveries) was of this kind. Fouls are not
contacts. These three corrections move the attacking side's first-contact rate from 58 % (naïve) to 35 % on the 360
set. Finally, first contact must come before the next restart: without that bound, 852 corners where play stopped
before anyone touched the ball, almost all for a foul, took their "first contact" from the restart that followed, usually a free kick.
Across the corpus the attack wins first contact 33 % of the time. It is a useful reminder that an event feed is a log
of what the annotator chose to record, not a sequence of touches. The median first contact comes 1.6 s after
delivery and 99 % come within 5 s.

**Outcome window.** We record any attacking-team shot, its xG, and any goal (including own goals forced) within
10 s in the same possession and before any restart, and separately the uncapped same-possession values. The 10 s
choice sits past the knee of the time-to-shot distribution on the 360 set (median 2.3 s, 75th percentile 4.8 s)
without absorbing sustained possession: 5 s captures 76 % of same-possession shots, 10 s 85 %, 15 s 90 %, 20 s 93 %.
It also matches the roughly 10 s set-piece segment in the programme document. We also store the literal event-type
chain in the window (e.g. `clearance>ball recovery>PASS>SHOT`).

**Where a chain ends.** A chain ends at the first of three events: the defending team wins the ball in play
(StatsBomb's possession id changes), the ball goes dead (the next restart), or 10 s pass. StatsBomb opens a new
possession at every restart (all 422,060 in the corpus), so the possession bound already stops a chain at a
stoppage; we keep the restart bound explicit so the rule does not depend on that convention. Events logged while the
ball is dead, such as a booking or a substitution, are not play. Counting them had pushed 1,496 chains past the cap
and hidden 22 of the 118 penalties won from corners. Across 32,600 deliveries, chains end at a stoppage (43.2 %), the
cap (34.5 %), a possession change (18.3 %), the corner going straight out (2.9 %) or the end of a period (1.0 %).
Penalties (118) and attacking free kicks (287) won are flagged from the restart that follows; a goal from that
penalty is not counted as a corner goal.

**Team identity.** Teams are keyed by StatsBomb team id, with names from the match table. Event files call some
women's sides by the men's club name (Manchester United W appears as "Manchester United" in 22 FA WSL matches,
Aston Villa W in 21), which broke score reconstruction until we switched to ids. A team's sex comes from StatsBomb's
competition gender; an earlier name-based rule had filed Liga F and the Frauen Bundesliga (3,398 corners) as men's.

**Freeze-frame features.** For each frame: attackers and defenders in the box and in the six-yard box (keepers and
the taker excluded), defenders on a post (within 3 units of the goal line and 2 of a post; median 1, mean 0.9 per frame,
five in six of them at the near post), the keeper's position, and the fraction of the box inside the camera's visible-area
polygon (median 0.92; frames below 0.8, 8 %, are excluded from clustering).

**Verification.** Full-time scores reconstructed from the events agree with StatsBomb's match table for all 3,961
matches. Corner ids are unique and every corner flagged as having a frame has frame rows; the build stops if either
check fails. An independent code review found seven defects, all fixed and covered by tests, before the numbers in
this paper were produced. A fresh clone on a second machine (macOS) reproduced the Euro 2024 build, the sanity report and the tests
on the current rules (November 11). Two of us will also hand-check 100 sampled corners
against the raw event log (85 random, 15 edge cases), reporting per-field accuracy with a Wilson interval and
agreement as Cohen's kappa (README Reference L).

### 3.1 What the corpus shows before any modelling

**Table 2 — Delivery technique and outcome, whole corpus, deliveries with known technique** (`corners_all`)

| Technique | n | Share | Shot ≤ 10 s | Goal | First contact won | xG / delivery |
|------------------|-------|-------|----------|-------|------------|----------|
| In-swinging | 15,740 | 50.5 % | 28.1 % | 3.4 % | 23.7 % | 0.031 |
| Out-swinging | 11,001 | 35.3 % | 38.5 % | 3.3 % | 39.4 % | 0.033 |
| Straight | 3,402 | 10.9 % | 37.5 % | 2.9 % | 42.3 % | 0.030 |
| Driven | 995 | 3.2 % | 28.4 % | 2.8 % | 88.6 % | 0.026 |
| Short → second ball | 3,989 | — | 21.4 % | 2.6 % | — | — |

In-swingers are the majority delivery. They produce the *fewest* shots and are won by the attack least often, yet
they convert at the same rate as out-swingers: when an in-swinger does produce a shot, the best chance in the chain
averages 0.110 xG, against 0.086 after an out-swinger. Short corners are the least productive by shot rate. The 33
direct attempts are too few to tabulate. Across the corpus the attacking side wins first contact 33 % of the time
(men 33 %, women 35 %); 47 % of deliveries are taken with the score level, 29 % trailing, 23 % leading.

## 4. Static setups (`src/p6a/setups.py`, `scripts/cluster_setups.py`; README Reference G)

### 4.1 Features and method

A setup is described by how many attackers stand in each cell of the 3 × 3 grid at the moment of delivery. The
representation is permutation-invariant, which matters because player order in a frame is arbitrary. Counts are
square-root transformed and clustered with k-means. Eligible frames: delivered corners with a frame and visible
fraction ≥ 0.8 (2,016 in the 360 set). Four feature sets were compared on Euro 2024 before scaling up (Table 3):
including defenders, or standardising sparse cells, destroys structure; attackers alone in the nine in-box cells give
silhouette 0.37–0.38 and split-half agreement 0.69–1.00.

**Table 3 — Feature-set comparison, Euro 2024, 252 frames; split-half ARI is the median over ten k-means seeds; ranges over k = 3–5** (`reports/feature_sets_55_282.csv`)

| Feature set | Dims | Silhouette (k = 3–5) | Split-half ARI |
|----------------------------------------|-----|------------------|----------------|
| All 40 attacker + defender cells, standardised | 40 | 0.07–0.09 | 0.24–0.45 |
| Attackers 20 cells + defenders by depth, sqrt | 24 | 0.13–0.14 | 0.35–0.57 |
| **Attackers, 9 in-box cells, sqrt** | **9** | **0.37–0.38** | **0.69–1.00** |
| Attackers 20 cells, sqrt + PCA(6) | 6 | 0.21–0.23 | 0.58–0.98 |

**Choosing k.** Silhouette alone cannot separate k = 3, 4, 5 (0.363 / 0.375 / 0.358). We therefore choose, among k
within 0.02 of the best silhouette whose smallest cluster holds at least 5 % of frames, the k with the highest
*minimum* adjusted Rand index when each competition (≥ 50 frames) is held out in turn. In plain terms, the clusters
found elsewhere must be the clusters found in the held-out competition. Each ARI is the median over ten k-means
seeds, because a single seed can swing a small competition's score by more than 0.4. k = 3 fails on the women's competitions
(ARI 0.39 on the Women's World Cup, 0.45 on the Women's Euro); k = 5 loses stability (minimum 0.58); k = 4 holds
everywhere (Table 4). Clusters are numbered by size, 0 being the largest.

**Table 4 — Hold-one-competition-out stability, k = 4, median ARI over ten seeds** (`reports/clusters_all360_stability.csv`)

| Held-out competition | Frames | ARI | Seed range |
|------------------------------|--------|------|----------|
| UEFA Euro (2020 + 2024) | 480 | 0.77 | 0.73–0.78 |
| FIFA World Cup 2022 | 263 | 0.72 | 0.72–0.73 |
| Women's World Cup 2023 | 353 | 0.72 | 0.68–0.87 |
| UEFA Women's Euro (2022 + 2025) | 301 | 0.89 | 0.54–1.00 |
| Bundesliga 2023/24 | 221 | 0.76 | 0.74–0.78 |
| La Liga 2020/21 | 164 | 0.88 | 0.88–0.90 |
| Ligue 1 (2021/22 + 2022/23) | 219 | 0.85 | 0.85–0.87 |

### 4.2 The four setups

Figure 1 shows the mean occupancy per cell. The clusters are depth patterns along the central column of the box:

![Figure 1. The four static setups (all 360 competitions, 2,016 frames). Top row: mean attackers per cell; bottom row: mean defenders. Taker at the left; near post on the left. Numbers in the titles are cluster size, shot rate within 10 s and mean xG per delivery.](figures/fig1_clusters.png)


**Table 5 — Cluster key, all 360 competitions** (`reports/clusters_all360_summary.csv`, `reports/cluster_outcomes_all360.csv`)

| Cluster | n | Attackers at edge / box / six (central column) | Name | In-swing share | Shot ≤ 10 s | First contact won, OR vs cluster 0 |
|------|-----|--------------|--------------------------------|--------|--------|------------------|
| 0 | 780 | 1.6 / 2.5 / 1.5 | spread column | 53 % | 36 % | reference |
| 1 | 578 | 0.0 / 3.1 / 2.2 | penalty-spot group + six-yard line, no edge | 76 % | 30 % | **0.61 [0.48, 0.77]** |
| 2 | 467 | 1.8 / 3.2 / 0.0 | penalty-spot block, empty six | 37 % | 38 % | **1.30 [1.02, 1.65]** |
| 3 | 191 | 1.5 / 0.3 / 3.6 | six-yard overload | 73 % | 37 % | 0.84 [0.58, 1.22] |

Delivery technique and setup travel together: the two setups that bring attackers onto the six-yard line are
in-swinger setups (73–76 %); the penalty-spot block with an empty six is an out-swinger setup (54 % out-swingers).

### 4.3 A negative result: lateral position

Attackers stand overwhelmingly within the width of the six-yard box: 96 % of in-box attacker positions in
delivered frames (11,515 of 11,958, keepers excluded) lie between y = 30 and 50. The near and far columns of the
grid are therefore almost empty, and the four clusters describe depth. We tested finer lateral bins, splitting the
central band at the goal's centre line (3 × 4) and at the posts (3 × 5). Both destroy cross-competition stability
(minimum hold-out ARI across k = 3–6, median over ten seeds: 0.27–0.44 for 3 × 4, 0.12–0.26 for 3 × 5, against 0.72
for the 3 × 3 grid at k = 4; `reports/lateral_bins_all360.txt`). Where attackers stand *across* the box at the moment of delivery is not a reproducible team-level
pattern in this data; how deep they stack is. We take this as a bound on what static frames support, not as a claim
about football.

### 4.4 Do setups differ in outcome? (`scripts/cluster_outcomes.py`)

A logistic regression of each outcome on cluster and competition-season, with standard errors clustered by match,
tests the cluster term by likelihood ratio (Table 6). Setup is associated with winning first contact and with
producing a shot. It is not detectably associated with goals, of which the 2,016 clustered frames contain only 64.
Cluster 1, the in-swinger setup that stacks the penalty spot and six-yard line with nobody at the edge, has 39 %
lower odds of winning first contact (OR 0.61 [0.48, 0.77]) and 22 % lower odds of a shot (OR 0.78 [0.61, 0.99]) than
the spread column. Cluster 2, the out-swinger block at the penalty spot with an empty six-yard box, has 30 % higher
odds of winning first contact (OR 1.30 [1.02, 1.65]). These are associations in observational data from teams that
chose their own setups. They are not effects.

**Table 6 — Competition-adjusted tests of the cluster term, 2,016 frames** (`reports/cluster_outcomes_all360.csv`)

| Outcome | LR χ² (3 df) | p |
|------------------------|------------|----------|
| First contact won | 34.8 | < 0.0001 |
| Shot within 10 s | 10.5 | 0.0145 |
| Goal | 2.6 | 0.46 |

## 5. Team profiles (`src/p6a/teams.py`, `scripts/team_signatures.py`, `scripts/team_holdout.py`; README Reference H, K)

### 5.1 Shrinkage

A team in one tournament takes a median of 15 corners (range 3–32 at Euro 2024). Raw proportions on such samples
are noise. We estimate every team-level distribution as a posterior mean under a prior centred on the pool with
strength α = 15 pseudo-corners: Dirichlet-multinomial for mixes (technique, zone, setup cluster), Beta-binomial for
rates (shot, goal, first contact, possession retained), with 90 % credible intervals from the posterior. A team
needs roughly 15 corners before its own data outweighs the pool. The choice of α is not decisive for the
conclusions: at α = 5, 15 and 30, 31 of the 32 teams with at least 30 deliveries keep the same leading *flagged*
technique signature. A team's shrunk shot rate spans at most 4.4 points across the three values and its interval
endpoints at most 7.5 (at most 1.2 for the four teams with 100+ deliveries).

Because women's deliveries produce more shots (41.6 % vs 32.6 %) and goals (4.2 % vs 2.8 %) than men's in the 360
set, a single pool would flag most women's teams as above average. Pools are therefore computed per sex, and each
team is compared to its own.

A **signature** is the shrunk team value minus the pool value, flagged only when it exceeds one posterior standard
deviation *and* the category is informative (team count ≥ 3 or expected count ≥ 3), so a rare zone a team never
hit does not flag on absence. All 32 teams with at least 30 deliveries show at least one flagged signature.

### 5.2 Do profiles carry forward? A later-match holdout

A flag says a team *did* something more often than the pool. A scout needs to know whether it will keep doing it. We
split each of the 32 teams with at least 30 deliveries by match date, fit its profile on the earliest matches
holding half its deliveries, and score the later corners. The score is the mean log-likelihood gain per corner over
the same-sex pool, which is rebuilt without the team's later matches. A dimension passes if the 90 % bootstrap
interval over teams (10,000 resamples) lies above zero. The script and this criterion were committed to the
repository before the first run.

**Table 7 — Later-match holdout, teams with 30+ deliveries in the 360 set** (`reports/team_holdout_all360.txt`)

| Dimension | Teams | Shrunk gain, nats per corner [90 % CI] | Teams improving | No pooling | Result |
|--------------------|------|----------------------------|----------|------------------------|-------|
| Setup cluster | 24 | +0.043 [+0.009, +0.080] | 16 | +0.004 [−0.054, +0.063] | pass |
| Delivery technique | 32 | +0.004 [−0.021, +0.029] | 17 | −0.045 [−0.087, −0.004] | fail |
| Target zone | 32 | −0.052 [−0.088, −0.015] | 6 | −0.077 [−0.115, −0.037] | fail |
| Shot rate (Brier gain) | 32 | −0.004 [−0.009, −0.0001] | 16 | — | fail |

Setups are tested on the 24 teams with at least ten clustered corners in each half. The setup mix is the only
dimension that carries forward: a team's earlier setups predict its later ones better than the pool, and 31 of the 42
setup flags raised on the early half sit on the same side of the pool later. Technique and zone do not beat the pool,
and the zone profile does worse; their flags hold their side less often (31 of 46 and 27 of 45). Shrinkage is not the
problem. Profiles without pooling do worse than the shrunk ones on every mix, so shrinkage helps but cannot create a
signal that does not persist. We read technique and zone signatures as a description of a team's past corners, and the
dossier labels them that way.

### 5.3 Examples (Figure 2)

![Figure 2a. Sweden Women's: technique, end zone, setup cluster and outcome rates against the women's pool. Grey = pool; coloured = team, shrunk; red/blue = above/below the pool by more than one posterior sd; whiskers = posterior sd (mixes) or 90 % credible interval (rates).](figures/fig2a_sweden.png)

![Figure 2b. England Women's, same layout: straight deliveries and the spread-column setup, with the highest shot rate among teams with 100+ deliveries.](figures/fig2b_england.png)


- **Sweden Women's** (93 deliveries): six-yard-overload setup +26 points, the kind of signature that carried forward
  in Section 5.2. In-swinging +20 and six-yard-central target +20 describe its past corners. Shot rate 41 % [33, 49]
  against a women's pool of 42 %: a recognisable routine family, and no better than average at producing shots from it.
- **Bayer Leverkusen** (168): fewer penalty-spot blocks (−11); in-swinging +11, six-yard-central +7.
- **England Women's** (103): spread-column setup +15; straight deliveries +12; shot rate 43 % [36, 51].
- **Paris Saint-Germain** (186): penalty-spot block +13; in-swinging +7.
- **Portugal** at Euro 2024 alone (32): no flagged signature on any axis. The shrinkage correctly declines to
  describe a team that looks like the pool. Pooled across Euro 2020, World Cup 2022 and Euro 2024 (58 deliveries), an
  out-swinging lean (+11) appears.

## 6. The dossier skeleton (`scripts/dossier.py`; `reports/dossier_all360_<team>.html`)

For each team, a one-page HTML dossier (Figure 3) renders what P6-a can fill: delivery technique and zone mix
against the pool, a pitch plot of delivery end points with the ones that led to a shot marked, the setup-cluster mix
with the cluster key, and outcome rates with intervals. Following Section 5.2, the page states that only the setup mix
predicted later corners and that technique and zone are a record of past corners. It leaves three explicit
placeholders. *Top routines* waits for P6-b (run vocabularies from tracking pre-labels). *Recommended defensive
scheme* waits for P6-c (optimisation over the opponent's routine distribution, hedged by predictive quality). *Video*
waits for P4 (precedent retrieval). The placeholders mark where this data stops. Dossiers are generated for all 32
teams with at least 30 deliveries.

![Figure 3. The dossier page for Sweden Women's, generated by `scripts/dossier.py`. Sections 1–3 are filled from this paper's pipeline; sections 4–6 are placeholders for P6-b, P6-c and P4.](figures/fig3_dossier_sweden.png)


## 7. Limitations

1. **Setups are not routines.** The one to two seconds between delivery and first contact, where routines actually
   happen, are not in the data. Everything here describes the starting picture.
2. **Partial 360 coverage** (60 % of deliveries in 360 competitions; 7 % overall) and partial visibility (8 % of
   frames excluded). Coverage may correlate with broadcast decisions we cannot see.
3. **Small per-team samples.** Signatures are relative to a tournament or season pool; shrinkage is a modelling
   choice (α = 15) and the figures should be read with their intervals. Only the setup mix carried forward to later
   matches, and the holdout covers 32 teams (24 for setups).
4. **Our conventions.** The 10 s window, the chain-end and first-contact rules, the on-post radius and the ≥ 3-event
   possession-retained rule are choices. Each is justified in README Reference E with its evidence, and each is a
   one-line change in the code.
5. **Missing fields.** Technique is absent for three 2018–19 competition-seasons and for almost all second balls
   after short corners; StatsBomb does not flag corners as crosses or record aerial duels won on the pass.
6. **Observational associations only.** Teams choose setups and deliveries; outcome differences by cluster or
   technique are adjusted for competition but not for team quality or opponent.

## 8. Future work: P6-b and P6-c

Once tracking pre-labels arrive from P1-a, the next sub-project annotates the runs between delivery and first
contact, builds a routine vocabulary over them (topic-model style, as in [41]), and attaches each corner in this
corpus to a routine. P6-c then models outcome as a function of routine and defensive scheme and recommends a scheme
per opponent, hedged by out-of-sample predictive quality. The corpus, cluster labels and team tables here are the
inputs those sub-projects will consume. The dossier placeholders are where their outputs land.

## Reproducibility and rights

Code and data: `github.com/Coolbluea001/COMP4900-5118-project`. `make all` rebuilds every table and figure from a
fresh StatsBomb pull; the processed tables are committed. Data © StatsBomb, used under their open-data licence with
attribution, non-commercially.

## References

[1] Hudl / StatsBomb. *StatsBomb open data.* github.com/hudl/open-data (accessed 2026-11-07).

[40] Wang, Z., Veličković, P., Hennes, D., Tomašev, N., Prince, L., Kaisers, M., Bachrach, Y., Elie, R., Wenliang,
L. K., Piccinini, F., Spearman, W., Graham, I., Connor, J., Yang, Y., Recasens, A., Khan, M., Beauguerlange, N.,
Sprechmann, P., Moreno, P., Heess, N., Bowling, M., Hassabis, D. and Tuyls, K. "TacticAI: an AI assistant for
football tactics." *Nature Communications* 15, 1906 (2024). doi:10.1038/s41467-024-45965-x.

[41] Shaw, L. and Gopaladesikan, S. "Routine Inspection: A Playbook for Corner Kicks." In Brefeld, U., Davis, J.,
Van Haaren, J. and Zimmermann, A. (eds), *Machine Learning and Data Mining for Sports Analytics (MLSA 2020)*,
Communications in Computer and Information Science vol. 1324, pp. 3–16, Springer (2020). doi:10.1007/978-3-030-64912-8_1.
Also presented at the MIT Sloan Sports Analytics Conference 2020.

[s1] statsbombpy (StatsBomb's Python client); mplsoccer (pitch plotting); scikit-learn; statsmodels; shapely.

*Supplementary files in the repository: `reports/sanity_corners_all.png` (corpus overview),
`reports/definition_checks.txt` (evidence for every definition), `reports/clusters_all360_candidates.csv` (k
selection), `reports/clusters_all360_stability.csv`, `reports/cluster_outcomes_all360.csv`,
`reports/team_holdout_all360.txt`, `data/processed/team_table_all360.csv` (all 172 teams).*
