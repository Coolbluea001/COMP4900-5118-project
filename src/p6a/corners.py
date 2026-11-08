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

POST_RADIUS = 2.0        # StatsBomb units (~yards) around y=36 / y=44 on the goal line
SECOND_BALL_WINDOW_S = 15.0

ENUMS = {
    # Driven = ground/low delivery into the box with no StatsBomb technique recorded
    "technique": ["Inswinging", "Outswinging", "Straight", "Driven", "Short", "Unknown"],
    "side": ["left", "right"],
    "end_zone": ["outside_box", "edge_near", "edge_central", "edge_far",
                 "box_near", "box_central", "box_far", "six_near", "six_central", "six_far"],
    "fc_team": ["attacking", "defending", "none"],
    "delivery_kind": ["direct", "short", "short_second_ball"],
    "sex": ["men", "women"],
}

WOMEN_RE = re.compile(r"women|wsl|nwsl", re.I)


def in_box(x: float, y: float) -> bool:
    return bool(x >= 102 and 18 <= y <= 62) if not (np.isnan(x) or np.isnan(y)) else False


# ---- helpers -----------------------------------------------------------------
def _ts_seconds(ts: str) -> float:
    h, m, s = ts.split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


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

    corners = ev[ev.get("pass_type") == "Corner"]
    rows, players = [], []

    for i, c in corners.iterrows():
        team = c["team"]
        opp = away if team == home else home
        x0, y0 = _xy(c["location"])
        side = "left" if y0 < 40 else "right"

        # --- delivery ---------------------------------------------------
        height = c.get("pass_height")
        raw_tech = c.get("pass_technique")
        ex, ey = _xy(c.get("pass_end_location"))
        ey_n = normalise_y(ey, side) if not np.isnan(ey) else np.nan
        zone = end_zone(ex, ey_n)
        ends_in_box = in_box(ex, ey)
        if height == "Ground Pass" and not ends_in_box:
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

        # --- first contact: next contact-type event after the corner -----
        after = ev.iloc[i + 1:]
        same_period = after[after["period"] == c["period"]]
        contacts = same_period[same_period["type"].isin(CONTACT_TYPES)]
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

        # --- outcome window: same possession, <= 10 s --------------------
        win = same_period[(same_period["possession"] == c["possession"])
                          & (same_period["t"] - c["t"] <= OUTCOME_WINDOW_S)]
        poss = same_period[same_period["possession"] == c["possession"]]
        poss_shots = poss[(poss["type"] == "Shot") & (poss["team"] == team)]
        first_shot_dt = float(poss_shots["t"].iloc[0] - c["t"]) if len(poss_shots) else np.nan
        poss_duration = float(poss["t"].max() - c["t"]) if len(poss) else 0.0
        shots = win[(win["type"] == "Shot") & (win["team"] == team)]
        shot_xg = shots["shot_statsbomb_xg"].max() if len(shots) else np.nan
        goal = bool((shots.get("shot_outcome") == "Goal").any()) if len(shots) else False
        own_goal_for = bool(((win["type"] == "Own Goal For") & (win["team"] == team)).any())
        goal = goal or own_goal_for
        # literal outcome chain: event types in the window, attacking team upper-case,
        # defending team lower-case, e.g. "BALL RECEIPT*>SHOT" or "clearance>ball recovery>PASS"
        chain = ">".join(
            (t.upper() if tm == team else t.lower())
            for t, tm in zip(win["type"], win["team"])
            if t not in ("Pressure", "Carry")
        )
        # possession retained = >=3 attacking-team events in the window after
        # the corner (win excludes the corner itself). Crude but stable.
        n_att = int((win["team"] == team).sum())
        retained = n_att >= 3

        # --- short corner: link the second-ball delivery into the box ------
        second_ball = dict(sb_event_id=None, sb_player=None, sb_dt=np.nan, sb_height=None,
                           sb_technique=None, sb_end_x=np.nan, sb_end_y_norm=np.nan, sb_end_zone=None)
        delivery_kind = "short" if is_short else "direct"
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
            sex="women" if WOMEN_RE.search(str(meta["competition_name"])) else "men",
            team=team, opponent=opp, taker=c.get("player"), taker_id=c.get("player_id"),
            side=side, period=int(c["period"]), minute=int(c["minute"]), second=int(c["second"]),
            score_for=g_for, score_against=g_against, score_diff_before=g_for - g_against,
            is_short=is_short, delivery_kind=delivery_kind, technique=technique, pass_technique_raw=raw_tech,
            height=height, length=c.get("pass_length"), angle=c.get("pass_angle"),
            body_part=c.get("pass_body_part"), end_x=ex, end_y=ey, end_y_norm=ey_n,
            end_zone=zone, recipient=c.get("pass_recipient"), pass_outcome=c.get("pass_outcome"),
            shot_assist=_flag(c.get("pass_shot_assist")), goal_assist=_flag(c.get("pass_goal_assist")),
            **fc_rec,
            n_events_in_window=len(win), shot_in_window=len(shots) > 0,
            shot_xg=shot_xg, goal=goal, own_goal_for=own_goal_for, possession_retained=retained,
            outcome_chain=chain, shot_in_possession=len(poss_shots) > 0, first_shot_dt=first_shot_dt,
            poss_duration=poss_duration,
            **second_ball,
            **f360,
        ))

    return pd.DataFrame(rows), pd.DataFrame(players)


# ---- corpus build ------------------------------------------------------------
def build(comp_seasons: list[tuple[int, int]], verbose: bool = True) -> tuple[pd.DataFrame, pd.DataFrame]:
    all_c, all_p = [], []
    comps = load.competitions().set_index(["competition_id", "season_id"])
    for cid, sid in comp_seasons:
        name = comps.loc[(cid, sid), "competition_name"]
        m = load.matches(cid, sid)
        m["competition_name"] = name
        m["season_name"] = comps.loc[(cid, sid), "season_name"]
        for k, (_, meta) in enumerate(m.iterrows(), 1):
            c, p = extract_match(int(meta["match_id"]), meta)
            all_c.append(c); all_p.append(p)
            if verbose and k % 10 == 0:
                print(f"  {name} {meta['season_name']}: {k}/{len(m)} matches", flush=True)
    corners = pd.concat(all_c, ignore_index=True)
    players = pd.concat([p for p in all_p if len(p)], ignore_index=True) if any(len(p) for p in all_p) else pd.DataFrame()
    for col, vals in ENUMS.items():
        corners[col] = pd.Categorical(corners[col], categories=vals)
    return corners, players
