"""Probe 24.12.2026 (4): neuer Code live — neue Leser, rejobs.org, Personio-Stellentexte, leere Seiten, LinkedIn-Suchen mit Nachholen."""
import json, logging, os, re, sys, time
import scan

os.makedirs("data/probe", exist_ok=True)
C = scan.CFG
cache = {}
out = {}


def show(name, jobs):
    print("==", name, None if jobs is None else len(jobs))
    for j in (jobs or [])[:40]:
        print("  ", j["title_tier"], "|", j["title"][:90], "|", (j.get("location") or "")[:40], "|", j.get("published"), "| d", len(scan.full_text(j.get("description"))), "|", j["url"][:120])


by = lambda kind, i: next(e for e in C[kind] if e["id"] == i)
if "li" not in sys.argv:
    show("voltfang", scan.scan_page(by("page", "voltfang"), cache))
    show("r-power", scan.scan_page(by("page", "r-power-deutschland"), cache))
    show("arteus", scan.scan_rippling(C["rippling"][0], cache))
    show("urbasolar", scan.scan_teamtailor(C["teamtailor"][0]))
    show("qcells", scan.scan_sitemap(by("sitemap", "qcells"), cache))
    show("personal-factory", scan.scan_personio(by("personio", "personal-factory"), cache))
    for i in ("dj-solar-energie", "galvanek-energiesysteme", "grenic", "voltvera"):
        show(i, scan.scan_join(by("join", i), cache))
    for i in ("sungrow-emea", "energieversum", "cube-green-energy-sunfarming"):
        show(i, scan.scan_personio(by("personio", i), cache))
    details = json.load(open("data/details.json", encoding="utf-8"))
    for i in ("energiekontor", "bessr"):
        print("leer?", i, scan.page_empty_why(by("page", i), details))
    t = scan.page_get("https://rejobs.org/sitemap-essentials.xml", quiet=True) or ""
    cats = sorted(set(re.findall(r"<loc>(https://rejobs\.org/de/erneuerbare-energien-jobs/[^<]+)</loc>", t)))
    print("Rubriken", len(cats)); print("\n".join("   " + c for c in cats[:150]))
    show("rejobs", scan.scan_rejobs(cache))
    print(scan.STATS.get("rejobs")); print("Fehler", scan.ERRORS); print("weg", scan.GONE)
else:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", stream=sys.stdout)
    logging.getLogger("jobspy").setLevel(logging.INFO)
    import jobspy
    orig = jobspy.scrape_jobs
    calls = []

    def spy(**kw):
        kw["verbose"] = 2
        t = time.time()
        df = orig(**kw)
        e = scan.site_error(df, "linkedin")
        calls.append({"at": round(t - scan.START), "sec": round(time.time() - t, 1), "term": kw["search_term"], "offset": kw.get("offset", 0), "rows": len(df), "err": e[:40]})
        print(f"[{calls[-1]['at']:4d}s] {kw['search_term'][:34]:34s} ab {kw.get('offset', 0):3d}: {len(df):3d} {'ABGEWIESEN' if e else ''}")
        return df
    jobspy.scrape_jobs = spy
    scan.li_fill_texts = lambda recs, cache, det, pace=None: []
    recs = scan.scan_jobspy({})
    st = scan.STATS["jobspy"]
    print("Stellen", len(recs), "in", round((time.time() - scan.START) / 60, 1), "min"); print(json.dumps(st, ensure_ascii=False))
