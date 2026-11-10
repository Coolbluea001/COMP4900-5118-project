"""Build data/processed/corners.parquet and corner_players.parquet.

usage:
  python scripts/build.py 55 282            # one competition-season
  python scripts/build.py --all-360         # every competition-season with 360
  python scripts/build.py --all             # entire open corpus (slow)
Add --workers N to any of these to extract matches in N parallel processes.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from p6a import corners, load  # noqa: E402

args = sys.argv[1:]
workers = 1
if "--workers" in args:
    k = args.index("--workers"); workers = int(args[k + 1]); del args[k:k + 2]
comps = load.competitions()
if args == ["--all-360"]:
    pairs = [tuple(x) for x in comps.loc[comps.has_360, ["competition_id", "season_id"]].to_numpy()]
    tag = "all360"
elif args == ["--all"]:
    pairs = [tuple(x) for x in comps[["competition_id", "season_id"]].to_numpy()]
    tag = "all"
elif args and args[0] == "--comps":
    # --comps 55:43,43:106 <tag>
    pairs = [tuple(int(v) for v in p.split(":")) for p in args[1].split(",")]
    tag = args[2]
else:
    pairs = [(int(args[0]), int(args[1]))]
    tag = f"{args[0]}_{args[1]}"

print(f"building {len(pairs)} competition-season(s)")
c, p = corners.build(pairs, workers=workers)
# integrity: one row per corner, and every corner with a 360 frame has its player rows
dup = c.corner_id[c.corner_id.duplicated()]
assert dup.empty, f"duplicate corner ids: {dup.head().tolist()}"
want = set(c.loc[c.has_360, "corner_id"])
got = set(p.corner_id) if len(p) else set()
assert want == got, f"360 join: {len(want - got)} corners without player rows, {len(got - want)} player rows without a corner"
c.to_parquet(load.PROCESSED / f"corners_{tag}.parquet", index=False)
p.to_parquet(load.PROCESSED / f"corner_players_{tag}.parquet", index=False)
print(f"corners: {len(c)} rows -> corners_{tag}.parquet")
print(f"players: {len(p)} rows -> corner_players_{tag}.parquet")
