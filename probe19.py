"""Probe 24.12.2026 (7): deutsche Rubriken von rejobs.org aus der Sitemap."""
import re
import scan

t = scan.page_get("https://rejobs.org/sitemap-essentials.xml", quiet=True) or ""
de = sorted(set(re.findall(r'https://rejobs\.org/de/[^"<\s]+', t)))
print("deutsche Adressen", len(de))
kw = re.compile(r"solar|photovolt|batter|speicher|projekt|einkauf|beschaff|vertrag|kaufm|koordin|netz|genehm|asset|supply|liefer|betrieb|deutschland", re.I)
hit = [u for u in de if kw.search(u)]
print(len(hit)); print("\n".join("   " + u[len("https://rejobs.org/de/"):] for u in hit[:260]))
