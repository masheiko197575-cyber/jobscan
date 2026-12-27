"""Probe 27.12.2026 (2): 20 Firmen mit leerer JOIN-Liste über ihre eigene Karriereseite — neue Einträge in config.json und
page_items in scan.py. 1) Alt gegen neu auf den bisherigen Karriereseiten (nur mein-solar darf sich ändern: Adresse),
2) genau der Ablauf des täglichen Laufs (_scan_feeds) für die 20 Firmen, 3) Adressen ?stelle=… laden, 4) Personio-Feed."""
import copy
import json
import os
import time

import requests

import scan
import scan_old

os.makedirs("data/probe", exist_ok=True)
IDS = ["climova", "kleines-kraftwerk", "jandp-batterie-projekte", "dj-solar-energie", "elements-green-deutschland", "epax-solar",
       "faber-solartechnik", "frankfurt-energy-holding", "galicium-solar", "grenic", "ibm-solar", "kawepeak", "kintlein-und-ose",
       "lumix-solar", "pvstrom-solar-investments", "qalitec-solutions", "sbv-solar-energy", "sonachhaltig", "timeless-planet", "voltvera"]
out = {}

# 1) bisherige Karriereseiten: gleiche Seite, alter und neuer Leser
pages, det = {}, scan.cache_wrap(scan.load_json("details.json", {}))
real_get = scan.page_get


def shared(url, quiet=False, as_json=False):
    k = (url, as_json)
    if k not in pages:
        pages[k] = real_get(url, quiet=quiet, as_json=as_json)
    return pages[k]


scan.page_get = scan_old.page_get = shared
diff = {}
for e in [x for x in scan.CFG["page"] if x["id"] not in IDS]:
    a, b = scan_old.scan_page(e, copy.deepcopy(det)), scan.scan_page(e, copy.deepcopy(det))
    same = json.dumps(a, ensure_ascii=False, sort_keys=True) == json.dumps(b, ensure_ascii=False, sort_keys=True)
    diff[e["id"]] = {"alt": None if a is None else len(a), "neu": None if b is None else len(b), "gleich": same}
    if not same:
        diff[e["id"]]["unterschiede"] = [{"alt": x, "neu": y} for x, y in zip(a or [], b or []) if x != y][:6]
    print("alt/neu", e["id"], json.dumps(diff[e["id"]], ensure_ascii=False)[:700])
out["alt_neu"] = diff
scan.page_get = real_get

# 2) der Ablauf des täglichen Laufs, nur für die 20 Firmen
cfg = scan.CFG
full = {k: cfg[k] for k in cfg if isinstance(cfg[k], list) and cfg[k] and isinstance(cfg[k][0], dict)}
for k, v in full.items():
    cfg[k] = [x for x in v if x.get("id") in IDS]
scan.ERRORS.clear()
cache = {}
res = scan._scan_feeds(cache)
out["feeds"] = {}
for cid in IDS:
    v = res.get(cid) or {}
    jobs = []
    for j in v.get("jobs", []):
        jobs.append(dict(j, description=scan.full_text(j.get("description") or ""), unsure=j["id"] in scan.UNSURE))
    out["feeds"][cid] = {"name": v.get("name"), "method": v.get("method"), "error": v.get("error"), "jobs": jobs}
    print("==", cid, v.get("method"), v.get("error") or "", len(jobs))
    for j in jobs:
        print("    ", j["title_tier"].ljust(6), "|", j["title"], "|", j.get("location"), "|", j["url"], "|", len(j["description"]), "unsicher" if j["unsure"] else "")
out["stats"] = {k: scan.STATS.get(k) for k in ("feeds", "page_counts", "feeds_gone")}
out["errors"] = list(scan.ERRORS)
print("FEHLER", json.dumps(scan.ERRORS, ensure_ascii=False))
print("STATS", json.dumps(out["stats"], ensure_ascii=False))

# 3) Adressen mit ?stelle=…: lädt dieselbe Seite, erlaubt robots.txt sie, und steht die Stelle darauf?
out["stelle"] = []
seen = set()
for cid, v in out["feeds"].items():
    for j in v["jobs"]:
        if "stelle=" not in j["url"] or cid in seen:
            continue
        seen.add(cid)
        r = requests.get(j["url"], headers=scan.PAGE_UA, timeout=40)
        rec = {"id": cid, "url": j["url"], "status": r.status_code, "final": r.url, "robots": scan.robots_ok(j["url"]),
               "titel_da": j["title"][:18] in scan.html.unescape(r.content.decode("utf-8", "replace"))}
        out["stelle"].append(rec)
        print("stelle", json.dumps(rec, ensure_ascii=False))
        time.sleep(1)

# 4) hat soNachhaltig einen Personio-Feed?
out["personio"] = []
for u in ("https://sonachhaltig.jobs.personio.de/xml", "https://sonachhaltig.jobs.personio.com/xml", "https://sonachhaltig.jobs.personio.com/search.json"):
    r = requests.get(u, headers=scan.UA, timeout=40)
    out["personio"].append({"url": u, "status": r.status_code, "size": len(r.content), "head": r.text[:300], "titel": scan.re.findall(r"<position>.*?<name>(.*?)</name>", r.text, scan.re.S)})
    print("personio", json.dumps(out["personio"][-1], ensure_ascii=False)[:900])
    time.sleep(1)
json.dump(out, open("data/probe/ergebnis.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
