"""Probe 23.12.2026: Karriereseiten und Listen, die im Morgenlauf Fehler gaben — nur lesen, Code und Kennung wie scan.py.
Ergebnis: data/probe/pages.json (Kurzfassung) und data/probe/html/*.gz (Seiten zum Nachsehen)."""
import gzip, json, os, re, time
import requests
import scan

os.makedirs("data/probe/html", exist_ok=True)
out = {"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "pages": [], "join": [], "personio": [], "other": {}}
ATS = re.compile(r"personio|join\.com|softgarden|recruitee|teamtailor|workable|greenhouse|lever\.co|ashbyhq|smartrecruiters|dvinci|rexx|umantis|"
                 r"workday|onlyfy|prescreen|jobbase|concludis|heyrecruit|b-ite|talention|kenjo|factorial|bamboohr|breezy|hrworks|coveto|jobs\.|karriere|career|stellen|job", re.I)


def grab(url, name=None):
    rec = {"url": url}
    try:
        if not scan.robots_ok(url):
            rec["robots"] = "verboten"
            out["pages"].append(rec)
            return None
        r = requests.get(url, headers=scan.PAGE_UA, timeout=40)
        rec.update(status=r.status_code, final=r.url, length=len(r.text), type=r.headers.get("Content-Type"))
        if r.status_code == 200:
            t = r.text
            rec["title"] = scan.strip_html((re.search(r"<title[^>]*>(.*?)</title>", t, re.S | re.I) or [None, ""])[1])[:160]
            links = {}
            for u, label, alt in scan.page_links(r.url, t):
                if ATS.search(u) or ATS.search(label):
                    links.setdefault(u, (label or alt)[:110])
            rec["links"] = [[u, v] for u, v in list(links.items())[:120]]
            rec["frames"] = re.findall(r'<(?:iframe|script)[^>]+src="([^"]+)"', t, re.I)[:60]
            fn = re.sub(r"[^a-z0-9]+", "-", (name or url).lower()).strip("-")[:90]
            with gzip.open(f"data/probe/html/{fn}.html.gz", "wt", encoding="utf-8") as f:
                f.write(t)
            rec["file"] = fn
        else:
            rec["body"] = r.text[:300]
    except Exception as e:  # noqa: BLE001
        rec["error"] = f"{type(e).__name__}: {e}"[:300]
    out["pages"].append(rec)
    print(rec.get("status") or rec.get("error") or rec.get("robots"), url, "→", rec.get("final"), len(rec.get("links") or []))
    time.sleep(0.8)
    return rec


for u in (
    # Voltfang, Arteus, R.Power: Liste weg
    "https://voltfang.jobs.personio.de/xml", "https://voltfang.jobs.personio.de/search.json", "https://voltfang.jobs.personio.de/",
    "https://voltfang.jobs.personio.com/xml", "https://voltfang.de/", "https://www.voltfang.de/karriere", "https://voltfang.de/karriere/",
    "https://voltfang.de/jobs", "https://voltfang.de/career", "https://voltfang.de/en/career", "https://voltfang.de/ueber-uns",
    "https://arteus-energy.jobs.personio.de/xml", "https://arteus-energy.jobs.personio.de/search.json", "https://arteus-energy.jobs.personio.de/",
    "https://arteus-energy.jobs.personio.com/xml", "https://www.arteus-energy.de/", "https://www.arteus-energy.de/karriere", "https://www.arteus-energy.de/jobs",
    "https://join.com/companies/rpower", "https://rpower.com/", "https://rpower.com/careers", "https://rpower.com/career", "https://rpower.com/de/karriere",
    "https://rpower.solar/", "https://rpower.solar/careers", "https://www.rpower.com/", "https://rpower.com/en/careers", "https://rpower.com/de/",
    # Seiten, die plötzlich leer sind
    "https://www.energiekontor.de/karriere.html", "https://www.energiekontor.de/karriere/solar.html", "https://www.energiekontor.de/karriere/freie-mitarbeiterinnen.html",
    "https://www.energiekontor.de/karriere/teamassistenz-kaufmaennische-stellen.html", "https://www.energiekontor.de/karriere/bau.html",
    "https://bessr-gmbh.de/karriere/", "https://bessr-gmbh.de/career/?lang=en", "https://bessr-gmbh.de/", "https://bessr-gmbh.de/jobs/",
    "https://www.q-cells.de/1/ueber-uns/jobs", "https://www.q-cells.de/jobs-en", "https://www.q-cells.de/", "https://qcells.com/de/", "https://qcells.com/de/karriere",
    "https://www.q-cells.de/ueber-uns/jobs", "https://www.q-cells.de/jobs",
    "https://notus-portal.rexx-systems.com/stellenangebote.html", "https://www.notus.de/karriere", "https://www.pfalzwerke.de/karriere/Jobs", "https://www.pfalzsolar.de/karriere",
    # neue Firmen unter Beobachtung ohne eigenen Leser
    "https://urbasolar.teamtailor.com/jobs", "https://urbasolar.teamtailor.com/jobs.rss", "https://personalfactory.jobs.personio.de/xml",
    # Workable
    "https://apply.workable.com/api/v1/widget/accounts/enfinity-global-2",
):
    grab(u)

# JOIN: neue Firmen und alle, die heute null Stellen zeigen — gibt es die Firma dort noch, was sagt pagination.total?
slugs = {"dj-solar-energie": "dj-solarenergie", "galvanek-energiesysteme": "galvanek-bau", "grenic": "grenic", "solora": "solora",
         "swiss-photovoltaik": "swiss-photovoltaik", "voltvera": "voltverade", "voltfang": "voltfang", "r-power": "rpower", "r-power-2": "r-power", "rpower-3": "rpowerrenewables"}
zero = "terra rct-power elementsgreen zolar stadtwerke-muehlacker energiekonzepte-deutschland dachfuerdach einklang-energyde klarsolar epax-solar faber-solartechnik feldwerke frankfurt-energy galicium graf isargreen jp-batterie kawepeakde kintlein-ose lumix qali-tec regridcapitalde sbv-solarenergy solyco sonachhaltig strrom voltstorage wegatech bullfrogenergyde climova ibm-solar kleineskraftwerk pvstrom solario timeless-planet axsol nexuneu".split()
for cid, slug in list(slugs.items()) + [(z, z) for z in zero]:
    rec = {"id": cid, "slug": slug}
    try:
        r = requests.get(f"https://join.com/companies/{slug}", headers=scan.UA, timeout=40)
        rec["status"], rec["final"] = r.status_code, r.url
        m = scan.JOIN_ISLAND.search(r.text)
        pd = (json.loads(m.group(1)).get("pageData") if m else None) or {}
        jl = pd.get("jobs") or {}
        co = pd.get("company") or {}
        rec.update(company=co.get("name"), total=(jl.get("pagination") or {}).get("total"), items=[(i.get("idParam"), i.get("title"), ((i.get("country") or {}).get("iso3166"))) for i in (jl.get("items") or [])],
                   keys=sorted(pd.keys())[:20])
    except Exception as e:  # noqa: BLE001
        rec["error"] = f"{type(e).__name__}: {e}"[:200]
    out["join"].append(rec)
    print("JOIN", slug, rec.get("status"), rec.get("company"), rec.get("total"), len(rec.get("items") or []), rec.get("error") or "")
    time.sleep(0.7)

for sub in ("personalfactory", "senec", "schoeller", "sonnenernte-gmbh", "goodyields-capital-gmbh", "kraftblock", "trina-solar-1", "energiekonzepte-deutschland", "voltark", "1komma5grad"):
    rec = {"sub": sub}
    try:
        r = requests.get(f"https://{sub}.jobs.personio.de/xml", headers=scan.UA, timeout=40)
        rec["status"], rec["final"] = r.status_code, r.url
        rec["positions"] = len(re.findall(r"<position>", r.text)) if r.status_code == 200 else None
        rec["names"] = [scan.strip_html(x) for x in re.findall(r"<position>.*?<name>(.*?)</name>", r.text, re.S)][:12]
    except Exception as e:  # noqa: BLE001
        rec["error"] = f"{type(e).__name__}: {e}"[:200]
    out["personio"].append(rec)
    print("Personio", sub, rec.get("status"), rec.get("positions"), rec.get("names"))
    time.sleep(0.7)

json.dump(out, open("data/probe/pages.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("fertig", len(out["pages"]), "Seiten")
