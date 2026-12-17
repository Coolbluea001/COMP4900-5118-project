"""Dossier skeleton (P6-a exit criterion): one self-contained HTML page per team.

usage: python scripts/dossier.py <tag> "<team>" ["<team>" ...]
       python scripts/dossier.py corners_all360 --top 3
       python scripts/dossier.py corners_all360 --min-n 30

Sections that P6-a can fill are filled from data; sections owned by later
sub-projects are rendered as explicit placeholders so the lab sees where the
pipeline extends (P6-b run routines, P6-c recommended scheme, P4 video links).
"""
import base64
import io
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from mplsoccer import VerticalPitch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from p6a import load, teams, setups  # noqa: E402

args = sys.argv[1:]
tag = args[0].removeprefix("corners_")
c = teams.load_table(tag)
pool = teams.pooled_by_sex(c)
tbl = pd.read_parquet(load.PROCESSED / f"team_table_{tag}.parquet")
if args[1] == "--top":
    team_list = tbl.team.head(int(args[2])).tolist()
elif args[1] == "--min-n":
    team_list = tbl[tbl.n >= int(args[2])].team.tolist()
else:
    team_list = args[1:]

cl_path = load.PROCESSED / f"setup_clusters_{tag}.parquet"
cl_summary = pd.read_csv(load.REPORTS / f"clusters_{tag}_summary.csv", index_col=0) if (load.REPORTS / f"clusters_{tag}_summary.csv").exists() else None
fc_median = c.loc[~c.is_short, "fc_dt"].median()   # seconds from the kick to first contact, all teams


def fig_to_b64(fig) -> str:
    buf = io.BytesIO(); fig.savefig(buf, format="png", dpi=110, bbox_inches="tight"); plt.close(fig)
    return base64.b64encode(buf.getvalue()).decode()


def pitch_scatter(t: pd.DataFrame) -> str:
    pitch = VerticalPitch(pitch_type="statsbomb", half=True, line_color="grey")
    fig, ax = plt.subplots(figsize=(4.6, 4.4)); pitch.draw(ax=ax)
    for tech, col in [("Inswinging", "#dd8452"), ("Outswinging", "#4c72b0"), ("Straight", "#55a868")]:
        s = t[t.technique == tech]
        if len(s):
            pitch.scatter(s.end_x, s.end_y_norm, ax=ax, s=28, alpha=.7, color=col, label=f"{tech} ({len(s)})")
    sh = t[t.shot_in_window]
    pitch.scatter(sh.end_x, sh.end_y_norm, ax=ax, s=70, facecolors="none", edgecolors="k", lw=.8, label="led to shot")
    ax.set_ylim(96, 121); ax.legend(fontsize=7, loc="upper center", bbox_to_anchor=(0.5, -0.02), ncol=2, frameon=False)
    ax.set_title("Delivery end points (taker at left, near post = left)", fontsize=9)
    return fig_to_b64(fig)


def mix_table(d: pd.DataFrame, label: str) -> str:
    rows = []
    for k, r in d.sort_values("shrunk", ascending=False).iterrows():
        cls = "up" if r.flag > 0 else "down" if r.flag < 0 else ""
        rows.append(f"<tr class='{cls}'><td>{k}</td><td>{int(r.n)}</td><td>{r.shrunk:.0%} ± {r.sd:.0%}</td><td>{r.pool:.0%}</td><td>{r.signature:+.0%}</td></tr>")
    return f"<table><tr><th>{label}</th><th>n</th><th>team (shrunk)</th><th>pool</th><th>Δ</th></tr>{''.join(rows)}</table>"


def rates_table(p: dict) -> str:
    rows = []
    for name in teams.RATES:
        r = p[name]
        rows.append(f"<tr><td>{name.replace('_', ' ')}</td><td>{r['k']}/{r['n']}</td><td>{r['shrunk']:.0%} [{r['lo']:.0%}, {r['hi']:.0%}]</td><td>{r['pool']:.0%}</td></tr>")
    x = p["xg_per_corner"]
    rows.append(f"<tr><td>xG per delivery (raw)</td><td>{x['n']}</td><td>{x['raw']:.3f}</td><td>{x['pool']:.3f}</td></tr>")
    return "<table><tr><th>outcome</th><th>k/n</th><th>team (90% CI)</th><th>pool</th></tr>" + "".join(rows) + "</table>"


