# P6-a revised proposal: corner-kick setups from StatsBomb open data

<p class="byline">Mohammed Akeef, Ryan Herzog, Antony Ren · COMP 4900/5118 · November 10, 2026</p>

We will build an open corpus of every corner kick in StatsBomb's open data, cluster the attacking setups visible in its 360 freeze frames, and profile each team's corners with estimates that respect small samples. This revision answers your eight questions with explicit rules. We built a prototype to check that each rule works on the data, so every count below comes from it. The definitions stay open until you approve them, and your questions have already changed three of them (sections 1, 2 and 6).

## 1. What counts as a corner

Any event that restarts play from the corner arc: a Pass with `pass_type` Corner (38,799) or a direct attempt, a Shot with `shot_type` Corner (33, of which 18 were goals). Our prototype read passes only, so your question recovered those 33. Each corner is one row keyed by its StatsBomb event id: 38,832 corners in 3,961 matches, 99.4 % of them logged within one unit of a corner arc.

## 2. Where the outcome chain ends

At the first of three events: the defending team wins the ball in play (the StatsBomb possession id changes), the ball goes dead (out of play, foul, offside, goal or end of period), or 10 s pass after the kick. StatsBomb gives every restart a new possession id (all 422,060 in the corpus), so the possession rule already stops a chain at a stoppage; we keep the stoppage bound explicit anyway. The 10 s cap matches the programme's roughly 10 s set-piece segment and covers 85 % of the shots taken in the same possession in the 360 set (median 2.3 s after the kick). Events logged while the ball is dead (cards, substitutions) are not play, so a booking after a foul cannot carry a chain past the cap; fixing this moved 1,496 chains off the cap. Across 32,600 deliveries, chains end at a stoppage (43.2 %), the cap (34.5 %), a possession change (18.3 %), the corner going straight out (2.9 %) or the end of a period (1.0 %).

Each chain records first contact (the first touch by either team before the ball goes dead), any shot and its xG, a goal (own goals included), possession kept (at least 3 attacking events of play in the window) and the restart that followed. Bounding first contact by the stoppage changed 852 corners where play stopped before anyone touched the ball, almost all of them for a foul. The 118 penalties won from corners are flagged, not counted as corner goals.

## 3. Delivery classes

Every corner falls in exactly one class.

| Class | Rule | Corners |
| ---------------- | ------------------------------------------ | ---------- |
| In-swinging, out-swinging, straight | StatsBomb `pass_technique` on a high or low pass | 15,740 · 11,001 · 3,402 |
| Driven | ground pass that ends inside the penalty area (StatsBomb records no technique for it) | 995 |
| Direct | shot straight from the corner | 33 |
| Short | ground pass that ends outside the penalty area (median length 11 units); the attacking team's first pass into the box in the same possession within 15 s is linked as the second ball (found for 64 %) | 6,232 |
| Unknown | high or low pass with no technique recorded; FA WSL 2018/19, World Cup 2018 and NWSL 2018 lack the field (1,349 of these) | 1,429 |

High or low corners that land outside the box (1,289: 684 in front of it, 605 wide of it) stay deliveries. Their median length is 66 units, and only 10 are completed passes shorter than 25 units, so treating them as short would change almost nothing.

## 4. Competitions and corners per team

| Data set | Used for | Competition-seasons | Matches | Corners | Teams | Deliveries per team, median (IQR) | Teams with 30+ |
| ---------- | ---------------- | -------- | ------ | ------ | ----- | ------------ | ------ |
| Full open corpus | delivery and outcome statistics | 80 | 3,961 | 38,832 | 353 | 58 (12–144) | 206 |
| 360 subset | setups, team profiles, dossiers | 12 | 477 | 4,484 | 172 | 11 (6–24) | 32 |
| Euro 2024 | pilot and regression test | 1 | 51 | 512 | 24 | 15 (11–24) | 2 |

