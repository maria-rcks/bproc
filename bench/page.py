#!/usr/bin/env python3
"""Puts the results of run.py into docs/numbers.md, the picture and the README.   usage: page.py, in the repository

docs/numbers.jsonl holds two whole measurements, one after the other. A test counts as won or lost only when
both agree and the gap is wider than what the same test moved between them. Everything else is a tie.
"""
import json, re, sys
from statistics import median
sys.path.insert(0, "bench")
import races
NAMES = ["bproc", "original", "busybox", "toybox", "uutils", "procs", "somo", "fuser", "ss", "lsfd"]
runs = {}
for l in open("docs/numbers.jsonl"):
    d = json.loads(l); runs.setdefault(d["place"], {}).setdefault(d["row"], {}).setdefault(d["who"], []).append(d)
page = open("docs/numbers.md").read()
mean = lambda ds: sum(d["us"] for d in ds) / len(ds)
count = {"won": 0, "tied": 0, "lost": 0}; behind = []; moved = {}
eligible = {}
for place, table in runs.items():
    who = [n for n in NAMES if any(n in w for w in table.values())]
    out = ["| | " + " | ".join(who) + " |", "|---|" + "---|" * len(who)]
    for row, w in table.items():
        # Only the small crowd has no worker 99. A shared error is never a match.
        expected = 1 if (place, row) == ("small", "pgrep -f") else 0
        exits = [d.get("exit") for d in w.get("bproc", [])]
        if len(exits) != 2:
            sys.exit(f"{place}: {row}: expected two bproc runs, got {len(exits)}")
        good = {n: ds for n, ds in w.items() if len(ds) == 2 and
                all(type(d.get("exit")) is int and d["exit"] == expected for d in ds)}
        if "bproc" not in good:
            sys.exit(f"{place}: {row}: expected bproc exit {expected} twice, got {exits}")
        if len(good) == 1:
            sys.exit(f"{place}: {row}: no rival matched both bproc exits")
        eligible[place, row] = good
        best = min((n for n in good if n != "bproc"), key=lambda n: mean(good[n]))
        moves = [abs(ds[0]["us"] - ds[-1]["us"]) / mean(ds) for n, ds in good.items() if n in ("bproc", best)]
        moved.setdefault(place, []).append(max(moves))
        gaps = [b["us"] / o["us"] - 1 for b, o in zip(good["bproc"], good[best], strict=True)]
        wide = min(map(abs, gaps)) > max(moves + [.03])
        verdict = "won" if wide and max(gaps) < 0 else "lost" if wide and min(gaps) > 0 else "tied"
        count[verdict] += 1
        if verdict == "lost": behind.append(f"{place}: {row} against {best}, {mean(good['bproc']) / mean(good[best]):.2f}")
        def cell(n):
            if n not in w: return ""
            if len(w[n]) != 2: return f"expected 2 runs, got {len(w[n])}"
            if n not in good: return "refuses"
            v = "%.2f" % (mean(good[n]) / 1000)
            return f"**{v}**" if (n == "bproc" and verdict != "lost") or (n == best and verdict != "won") else v
        out.append(f"| `{row}` | " + " | ".join(map(cell, who)) + " |")
    page, n = re.subn(rf"(<!-- {place} -->\n).*?(\n<!-- end -->)", lambda m: m[1] + "\n".join(out) + m[2], page, flags=re.S)
    if n != 1: sys.exit(f"docs/numbers.md has no place for {place}")
open("docs/numbers.md", "w").write(page)
PICTURE = [("List 10,000 processes", "crowd", "ps aux", "ps"), ("Who listens on port 3000?", "small", "lsof one port", "lsof"), ("Search 10,000 command lines", "crowd", "pgrep -f", "pgrep"),
           ("Look up one of 10,000 processes", "crowd", "ps -p", "ps"), ("List 200 connections", "small", "ss -tan", "ss"), ("List 10,000 on one core", "one", "ps aux", "ps")]
tests = []
for title, place, row, name in PICTURE:
    w = eligible[place, row]
    tests.append((title, "ms", {name if n == "original" else n: mean(ds) / 1000 for n, ds in w.items()}))
for mode, svg in races.races("bproc", tests).items(): open(f"docs/numbers-{mode}.svg", "w").write(svg)
readme = open("README.md").read()
readme, n = re.subn(r'(<img src="docs/numbers-light.svg" alt=")[^"]*', lambda m: m[1] + races.words(tests), readme)
readme, k = re.subn(r"Fastest in \d+ of \d+ tests, tied in \d+, behind in \d+\.", f"Fastest in {count['won']} of {sum(count.values())} tests, tied in {count['tied']}, behind in {count['lost']}.", readme)
if n != 1 or k != 1: sys.exit("the README has no place for the picture or the count")
open("README.md", "w").write(readme)
print(count, *behind, sep="\n"); print({p: f"median {median(m):.0%}, worst {max(m):.0%}" for p, m in moved.items()})
