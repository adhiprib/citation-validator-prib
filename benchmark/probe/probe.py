import urllib.request, re, sys
from urllib.parse import quote
UA={"User-Agent":"Mozilla/5.0 (compatible; citation-benchmark/1.0)"}
def get(u,n=1500):
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=40); b=r.read().decode("utf-8","replace"); print("\n#####",u,r.status,len(b)); print(b[:n]); return b
    except Exception as e: print("\n#####",u,"ERR",e, getattr(e,"headers",""))
t="bibjson.title:("+" ".join("PENERAPAN TEKNOLOGI PENGOLAHAN LIMBAH MINYAK GORENG BEKAS".split())+")"
get("https://doaj.org/api/search/articles/"+quote(t,safe="")+"?pageSize=2",1500)
g="https://garuda.kemdiktisaintek.go.id"
get(g+"/robots.txt",800)
for i in (1234567,2500000,3700000): 
    b=get(g+f"/documents/detail/{i}",0) or ""
    x=b.find("<title"); print(b[x:x+1500]); 
    print(re.findall(r'<meta name="?citation[^>]*>',b)[:20]); y=b.find("article-title"); print(b[y-200:y+3000])
