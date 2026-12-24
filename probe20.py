"""Probe 24.12.2026 (8): PNE — was sagt robots.txt, seit der Scanner die Seite nicht mehr liest?"""
import requests
import scan

for u in ("https://karriere.pne-ag.com/robots.txt", "https://www.pne-ag.com/robots.txt"):
    try:
        r = requests.get(u, headers=scan.PAGE_UA, timeout=20)
        print(u, r.status_code, r.headers.get("content-type"), r.headers.get("server"), len(r.text), "|", r.text[:900].replace("\n", " ; "))
    except Exception as ex:
        print(u, type(ex).__name__, str(ex)[:200])
print("erlaubt?", scan.robots_ok("https://karriere.pne-ag.com/de"))
