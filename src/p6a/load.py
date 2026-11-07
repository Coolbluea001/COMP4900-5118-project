"""Layer 1: load StatsBomb open data once, cache to data/interim as Parquet.

Nothing in here interprets the data. It only fetches and flattens.
"""
from __future__ import annotations

import warnings
from pathlib import Path

import pandas as pd
from statsbombpy import sb

warnings.filterwarnings("ignore", module="statsbombpy")

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"
for p in (RAW, INTERIM, PROCESSED, REPORTS):
    p.mkdir(parents=True, exist_ok=True)


LOCAL_OPEN_DATA = RAW / "open-data" / "data"


def _install_local_reader() -> bool:
    """If data/raw/open-data (a clone of github.com/hudl/open-data) exists,
    make statsbombpy read JSON from disk instead of the GitHub raw API.
    The clone is ~50x faster for a full-corpus build and avoids rate limits."""
    if not LOCAL_OPEN_DATA.exists():
        return False
    import json
    import statsbombpy.public as pub

    def get_response(path: str):
        rel = path.split("/master/data/", 1)[1]
        local = LOCAL_OPEN_DATA / rel
        if local.exists():
            with open(local, encoding="utf-8") as fh:
                return json.load(fh)
        # not in the clone (e.g. no 360 file): behave like a 404
        import requests
        resp = requests.Response(); resp.status_code = 404
        raise requests.HTTPError(f"404 (local) {rel}", response=resp)

    pub.get_response = get_response
    return True


USING_LOCAL = _install_local_reader()


def competitions() -> pd.DataFrame:
    """All competition-seasons with a `has_360` flag."""
    c = sb.competitions()
    c["has_360"] = c["match_available_360"].notna()
    return c


def matches(competition_id: int, season_id: int) -> pd.DataFrame:
    path = INTERIM / f"matches_{competition_id}_{season_id}.parquet"
    if path.exists():
        return pd.read_parquet(path)
    m = sb.matches(competition_id=competition_id, season_id=season_id)
    m["competition_id"] = competition_id
    m["season_id"] = season_id
    # some matches list two managers ("4268, 228"): keep every non-core column as str
    for col in m.columns:
        if col not in ("match_id", "competition_id", "season_id") and m[col].dtype == object:
            m[col] = m[col].astype(str)
    m.to_parquet(path, index=False)
    return m


def _stringify_objects(df: pd.DataFrame) -> pd.DataFrame:
    """Parquet can't hold ragged Python objects (lists of mixed types, dicts).
    Keep list-of-float columns (location, pass_end_location, visible_area)
    and stringify anything else that is an object."""
    keep_lists = {"location", "pass_end_location", "carry_end_location",
                  "shot_end_location", "goalkeeper_end_location", "visible_area"}
    for col in df.columns:
        if df[col].dtype == object and col not in keep_lists:
            df[col] = df[col].apply(lambda v: None if v is None or v != v else str(v) if not isinstance(v, str) else v)
    return df


def events(match_id: int) -> pd.DataFrame:
    path = INTERIM / "events" / f"{match_id}.parquet"
    if path.exists():
        return pd.read_parquet(path)
    path.parent.mkdir(exist_ok=True)
    ev = sb.events(match_id=match_id)
    ev = _stringify_objects(ev)
    ev.to_parquet(path, index=False)
    return ev


def frames(match_id: int) -> pd.DataFrame | None:
    """360 freeze frames; None when the match has no 360 file."""
    path = INTERIM / "frames" / f"{match_id}.parquet"
    if path.exists():
        f = pd.read_parquet(path)
        return None if f.empty else f
    path.parent.mkdir(exist_ok=True)
    try:
        f = sb.frames(match_id=match_id, fmt="dataframe")
    except Exception:  # statsbombpy raises on 404 for non-360 matches
        f = pd.DataFrame()
    f.to_parquet(path, index=False)
    return None if f.empty else f
