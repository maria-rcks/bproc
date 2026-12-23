#!/usr/bin/env python3
"""Turns the lines of run.py into tables.   usage: table.py < RESULTS"""
import json, sys
rows = {}
for l in sys.stdin:
    if l[0] == "{": d = json.loads(l); rows.setdefault((d["place"], d["row"]), {})[d["who"]] = d
for (place, row), who in rows.items():
    best = min((d for k, d in who.items() if k != "bproc" and d["exit"] == who["bproc"]["exit"]), key=lambda d: d["us"], default=None)
    b = who["bproc"]
    print(f"{place:6}{row:17}", "  ".join(f"{k} {d['us']/1000:.2f} ms {d['kib']/1024:.1f} MB" + (f" !{d['exit']}" if d["exit"] else "") for k, d in who.items()), "|", "won" if b["us"] <= best["us"] else "LOST", f"x{best['us']/b['us']:.1f} to {best['who']}")
