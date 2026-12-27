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

links("https://m.sinotex.cn/news/",True)
for u in ("http://www.sinotex.cn/news/News.asp?Channel=MHHQ","https://www.sinotex.cn/news/News.asp?Channel=MHHQ&page=2","https://www.sinotex.cn/news/Html/mianhua-info/mianhuaxianhuo/","https://www.sinotex.cn/news/Html/mianhua-info/meimianxianhuo/","https://www.sinotex.cn/news/Html/mianhua-info/shouchu/","https://www.sinotex.cn/News/oldnews.html","https://www.sinotex.cn/news/Newest.asp","https://m.sinotex.cn/news/list.asp?channel=MHHQ","https://m.sinotex.cn/news/?page=2"):
    L=links(u); 
    for h,t in L:
        if re.search("下一页|末页|尾页",t): p("   NEXT",t,h)
for h,t in seen.items(): p("ART",t[:70],h)
for ty in ("quarterlyTotalRevenue","quarterlyInventory,quarterlyTotalRevenue","quarterlyInventory,quarterlyTotalRevenue,annualInventory,annualTotalRevenue","quarterlyOperatingRevenue"):
  for sym in ("SBUX","9983.T"):
    try:
        r=S.get(f"https://query2.finance.yahoo.com/ws/fundamentals-timeseries/v1/finance/timeseries/{sym}?symbol={sym}&type={ty}&period1=1262304000&period2={int(time.time())}",timeout=40)
        p("YH",sym,ty,r.status_code,[(x["meta"]["type"][0],len([y for y in x.get(x["meta"]["type"][0],[]) or [] if y])) for x in r.json()["timeseries"]["result"]])
    except Exception as e: p("YH",sym,ty,repr(e)[:200])
