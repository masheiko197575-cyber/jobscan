"""Probe 08.12.2026 (2): JOIN liefert die Daten jetzt in <script type="application/json" id="island-page-data">.
Struktur der Liste und einer Stellenseite ausgeben. Nur lesen, User-Agent wie scan.py."""
import json, os, re, time
import requests

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) jobscan/1.0"}
ISLAND = re.compile(r'<script[^>]*id="island-page-data"[^>]*>(.*?)</script>', re.S)
os.makedirs("data/probe", exist_ok=True)
out = {"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "pages": []}

def shape(o, depth=3):
    if isinstance(o, dict):
        return {k: (shape(v, depth - 1) if depth > 0 else type(v).__name__) for k, v in list(o.items())[:40]}
    if isinstance(o, list):
        return [f"list[{len(o)}]"] + ([shape(o[0], depth - 1)] if o and depth > 0 else [])
    if isinstance(o, str):
        return "str:" + o[:60]
    return o

def island(url):
    r = requests.get(url, headers=UA, timeout=40)
    m = ISLAND.search(r.text)
    return r.status_code, len(r.text), (json.loads(m.group(1)) if m else None), len(ISLAND.findall(r.text))

for slug in ("nexuneu", "terra", "zolar", "energiekonzepte-deutschland", "1komma5grad"):
    base = f"https://join.com/companies/{slug}"
    rec = {"slug": slug}
    try:
        st, ln, d, n = island(base)
        rec.update(status=st, length=ln, islands=n, top=list(d.keys()) if isinstance(d, dict) else None)
        pd = (d or {}).get("pageData") or {}
        rec["pageData_keys"] = list(pd.keys())
        jl = pd.get("jobs") or {}
        items = jl.get("items") or []
        rec["jobs_keys"] = list(jl.keys()) if isinstance(jl, dict) else None
        rec["pagination"] = jl.get("pagination")
        rec["items"] = len(items)
        rec["titles"] = [(it.get("idParam"), it.get("title")) for it in items[:8]]
        if items:
            rec["first_item"] = items[0]
            rec["item_shape"] = shape(items[0], 2)
            # zweite Seite: gleiches Verhalten wie bisher?
            pag = jl.get("pagination") or {}
            if int(pag.get("pageCount") or 1) > 1:
                time.sleep(0.8)
                st2, ln2, d2, _ = island(base + "?page=2")
                j2 = ((d2 or {}).get("pageData") or {}).get("jobs") or {}
                rec["page2"] = {"status": st2, "pagination": j2.get("pagination"), "items": len(j2.get("items") or []), "first": [(x.get("idParam")) for x in (j2.get("items") or [])[:2]]}
            time.sleep(0.8)
            ju = f"{base}/{items[0].get('idParam')}"
            st3, ln3, d3, n3 = island(ju)
            job = ((d3 or {}).get("pageData") or {}).get("job") or {}
            rec["job_page"] = {"url": ju, "status": st3, "length": ln3, "islands": n3, "pageData_keys": list(((d3 or {}).get("pageData") or {}).keys()),
                               "job_shape": shape(job, 1), "desc_len": len(job.get("description") or ""), "desc_start": (job.get("description") or "")[:300]}
    except Exception as e:  # noqa: BLE001
        rec["error"] = f"{type(e).__name__}: {e}"[:300]
    out["pages"].append(rec)
    time.sleep(1.0)
json.dump(out, open("data/probe/join.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps([{k: p.get(k) for k in ("slug", "status", "islands", "items", "pagination", "error")} for p in out["pages"]], ensure_ascii=False))
