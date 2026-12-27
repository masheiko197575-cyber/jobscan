"""Probe 27.12.2026 (1): eigene Karriereseiten von 20 beobachteten Firmen, deren JOIN-Liste leer ist — Rohseiten holen."""
import gzip
import json
import os
import re
import time

import requests

import scan

os.makedirs("data/probe/html", exist_ok=True)
SITES = {
    "climova": ["https://amperio.jobs.personio.de/xml", "https://amperio.jobs.personio.de/"],
    "kleines-kraftwerk": ["https://kleineskraftwerk.jobs.personio.de/xml", "https://kleineskraftwerk.jobs.personio.de/"],
    "jandp-batterie-projekte": ["https://return.energy/careers", "https://jobs.polymer.co/return",
                                "https://api.polymer.co/v1/hire/organizations/return/jobs"],
    "dj-solar-energie": ["https://dj-solarenergie.de/karriere"],
    "elements-green-deutschland": ["https://elements-re.de/karriere/"],
    "epax-solar": ["https://www.epax-solar.de/de/info/karriere.html"],
    "faber-solartechnik": ["https://faber-solartechnik.de/jobs/"],
    "frankfurt-energy-holding": ["https://www.frankfurt-energy.de/karriere"],
    "galicium-solar": ["https://galicium.de/stellenangebote-bei-galicium-solar/"],
    "grenic": ["https://grenic.de/karriere/"],
    "ibm-solar": ["https://ibm-solar.com/unser-unternehmen/"],
    "kawepeak": ["https://kawepeak.de/karriere/"],
    "kintlein-und-ose": ["https://kintlein-ose.de/unternehmen/karriere/"],
    "lumix-solar": ["https://www.lumix.solar/karriere"],
    "pvstrom-solar-investments": ["https://www.pvstrom.de/karriere"],
    "qalitec-solutions": ["https://qali-tec.com/geschaeftskunden/stellenangebote/"],
    "sbv-solar-energy": ["https://sbv-solarenergy.de/job-angebote/"],
    "sonachhaltig": ["https://www.sonachhaltig.de/karriere"],
    "timeless-planet": ["https://timeless-planet.com/job/"],
    "voltvera": ["https://voltvera.de/karriere/"],
}
out = {}
for cid, urls in SITES.items():
    for u in urls:
        rec = {"url": u, "robots": scan.robots_ok(u)}
        if rec["robots"]:
            try:
                r = requests.get(u, headers=scan.PAGE_UA, timeout=40)
                fn = f"{cid}-{len(out.get(cid, []))}.gz"
                with gzip.open(f"data/probe/html/{fn}", "wt", encoding="utf-8") as f:
                    f.write(r.text)
                rec.update(status=r.status_code, final=r.url, size=len(r.text), type=r.headers.get("Content-Type"), file=fn,
                           links=len(scan.page_links(r.url, r.text)))
            except Exception as ex:  # noqa: BLE001
                rec["error"] = f"{type(ex).__name__}: {str(ex)[:200]}"
        out.setdefault(cid, []).append(rec)
        print(cid, json.dumps(rec, ensure_ascii=False))
        time.sleep(1.0)
json.dump(out, open("data/probe/seiten.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
