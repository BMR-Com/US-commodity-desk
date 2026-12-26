import requests
r=requests.get("https://www.ice.com/publicdocs/futures/LIFFE_COT_Hist.csv",headers={"User-Agent":"Mozilla/5.0 (BMR-Com research; github actions)"},timeout=90)
open("probe/out.txt","w").write(f"{r.status_code} {len(r.content)}\n"); open("probe/liffe.csv","wb").write(r.content if r.ok else b"")
