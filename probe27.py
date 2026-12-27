"""Probe 27.12.2026 (7): alle 48 Karriereseiten und die 20 neuen Firmen über _scan_feeds auf drei Servern — Ergebnis, Fehler, Dauer."""
import json
import time

import requests

import scan

try:
    print("IP", requests.get("https://api.ipify.org", timeout=20).text)
except Exception as ex:  # noqa: BLE001
    print("IP ?", ex)
new = {e["id"] for e in scan.CFG["page"][30:]} | {"climova", "kleines-kraftwerk"}
for k, v in list(scan.CFG.items()):
    if isinstance(v, list) and v and isinstance(v[0], dict) and k != "page":
        scan.CFG[k] = [x for x in v if x.get("id") in new] if k in ("join", "personio") else []
cache = scan.cache_wrap(scan.load_json("details.json", {}))
t = time.time()
res = scan._scan_feeds(cache)
print("DAUER", round(time.time() - t), "s")
print("ERG", json.dumps({c: [v["method"], len(v["jobs"]), v.get("error") or ""] for c, v in res.items()}, ensure_ascii=False))
print("SEITEN", json.dumps(scan.STATS.get("page_counts"), ensure_ascii=False))
print("FEHLER", json.dumps(scan.ERRORS, ensure_ascii=False))
print("GESPERRT", json.dumps(scan.STATS["feeds"]["failed"]))