AFCON 2023 is listed as a 360 competition but has no frames. Each club season in the 360 subset follows one club (Barcelona 2020/21, PSG 2021–23, Leverkusen 2023/24, Inter Miami 2023), so that club is deep (up to 186 deliveries) and its opponents appear one to four times (most twice). In the 360 subset, women's deliveries lead to a shot within 10 s more often than men's (41.6 % against 32.6 %), so each team is compared with the pool of its own sex.

## 5. Exit criteria

| # | Criterion | Threshold | Now |
| - | ---------- | ---------------------------------- | ------------------ |
| 1 | Corpus complete | every match of the 80 competition-seasons processed; final scores rebuilt from events equal the official score | 3,961 of 3,961 |
| 2 | Labels correct | manual audit (section 7): at least 95 % correct on every field | sample drawn; audit by Nov 20 |
| 3 | Setups stable | hold-one-competition-out ARI of at least 0.70 for every competition with 50+ frames (median over 10 k-means seeds) | 0.72–0.89 at k = 4 |
| 4 | Profiles honest | a profile dimension is shown as predictive only if it passes the later-match holdout (section 6) | setups pass; technique, zone and shot rate do not |
| 5 | Dossiers | one for every team with 30+ deliveries in the 360 subset | 32 of 32 |
| 6 | Reproducible | a clean clone on another machine rebuilds Euro 2024 with an unchanged sanity report and passes the tests | passed on Ryan's Mac before today's rebuild; rerun due |
| 7 | Paper | descriptive paper submitted | due Dec 18 |

## 6. Team-profile reliability

**Sample size.** Every profile prints its n, and dossiers exist only for teams with 30+ deliveries (32 teams; the median team in the 360 subset has 11).

**Intervals.** Estimates shrink toward the pool of the team's sex with a prior worth 15 corners. Rates carry 90 % credible intervals and mixes a posterior sd; a difference from the pool is flagged only beyond one sd.

**Later-match holdout.** We split each team's matches by date, fit the profile on the earlier half and score the later corners against the pool (mean log-likelihood gain per corner; a dimension passes if its 90 % bootstrap interval over teams lies above zero). The test and its threshold were committed before the first run. The setup mix passes (+0.043 nats [0.009, 0.080]; 16 of the 24 teams with enough frames improve). Delivery technique does not (+0.004 [−0.021, 0.029] over 32 teams). Target zone does worse than the pool (−0.052 [−0.088, −0.015]), and so does the shot rate, slightly (Brier gain −0.004 [−0.009, −0.0001]). Profiles without pooling do worse than the shrunk ones on all three mixes, so shrinkage helps, but only setups carry forward. The dossier will therefore present technique and zone as a record of past corners, not as a forecast.

## 7. Validation

**Manual audit of sampled sequences.** We drew 100 corners with a fixed seed: 85 at random, to estimate the error rate, and 15 edge cases (driven, unknown, direct). Each row of the audit sheet shows a corner's labels next to its raw event sequence. Two of us mark five fields (class, zone, first contact, chain end, outcome) independently, then reconcile. We report accuracy on the random 85 with a Wilson 90 % interval and agreement as Cohen's kappa. A field passes at 95 % or better; a failing field means a rule fix and a fresh sample.

**Automated checks.** The build stops on a duplicate corner id or a 360 frame without its player rows. A check script rebuilds every final score from the events (3,961 of 3,961 agree) and confirms that corners start at an arc; unit and regression tests run with `make test`. The score check has already paid off: it caught event files that name some women's sides exactly like the men's club (Manchester United W appears as "Manchester United"), so teams are now keyed by team id.

## Schedule

On your approval (target Nov 13): freeze the definitions and rebuild the corpus. Nov 20: manual audit complete. Nov 27: profiles, dossiers and paper draft frozen. Dec 7: corpus, code, clusters and dossiers delivered. Dec 18: paper.
