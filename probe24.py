"""Probe 27.12.2026 (4): Endstand. 1) alt gegen neu auf den bisherigen Karriereseiten mit frisch gelesenen Stellenseiten (höchstens
6 je Firma), auf Sitemap-Seiten und XING; 2) der Ablauf des täglichen Laufs (_scan_feeds) für die 20 Firmen; 3) page_details je Firma."""
import json
import os
import re
import time

import scan
import scan_old

os.makedirs("data/probe", exist_ok=True)
IDS = [e["id"] for e in json.load(open("config.json", encoding="utf-8"))["page"]][30:] + ["climova", "kleines-kraftwerk"]
out = {"ids": IDS}
J = lambda x: json.dumps(x, ensure_ascii=False, sort_keys=True)  # noqa: E731

pages, real_get = {}, scan.page_get


def shared(url, quiet=False, as_json=False):
    k = (url, as_json)
    if k not in pages:
        pages[k] = real_get(url, quiet=quiet, as_json=as_json)
    return pages[k]


scan.page_get = scan_old.page_get = shared
diff = {}
for e in [x for x in scan.CFG["page"] if x["id"] not in IDS]:
    e = dict(e, max_details=6)
    da, db = {}, {}
    a, b = scan_old.scan_page(e, da), scan.scan_page(e, db)
    d = [{"alt": x, "neu": y} for x, y in zip(a or [], b or []) if J(x) != J(y)]
    det = [k for k in set(da) | set(db) if J(da.get(k)) != J(db.get(k))]
    diff[e["id"]] = {"alt": None if a is None else len(a), "neu": None if b is None else len(b), "anders": len(d), "stellenseiten": len(da), "details_anders": det,
                     "beispiele": d[:3], "det": [{"alt": da.get(k), "neu": db.get(k)} for k in det[:3]]}
    print("alt/neu", e["id"], {k: v for k, v in diff[e["id"]].items() if k not in ("beispiele", "det")})
out["alt_neu"] = diff
scan.page_get = real_get

cache = scan.load_json("details.json", {})
sm = {}
for k in cache:
    if k.startswith("sm:"):
        h = re.sub(r"^sm:https?://([^/]+).*$", r"\1", k)
        if len(sm.setdefault(h, [])) < 2:
            sm[h].append(k[3:])
res = []
for h, us in sm.items():
    for u in us:
        t = scan.http_get(u, headers=scan.LI_HEADERS, as_json=False)
        t = t.decode("utf-8", "replace") if isinstance(t, bytes) else (t or "")
        x, y = scan_old.xing_details(t), scan.xing_details(t)
        res.append({"url": u, "gleich": J(x) == J(y), "da": bool(x), "alt": None if J(x) == J(y) else x, "neu": None if J(x) == J(y) else y})
        time.sleep(0.7)
cards = scan.xing_cards(scan.xing_get("https://www.xing.com/jobs/search?keywords=Photovoltaik&location=Stuttgart") or "")
for c in cards[:4]:
    t = scan.xing_get("https://www.xing.com" + c["path"])
    x, y = scan_old.xing_details(t), scan.xing_details(t)
    res.append({"url": c["path"], "gleich": J(x) == J(y), "da": bool(x), "alt": None if J(x) == J(y) else x, "neu": None if J(x) == J(y) else y})
    time.sleep(1.5)
out["jsonld"] = res
for r in res:
    print("jsonld", J({k: r[k] for k in ("url", "gleich", "da")}))

cfg = scan.CFG
full = {k: cfg[k] for k in cfg if isinstance(cfg[k], list) and cfg[k] and isinstance(cfg[k][0], dict)}
for k, v in full.items():
    cfg[k] = [x for x in v if x.get("id") in IDS]
scan.ERRORS.clear()
dc = {}
feeds = scan._scan_feeds(dc)
out["feeds"] = {}
for cid in dict.fromkeys(IDS):
    v = feeds.get(cid) or {}
    jobs = [dict(j, description=scan.full_text(j.get("description") or ""), unsure=j["id"] in scan.UNSURE) for j in v.get("jobs", [])]
    out["feeds"][cid] = {"name": v.get("name"), "method": v.get("method"), "error": v.get("error"), "jobs": jobs}
    print("==", cid, v.get("method"), v.get("error") or "", len(jobs))
out["errors"] = list(scan.ERRORS)
print("FEHLER", J(scan.ERRORS))

# 3) eine Stellenseite je Firma, auch wenn der Titel heute ausgeschlossen ist: kommt der ganze Text an?
out["seiten"] = []
for cid, v in out["feeds"].items():
    for j in v["jobs"]:
        u = j["url"]
        if "stelle=" in u or "personio" in u or u.endswith(".pdf"):
            continue
        d = scan.page_details(u, {}) or {}
        out["seiten"].append({"id": cid, "url": u, "det": d})
        print("seite", cid, u, J({k: (len(x) if k == "description" else x) for k, x in d.items()}))
        break
json.dump(out, open("data/probe/endstand.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
