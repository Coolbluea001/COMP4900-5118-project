"""Week-1 sanity report: counts + 4 plots. usage: python scripts/sanity.py corners_55_282"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from mplsoccer import VerticalPitch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from p6a import load  # noqa: E402

tag = sys.argv[1] if len(sys.argv) > 1 else "corners_55_282"
c = pd.read_parquet(load.PROCESSED / f"{tag}.parquet")
d = c[~c.is_short]

lines = [
    f"corners: {len(c)} (direct shots {int((c.technique == 'Direct').sum())})  | deliveries (non-short): {len(d)}  | short: {int(c.is_short.sum())}",
    f"matches: {c.match_id.nunique()}  | deliveries/match: {len(d)/c.match_id.nunique():.2f}  | per team-game: {len(d)/c.match_id.nunique()/2:.2f}",
    f"360 coverage of deliveries: {d.has_360.sum()}/{len(d)} = {d.has_360.mean():.0%}",
    f"shot within 10s: {d.shot_in_window.mean():.1%}  | goals: {int(d.goal.sum())} ({d.goal.mean():.2%})  | mean xG/delivery: {d.shot_xg.fillna(0).mean():.3f}",
    f"first contact attacking: {(d.fc_team=='attacking').mean():.0%}  | median fc delay: {d.fc_dt.median():.2f}s",
    f"per-team deliveries: median {d.groupby('team').size().median():.0f}, min {d.groupby('team').size().min()}, max {d.groupby('team').size().max()}",
]
report = "\n".join(lines)
print(report)
(load.REPORTS / f"sanity_{tag}.txt").write_text(report + "\n")

fig = plt.figure(figsize=(14, 10))
# 1 technique mix
ax = fig.add_subplot(2, 2, 1)
c.technique.value_counts().plot.bar(ax=ax, color="#4c72b0")
ax.set_title("Delivery technique (all corners)"); ax.set_xlabel(""); ax.tick_params(axis="x", rotation=0)
# 2 end locations on pitch (side-normalised, taker at bottom-left)
pitch = VerticalPitch(pitch_type="statsbomb", half=True, line_color="grey")
ax = fig.add_subplot(2, 2, 2)
pitch.draw(ax=ax)
for tech, col in [("Inswinging", "#dd8452"), ("Outswinging", "#4c72b0"), ("Straight", "#55a868")]:
    s = d[d.technique == tech]
    pitch.scatter(s.end_x, s.end_y_norm, ax=ax, s=18, alpha=.6, color=col, label=f"{tech} ({len(s)})")
ax.legend(loc="lower right", fontsize=8); ax.set_title("Delivery end location (side-normalised; taker at y=0)")
# 3 end zone counts
ax = fig.add_subplot(2, 2, 3)
d.end_zone.value_counts().plot.barh(ax=ax, color="#8172b2"); ax.set_title("End zone (deliveries)")
# 4 per-team deliveries and 360 coverage
ax = fig.add_subplot(2, 2, 4)
t = d.groupby("team").agg(n=("corner_id", "size"), n360=("has_360", "sum")).sort_values("n", ascending=False)
t.plot.bar(ax=ax, color=["#c44e52", "#55a868"], width=.8)
ax.set_title("Deliveries per team (red) and with 360 frame (green)"); ax.set_xlabel(""); ax.tick_params(axis="x", labelsize=7)
fig.tight_layout()
out = load.REPORTS / f"sanity_{tag}.png"
fig.savefig(out, dpi=130)
print("->", out)
