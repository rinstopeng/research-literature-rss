#!/usr/bin/env python3
"""Generate RSS 2.0 feeds from stored metadata and Markdown reports."""
import json, re, datetime as dt
from pathlib import Path
from email.utils import format_datetime
from xml.etree import ElementTree as ET
from xml.dom import minidom
ROOT=Path(__file__).resolve().parents[1]
DOCS=ROOT/"docs";DOCS.mkdir(exist_ok=True)
BASE="https://rinstopeng.github.io/research-literature-rss/"
def rfc(value):
    try:
        d=dt.datetime.fromisoformat(value.replace("Z","+00:00"))
        if d.tzinfo is None:d=d.replace(tzinfo=dt.timezone.utc)
        return format_datetime(d)
    except (ValueError,TypeError):return format_datetime(dt.datetime.now(dt.timezone.utc))
def channel(title,description,filename,items):
    rss=ET.Element("rss",version="2.0");ch=ET.SubElement(rss,"channel")
    for tag,val in [("title",title),("link",BASE),("description",description),("language","zh-cn"),("lastBuildDate",rfc(dt.datetime.now(dt.timezone.utc).isoformat()))]:ET.SubElement(ch,tag).text=val
    for p in items:
        item=ET.SubElement(ch,"item")
        for tag,val in p.items():
            if val is None:continue
            el=ET.SubElement(item,tag)
            if tag=="guid":el.set("isPermaLink","false")
            el.text=str(val)
    DOCS.joinpath(filename).write_bytes(minidom.parseString(ET.tostring(rss,encoding="utf-8")).toprettyxml(indent="  ",encoding="utf-8"))
papers=json.loads((ROOT/"data/papers.json").read_text()) if (ROOT/"data/papers.json").exists() else []
items=[]
for p in sorted(papers,key=lambda p:p.get("discovered",""),reverse=True)[:100]:
    items.append({"title":p["title"],"link":p["url"],"guid":p["id"],"pubDate":rfc(p["discovered"]),"description":(p.get("abstract","")[:1200]+"\nSource: "+p.get("source","")+"; DOI: "+p.get("doi",""))})
channel("Coupled Variational DA — New Papers","Daily metadata discovery; relevance is automatically screened, not peer-reviewed.","papers.xml",items)
reports=[]
for p in sorted((ROOT/"reports").glob("*/*.md"),reverse=True):
    content=p.read_text(encoding="utf-8");title=next((line.lstrip("# ").strip() for line in content.splitlines() if line.startswith("# ")),"Research report "+p.stem)
    link="https://github.com/rinstopeng/research-literature-rss/blob/main/"+p.relative_to(ROOT).as_posix()
    reports.append({"title":title,"link":link,"guid":p.relative_to(ROOT).as_posix(),"pubDate":rfc(p.stem+"T15:00:00+08:00"),"description":re.sub(r"\s+"," ",content)[:3000]})
channel("Coupled Variational DA — Weekly Reports","Archived weekly research reviews, published only after Markdown is committed.","reports.xml",reports[:100])
print("Published",len(items),"papers and",len(reports),"reports")
