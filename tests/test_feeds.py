"""Offline regression tests. All writes go to disposable repositories."""
import json
import re
import shutil
import subprocess
import sys
import unittest
from email.message import EmailMessage
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

from scripts import build_feeds as feeds
from scripts.import_report import Links, import_report

ROOT = Path(__file__).resolve().parents[1]
MARKER = "WTR37DB9A5C143E"
DAY = "2026-12-27"
TITLE = MARKER + " 强耦合变分同化文献周报｜" + DAY
GUID = "reports/2026/2026-12-27.md"
ARCHIVE = "https://github.com/rinstopeng/research-literature-rss/blob/main/" + GUID
RSS = "https://rinstopeng.github.io/research-literature-rss/reports.xml"
ENCODED = "{http://purl.org/rss/1.0/modules/content/}encoded"
URL = "https://example.org/article?a=1&b=2#results"
FOOTER = f"[周报归档]({ARCHIVE}) · [RSS 订阅]({RSS})"
BODY = ("正文" * 3100 + "\n\n第二段 & 2 < 3\n下一行\n\n"
        f"[结论]({URL})\n\n全文末尾\n\n{FOOTER}\n")


def email(body=TITLE + "\n\n" + BODY, subject=TITLE, subtype="plain"):
    msg = EmailMessage()
    msg["Subject"] = subject
    msg.set_content(body, subtype=subtype, charset="utf-8", cte="base64")
    return msg


class FeedTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.report = self.root / GUID
        self.xml = self.root / "docs/reports.xml"
        self.papers = self.root / "docs/papers.xml"
        self.db = self.root / "data/papers.json"
        for path in (self.report, self.xml, self.db):
            path.parent.mkdir(exist_ok=True, parents=True)
        self.script = self.root / "scripts/build_feeds.py"
        self.script.parent.mkdir()
        shutil.copyfile(ROOT / "scripts/build_feeds.py", self.script)

    def build(self, option="--reports-only"):
        subprocess.run([sys.executable, str(self.script), option], check=True,
                       capture_output=True, cwd=self.root)

    def item(self):
        items = ET.parse(self.xml).findall("channel/item")
        self.assertEqual(len(items), 1)
        item = items[0]
        self.assertEqual(item.findtext("title"), TITLE)
        self.assertEqual(item.findtext("guid"), GUID)
        self.assertEqual(item.find("guid").get("isPermaLink"), "false")
        self.assertEqual(item.findtext("pubDate"), "Sun, 27 Dec 2026 15:00:00 +0800")
        self.assertEqual(item.findtext("link"), ARCHIVE)
        html = item.findtext("description")
        self.assertEqual(html, item.findtext(ENCODED))
        self.assertTrue(html.startswith(f"<h1>{TITLE}</h1>"))
        self.assertEqual(html.count(MARKER), 1)
        return html

    def test_real_archive_to_last_link(self):
        source = (ROOT / GUID).read_text(encoding="utf-8")
        self.assertEqual(source.splitlines()[0], "# " + TITLE)
        self.report.write_text(source, encoding="utf-8")
        self.build()
        html = self.item()
        self.assertIn("<table>", html)
        self.assertIn("六、检索与去重记录", html)
        self.assertIn("保留在历史版本中。", html)
        links = re.findall(r"\]\((https?://[^)]+)\)", source)
        self.assertGreater(len(links), 2)
        self.assertEqual(Links(html).urls, links)
        self.assertEqual(links[-2:], [ARCHIVE, RSS])

    def test_january_report_includes_originally_truncated_sections(self):
        day = "2027-01-01"
        relative = feeds.report_path(day)
        source = (ROOT / relative).read_text(encoding="utf-8")
        path = self.root / relative
        path.parent.mkdir(parents=True)
        path.write_text(source, encoding="utf-8")
        self.build()
        item = ET.parse(self.xml).find("channel/item")
        html = item.findtext("description")
        self.assertEqual(item.findtext("title"), feeds.PREFIX + day)
        self.assertEqual(item.findtext("guid"), relative.as_posix())
        self.assertEqual(html, item.findtext(ENCODED))
        self.assertEqual(html, feeds.render_report(source, day))
        self.assertIn("<h2>四、对工程强耦合4D-Var的启示</h2>", html)
        self.assertIn("<h2>五、检索与去重说明</h2>", html)
        self.assertIn("此前PlaSTiC、LI2WRFDA、MARINADE等不再重复。", html)
        self.assertEqual(Links(html).urls, re.findall(r"\]\((https?://[^)]+)\)", source))
        self.assertEqual(Links(html).urls[-2:], [feeds.ARCHIVE + relative.as_posix(), RSS])

    def test_mail_markdown_rss_full_text_and_replay(self):
        msg = email()
        msg.add_attachment(b"do not archive", maintype="text", subtype="plain",
                           filename="note.txt")
        raw = msg.as_bytes()
        self.assertEqual(import_report(raw, self.root)[0], "would create")
        self.assertFalse(self.report.exists())
        self.assertEqual(import_report(raw, self.root, write=True)[0], "created")
        self.assertEqual(self.report.read_text(encoding="utf-8"), "# " + TITLE + "\n\n" + BODY)
        self.build()
        html = self.item()
        self.assertIn("正文" * 3100, html)
        self.assertIn("<p>第二段 &amp; 2 &lt; 3<br />\n下一行</p>", html)
        self.assertIn("全文末尾", html)
        self.assertEqual(Links(html).urls, [URL, ARCHIVE, RSS])
        before = self.xml.read_bytes()
        msg["Message-ID"] = "<new-id@example.org>"
        self.assertEqual(import_report(msg.as_bytes(), self.root, write=True)[0], "unchanged")
        self.build()
        self.assertEqual(self.xml.read_bytes(), before)

    def test_replay_preserves_previous_build_time(self):
        self.report.write_text("# " + TITLE + "\n\n正文", encoding="utf-8")
        self.build()
        dated = re.sub(b"<lastBuildDate>.*?</lastBuildDate>",
                       b"<lastBuildDate>Fri, 25 Dec 2026 00:00:00 +0000</lastBuildDate>",
                       self.xml.read_bytes())
        self.xml.write_bytes(dated)
        self.build()
        self.assertEqual(self.xml.read_bytes(), dated)

    def test_same_day_conflict_requires_manual_revision(self):
        import_report(email().as_bytes(), self.root, write=True)
        old = self.report.read_bytes()
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            import_report(email(TITLE + "\n修订\n" + BODY).as_bytes(), self.root, write=True)
        self.assertEqual(self.report.read_bytes(), old)
        self.report.write_text("# " + TITLE + "\n\n人工修订", encoding="utf-8")
        self.build()
        self.assertIn("人工修订", self.item())

    def test_wrong_or_incomplete_mail_never_creates_file(self):
        for msg in [email(subject=TITLE + "【测试】"), email(subject="Re: " + TITLE),
                    email(subject=TITLE.replace(MARKER, "")), email("无标记\n" + BODY),
                    email(TITLE.replace(DAY, "2026-12-28") + "\n" + BODY),
                    email(TITLE + "\n通知摘要"), email(TITLE + "\n" + FOOTER),
                    email(subject=TITLE.replace(DAY, "2026-02-30"))]:
            with self.subTest(subject=str(msg["Subject"])), self.assertRaises(ValueError):
                import_report(msg.as_bytes(), self.root, write=True)
        self.assertEqual(list(self.root.rglob("*.md")), [])

    @unittest.skipUnless(shutil.which("pandoc"), "HTML recovery requires Pandoc")
    def test_html_alternative_uses_body_links_and_table(self):
        msg = email("Notification only")
        msg.add_alternative(
            f"<h1>{TITLE}</h1><p>首段</p><p>次段</p>"
            "<table><tr><th>误差</th></tr><tr><td>0.145</td></tr></table>"
            '<p><a href="https://example.org/article?a=1&amp;b=2#results">论文</a></p>'
            f'<p><a href="{ARCHIVE}">归档</a> · <a href="{RSS}">RSS</a></p>',
            subtype="html")
        import_report(msg.as_bytes(), self.root, write=True)
        self.build()
        html = self.item()
        self.assertIn("<p>首段</p>\n<p>次段</p>", html)
        self.assertIn("<table>", html)
        self.assertIn("0.145", html)
        self.assertEqual(Links(html).urls, [URL, ARCHIVE, RSS])

    def test_unsafe_markup_and_bare_links(self):
        self.report.write_text("# " + TITLE + "\n\n<script>alert(1)</script>\n\n"
                               "[bad](javascript:alert)\n\nhttps://doi.org/10.1000/demo",
                               encoding="utf-8")
        self.build()
        html = self.item()
        self.assertNotIn("<script", html)
        self.assertEqual(Links(html).urls, ["https://doi.org/10.1000/demo"])

    def test_wrong_archive_fails_without_replacing_feed(self):
        self.xml.write_bytes(b"previous")
        for header in ["# " + TITLE.replace(MARKER, ""), "# " + TITLE + "【测试】",
                       "# " + TITLE.replace(DAY, "2026-12-28"), "# " + TITLE + MARKER]:
            self.report.write_text(header + "\n\n正文", encoding="utf-8")
            with self.assertRaises(ValueError):
                feeds.build_reports(self.root)
            self.assertEqual(self.xml.read_bytes(), b"previous")

    def test_report_only_does_not_even_read_daily_data(self):
        self.db.write_bytes(b"deliberately invalid JSON")
        self.papers.write_bytes(b"daily snapshot")
        self.report.write_text("# " + TITLE + "\n\n本期正文", encoding="utf-8")
        self.build()
        self.assertEqual(self.db.read_bytes(), b"deliberately invalid JSON")
        self.assertEqual(self.papers.read_bytes(), b"daily snapshot")

    def test_new_year_is_a_new_item_with_no_duplicate_date(self):
        first = email("# " + TITLE + "\n\n" + BODY, subtype="markdown")
        import_report(first.as_bytes(), self.root, write=True)
        day = "2027-01-01"
        second = TITLE.replace(DAY, day)
        body = BODY.replace("2026/" + DAY, "2027/" + day)
        import_report(email(second + "\n" + body, second).as_bytes(), self.root, write=True)
        self.build()
        self.assertEqual([item.findtext("guid") for item in ET.parse(self.xml).findall("channel/item")],
                         ["reports/2027/2027-01-01.md", GUID])
        before = self.xml.read_bytes()
        shutil.copyfile(self.report, self.root / "reports/2027/2026-12-27.md")
        with self.assertRaisesRegex(ValueError, "Wrong year"):
            feeds.build_reports(self.root)
        self.assertEqual(self.xml.read_bytes(), before)

    def test_daily_without_weekly_packages_or_valid_report(self):
        self.report.write_bytes(b"invalid report")
        self.xml.write_bytes(b"weekly snapshot")
        rows = [dict(title=str(i), id=f"paper:{i}", url=URL, abstract="X" * 1300,
                     discovered=f"2026-01-01T00:{i//60:02}:{i%60:02}Z", source="S", doi="D")
                for i in range(101)]
        self.db.write_text(json.dumps(rows), encoding="utf-8")
        subprocess.run([sys.executable, "-I", "-S", str(self.script), "--papers-only"],
                       check=True, capture_output=True)
        items = ET.parse(self.papers).findall("channel/item")
        self.assertEqual([i.findtext("guid") for i in items],
                         [f"paper:{i}" for i in range(100, 0, -1)])
        self.assertEqual(items[0].findtext("description"), "X" * 1200 + "\nSource: S; DOI: D")
        self.assertEqual(self.xml.read_bytes(), b"weekly snapshot")
