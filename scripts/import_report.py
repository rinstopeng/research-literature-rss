"""Recover a report from a trusted local .eml. Never poll Gmail or send mail."""
import argparse
import os
import re
import subprocess
from email import policy
from email.parser import BytesParser
from html.parser import HTMLParser
from pathlib import Path
from tempfile import TemporaryDirectory

from .build_feeds import ARCHIVE, BASE, PREFIX, ROOT, render_report, report_path


class Links(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.urls = []
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag == "a" and "href" in dict(attrs):
            self.urls.append(dict(attrs)["href"])


def extract(raw):
    msg = BytesParser(policy=policy.default).parsebytes(raw)
    subject = str(msg.get("Subject", "")).strip()
    match = re.fullmatch(re.escape(PREFIX) + r"([0-9]{4}-[0-9]{2}-[0-9]{2})", subject)
    if len(msg.get_all("Subject", [])) != 1 or not match:
        raise ValueError("Expected one exact production subject (no tests or replies)")
    day = match[1]
    relative = report_path(day)
    part = msg.get_body(preferencelist=("markdown", "html", "plain"))
    if part is None:
        raise ValueError("No inline report")
    body = part.get_content(errors="strict")
    if msg.defects or part.defects:
        raise ValueError("Malformed MIME message")
    original_links = None
    if part.get_content_type() == "text/html":
        original_links = Links(body).urls
        body = subprocess.run(
            ["pandoc", "--sandbox", "-f", "html", "-t", "gfm-raw_html", "--wrap=none"],
            input=body, encoding="utf-8", capture_output=True, timeout=30, check=True,
        ).stdout
    title, _, rest = body.replace("\r\n", "\n").replace("\r", "\n").partition("\n")
    if title.removeprefix("# ") != subject:
        raise ValueError("First line must match the subject")
    source = f"# {subject}\n" + rest.rstrip("\n") + "\n"
    html = render_report(source, day)
    urls = Links(html).urls
    if original_links is not None and urls != original_links:
        raise ValueError("HTML conversion changed links. Review the source manually")
    # The scheduled report ends with these two links. Reject clipped notifications.
    footer = [ARCHIVE + relative.as_posix(), BASE + "reports.xml"]
    if urls[-2:] != footer or not rest.strip().rpartition("\n")[0].strip():
        raise ValueError("Missing report body or canonical archive/RSS footer")
    return relative, source


def import_report(raw, root, *, write=False):
    relative, source = extract(raw)
    path = root / relative
    if path.exists():
        if path.read_text(encoding="utf-8").rstrip("\n") == source.rstrip("\n"):
            return "unchanged", relative
        raise ValueError(f"Conflicting edition of {relative}. Archive left untouched")
    if not write:
        return "would create", relative
    path.parent.mkdir(parents=True, exist_ok=True)
    # Publish a complete file without replacing a concurrent writer's edition.
    with TemporaryDirectory(dir=path.parent) as tmp:
        pending = Path(tmp) / "report"
        pending.write_bytes(source.encode("utf-8"))
        os.link(pending, path)
    return "created", relative


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("message", type=Path)
    parser.add_argument("--write", action="store_true", help="create missing Markdown only")
    args = parser.parse_args()
    try:
        print(*import_report(args.message.read_bytes(), ROOT, write=args.write))
    except (ValueError, OSError, subprocess.SubprocessError, LookupError) as exc:
        parser.exit(1, f"Import stopped: {exc}\n")
