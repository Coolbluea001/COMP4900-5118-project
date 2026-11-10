"""Checks behind the project definitions (corner identification, chain end, delivery
classes, corners per team) plus a score reconstruction over every match.

usage: python scripts/definition_checks.py [--workers N]  -> reports/definition_checks.txt
Needs the event cache (scripts/prefetch.py --all) and corners_all / corners_all360.
"""
import glob
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from p6a import corners as cr, load  # noqa: E402

WORKERS = int(sys.argv[sys.argv.index("--workers") + 1]) if "--workers" in sys.argv else 2


def scan(path: str) -> dict:
    ev = pd.read_parquet(path).sort_values("index").reset_index(drop=True)
    pt, st = cr._col(ev, "pass_type"), cr._col(ev, "shot_type")
    is_r = (pt.isin(cr.RESTART_PASS_TYPES) | ((ev.type == "Shot") & st.isin(cr.RESTART_SHOT_TYPES))
            | (ev.type == "Referee Ball-Drop"))
    # possession id of each restart vs the last live (non-bookkeeping) event before it
    live = ~ev.type.isin(cr.BOOKKEEPING_TYPES | {"Referee Ball-Drop"})
    last_live_poss = ev.possession.where(live).ffill().shift(1)
    rs = ev[is_r & last_live_poss.notna()]
    same = int((rs.possession == last_live_poss[rs.index]).sum())
    # corner start locations
    corner = ev[(pt == "Corner") | ((ev.type == "Shot") & (st == "Corner"))]
    xy = np.array([l[:2] for l in corner.location])
    at_arc = int((((xy[:, 0] >= 119) & ((xy[:, 1] <= 1) | (xy[:, 1] >= 79)))).sum()) if len(xy) else 0
    # goals from events (shoot-outs are period 5 and excluded)
    g = ev[(((cr._col(ev, "shot_outcome") == "Goal") & (ev.type == "Shot")) | (ev.type == "Own Goal For")) & (ev.period <= 4)]
    return dict(match_id=int(Path(path).stem), restarts=len(rs), restarts_same_poss=same,
                corners=len(corner), corners_at_arc=at_arc, goals=g.groupby("team_id").size().to_dict())