CSS = """
body{font-family:-apple-system,Segoe UI,Helvetica,Arial,sans-serif;max-width:1000px;margin:24px auto;color:#222;font-size:13px}
h1{margin:0 0 2px}h2{border-bottom:1px solid #ddd;padding-bottom:3px;margin-top:22px;font-size:15px}
.meta{color:#666;margin-bottom:12px}.grid{display:grid;grid-template-columns:1fr 1fr;gap:18px}
table{border-collapse:collapse;width:100%}td,th{padding:3px 6px;border-bottom:1px solid #eee;text-align:left}
th{background:#f6f6f6}tr.up td{background:#fdecec}tr.down td{background:#e9f0fb}
.ph{border:1px dashed #b55;background:#fff8f8;padding:10px;color:#833;font-size:12px}
.note{color:#666;font-size:11px}img{max-width:100%}
"""

for team in team_list:
    p = teams.team_profile(c, team, pool)
    t = c[c.team == team]
    # cluster mix with cluster descriptions
    clmix = mix_table(p["cluster_id"], "setup cluster")
    cl_note = ""
    if cl_summary is not None:
        cl_note = "<p class='note'>Cluster key (pool): " + " · ".join(
            f"<b>{i}</b> n={int(r.n)}, shot {r.shot_rate:.0%}, xG {r.xg:.3f}, inswing {r.inswing_share:.0%}" for i, r in cl_summary.iterrows()) + "</p>"
    html = f"""<!doctype html><html><head><meta charset='utf-8'><title>{team}: corner dossier</title><style>{CSS}</style></head><body>
<h1>{team}: attacking corners</h1>
<div class='meta'>{p['n_deliveries']} deliveries ({p['n_360']} with 360 setup) · {', '.join(p['competitions'])} · data: StatsBomb open data · generated by P6-a pipeline, tag <code>{tag}</code></div>
<div class='note'>Red rows are above the pooled distribution by more than one posterior sd and blue rows are below it. Estimates are shrunk toward the pool with α={teams.ALPHA:g} pseudo-corners. Descriptive only, with no causal claims.
In the later-match holdout (<code>reports/team_holdout_all360.txt</code>) the setup mix predicted teams' later corners better than the pool.
Technique, end zone and the shot rate did not, so read those as a record of past corners and not as a forecast.</div>

<div class='grid'>
<div><h2>1. Delivery</h2>{mix_table(p['technique'], 'technique')}<br>{mix_table(p['end_zone'], 'end zone')}</div>
<div><h2>&nbsp;</h2><img src='data:image/png;base64,{pitch_scatter(t)}'></div>
</div>

<h2>2. Static setup at delivery (360 subset)</h2>
{clmix}{cl_note}
<p class='note'>Setups, not routines: the runs between delivery and first contact (median {fc_median:.1f} s) are not in the open data.</p>

<h2>3. Outcomes</h2>
{rates_table(p)}

<h2>4. Top routines <span class='note'>(P6-b placeholder)</span></h2>
<div class='ph'>Run-ensemble routine vocabulary from tracking pre-labels (P1-a) and annotated corners. Will list this team's top routines with frequency and outcome rate on unseen corners.</div>

<h2>5. Recommended defensive scheme <span class='note'>(P6-c placeholder)</span></h2>
<div class='ph'>Marking assignments and zonal posts minimising expected threat under this team's routine distribution, with simulated deltas against the default scheme. Hedged by predictive quality and never a causal guarantee.</div>

<h2>6. Video <span class='note'>(P4 placeholder)</span></h2>
<div class='ph'>Precedent-retrieval links to the video of every instance above.</div>
</body></html>"""
    out = load.REPORTS / f"dossier_{tag}_{team.replace(' ', '_').replace(chr(39), '')}.html"
    out.write_text(html, encoding="utf-8")
    print("->", out)
