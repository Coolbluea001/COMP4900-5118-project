import sys; from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import numpy as np
from p6a.corners import end_zone, normalise_y, visible_fraction

def test_normalise_y():
    assert normalise_y(10, "left") == 10
    assert normalise_y(10, "right") == 70

def test_end_zone_grid():
    assert end_zone(118, 40) == "six_central"
    assert end_zone(118, 20) == "six_near"
    assert end_zone(110, 60) == "box_far"
    assert end_zone(104, 40) == "edge_central"
    assert end_zone(95, 40) == "outside_box"
    assert end_zone(118, 70) == "outside_box" and end_zone(110, 10) == "outside_box"
    assert end_zone(np.nan, 40) == "outside_box"

def test_team_label_keeps_sexes_apart():
    from p6a.corners import team_label
    assert team_label("Villarreal", "women") == "Villarreal W"
    assert team_label("Villarreal", "men") == "Villarreal"
    assert team_label("Juventus W", "men") == "Juventus"
    assert team_label("Juventus W", "women") == "Juventus W"
    assert team_label("England Women's", "women") == "England Women's"
    assert team_label("Arsenal WFC", "women") == "Arsenal WFC"


def test_short_and_driven_rules():
    from p6a.corners import in_box
    assert in_box(110, 40) and not in_box(100, 40) and not in_box(110, 10)


def test_visible_fraction_full_box():
    # polygon covering the whole attacking half
    va = [60, 0, 120, 0, 120, 80, 60, 80, 60, 0]
    assert abs(visible_fraction(va) - 1.0) < 1e-9


def test_extract_match_regression():
    """Regression on a cached match (Portugal v Czech Republic, Euro 2024).
    Requires data/interim/events/3930166.parquet (run `make euro2024` once)."""
    import pandas as pd
    from p6a import load, corners
    if not (load.INTERIM / "events" / "3930166.parquet").exists():
        import pytest; pytest.skip("cached match not present")
    meta = pd.Series(dict(home_team="Portugal", away_team="Czech Republic", competition_id=55,
                          season_id=282, competition_name="UEFA Euro", season_name="2024"))
    c, p = corners.extract_match(3930166, meta)
    assert len(c) == 13                       # corners (all passes in this match)
    assert (~c.is_short).sum() == 6           # delivered
    assert c.has_360.sum() == 3
    assert set(c.technique.astype(str)) <= set(corners.ENUMS["technique"])
    assert c.side.isin(["left", "right"]).all()
    assert c.loc[~c.is_short, "end_zone"].astype(str).isin(corners.ENUMS["end_zone"]).all()
    assert (c.fc_dt.dropna() >= 0).all()
    assert c.outcome_chain.str.len().gt(0).any()
    assert set(c.delivery_kind.astype(str)) <= set(corners.ENUMS["delivery_kind"])
    assert (c.sex == "men").all()
    # incomplete receipts are never a first contact
    assert not ((c.fc_type == "Ball Receipt*") & (c.fc_team == "defending")).any()
    assert c.loc[c.pass_outcome == "Out", "fc_team"].astype(str).eq("none").all()
    # second balls only on short corners, and later than the corner
    assert c.loc[~c.is_short, "sb_event_id"].isna().all()
    assert (c.sb_dt.dropna() > 0).all()
    assert (c.first_shot_dt.dropna() >= 0).all() and (c.poss_duration >= 0).all()
    assert len(p) == 60                       # 3 frames x 20 visible players, keepers included
    assert p.keeper.sum() == 3
    assert not c.fc_type.isin(["Duel", "Foul Committed", "Foul Won"]).any()
    # zones respect the box: short corners (outside the box by definition) never get a box zone
    assert c.loc[c.is_short, "end_zone"].astype(str).eq("outside_box").all()
