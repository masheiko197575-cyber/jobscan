"""Probe 27.12.2026 (3): einzelne Stellenseiten der neuen Firmen — liest page_details den ganzen Text? Rohseiten zum Nachsehen."""
import gzip
import json
import os
import time

import requests

import scan

os.makedirs("data/probe/html", exist_ok=True)
URLS = {
    "lumix-solar": ["https://www.lumix.solar/jobs/solar-operations-specialist-m-w-d", "https://www.lumix.solar/jobs/founders-associate-m-w-d"],
    "epax-solar": ["https://www.epax-solar.de/de/info/steuerfach.html", "https://www.epax-solar.de/de/info/werkstudent-vertrieb.html"],
    "kintlein-und-ose": ["https://kintlein-ose.de/jobs/bauleiterin-photovoltaik-freiland-gewerbedaecher/"],
    "pvstrom-solar-investments": ["https://www.pvstrom.de/karriere/details/planungsingenieur-in-m-w-d"],
    "faber-solartechnik": ["https://faber-solartechnik.de/job/job-lagerist-buende/"],
    "jandp-batterie-projekte": ["https://jobs.polymer.co/return/38110", "https://jobs.polymer.co/return/41823"],
    "sonachhaltig": ["https://www.sonachhaltig.de/koordinator_dc?hsLang=de"],
    "qalitec-solutions": ["https://qali-tec.com/wp-content/uploads/2026/02/Persoenliche-Assistenz-der-Geschaeftsleitung.pdf"],
}
out = {}
for cid, urls in URLS.items():
    for u in urls:
        r = requests.get(u, headers=scan.PAGE_UA, timeout=40)
        fn = f"{cid}-{len(out.get(cid, []))}.gz"
        with gzip.open(f"data/probe/html/{fn}", "wb") as f:
            f.write(r.content[:4_000_000])
        det = scan.page_details(u, {}) or {}
        rec = {"url": u, "status": r.status_code, "type": r.headers.get("Content-Type"), "size": len(r.content), "file": fn, "det": det, "robots": scan.robots_ok(u)}
        out.setdefault(cid, []).append(rec)
        print("==", cid, u, r.status_code, len(r.content), json.dumps({k: (v if k != "description" else len(v)) for k, v in det.items()}, ensure_ascii=False))
        time.sleep(1)
json.dump(out, open("data/probe/stellenseiten.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
