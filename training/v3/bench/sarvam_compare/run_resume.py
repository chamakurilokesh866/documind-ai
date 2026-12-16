#!/usr/bin/env python3
"""Run bench/run_bench.py logic but skip ids already present in --done, then merge and report."""
import argparse, json, os, subprocess, sys
ap = argparse.ArgumentParser(); ap.add_argument("--done"); ap.add_argument("--out"); ap.add_argument("args", nargs=argparse.REMAINDER)
a = ap.parse_args()
here = os.path.dirname(os.path.abspath(__file__))
done = [json.loads(l) for l in open(a.done)] if a.done and os.path.exists(a.done) else []
dids = {d["id"] for d in done}
items = [json.loads(l) for l in open(os.path.join(here, "..", "bench.jsonl"))]
rest = [i for i in items if i["id"] not in dids]
sub = a.out.replace(".jsonl", ".remaining_items.jsonl")
open(sub, "w").write("".join(json.dumps(i, ensure_ascii=False) + "\n" for i in rest))
part = a.out.replace(".jsonl", ".remaining_results.jsonl")
print(f"done={len(done)} remaining={len(rest)}", flush=True)
subprocess.run([sys.executable, os.path.join(here, "..", "run_bench.py"), "--bench", sub, "--out", part] + [x for x in a.args if x != "--"], check=True, stderr=sys.stderr)
sys.path.insert(0, os.path.join(here, ".."))
import run_bench
new = [json.loads(l) for l in open(part)]
byid = {r["id"]: r for r in done + new}
rows = [byid[i["id"]] for i in items if i["id"] in byid]
open(a.out, "w").write("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
rep = run_bench.report(rows); open(a.out.replace(".jsonl", ".md"), "w").write(rep); print(rep)