if __name__ == "__main__":
    files = sorted(glob.glob(str(load.INTERIM / "events" / "*.parquet")))
    with ProcessPoolExecutor(WORKERS) as ex:
        S = list(ex.map(scan, files, chunksize=20))
    L = []
    # A. corner identification
    c = pd.read_parquet(load.PROCESSED / "corners_all.parquet")
    d = c[~c.is_short]
    ds = c[c.delivery_kind == "direct_shot"]
    L += ["A. What counts as a corner",
          f"   corner passes (pass_type Corner): {int((c.delivery_kind != 'direct_shot').sum()):,}",
          f"   direct attempts (shot_type Corner): {len(ds)}  (goals {int(ds.goal.sum())}, saved/post/off {len(ds) - int(ds.goal.sum())})",
          f"   total corners: {len(c):,} in {c.match_id.nunique():,} matches",
          f"   start location within 1 unit of a corner arc: {sum(s['corners_at_arc'] for s in S):,} of {sum(s['corners'] for s in S):,}",
          f"   team names taken from the match table by team id; {c.team_id.nunique():,} team ids, {c.team.nunique():,} names", ""]
    # B. chain end
    R, Rs = sum(s["restarts"] for s in S), sum(s["restarts_same_poss"] for s in S)
    ce = c.chain_end.value_counts()
    L += ["B. Where the outcome chain ends",
          f"   restarts that keep the previous possession id: {Rs:,} of {R:,} (every stoppage opens a new possession)",
          "   chain end, all corners: " + ", ".join(f"{k} {v:,} ({v / len(c):.1%})" for k, v in ce.items()),
          "   chain end, deliveries:  " + ", ".join(f"{k} {v:,} ({v / len(d):.1%})" for k, v in d.chain_end.value_counts().items()),
          f"   chains ended by a stoppage, by restart: " + ", ".join(f"{k} {v:,}" for k, v in c[c.chain_end == 'stoppage'].restart_type.value_counts().items()),
          f"   penalties won: {int(c.penalty_won.sum())} | attacking free kicks won: {int(c.free_kick_won.sum())}",
          f"   first contact: attacking {int((d.fc_team == 'attacking').sum()):,} ({(d.fc_team == 'attacking').mean():.1%}), "
          f"defending {int((d.fc_team == 'defending').sum()):,} ({(d.fc_team == 'defending').mean():.1%}), none {int((d.fc_team == 'none').sum()):,} ({(d.fc_team == 'none').mean():.1%}) of deliveries",
          f"   first contact within 5 s of the kick: {(d.fc_dt <= 5).sum() / d.fc_dt.notna().sum():.1%}; max {d.fc_dt.max():.1f} s", ""]
    # C. delivery classes
    raw = c.copy()
    in_box_end = (raw.end_x >= 102) & (raw.end_y >= 18) & (raw.end_y <= 62)
    lofted_out = raw[(raw.delivery_kind == "direct") & ~in_box_end & (raw.height != "Ground Pass")]
    L += ["C. Delivery classes (all corners)"] + [f"   {k:12s} {v:6,}" for k, v in c.technique.value_counts().items()]
    L += [f"   delivery kinds: " + ", ".join(f"{k} {v:,}" for k, v in c.delivery_kind.value_counts().items()),
          f"   short corners: median pass length {c[c.is_short].length.median():.1f}; second ball linked {c[c.is_short].sb_event_id.notna().mean():.0%}",
          f"   lofted deliveries ending outside the box: {len(lofted_out):,}, median length {lofted_out.length.median():.0f}; "
          f"completed and shorter than 25 units: {int(((lofted_out.length < 25) & lofted_out.pass_outcome.isna()).sum())}",
          f"   Unknown technique by competition-season (top): " + ", ".join(
              f"{k} {v}" for k, v in c[c.technique == 'Unknown'].groupby(c.competition + ' ' + c.season).size().sort_values(ascending=False).head(5).items()), ""]
    # D. corners per team
    L += ["D. Corners per team"]
    for tag in ("all", "all360", "55_282"):
        t = pd.read_parquet(load.PROCESSED / f"corners_{tag}.parquet")
        td = t[~t.is_short]
        per = td.groupby("team").size()
        L.append(f"   {tag:7s} comp-seasons {t.groupby(['competition_id', 'season_id']).ngroups:3d} | matches {t.match_id.nunique():5,} | corners {len(t):6,} "
                 f"| deliveries {len(td):6,} | teams {per.size:3d} | deliveries per team median {per.median():.0f} "
                 f"(IQR {per.quantile(.25):.0f}-{per.quantile(.75):.0f}, max {per.max():,}) | teams with >= 30: {(per >= 30).sum()}")
    t = pd.read_parquet(load.PROCESSED / "corners_all360.parquet")
    for (cid, sid), g in t.groupby(["competition_id", "season_id"]):
        m = load.matches(cid, sid)
        teams_in_all = set(m.home_team) & set(m.away_team)
        focal = [x for x in pd.concat([m.home_team, m.away_team]).value_counts().index if (m.home_team.eq(x) | m.away_team.eq(x)).all()]
        if focal:
            L.append(f"   single-club subset: {g.competition.iloc[0]} {g.season.iloc[0]} follows {focal[0]} ({len(m)} matches)")
    L.append("")
    # E. score reconstruction
    M = pd.concat([pd.read_parquet(p) for p in load.INTERIM.glob("matches_*.parquet")]).drop_duplicates("match_id").set_index("match_id")
    bad = []
    for s in S:
        r = M.loc[s["match_id"]]
        hs, as_ = s["goals"].get(r.home_team_id, 0), s["goals"].get(r.away_team_id, 0)   # by team id: names can differ
        if (hs, as_) != (int(r.home_score), int(r.away_score)):
            bad.append((s["match_id"], r.home_team, r.away_team, (hs, as_), (int(r.home_score), int(r.away_score))))
    L += ["E. Score reconstruction from events (periods 1-4)",
          f"   matches agreeing with the official score: {len(S) - len(bad):,} of {len(S):,}"]
    L += [f"   mismatch {b[0]} {b[1]} v {b[2]}: events {b[3]} vs official {b[4]}" for b in bad[:15]]
    text = "\n".join(L)
    print(text)
    (load.REPORTS / "definition_checks.txt").write_text(text + "\n")
