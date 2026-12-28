#!/usr/bin/env python3
"""Puts the results of run.py into docs/numbers.md, the picture and the README.   usage: page.py [RESULTS.jsonl], in the repository

docs/numbers.jsonl holds two whole measurements, one after the other. A test counts as won or lost only when
both agree and the gap is wider than what the same test moved between them. Everything else is a tie.
"""
import json, re, sys
from itertools import groupby
sys.path.insert(0, "bench")
import races
NAMES = ["bproc", "original", "busybox", "toybox", "uutils", "procs", "somo", "fuser", "ss", "lsfd"]
# all.sh emits one contiguous block per place per pass. Count within
# each block so two samples from one pass cannot stand in for a pair.
places = ("small", "net", "crowd", "one")
runs = {place: {} for place in places}
with open(sys.argv[1] if len(sys.argv) > 1 else "docs/numbers.jsonl") as source:
    blocks = groupby(map(json.loads, source), key=lambda d: d["place"])
    for i, expected in enumerate(places * 2):
        place, block = next(blocks, (None, None))
        if place != expected:
            sys.exit(f"expected {expected} in pass {i // len(places) + 1}, got {place}")
        for d in block:
            row, who = d["row"], d["who"]
            if who not in NAMES or type(d["us"]) is not int or d["us"] <= 0 or type(d["exit"]) is not int:
                sys.exit(f"{place}: {row}: invalid result for {who}")
            pair = runs[place].setdefault(row, {}).setdefault(who, [])
            if len(pair) != i // len(places):
                sys.exit(f"{place}: {row}: duplicate or unpaired result for {who}")
            pair.append(d)
    if next(blocks, None) is not None:
        sys.exit("unexpected results after two passes")
page = open("docs/numbers.md").read()
mean = lambda ds: sum(d["us"] for d in ds) / len(ds)
count = {"won": 0, "tied": 0, "lost": 0}; behind = []; moved = {}
comparable = {}
for place, table in runs.items():
    who = [n for n in NAMES if any(n in w for w in table.values())]
    out = ["| | " + " | ".join(who) + " |", "|---|" + "---|" * len(who)]
    for row, w in table.items():
        expected = 1 if place == "small" and row == "pgrep -f" else 0
        good = {}
        for name, pair in w.items():
            if len(pair) != 2 or pair[0]["exit"] != pair[1]["exit"]:
                sys.exit(f"{place}: {row}: missing or inconsistent results for {name}")
            if pair[0]["exit"] == expected:
                good[name] = pair
        if "bproc" not in good:
            sys.exit(f"{place}: {row}: missing or unexpected bproc result")
        if len(good) < 2:
            sys.exit(f"{place}: {row}: no comparable rival")
        comparable[place, row] = good
        best = min((n for n in good if n != "bproc"), key=lambda n: mean(good[n]))
        moves = [abs(ds[0]["us"] - ds[-1]["us"]) / mean(ds) for n, ds in good.items() if n in ("bproc", best)]
        moved.setdefault(place, []).append(max(moves))
        gaps = [b["us"] / o["us"] - 1 for b, o in zip(good["bproc"], good[best])]
        wide = min(map(abs, gaps)) > max(moves + [.03])
        verdict = "won" if wide and max(gaps) < 0 else "lost" if wide and min(gaps) > 0 else "tied"
        count[verdict] += 1
        if verdict == "lost": behind.append(f"{place}: {row} against {best}, {mean(good['bproc']) / mean(good[best]):.2f}")
        def cell(n):
            if n not in w: return ""
            if n not in good: return "refuses"
            v = "%.2f" % (mean(good[n]) / 1000)
            return f"**{v}**" if (n == "bproc" and verdict != "lost") or (n == best and verdict != "won") else v
        out.append(f"| `{row}` | " + " | ".join(map(cell, who)) + " |")
    page, n = re.subn(rf"(<!-- {place} -->\n).*?(\n<!-- end -->)", lambda m: m[1] + "\n".join(out) + m[2], page, flags=re.S)
    if n != 1: sys.exit(f"docs/numbers.md has no place for {place}")
PICTURE = [("List 10,000 processes", "crowd", "ps aux", "ps"), ("Who listens on port 3000?", "small", "lsof one port", "lsof"), ("Search 10,000 command lines", "crowd", "pgrep -f", "pgrep"),
           ("Look up one of 10,000 processes", "crowd", "ps -p", "ps"), ("List about 200 TCP sockets", "small", "ss -tan", "ss"), ("List 10,000 on one core", "one", "ps aux", "ps")]
tests = []
for title, place, row, name in PICTURE:
    w = comparable[place, row]
    tests.append((title, "ms", {name if n == "original" else n: mean(ds) / 1000 for n, ds in w.items()}))
pictures = races.races("bproc", tests)
readme = open("README.md").read()
readme, n = re.subn(r'(<img src="docs/numbers-light.svg" alt=")[^"]*', lambda m: m[1] + races.words(tests), readme)
readme, k = re.subn(r"Fastest in \d+ of \d+ tests, tied in \d+, behind in \d+\.", f"Fastest in {count['won']} of {sum(count.values())} tests, tied in {count['tied']}, behind in {count['lost']}.", readme)
if n != 1 or k != 1: sys.exit("the README has no place for the picture or the count")
open("docs/numbers.md", "w").write(page)
for mode, svg in pictures.items(): open(f"docs/numbers-{mode}.svg", "w").write(svg)
open("README.md", "w").write(readme)
print(count, *behind, sep="\n"); print({p: f"median {sorted(m)[len(m) // 2]:.0%}, worst {max(m):.0%}" for p, m in moved.items()})
