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
for u in ("https://www.sinotex.cn/news/","https://www.sinotex.cn/"): links(u,True)
for u in ("https://www.sinotex.cn/news/subject/ShouChu/","https://www.sinotex.cn/news/subject/shouchu/index.asp","https://www.sinotex.cn/news/list.asp?keyword=%BD%F8%BF%DA%C3%DE","https://m.sinotex.cn/news/","https://www.168tex.com/","https://m.tnc.com.cn/info/list-034001-1.html"): links(u)
for h,t in seen.items(): p("ART",t[:70],h)
for u in list(seen)[:8]:
    q=get(u)
    if q is None: continue
    x=re.sub(r"\s+"," ",re.sub("<.*?>"," ",re.sub(r"<(script|style).*?</\1>","",q.text,flags=re.S))); i=x.find("据"); p("BODY",u,x[max(0,i-150):i+1500]); time.sleep(2)
