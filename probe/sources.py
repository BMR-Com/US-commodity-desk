import os,requests,json,pathlib
K=os.environ["USDA_API_KEY"]; o=[]
def g(p):
    try:
        r=requests.get("https://api.fas.usda.gov/api/"+p,headers={"X-Api-Key":K,"Accept":"application/json"},timeout=60); o.append(f"{p} -> {r.status_code} {len(r.text)} {r.text[:260]}"); return r
    except Exception as e: o.append(f"{p} {type(e).__name__}")
g("gats/census/data/exports/dataReleaseDates"); g("gats/census/data/imports/dataReleaseDates")
for c in("1518004000","1511900000","1514110000","0201100510"):
    for y,m in(("2026","10"),("2026","08"),("2025","06")): g(f"gats/censusImports/commodityCode/{c}/year/{y}/month/{m}")
r=g("gats/commodities")
try:
    for x in r.json():
        h=str(x.get("hS10Code") or x.get("hs10Code") or x.get("commodityCode") or x)
        if h.startswith(("151800","15021","15029","15141","15071","15079","15111","15119")): o.append(json.dumps(x)[:230])
except Exception as e: o.append(str(e)[:100])
pathlib.Path("probe/out.txt").write_text("\n".join(o).replace(K,"***"))
