"""Probe 27.12.2026 (5): Timeless Planet und R.Power zeigten im ganzen Lauf um 15:20 UTC keine Stelle, kurz vorher schon — mehrmals laden."""
import gzip
import json
import os
import time

import requests

import scan

os.makedirs("data/probe/html", exist_ok=True)
E = {e["id"]: e for e in scan.CFG["page"]}
out = []
for n in range(5):
    for cid in ("timeless-planet", "r-power-deutschland"):
        e = E[cid]
        r = requests.get(e["url"], headers=scan.PAGE_UA, timeout=40)
        fn = f"{cid}-{n}.gz"
        with gzip.open(f"data/probe/html/{fn}", "wb") as f:
            f.write(r.content)
        js = scan.scan_page(dict(e, text=False), {}) or []
        rec = {"id": cid, "n": n, "status": r.status_code, "final": r.url, "size": len(r.content), "stellen": [j["title"] for j in js], "file": fn,
               "hdr": {k: v for k, v in r.headers.items() if k.lower() in ("x-cache", "cf-cache-status", "age", "server", "x-litespeed-cache", "date", "last-modified", "cache-control", "vary", "x-powered-by", "content-type")}}
        out.append(rec)
        print(json.dumps(rec, ensure_ascii=False))
    time.sleep(25)
json.dump(out, open("data/probe/zwei.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
