"""Prefetch events + 360 frames for many matches into data/interim in parallel.

usage: python scripts/prefetch.py --comps 9:281,11:90 [--workers 8]
       python scripts/prefetch.py --all-360
       python scripts/prefetch.py --all
After this, scripts/build.py runs from cache and is fast.
"""
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from p6a import load  # noqa: E402

args = sys.argv[1:]
workers = int(args[args.index("--workers") + 1]) if "--workers" in args else 8
comps = load.competitions()
if "--all-360" in args:
    pairs = [tuple(x) for x in comps.loc[comps.has_360, ["competition_id", "season_id"]].to_numpy()]
elif "--all" in args:
    pairs = [tuple(x) for x in comps[["competition_id", "season_id"]].to_numpy()]
else:
    pairs = [tuple(int(v) for v in p.split(":")) for p in args[args.index("--comps") + 1].split(",")]

match_ids = []
for cid, sid in pairs:
    m = load.matches(int(cid), int(sid))
    match_ids += m.match_id.astype(int).tolist()
todo = [m for m in match_ids if not (load.INTERIM / "events" / f"{m}.parquet").exists()
        or not (load.INTERIM / "frames" / f"{m}.parquet").exists()]
print(f"{len(match_ids)} matches in {len(pairs)} competition-seasons; {len(todo)} to fetch; workers={workers}", flush=True)


def fetch(mid):
    load.events(mid); load.frames(mid)
    return mid


t0 = time.time(); done = 0; failed = []
with ThreadPoolExecutor(max_workers=workers) as ex:
    futs = {ex.submit(fetch, m): m for m in todo}
    for f in as_completed(futs):
        done += 1
        try:
            f.result()
        except Exception as e:  # keep going; report at the end
            failed.append((futs[f], repr(e)[:80]))
        if done % 50 == 0 or done == len(todo):
            el = time.time() - t0
            print(f"  {done}/{len(todo)}  {el/60:.1f} min  ({el/done:.2f} s/match)", flush=True)
print("failed:", failed[:10], f"({len(failed)} total)")
