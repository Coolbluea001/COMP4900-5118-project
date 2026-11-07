# Paper skeleton — P6-a descriptive paper (due Dec 18, 2026)

Working title: **Corner setups, not routines: what open event + 360 data can and cannot tell you about set pieces**
Target length: 6–8 pages. Venue style: Sloan / StatsBomb Conference (practitioner) — figures first, prose second.

Every figure below maps to a file the pipeline already produces (`reports/`). Owners per the team split.
Status key: ✅ exists · 🔧 exists, needs polish · ⬜ not started.

## 0. Abstract (C) ⬜
One paragraph: data reality (360 gives setup + first contact, not runs), corpus size, four recurring setup types, team signatures with shrinkage, limitations, what P6-b/c add.

## 1. Introduction (C) ⬜
- Corners are the rehearsed part of soccer; ~2 % direct conversion, high variance across teams (cite program doc, Shaw & Gopaladesikan 2020 [41]).
- Our question: how much opponent-scouting signal is in *accessible* data (StatsBomb open events + 360)?
- Contributions: (i) open corner corpus + schema, (ii) setup clustering with cross-competition stability, (iii) shrunk per-team signatures, (iv) dossier skeleton that later sub-projects fill.

## 2. Data (A) 🔧
- Table 1: competition coverage — matches, deliveries, 360 coverage, goal/shot rate. **Source: README "Seven-tournament build" table; extend to full corpus once `make all` has run.**
- Fig 1: `reports/sanity_corners_<tag>.png` — technique mix, end points, zones, per-team n. ✅
- Note AFCON 2023 has no 360 despite catalogue flag. ✅ (finding)
- Note short corners (16 % of corner-type passes) and how they're handled.
- Rights: StatsBomb attribution, non-commercial.

## 3. The corner table: definitions (A) 🔧
- Side normalisation, 3×3 end-zone grid, first-contact rule, 10-s outcome window, outcome chain string, 360 box counts, visible-area fraction. **Source: README interface section.**
- Fig 2 (optional): schematic of the grid on a pitch. ⬜

## 4. Static setups (B) 🔧
- Features: attacker counts in 9 in-box cells, sqrt. Why not defenders (Table 2: feature-set comparison from README Week-2 section). ✅
- Fig 3: `reports/clusters_tournaments7.png` — four centroid heatmaps with n, shot %, xG. ✅
- Table 3: `reports/clusters_tournaments7_stability.csv` — hold-one-competition-out ARI 0.73–0.78. ✅
- Interpretation: column spread / six-yard overload / penalty-spot group / penalty-spot block. Inswing share differs by cluster (34 %–79 %).
- **Claim to verify before writing:** cluster outcome differences (shot 29 %–40 %) — are they significant after competition adjustment? ⬜ (B)

## 5. Team signatures (C) 🔧
- Shrinkage model (Dirichlet / Beta, α = 15), evidence-gated flags.
- Fig 4: `reports/signature_tournaments7_<team>.png` for 2–3 teams: one with a strong signature (Sweden Women's), one pool-like (Portugal). ✅
- Table 4: top-10 teams by n with signature strings — from `team_table_tournaments7.csv`. ✅
- **Decision needed:** men's/women's pools (women's goal rate ~2× men's). ⬜ (group, Mon sync)

## 6. Dossier skeleton (C) 🔧
- Fig 5: screenshot of `reports/dossier_tournaments7_<team>.html` with P6-b/c placeholders visible. ✅ (html exists; screenshot ⬜)

## 7. Limitations (all) ⬜
- Setups ≠ routines (no runs between delivery and first contact).
- 360 coverage 56–73 % of deliveries, partial visible area.
- Small per-team n → shrinkage; signatures are relative to a tournament pool.
- `possession_retained`, posts-radius, first-contact rule are our conventions.
- Short-corner second balls not linked.

## 8. Future work: P6-b, P6-c (all) ⬜
Tracking pre-labels from P1-a → run annotation → routine vocabulary → outcome model + optimisation → full dossier.

## References
Program doc refs [1] StatsBomb open data, [40] TacticAI, [41] Shaw & Gopaladesikan, plus kloppy/statsbombpy.

---
## Writing schedule (from the plan doc)
- Dec 8–10: all figures placed with captions (this file → LaTeX/Docs).
- Dec 11–14: full draft. Dec 15: to supervisor. Dec 16–17: revise. **Dec 18: submit.**
