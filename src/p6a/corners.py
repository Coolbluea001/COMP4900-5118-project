"""Layer 2: one row per corner (+ one row per player in its freeze frame).

Every classification here is a deterministic rule on existing StatsBomb
columns. Raw values are kept next to derived labels so a wrong rule is a
one-line fix, not a re-extract. Enums are listed in ENUMS and in README.md.

Pitch: StatsBomb 120 x 80, attacking goal at x = 120. After side
normalisation every corner is taken from (120, 0.1) i.e. the "left" corner,
so y increases away from the taker: low y = near post, high y = far post.
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd
from shapely.geometry import Polygon, box as shp_box

from . import load

# ---- constants ---------------------------------------------------------------
PITCH_W = 80.0
BOX = shp_box(102.0, 18.0, 120.0, 62.0)          # penalty area
SIX_YARD = shp_box(114.0, 30.0, 120.0, 50.0)
OUTCOME_WINDOW_S = 10.0

# Event types that count as a "contact" after the delivery. Pressure / Carry
# are not touches; Ball Receipt* is the attacker's own first touch.
CONTACT_TYPES = {
    "Ball Receipt*", "Clearance", "Shot", "Duel", "Pass", "Interception",
    "Goal Keeper", "Block", "Ball Recovery", "Miscontrol", "Dribble",
    "Own Goal Against", "Own Goal For",
}
# a corner with one of these outcomes is dead: no first contact, no outcome window
DEAD_BALL_OUTCOMES = {"Out", "Pass Offside", "Injury Clearance"}

# Restarts: the first event of play after the ball was dead. In StatsBomb data every
# restart opens a new possession id (checked on all 422,060 restarts in the open corpus),
# so "same possession" already stops a chain at a stoppage; the restart index is also
# used to keep first contact from being read off a free kick or goal kick taken later.
RESTART_PASS_TYPES = {"Throw-in", "Corner", "Free Kick", "Goal Kick", "Kick Off"}
RESTART_SHOT_TYPES = {"Free Kick", "Penalty", "Corner"}
# bookkeeping events logged while the ball is dead; they are not play
BOOKKEEPING_TYPES = {"Foul Won", "Foul Committed", "Substitution", "Tactical Shift", "Bad Behaviour",
                     "Player Off", "Player On", "Injury Stoppage", "Half End", "Half Start", "Starting XI"}
# the foul events mark the moment play stopped; the rest are logged later, while the
# ball is already dead (a card, a substitution), so they must not move that moment
DEAD_TIME_TYPES = BOOKKEEPING_TYPES - {"Foul Won", "Foul Committed"}

POST_RADIUS = 2.0        # StatsBomb units (~yards) around y=36 / y=44 on the goal line
SECOND_BALL_WINDOW_S = 15.0

ENUMS = {
    # Driven = ground delivery into the box (StatsBomb records no technique for it)
    # Direct = shot taken straight from the corner (StatsBomb Shot with shot_type "Corner")
    "technique": ["Inswinging", "Outswinging", "Straight", "Driven", "Direct", "Short", "Unknown"],
    "side": ["left", "right"],
    "end_zone": ["outside_box", "edge_near", "edge_central", "edge_far",
                 "box_near", "box_central", "box_far", "six_near", "six_central", "six_far"],
    "fc_team": ["attacking", "defending", "none"],
    "delivery_kind": ["direct", "direct_shot", "short", "short_second_ball"],
    # why the outcome chain ended (first of possession change, stoppage, 10 s cap)
    "chain_end": ["possession_change", "stoppage", "time_cap", "corner_out", "period_end"],
    "sex": ["men", "women"],
}

WOMEN_RE = re.compile(r"women|wsl|nwsl", re.I)       # fallback only: competition name -> sex
# a women's team name that already says so (StatsBomb uses " W", "WFC", "LFC", "Women's", ...)
WOMEN_TEAM_MARK = re.compile(r"women|wfc|lfc|fcw|\bw$|wnt|ladies|femen|femin|frauen", re.I)


def team_label(name: str, sex: str) -> str:
    """Keep women's and men's teams apart under one naming rule. StatsBomb names some women's
    sides exactly like the men's club (Liga F "Villarreal") and once reuses a women's team record
    in a men's fixture ("Juventus W", UEFA Cup 1988/89). Women's names without a marker get
    StatsBomb's own " W" suffix; a men's fixture never carries it."""
    if not isinstance(name, str):
        return name
    if sex == "women" and not WOMEN_TEAM_MARK.search(name):
        return f"{name} W"
    if sex == "men" and name.endswith(" W"):
        return name[:-2]
    return name


def in_box(x: float, y: float) -> bool:
    return bool(x >= 102 and 18 <= y <= 62) if not (np.isnan(x) or np.isnan(y)) else False


# ---- helpers -----------------------------------------------------------------
def _ts_seconds(ts: str) -> float:
    h, m, s = ts.split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


def _col(ev: pd.DataFrame, name: str) -> pd.Series:
    """Column if present, else an all-None Series (older files lack some columns)."""
    return ev[name] if name in ev.columns else pd.Series([None] * len(ev), index=ev.index)


def _flag(v) -> bool:
    """StatsBomb boolean flags arrive as True / NaN, or as the string 'True' from the cache."""
    return v is True or v == "True" or (isinstance(v, (bool, np.bool_)) and bool(v))


def _xy(loc) -> tuple[float, float]:
    if loc is None or (isinstance(loc, float) and np.isnan(loc)):
        return (np.nan, np.nan)
    return (float(loc[0]), float(loc[1]))


def normalise_y(y: float, side: str) -> float:
    """Mirror right-side corners so all corners are taken from y≈0."""
    return y if side == "left" else PITCH_W - y


def end_zone(x: float, y: float) -> str:
    """3 x 3 grid over the penalty area; y is side-normalised (low = near post).

    depth:  edge 102-108 | box 108-114 | six 114-120  (six = goal line to 6-yd line)
    width:  near < 30    | central 30-50 | far > 50   (30-50 = width of the 6-yd box)
    """
    if np.isnan(x) or np.isnan(y) or x < 102 or y < 18 or y > 62:
        return "outside_box"
    band = "edge" if x < 108 else "box" if x < 114 else "six"
    lat = "near" if y < 30 else "central" if y <= 50 else "far"
    return f"{band}_{lat}"


def _first_str(row: pd.Series, *cols) -> str | None:
    """First non-null string among cols (NaN is truthy, so `or` chains fail)."""
    for col in cols:
        v = row.get(col)
        if isinstance(v, str):
            return v
    return None


def visible_fraction(visible_area) -> float:
    """Fraction of the penalty box covered by the 360 visible-area polygon."""
    if visible_area is None or len(visible_area) < 6:
        return np.nan
    pts = list(zip(visible_area[0::2], visible_area[1::2]))
    try:
        poly = Polygon(pts)
        if not poly.is_valid:
            poly = poly.buffer(0)
        return float(poly.intersection(BOX).area / BOX.area)
    except Exception:
        return np.nan


# ---- per-match extraction ----------------------------------------------------
def extract_match(match_id: int, meta: pd.Series) -> tuple[pd.DataFrame, pd.DataFrame]:
    ev = load.events(match_id).sort_values("index").reset_index(drop=True)
    fr = load.frames(match_id)
    frame_ids = set(fr["id"]) if fr is not None else set()

    ev["t"] = ev["timestamp"].map(_ts_seconds)
    is_goal = (ev.get("shot_outcome") == "Goal") | (ev["type"] == "Own Goal For")
    home, away = meta["home_team"], meta["away_team"]

    pass_type, shot_type = _col(ev, "pass_type"), _col(ev, "shot_type")
    # a corner is a Pass with pass_type "Corner" or a direct attempt: a Shot with shot_type "Corner"
    is_corner_shot = (ev["type"] == "Shot") & (shot_type == "Corner")
    corners = ev[(pass_type == "Corner") | is_corner_shot]
    is_restart = (pass_type.isin(RESTART_PASS_TYPES)
                  | ((ev["type"] == "Shot") & shot_type.isin(RESTART_SHOT_TYPES))
                  | (ev["type"] == "Referee Ball-Drop"))
    restart_idx = ev.index[is_restart].to_numpy()
    rows, players = [], []

    # Team names: event files sometimes use a different name from the match table for the
    # same team id (e.g. FA WSL "Manchester United" for Manchester United W, "Marseille" for
    # Olympique de Marseille). Output names come from the match table via the team id, so a
    # women's side is never merged with the men's club of the same name.
    gender = meta.get("competition_gender")
    sex = (("women" if gender == "female" else "men") if isinstance(gender, str)
           else ("women" if WOMEN_RE.search(str(meta["competition_name"])) else "men"))
    id2name = {}
    for side_ in ("home", "away"):
        if f"{side_}_team_id" in meta:
            id2name[meta[f"{side_}_team_id"]] = meta[f"{side_}_team"]

    for i, c in corners.iterrows():
        team = c["team"]                                   # event-file name: used for comparisons below
        team_name = team_label(id2name.get(c.get("team_id"), team), sex)   # what the table stores
        if id2name and c.get("team_id") in id2name:
            opp = next(n for k, n in id2name.items() if k != c.get("team_id"))
        else:
            opp = away if team == home else home
        opp = team_label(opp, sex)
        x0, y0 = _xy(c["location"])
        side = "left" if y0 < 40 else "right"
        direct_shot = bool(is_corner_shot.loc[i])

        # --- delivery ---------------------------------------------------
        height = c.get("pass_height") if not direct_shot else None
        raw_tech = c.get("pass_technique") if not direct_shot else None
        ex, ey = _xy(c.get("shot_end_location") if direct_shot else c.get("pass_end_location"))
        ey_n = normalise_y(ey, side) if not np.isnan(ey) else np.nan
        zone = end_zone(ex, ey_n)
        ends_in_box = in_box(ex, ey)
        if direct_shot:
            is_short, technique = False, "Direct"         # shot straight from the corner
        elif height == "Ground Pass" and not ends_in_box:
            is_short, technique = True, "Short"           # played short, outside the box
        elif isinstance(raw_tech, str) and raw_tech in ENUMS["technique"]:
            is_short, technique = False, raw_tech
        elif height == "Ground Pass" and ends_in_box:
            is_short, technique = False, "Driven"         # low delivery into the box
        else:
            is_short, technique = False, "Unknown"

        # --- score state before the corner -------------------------------
        before = ev.iloc[:i]
        g_for = int((is_goal.iloc[:i] & (before["team"] == team)).sum())
        g_against = int((is_goal.iloc[:i] & (before["team"] != team)).sum())

        # --- next restart (ball was dead in between) ---------------------
        after = ev.iloc[i + 1:]
        same_period = after[after["period"] == c["period"]]
        later = restart_idx[restart_idx > i]
        r = int(later[0]) if len(later) and ev.at[int(later[0]), "period"] == c["period"] else None
        live = same_period[same_period.index < r] if r is not None else same_period

        # --- first contact: first touch before the ball goes dead ---------
        contacts = live[live["type"].isin(CONTACT_TYPES)]
        # a Ball Receipt* with an outcome (Incomplete) means the receiver never touched it
        if "ball_receipt_outcome" in contacts:
            contacts = contacts[~((contacts["type"] == "Ball Receipt*") & contacts["ball_receipt_outcome"].notna())]
        # StatsBomb logs an "Aerial Lost" Duel for the LOSER; the winner's touch is the next event
        if "duel_type" in contacts:
            contacts = contacts[~((contacts["type"] == "Duel") & (contacts["duel_type"] == "Aerial Lost"))]
        dead = c.get("pass_outcome") in DEAD_BALL_OUTCOMES
        fc = contacts.head(0) if dead else contacts.head(1)
        if len(fc):
            fc = fc.iloc[0]
            fcx, fcy = _xy(fc["location"])
            fc_rec = dict(
                fc_event_id=fc["id"], fc_type=fc["type"], fc_player=fc.get("player"),
                fc_team="attacking" if fc["team"] == team else "defending",
                fc_x=fcx, fc_y=normalise_y(fcy, side) if not np.isnan(fcy) else np.nan,
                fc_body_part=_first_str(fc, "pass_body_part", "shot_body_part",
                                        "clearance_body_part", "goalkeeper_body_part"),
                fc_dt=fc["t"] - c["t"],
            )
        else:
            fc_rec = dict(fc_event_id=None, fc_type=None, fc_player=None, fc_team="none",
                          fc_x=np.nan, fc_y=np.nan, fc_body_part=None, fc_dt=np.nan)

        # --- outcome chain: same possession, before any restart, <= 10 s ----
        # (the restart bound is implied by the possession bound in StatsBomb data;
        # it is kept explicit so the rule does not depend on that convention)
        win = live[(live["possession"] == c["possession"]) & (live["t"] - c["t"] <= OUTCOME_WINDOW_S)]
        poss = live[live["possession"] == c["possession"]]
        if direct_shot:   # the corner itself is the first shot of its chain
            poss = pd.concat([ev.loc[[i]], poss])
            win = pd.concat([ev.loc[[i]], win])
        poss_shots = poss[(poss["type"] == "Shot") & (poss["team"] == team)]
        first_shot_dt = float(poss_shots["t"].iloc[0] - c["t"]) if len(poss_shots) else np.nan
        in_play = poss[~poss["type"].isin(DEAD_TIME_TYPES)]
        poss_duration = float(in_play["t"].max() - c["t"]) if len(in_play) else 0.0
        shots = win[(win["type"] == "Shot") & (win["team"] == team)]
        shot_xg = shots["shot_statsbomb_xg"].max() if len(shots) else np.nan
        goal = bool((shots.get("shot_outcome") == "Goal").any()) if len(shots) else False
        own_goal_for = bool(((win["type"] == "Own Goal For") & (win["team"] == team)).any())
        goal = goal or own_goal_for
        # literal outcome chain: event types in the window, attacking team upper-case,
        # defending team lower-case, e.g. "BALL RECEIPT*>SHOT" or "clearance>ball recovery>PASS"
        chain_events = win.iloc[1:] if direct_shot else win
        chain = ">".join(
            (t.upper() if tm == team else t.lower())
            for t, tm in zip(chain_events["type"], chain_events["team"])
            if t not in ("Pressure", "Carry")
        )
        # possession retained = >=3 attacking-team events of play in the window after
        # the corner (the corner itself, fouls, cards and substitutions are not counted)
        n_att = int(((win["team"] == team) & ~win["type"].isin(BOOKKEEPING_TYPES)).sum()) - (1 if direct_shot else 0)
        retained = n_att >= 3

        # --- why the chain ended -----------------------------------------
        # first of: possession won by the defence in play, ball dead (restart follows),
        # 10 s cap; "corner_out" = the corner itself went out / offside
        new_live = live[(live["possession"] != c["possession"]) & ~live["type"].isin(BOOKKEEPING_TYPES)]
        if dead:
            chain_end, chain_dt = "corner_out", 0.0
        elif len(new_live):
            t_pc = float(new_live["t"].iloc[0] - c["t"])
            chain_end = "possession_change" if t_pc <= OUTCOME_WINDOW_S else "time_cap"
            chain_dt = min(t_pc, OUTCOME_WINDOW_S)
        else:
            t_last = poss_duration   # last event of play in the possession (the stoppage itself)
            ended = "stoppage" if r is not None else "period_end"
            chain_end = ended if t_last <= OUTCOME_WINDOW_S else "time_cap"
            chain_dt = min(t_last, OUTCOME_WINDOW_S)
        if r is not None:
            rr = ev.loc[r]
            if isinstance(rr.get("pass_type"), str):
                restart_type = rr["pass_type"]
            elif rr["type"] == "Shot":
                restart_type = "Penalty" if rr.get("shot_type") == "Penalty" else f"{rr.get('shot_type')} shot"
            else:
                restart_type = rr["type"]
            restart_team = "attacking" if rr["team"] == team else "defending"
            restart_dt = float(rr["t"] - c["t"])
        else:
            restart_type, restart_team, restart_dt = None, None, np.nan
        ended_by_stoppage = chain_end == "stoppage"
        penalty_won = bool(ended_by_stoppage and restart_type == "Penalty" and restart_team == "attacking")
        free_kick_won = bool(ended_by_stoppage and restart_type in ("Free Kick", "Free Kick shot")
                             and restart_team == "attacking")

        # --- short corner: link the second-ball delivery into the box ------
        second_ball = dict(sb_event_id=None, sb_player=None, sb_dt=np.nan, sb_height=None,
                           sb_technique=None, sb_end_x=np.nan, sb_end_y_norm=np.nan, sb_end_zone=None)
        delivery_kind = "direct_shot" if direct_shot else ("short" if is_short else "direct")
        if is_short:
            cand = poss[(poss["type"] == "Pass") & (poss["team"] == team)
                        & (poss["t"] - c["t"] <= SECOND_BALL_WINDOW_S)]
            for _, sbp in cand.iterrows():
                sx, sy = _xy(sbp.get("pass_end_location"))
                if in_box(sx, sy):
                    syn = normalise_y(sy, side)
                    st = sbp.get("pass_technique")
                    second_ball = dict(sb_event_id=sbp["id"], sb_player=sbp.get("player"), sb_dt=float(sbp["t"] - c["t"]),
                                       sb_height=sbp.get("pass_height"),
                                       sb_technique=st if isinstance(st, str) else ("Driven" if sbp.get("pass_height") == "Ground Pass" else "Unknown"),
                                       sb_end_x=sx, sb_end_y_norm=syn, sb_end_zone=end_zone(sx, syn))
                    delivery_kind = "short_second_ball"
                    break

        # --- 360 ---------------------------------------------------------
        has_360 = c["id"] in frame_ids
        f360 = dict(has_360=has_360, n_att_in_box=np.nan, n_def_in_box=np.nan,
                    n_att_in_six=np.nan, n_def_in_six=np.nan, n_def_on_posts=np.nan,
                    keeper_x=np.nan, keeper_y=np.nan, visible_frac=np.nan, n_visible=np.nan)
        if has_360:
            f = fr[fr["id"] == c["id"]]
            f360["visible_frac"] = visible_fraction(f["visible_area"].iloc[0])
            f360["n_visible"] = len(f)
            att = def_ = att6 = def6 = posts = 0
            for _, p in f.iterrows():
                px, py = _xy(p["location"])
                px = min(px, 120.0)                 # 360 locations can sit just past the goal line
                py = normalise_y(py, side)
                p_box = px >= 102 and 18 <= py <= 62
                p_six = px >= 114 and 30 <= py <= 50
                is_keeper = bool(p["keeper"])
                if is_keeper and not p["teammate"]:
                    f360["keeper_x"], f360["keeper_y"] = px, py
                if not is_keeper:                   # keepers (either side) never count as box players
                    if p["teammate"]:
                        att += p_box; att6 += p_six
                    else:
                        def_ += p_box; def6 += p_six
                        # on a post: within 3 units of the goal line and POST_RADIUS of a post (y=36 or 44)
                        if px >= 117 and (abs(py - 36) <= POST_RADIUS or abs(py - 44) <= POST_RADIUS):
                            posts += 1
                players.append(dict(
                    corner_id=c["id"], match_id=match_id, teammate=bool(p["teammate"]),
                    keeper=bool(p["keeper"]), actor=bool(p["actor"]), x=px, y=py,
                    in_box=p_box, in_six=p_six,
                ))
            f360.update(n_att_in_box=att, n_def_in_box=def_, n_att_in_six=att6,
                        n_def_in_six=def6, n_def_on_posts=posts)

        rows.append(dict(
            corner_id=c["id"], match_id=match_id,
            competition_id=meta["competition_id"], season_id=meta["season_id"],
            competition=meta["competition_name"], season=meta["season_name"],
            sex=sex,
            team=team_name, team_id=c.get("team_id"), opponent=opp, taker=c.get("player"), taker_id=c.get("player_id"),
            side=side, period=int(c["period"]), minute=int(c["minute"]), second=int(c["second"]),
            score_for=g_for, score_against=g_against, score_diff_before=g_for - g_against,
            is_short=is_short, delivery_kind=delivery_kind, technique=technique, pass_technique_raw=raw_tech,
            height=height, length=c.get("pass_length"), angle=c.get("pass_angle"),
            body_part=c.get("pass_body_part"), end_x=ex, end_y=ey, end_y_norm=ey_n,
            end_zone=zone, recipient=c.get("pass_recipient"), pass_outcome=c.get("pass_outcome"),
            shot_assist=_flag(c.get("pass_shot_assist")), goal_assist=_flag(c.get("pass_goal_assist")),
            shot_outcome=c.get("shot_outcome") if direct_shot else None,
            **fc_rec,
            n_events_in_window=len(win) - (1 if direct_shot else 0), shot_in_window=len(shots) > 0,
            shot_xg=shot_xg, goal=goal, own_goal_for=own_goal_for, possession_retained=retained,
            outcome_chain=chain, shot_in_possession=len(poss_shots) > 0, first_shot_dt=first_shot_dt,
            poss_duration=poss_duration, chain_end=chain_end, chain_dt=chain_dt,
            restart_type=restart_type, restart_team=restart_team, restart_dt=restart_dt,
            penalty_won=penalty_won, free_kick_won=free_kick_won,
            **second_ball,
            **f360,
        ))

    return pd.DataFrame(rows), pd.DataFrame(players)


# ---- corpus build ------------------------------------------------------------
def _extract(args):
    return extract_match(*args)


def build(comp_seasons: list[tuple[int, int]], verbose: bool = True,
          workers: int = 1) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Extract every match of the given competition-seasons. workers > 1 runs matches in
    parallel processes; output row order is the same either way."""
    all_c, all_p = [], []
    comps = load.competitions().set_index(["competition_id", "season_id"])
    pool = None
    if workers > 1:
        from concurrent.futures import ProcessPoolExecutor
        pool = ProcessPoolExecutor(max_workers=workers)
    for cid, sid in comp_seasons:
        name = comps.loc[(cid, sid), "competition_name"]
        m = load.matches(cid, sid)
        m["competition_name"] = name
        m["season_name"] = comps.loc[(cid, sid), "season_name"]
        m["competition_gender"] = comps.loc[(cid, sid), "competition_gender"]
        jobs = [(int(meta["match_id"]), meta) for _, meta in m.iterrows()]
        results = pool.map(_extract, jobs, chunksize=4) if pool else map(_extract, jobs)
        for k, (c, p) in enumerate(results, 1):
            all_c.append(c); all_p.append(p)
            if verbose and k % 10 == 0:
                print(f"  {name} {m['season_name'].iloc[0]}: {k}/{len(m)} matches", flush=True)
    if pool:
        pool.shutdown()
    corners = pd.concat(all_c, ignore_index=True)
    players = pd.concat([p for p in all_p if len(p)], ignore_index=True) if any(len(p) for p in all_p) else pd.DataFrame()
    for col, vals in ENUMS.items():
        corners[col] = pd.Categorical(corners[col], categories=vals)
    return corners, players
