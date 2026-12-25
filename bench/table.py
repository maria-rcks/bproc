#!/usr/bin/env python3
"""Summarize every run, including failed commands.   usage: table.py < RESULTS"""
import json, sys

rows = {}
for line in sys.stdin:
    if not line.startswith("{"): continue
    d = json.loads(line)
    rows.setdefault((d["place"], d["row"]), {}).setdefault(d["who"], []).append(d)

for (place, row), who in rows.items():
    print(f"{place:6}{row:17}", end="")
    for name, runs in who.items():
        times = [d["us"] for d in runs]
        span = f"{min(times)/1000:.3f}"
        if len(times) > 1: span += f"–{max(times)/1000:.3f}"
        peak = max(d["kib"] for d in runs)
        errors = sorted({d["exit"] for d in runs if d["exit"]})
        print(f"  {name} {span} ms {peak} KiB" + (f" exits {errors}" if errors else ""), end="")
    print()
