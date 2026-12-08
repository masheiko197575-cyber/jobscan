"""Probe 08.12.2026: was liefert JOIN (join.com/companies/<slug>) dem GitHub-Server? Der Scanner liest seit Anfang
Dezember 0 Stellen, ohne Fehler. Nur lesen, gleicher User-Agent wie scan.py, keine Umgehung von Sperren."""
import json, os, re, time
import requests

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) jobscan/1.0"}
NEXT_DATA = re.compile(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', re.S)
cfg = json.load(open("config.json", encoding="utf-8"))
slugs = [e["slug"] for e in cfg.get("join", [])]
pick = slugs[:4] + slugs[30:32]
out = {"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "total_slugs": len(slugs), "pages": []}
os.makedirs("data/probe", exist_ok=True)

def keys(o, depth=2):
    if isinstance(o, dict):
        return {k: (keys(v, depth - 1) if depth > 0 else type(v).__name__) for k, v in list(o.items())[:25]}
    if isinstance(o, list):
        return [f"list[{len(o)}]", keys(o[0], depth - 1) if o and depth > 0 else None]
    return type(o).__name__

for i, slug in enumerate(pick):
    url = f"https://join.com/companies/{slug}"
    rec = {"slug": slug, "url": url}
    try:
        r = requests.get(url, headers=UA, timeout=40)
        t = r.text
        rec.update(status=r.status_code, final_url=r.url, length=len(t),
                   headers={k: v for k, v in r.headers.items() if k.lower() in ("server", "content-type", "cf-mitigated", "cf-ray", "x-powered-by", "x-nextjs-cache", "x-matched-path", "cache-control", "location")},
                   title=(re.search(r"<title[^>]*>(.*?)</title>", t, re.S) or [None, None])[1],
                   has_next_data=bool(NEXT_DATA.search(t)), next_f_pushes=t.count("self.__next_f.push"),
                   count_idParam=t.count("idParam"), count_jobs_word=len(re.findall(r'"jobs"', t)),
                   ld_json=len(re.findall(r'application/ld\+json', t)),
                   script_srcs=re.findall(r'<script[^>]+src="([^"]+)"', t)[:6],
                   api_hints=sorted(set(re.findall(r'["\'](/api/[a-zA-Z0-9_/\-{}.]+)', t)))[:20],
                   body_start=re.sub(r"\s+", " ", t[:300]))
        m = NEXT_DATA.search(t)
        if m:
            try:
                nd = json.loads(m.group(1))
                pp = (nd.get("props") or {}).get("pageProps") or {}
                rec["next_data_top"] = list(nd.keys())
                rec["page"] = nd.get("page")
                rec["pageProps_keys"] = keys(pp, 2)
                pd = pp.get("pageData") or pp.get("initialState") or {}
                jl = pd.get("jobs") if isinstance(pd, dict) else None
                rec["jobs_items"] = len((jl or {}).get("items") or []) if isinstance(jl, dict) else None
                rec["pagination"] = (jl or {}).get("pagination") if isinstance(jl, dict) else None
            except Exception as e:  # noqa: BLE001
                rec["next_data_error"] = str(e)[:200]
        j = t.find("idParam")
        if j >= 0:
            rec["around_idParam"] = t[max(0, j - 400): j + 600]
        if i == 0:
            open("data/probe/join_first.html", "w", encoding="utf-8").write(t[:600000])
    except Exception as e:  # noqa: BLE001
        rec["error"] = f"{type(e).__name__}: {e}"[:300]
    out["pages"].append(rec)
    time.sleep(1.0)
json.dump(out, open("data/probe/join.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps([{k: p.get(k) for k in ("slug", "status", "length", "has_next_data", "next_f_pushes", "count_idParam", "jobs_items")} for p in out["pages"]]))
