"""Draw the manual-audit sample and write a reviewer sheet.

100 corners from the full corpus (tag `all`), seed 0:
  85 drawn uniformly at random from all corners  -> estimates the error rate of the pipeline
  15 targeted at rule edge cases: 5 Driven, 5 Unknown, 5 direct corner shots
For each corner the sheet gives the derived labels and the raw StatsBomb event sequence
from the corner to the end of its chain plus three events of context, so a reviewer can
check every label against the event log without running code.

Protocol: two reviewers mark each of the five fields (class, zone, first contact, chain
end, outcome) ok / wrong independently, then reconcile. Report per-field accuracy on the
random 85 with a Wilson 90 % interval, and reviewer agreement (percent and Cohen's kappa).
Pass: >= 95 % accuracy on every field. A failing field means a rule fix and a fresh sample.

usage: python scripts/audit_sample.py      -> reports/audit_sample.csv
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from p6a import load  # noqa: E402

SEED, N_RANDOM, N_EDGE, CONTEXT = 0, 85, 5, 3
c = pd.read_parquet(load.PROCESSED / "corners_all.parquet")
rng = np.random.default_rng(SEED)

random_part = c.iloc[np.sort(rng.choice(len(c), size=N_RANDOM, replace=False))].assign(stratum="random")
taken = set(random_part.corner_id)
edge_parts = []
for name, mask in (("edge: driven", c.technique == "Driven"), ("edge: unknown technique", c.technique == "Unknown"),
                   ("edge: direct shot", c.delivery_kind == "direct_shot")):
    pool = c[mask & ~c.corner_id.isin(taken)]
    pick = pool.iloc[np.sort(rng.choice(len(pool), size=min(N_EDGE, len(pool)), replace=False))].assign(stratum=name)
    taken |= set(pick.corner_id)
    edge_parts.append(pick)
sample = pd.concat([random_part] + edge_parts, ignore_index=True)

matches = pd.concat([pd.read_parquet(p) for p in load.INTERIM.glob("matches_*.parquet")]).drop_duplicates("match_id").set_index("match_id")


def fmt_event(e, t0, team):
    side = "ATT" if e["team"] == team else "def"
    sub = [str(e.get(k)) for k in ("pass_type", "shot_type", "pass_height", "pass_technique", "duel_type")
           if isinstance(e.get(k), str)]
    out = [str(e.get(k)) for k in ("pass_outcome", "shot_outcome", "ball_receipt_outcome") if isinstance(e.get(k), str)]
    loc = e.get("location")
    where = f"@({loc[0]:.0f},{loc[1]:.0f})" if isinstance(loc, (list, np.ndarray)) and len(loc) >= 2 else ""
    end = e.get("pass_end_location")
    to = f"->({end[0]:.0f},{end[1]:.0f})" if isinstance(end, (list, np.ndarray)) and len(end) >= 2 else ""
    return (f"+{e['t'] - t0:.1f}s {side} {e['type']}" + (f" [{', '.join(sub)}]" if sub else "")
            + (f" {e.get('player')}" if isinstance(e.get("player"), str) else "") + f" {where}{to}"
            + (f" ({', '.join(out)})" if out else ""))


seqs = []
for _, r in sample.iterrows():
    ev = load.events(int(r.match_id)).sort_values("index").reset_index(drop=True)
    ev["t"] = ev.timestamp.map(lambda s: int(s[:2]) * 3600 + int(s[3:5]) * 60 + float(s[6:]))
    i = int(ev.index[ev.id == r.corner_id][0])
    t0 = ev.at[i, "t"]
    # through the chain (10 s, same period) and a few events of context after it
    stop = i + 1
    while stop < len(ev) and ev.at[stop, "period"] == ev.at[i, "period"] and ev.at[stop, "t"] - t0 <= 10.0:
        stop += 1
    window = ev.iloc[i:min(stop + CONTEXT, len(ev))]
    seqs.append(" | ".join(fmt_event(e, t0, r.team) for _, e in window.iterrows()))

m = matches.loc[sample.match_id]
sheet = pd.DataFrame({
    "audit_id": range(1, len(sample) + 1),
    "stratum": sample.stratum,
    "corner_id": sample.corner_id,
    "match_id": sample.match_id,
    "competition": sample.competition + " " + sample.season,
    "match": (m.home_team.values + " v " + m.away_team.values),
    "period": sample.period,
    "clock": sample.minute.astype(str).str.zfill(2) + ":" + sample.second.astype(str).str.zfill(2),
    "team": sample.team,
    "taker": sample.taker,
    "label_class": sample.delivery_kind.astype(str) + " / " + sample.technique.astype(str),
    "label_zone": sample.end_zone.astype(str),
    "label_first_contact": sample.fc_team.astype(str) + np.where(sample.fc_type.notna(), " (" + sample.fc_type.astype(str) + ")", ""),
    "label_chain_end": sample.chain_end.astype(str) + np.where((sample.chain_end.astype(str) == "stoppage") & sample.restart_type.notna(),
                                                              " (then " + sample.restart_type.astype(str) + ")", ""),
    "label_outcome": np.where(sample.goal, "goal", np.where(sample.shot_in_window, "shot", "no shot")),
    "event_sequence": seqs,
})
for who in ("r1", "r2"):
    for f in ("class", "zone", "first_contact", "chain_end", "outcome"):
        sheet[f"{who}_{f}_ok"] = ""
sheet["notes"] = ""
out = load.REPORTS / "audit_sample.csv"
sheet.to_csv(out, index=False)
print(f"{len(sheet)} corners -> {out}")
print(sheet.stratum.value_counts().to_string())
