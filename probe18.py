"""Probe 24.12.2026 (6): Personio-Stellen ohne Text in der Liste (Sungrow, Cube, Flexa, greencells), Rubriken von rejobs.org. Ohne LinkedIn."""
import json, re
import scan

C, cache = scan.CFG, {}
by = lambda kind, i: next(e for e in C[kind] if e["id"] == i)
for i in ("sungrow-emea", "cube-green-energy-sunfarming", "flexa", "greencells", "schletter", "sunnic-lighthouse", "energieversum"):
    try:
        jobs = scan.scan_personio(by("personio", i), cache) or []
    except StopIteration:
        print("==", i, "nicht in config"); continue
    pr = [j for j in jobs if j["title_tier"] == "prefer"]
    print("==", i, len(jobs), "Rollentitel", len(pr), "mit Text", sum(1 for j in pr if j.get("description")))
    for j in pr[:4]:
        print("    ", j["title"][:60], "|", j.get("published"), "|", len(scan.full_text(j.get("description"))), "|", scan.full_text(j.get("description"))[:110].replace("\n", " "))
t = scan.page_get("https://rejobs.org/sitemap-essentials.xml", quiet=True) or ""
locs = re.findall(r"<loc>([^<]+)</loc>", t)
print("sitemap-essentials", len(t), len(locs)); print("\n".join("   " + u for u in locs if "/de/" in u or "germany" in u or "deutschland" in u)[:6000])
print("\n".join("   " + u for u in locs[:12]))
