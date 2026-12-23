#!/usr/bin/env python3
"""Puts the results of run.py into the tables of docs/numbers.md.   usage: page.py, in the repository"""
import json, re
NAMES = ["bproc", "original", "busybox", "toybox", "uutils", "procs", "somo", "fuser", "ss", "lsfd"]
rows = {}
for l in open("docs/numbers.jsonl"):
    d = json.loads(l); rows.setdefault(d["place"], {}).setdefault(d["row"], {})[d["who"]] = d
page = open("docs/numbers.md").read()
for place, table in rows.items():
    who = [n for n in NAMES if any(n in w for w in table.values())]
    out = ["| | " + " | ".join(who) + " |", "|---|" + "---|" * len(who)]
    for row, w in table.items():
        good = {n: d["us"] for n, d in w.items() if d["exit"] == w["bproc"]["exit"]}
        def cell(n):
            if n not in w: return ""
            if n not in good: return "refuses"
            v = "%.2f" % (good[n] / 1000); return f"**{v}**" if good[n] == min(good.values()) else v
        out.append(f"| `{row}` | " + " | ".join(map(cell, who)) + " |")
    page = re.sub(rf"(<!-- {place} -->\n).*?(\n<!-- end -->)", lambda m: m[1] + "\n".join(out) + m[2], page, flags=re.S)
open("docs/numbers.md", "w").write(page)
