#!/usr/bin/env python3
"""Generate RSS 2.0 feeds from stored metadata and Markdown reports."""
import argparse
import datetime as dt
import json
from email.utils import format_datetime
from pathlib import Path
from xml.dom import minidom
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://rinstopeng.github.io/research-literature-rss/"
ARCHIVE = "https://github.com/rinstopeng/research-literature-rss/blob/main/"
MARKER = "WTR37DB9A5C143E"
PREFIX = f"{MARKER} 强耦合变分同化文献周报｜"
CONTENT = "http://purl.org/rss/1.0/modules/content/"
ET.register_namespace("content", CONTENT)


def rfc(value):
    try:
        d = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
        if d.tzinfo is None:
            d = d.replace(tzinfo=dt.timezone.utc)
        return format_datetime(d)
    except (ValueError, TypeError):
        return format_datetime(dt.datetime.now(dt.timezone.utc))


def channel(title, description, path, items):
    rss = ET.Element("rss", version="2.0")
    ch = ET.SubElement(rss, "channel")
    for tag, val in [("title", title), ("link", BASE), ("description", description),
                     ("language", "zh-cn")]:
        ET.SubElement(ch, tag).text = val
    built = ET.SubElement(ch, "lastBuildDate")
    for p in items:
        item = ET.SubElement(ch, "item")
        for tag, val in p.items():
            if val is None:
                continue
            el = ET.SubElement(item, tag)
            if tag == "guid":
                el.set("isPermaLink", "false")
            el.text = str(val)

    def serialize():
        return minidom.parseString(ET.tostring(rss, encoding="utf-8")).toprettyxml(
            indent="  ", encoding="utf-8")

    # A report replay should produce neither a new item nor a timestamp-only commit.
    if path.name == "reports.xml" and path.exists():
        previous = path.read_bytes()
        try:
            built.text = ET.fromstring(previous).findtext("channel/lastBuildDate")
        except ET.ParseError:
            pass
        if built.text and serialize() == previous:
            return
    built.text = format_datetime(dt.datetime.now(dt.timezone.utc))
    data = serialize()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def build_papers(root):
    path = root / "data/papers.json"
    papers = json.loads(path.read_text()) if path.exists() else []
    items = []
    for p in sorted(papers, key=lambda p: p.get("discovered", ""), reverse=True)[:100]:
        items.append({
            "title": p["title"], "link": p["url"], "guid": p["id"],
            "pubDate": rfc(p["discovered"]),
            "description": (p.get("abstract", "")[:1200] + "\nSource: " + p.get("source", "")
                            + "; DOI: " + p.get("doi", "")),
        })
    channel("Coupled Variational DA — New Papers",
            "Daily metadata discovery; relevance is automatically screened, not peer-reviewed.",
            root / "docs/papers.xml", items)
    print("Built", len(items), "papers")


def report_path(day):
    if dt.date.fromisoformat(day).isoformat() != day:
        raise ValueError("Expected YYYY-MM-DD")
    return Path("reports") / day[:4] / (day + ".md")


def render_report(source, day):
    from markdown_it import MarkdownIt

    header, _, body = source.partition("\n")
    if header != "# " + PREFIX + day or not body.strip():
        raise ValueError(f"{day}: expected marked, dated H1 and non-empty body")
    md = MarkdownIt("commonmark", {"html": False, "breaks": True, "linkify": True})
    md.enable(["table", "linkify"])
    md.linkify.set({"fuzzy_link": False, "fuzzy_email": False})
    return md.render(source)


def build_reports(root):
    items = []
    for path in sorted((root / "reports").glob("*/*.md"), reverse=True):
        day = path.stem
        relative = report_path(day)
        if path != root / relative:
            raise ValueError(f"Wrong year for {path}")
        html = render_report(path.read_text(encoding="utf-8"), day)
        items.append({
            "title": PREFIX + day, "link": ARCHIVE + relative.as_posix(),
            "guid": relative.as_posix(), "pubDate": rfc(day + "T15:00:00+08:00"),
            "description": html, f"{{{CONTENT}}}encoded": html,
        })
    channel("Coupled Variational DA — Weekly Reports",
            "Archived weekly research reviews, published only after Markdown is committed.",
            root / "docs/reports.xml", items[:100])
    print("Built", min(len(items), 100), "reports")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--reports-only", action="store_true")
    mode.add_argument("--papers-only", action="store_true")
    args = parser.parse_args()
    if not args.reports_only:
        build_papers(ROOT)
    if not args.papers_only:
        build_reports(ROOT)
