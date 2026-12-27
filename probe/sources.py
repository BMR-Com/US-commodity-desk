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

seen={}
def links(u,show=False):
    r=get(u)
    if r is None: return []
    L=[(urljoin(r.url,h),re.sub(r"\s+"," ",re.sub("<.*?>","",t)).strip()) for h,t in re.findall(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>',r.text,re.S)]
    n=0
    for h,t in L:
        if t.startswith("进口棉") : seen.setdefault(h,t); n+=1
    p("PAGE",r.status_code,u,len(L),"links",n,"import-cotton")
    if show:
        for h,t in L[:140]:
            if 1<len(t)<14: p("   ",t,h)
    return L


from urllib.parse import quote
for pg in range(1,9):
    links(f"https://m.sinotex.cn/news/?page={pg}&keyword={quote('进口棉：')}"); time.sleep(1)
p("FOUND",len(seen))
for u,t in list(seen.items())[:90]:
    q=get(u)
    if q is None: continue
    x=re.sub(r"\s+"," ",re.sub("<.*?>"," ",re.sub(r"<(script|style).*?</\1>","",q.text,flags=re.S)))
    d=re.search(r"20\d\d/\d+/\d+",x); p("##",d and d.group(0),t[:50],u)
    for c in re.split("[。；]",x):
        if "美分" in c and "基差" in c: p("   ",c.strip()[:420])
    time.sleep(1)
r=get("https://www.ers.usda.gov/publications/116025"); p("REL",re.findall(r'href="([^"]*)"[^>]*>\s*(Cotton and Wool Outlook: [^<]+)<',r.text)[:12])
r=get("https://www.ers.usda.gov/publications"); p("PUBS",r.status_code,re.findall(r'href="([^"]*)"[^>]*>\s*(Cotton and Wool Outlook: [^<]+)<',r.text)[:5])
