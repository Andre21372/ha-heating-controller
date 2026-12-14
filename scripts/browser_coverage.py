"""Summarize V8 executed source ranges; raw per-test data remains available."""
from pathlib import Path
import json
import os
from collections import defaultdict
files=defaultdict(list)
for report in Path("test-results").rglob("v8.json"):
    for item in json.loads(report.read_text()):
        files[item["url"].split("/")[-1]].append(item)
if not files:
    raise SystemExit("No browser coverage collected")
lines=["## Chromium source-range coverage", "", "| Module | Executed source range |", "|---|---:|"]
for name,items in sorted(files.items()):
    source=items[0].get("source","")
    size=len(source.encode("utf-16-le"))//2
    # Merge deepest-range execution per run, then union across runs.
    covered=set()
    for item in items:
        ranges=[r for f in item["functions"] for r in f["ranges"]]
        executed=set()
        for r in sorted(ranges,key=lambda r: r["endOffset"]-r["startOffset"],reverse=True):
            points=range(r["startOffset"],r["endOffset"])
            if r["count"]: executed.update(points)
            else: executed.difference_update(points)
        covered.update(executed)
    pct=100*len(covered)/max(size,1)
    lines.append(f"| {name} | {pct:.2f}% |")
lines.extend(["","V8 UTF-16 source-range metric, including whitespace; not statement or branch coverage. Raw per-test reports retained."])
report="\n".join(lines)+"\n"
print(report)
with open(os.environ["GITHUB_STEP_SUMMARY"],"a") as out: out.write(report)
