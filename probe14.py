"""Probe 24.12.2026 (2): neue Stellenlisten von Voltfang (Leapsome), Q CELLS (karriereportal.cloud), R.Power, Arteus; BESSr-Stellenseiten."""
import gzip, json, os, re, time
import requests
import scan

os.makedirs("data/probe/html", exist_ok=True)
out = {"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "pages": []}


def grab(url, headers=None, keep=True):
    rec = {"url": url}
    try:
        rec["robots"] = scan.robots_ok(url)
        if not rec["robots"]:
            out["pages"].append(rec); print("robots verboten", url); return None
        r = requests.get(url, headers=headers or scan.PAGE_UA, timeout=40)
        rec.update(status=r.status_code, final=r.url, length=len(r.text), type=r.headers.get("Content-Type"), server=r.headers.get("Server"))
        if keep:
            fn = re.sub(r"[^a-z0-9]+", "-", url.lower()).strip("-")[:110]
            with gzip.open(f"data/probe/html/{fn}.gz", "wt", encoding="utf-8") as f:
                f.write(r.text)
            rec["file"] = fn
        out["pages"].append(rec)
        print(r.status_code, url, "→", r.url, len(r.text), r.headers.get("Content-Type"))
        time.sleep(0.8)
        return r.text
    except Exception as e:  # noqa: BLE001
        rec["error"] = f"{type(e).__name__}: {e}"[:300]
        out["pages"].append(rec); print("ERR", url, rec["error"])
        return None


t = grab("https://jobs.leapsome.com/voltfang-gmbh")
for s in re.findall(r'<script[^>]+src="([^"]+)"', t or "")[:25]:
    print("   leapsome script", s)
for u in ("https://jobs.leapsome.com/robots.txt", "https://jobs.leapsome.com/voltfang-gmbh/", "https://jobs.leapsome.com/voltfang-gmbh.json",
          "https://jobs.leapsome.com/api/voltfang-gmbh/jobs", "https://jobs.leapsome.com/sitemap.xml"):
    grab(u)

t = grab("https://8170263504.karriereportal.cloud/")
for u in ("https://8170263504.karriereportal.cloud/robots.txt", "https://8170263504.karriereportal.cloud/jobs", "https://8170263504.karriereportal.cloud/de", "https://8170263504.karriereportal.cloud/sitemap.xml"):
    grab(u)

for u in ("https://rpower.energy/kariera/", "https://rpower.energy/en/career/", "https://rpower.energy/en/careers/", "https://rpower.energy/de/karriere/", "https://rpower.energy/en/"):
    grab(u)

js = grab("https://www.arteus-energy.de/assets/index-DCeXp3X3.js")
if js:
    hits = sorted(set(re.findall(r'https?://[^"\'`\s\\)]+', js)))
    out["arteus_urls"] = [h for h in hits if re.search(r"job|karriere|career|personio|join|recruit|supabase|softgarden|teamtailor|notion|bewerb", h, re.I)][:80]
    out["arteus_chunks"] = sorted(set(re.findall(r'assets/[A-Za-z0-9_.-]*(?:arrier|areer|ob)[A-Za-z0-9_.-]*\.js', js)))[:40]
    out["arteus_ctx"] = [js[max(0, m.start() - 200):m.end() + 300] for m in re.finditer(r"personio|[Kk]arriere|offene Stelle|softgarden|join\.com", js)][:25]
    print("arteus urls", out["arteus_urls"]); print("chunks", out["arteus_chunks"])
    for c in out["arteus_chunks"][:6]:
        grab("https://www.arteus-energy.de/" + c)
grab("https://www.arteus-energy.de/sitemap.xml")

for u in ("https://bessr-gmbh.de/karriere/stellenanzeige-junior-project-manager/", "https://bessr-gmbh.de/karriere/stellenanzeige-project-engineer/",
          "https://bessr-gmbh.de/career/job-opening-project-manager/?lang=en", "https://bessr-gmbh.de/wp-json/wp/v2/pages?parent=169&per_page=50&_fields=id,slug,link,status,title,modified",
          "https://bessr-gmbh.de/wp-json/wp/v2/pages?per_page=100&_fields=id,slug,link,title,modified",
          "https://www.energiekontor.de/karriere/freie-mitarbeiterin-projektentwicklung-akquisition-fuer-nrw.html"):
    grab(u)

# rejobs.org und StepStone vom GitHub-Server (bekannt: abgewiesen) — nur Status
for u in ("https://rejobs.org/de/erneuerbare-energien-jobs/projektmanagement",):
    grab(u, keep=False)
json.dump(out, open("data/probe/pages2.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("fertig")
