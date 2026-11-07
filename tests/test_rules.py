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
    assert end_zone(np.nan, 40) == "outside_box"

def test_visible_fraction_full_box():
    # polygon covering the whole attacking half
    va = [60, 0, 120, 0, 120, 80, 60, 80, 60, 0]
    assert abs(visible_fraction(va) - 1.0) < 1e-9
