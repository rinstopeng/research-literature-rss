#!/usr/bin/env python3
"""Collect public bibliographic metadata; no model-generated claims."""
import json, os, re, time, datetime as dt
from pathlib import Path
from urllib.parse import urlencode
import requests, feedparser

ROOT=Path(__file__).resolve().parents[1]
CONFIG=json.loads((ROOT/"config/queries.json").read_text())
PATH=ROOT/"data/papers.json"
UTC=dt.timezone.utc
now=dt.datetime.now(UTC)
session=requests.Session()
session.headers.update({"User-Agent":"ResearchLiteratureRSS/1.0 (academic bibliographic monitoring)"})
def iso(s):
    if not s:return ""
    try:return dt.datetime.fromisoformat(s.replace("Z","+00:00")).astimezone(UTC).isoformat()
    except (ValueError,TypeError):return ""
def date_ok(value):
    try:return dt.datetime.fromisoformat(value.replace("Z","+00:00")).astimezone(UTC)>=now-dt.timedelta(days=CONFIG["days_back"])
    except (ValueError,TypeError):return False
def score(p):
    t=(p["title"]+" "+p.get("abstract","")).lower()
    terms={"4d-var":4,"4dvar":4,"variational data assimilation":5,"incremental variational":4,"newton-krylov":4,"adjoint":2,"multiphysics":2,"multi-physics":2,"coupled":1,"reactor":2,"neutronic":2,"thermal hydraulic":2,"inverse problem":1,"data assimilation":2,"jacobian":1,"implicit":1}
    return sum(v for k,v in terms.items() if k in t)
def normalize_doi(s):return re.sub(r"^https?://(?:dx\.)?doi\.org/","",str(s or "").strip(),flags=re.I).lower()
def collect_arxiv():
    out=[]
    for q in CONFIG["arxiv_queries"]:
        url="https://export.arxiv.org/api/query?"+urlencode({"search_query":q,"start":0,"max_results":CONFIG["max_per_query"],"sortBy":"submittedDate","sortOrder":"descending"})
        try:
            r=session.get(url,timeout=35);r.raise_for_status()
            feed=feedparser.parse(r.content)
            for e in feed.entries:
                title=" ".join(e.get("title","").split())
                link=e.get("id","")
                aid=link.rsplit("/",1)[-1].split("v")[0]
                published=e.get("published","")
                if not aid or not date_ok(published):continue
                doi=""
                for l in e.get("links",[]):
                    if l.get("title")=="doi":doi=normalize_doi(l.get("href"))
                p={"id":"arxiv:"+aid,"arxiv_id":aid,"doi":doi,"title":title,"authors":[a.name for a in e.get("authors",[])],"abstract":" ".join(e.get("summary","").split()),"url":"https://arxiv.org/abs/"+aid,"source":"arXiv","published":iso(published),"updated":iso(e.get("updated","")),"discovered":now.isoformat()}
                p["score"]=score(p)
                if p["score"]>=CONFIG["min_score"]:out.append(p)
        except (requests.RequestException,ValueError) as ex:print("arXiv error:",str(ex))
        time.sleep(3)
    return out
def collect_crossref():
    out=[]
    for q in CONFIG["crossref_queries"]:
        params={"query.bibliographic":q,"rows":CONFIG["max_per_query"],"filter":"from-pub-date:"+str((now-dt.timedelta(days=CONFIG["days_back"])).date()),"select":"DOI,title,author,abstract,URL,published,created,container-title"}
        try:
            r=session.get("https://api.crossref.org/works",params=params,timeout=35);r.raise_for_status()
            for e in r.json()["message"]["items"]:
                doi=normalize_doi(e.get("DOI"));title=" ".join((e.get("title") or [""])[0].split())
                if not doi or not title:continue
                parts=(e.get("published") or e.get("created") or {}).get("date-parts",[[2000,1,1]])[0]
                published=dt.datetime(*(parts+[1,1])[:3],tzinfo=UTC).isoformat()
                if not date_ok(published):continue
                abstract=re.sub("<[^>]*>"," ",e.get("abstract",""))
                p={"id":"doi:"+doi,"doi":doi,"arxiv_id":"","title":title,"authors":[(a.get("given","")+" "+a.get("family","")).strip() for a in e.get("author",[])],"abstract":" ".join(abstract.split()),"url":"https://doi.org/"+doi,"source":(e.get("container-title") or ["Crossref"])[0],"published":published,"updated":"","discovered":now.isoformat()}
                p["score"]=score(p)
                if p["score"]>=CONFIG["min_score"]:out.append(p)
        except (requests.RequestException,ValueError,KeyError) as ex:print("Crossref error:",str(ex))
        time.sleep(1)
    return out
def main():
    old=json.loads(PATH.read_text()) if PATH.exists() else []
    by_id={p["id"]:p for p in old}
    doi_to_id={p["doi"]:p["id"] for p in old if p.get("doi")}
    fresh=collect_arxiv()+collect_crossref()
    for p in fresh:
        key=doi_to_id.get(p.get("doi")) or p["id"]
        if key in by_id:
            oldp=by_id[key]
            oldp["score"]=max(oldp.get("score",0),p["score"])
            if not oldp.get("doi") and p.get("doi"):oldp["doi"]=p["doi"]
            if p.get("arxiv_id") and not oldp.get("arxiv_id"):oldp["arxiv_id"]=p["arxiv_id"]
            if len(p.get("abstract",""))>len(oldp.get("abstract","")):oldp["abstract"]=p["abstract"]
        else:
            by_id[key]=p
            if p.get("doi"):doi_to_id[p["doi"]]=key
    PATH.parent.mkdir(parents=True,exist_ok=True)
    PATH.write_text(json.dumps(sorted(by_id.values(),key=lambda p:p["discovered"],reverse=True),ensure_ascii=False,indent=2)+"\n")
    print("Fetched",len(fresh),"records; stored",len(by_id))
if __name__=="__main__":main()
