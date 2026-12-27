"""Probe 27.12.2026 (6): liefern Seiten manchen GitHub-Servern (IP) eine andere Fassung? Jeder Lauf auf fünf Servern; leere Seiten werden gezeigt."""
import json
import re
import time

import requests

import scan

NEW = [e for e in scan.CFG["page"]][30:] + [e for e in scan.CFG["page"] if e["id"] in ("r-power-deutschland", "mein-solar", "bessr")]
try:
    print("IP", requests.get("https://api.ipify.org", timeout=20).text)
except Exception as ex:  # noqa: BLE001
    print("IP ?", ex)
raw = {}
g0 = scan.http_get


def get(url, **k):
    x = g0(url, **k)
    raw[url] = x
    return x


scan.http_get = get
for e in NEW:
    js = scan.scan_page(dict(e, text=False), {})
    n = None if js is None else len(js)
    print("ERG", json.dumps({"id": e["id"], "n": n, "size": len(raw.get(e["url"]) or b"")}))
    if not n:
        t = (raw.get(e["url"]) or b"").decode("utf-8", "replace")
        print("LEER", e["id"], json.dumps({"title": re.findall(r"<title[^>]*>(.*?)</title>", t, re.S | re.I)[:2], "text": scan.strip_html(scan.PAGE_JUNK.sub(" ", t))[:900], "roh": t[:1200]}, ensure_ascii=False))
        time.sleep(20)
        js = scan.scan_page(dict(e, text=False), {})
        print("NOCHMAL", e["id"], None if js is None else len(js), len(raw.get(e["url"]) or b""))
print("FEHLER", json.dumps(scan.ERRORS, ensure_ascii=False))
