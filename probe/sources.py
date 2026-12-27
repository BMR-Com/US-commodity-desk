import requests, re, io, json, time
from urllib.parse import urljoin, urlparse
import urllib.robotparser as RP
UA="BMR-Com research (github.com/BMR-Com)"; S=requests.Session(); S.headers["User-Agent"]="Mozilla/5.0 (compatible; "+UA+")"
out=open("probe/out.txt","w"); 
def p(*a): print(*a,file=out,flush=True)
rob={}
def ok(u):
    b="{0.scheme}://{0.netloc}".format(urlparse(u))
    if b not in rob:
        try:
            r=S.get(b+"/robots.txt",timeout=40); q=RP.RobotFileParser(); 
            is_txt=r.status_code==200 and "<html" not in r.text[:500].lower()
            q.parse(r.text.splitlines() if is_txt else []); q.modified(); rob[b]=q if r.status_code<500 else None
            p("ROBOTS",b,r.status_code,is_txt,r.text[:300].replace("\n"," | ") if is_txt else "")
        except Exception as e: rob[b]=None; p("ROBOTS",b,"unreadable",repr(e)[:120])
    return rob[b] is not None and rob[b].can_fetch(UA,u)
def get(u):
    if not ok(u): p("NOT ALLOWED",u); return None
    for i in range(2):
        try:
            r=S.get(u,timeout=60)
            if "charset" not in r.headers.get("content-type","").lower() or r.encoding.lower()=="iso-8859-1": r.encoding=r.apparent_encoding
            return r
        except Exception as e: p("ERR",u,repr(e)[:120]); time.sleep(5)
r=get("https://www.sinotex.cn/news/")
if r is not None:
    p("LIST",r.status_code,len(r.text)); L=dict((urljoin(r.url,h),re.sub("<.*?>","",t).strip()) for h,t in re.findall(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>',r.text,re.S) if "进口棉" in t)
    for u,t in L.items(): p("ART",t[:60],u)
    for u,t in [x for x in L.items() if "基差" in x[1] or x[1].startswith("进口棉")][:6]:
        q=get(u)
        if q is None: continue
        x=re.sub(r"\s+"," ",re.sub("<.*?>"," ",re.sub(r"<(script|style).*?</\1>","",q.text,flags=re.S)))
        i=x.find("据"); p("BODY",u,q.status_code,x[max(0,i-150):i+1800]); time.sleep(3)
try:
    import openpyxl
except ImportError:
    import subprocess,sys; subprocess.run([sys.executable,"-m","pip","install","-q","openpyxl"]); import openpyxl
for pg in ("https://www.ers.usda.gov/publications/116025",):
    r=get(pg); 
    if r is None: continue
    p("ERS",r.status_code); m=re.findall(r'href="([^"]*tables[^"]*\.xlsx[^"]*)"',r.text); p(m[:3])
    if m:
        z=get(urljoin(r.url,m[0])); p("XLSX",z.status_code,len(z.content)); wb=openpyxl.load_workbook(io.BytesIO(z.content),data_only=True)
        for ws in wb:
            if "5" in ws.title or "price" in ws.title.lower():
                p("SHEET",ws.title)
                for row in ws.iter_rows(values_only=True):
                    if any(c is not None for c in row): p([c for c in row])
r=get("https://www.cftc.gov/MarketReports/CottonOnCall/index.htm")
if r is not None: 
    x=re.sub(r"\s+"," ",re.sub("<.*?>"," ",r.text)); i=x.find("2026"); p("CFTC",r.status_code,x[max(0,i-300):i+900])
