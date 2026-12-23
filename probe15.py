"""Probe 24.12.2026 (3): Rippling (Arteus), Leapsome-Stellenseiten (Voltfang), R.Power-Stellenseite, rejobs.org (robots.txt, Listen, Stellenseite)."""
import gzip, json, os, re, time
import requests
import scan

os.makedirs("data/probe/html", exist_ok=True)


def grab(url, headers=None):
    try:
        ok = scan.robots_ok(url)
        r = requests.get(url, headers=headers or scan.PAGE_UA, timeout=40) if ok else None
        if r is None:
            print("robots verboten", url); return None
        fn = re.sub(r"[^a-z0-9]+", "-", url.lower()).strip("-")[:120]
        with gzip.open(f"data/probe/html/{fn}.gz", "wt", encoding="utf-8") as f:
            f.write(r.text)
        print(r.status_code, url, "→", r.url, len(r.text), r.headers.get("Content-Type"))
        time.sleep(1.0)
        return r.text if r.status_code == 200 else None
    except Exception as e:  # noqa: BLE001
        print("ERR", url, type(e).__name__, str(e)[:200])
        return None


t = grab("https://api.rippling.com/platform/api/ats/v1/board/arteus-energy/jobs")
try:
    d = json.loads(t or "[]")
    items = d if isinstance(d, list) else (d.get("items") or d.get("results") or [])
    print("Rippling", len(items), json.dumps(items[:2], ensure_ascii=False)[:900])
    if items:
        grab(f"https://api.rippling.com/platform/api/ats/v1/board/arteus-energy/jobs/{items[0].get('uuid')}")
except Exception as e:  # noqa: BLE001
    print("Rippling kein JSON", e, (t or "")[:300])
grab("https://ats.rippling.com/de-DE/arteus-energy/jobs")
grab("https://api.rippling.com/robots.txt")

for s in ("projektmanager-bess-c-i-m-w-d", "projektmanager-gro-batteriespeicher-m-w-d", "projekteinkaufer-m-w-d"):
    grab(f"https://jobs.leapsome.com/voltfang-gmbh/jobs/{s}")
grab("https://rpower.energy/en/job/construction-project-manager-4/")
grab("https://bessr-gmbh.de/career/?lang=en")

rb = grab("https://rejobs.org/robots.txt")
print((rb or "")[:1500])
base = "https://rejobs.org/de/erneuerbare-energien-jobs"
for u in (f"{base}/projektmanagement", f"{base}/projektmanagement?page=2", f"{base}/batterietechnologie", f"{base}/photovoltaik", f"{base}?employer=voltfang", "https://rejobs.org/sitemap.xml"):
    x = grab(u)
    if x and "sitemap" not in u:
        ls = [l for l, _, _ in scan.page_links(u, x) if re.search(r"/erneuerbare-energien-jobs/\d+", l)]
        print("   Stellen-Links", len(set(ls)), ls[:2])
x = grab(f"{base}/projektmanagement")
ls = [l for l, _, _ in scan.page_links(base, x or "") if re.search(r"/erneuerbare-energien-jobs/\d+", l)]
if ls:
    grab(ls[0])
print("fertig")
