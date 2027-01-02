# Weekly report contract

Use one UTF-8 file per issue, for example `reports/2027/2027-01-01.md`. The first line must be exactly the following H1 with the issue date substituted.

```markdown
# WTR37DB9A5C143E 强耦合变分同化文献周报｜2027-01-01
```

Follow with a blank line, the complete review, and the archive and feed links. Use Markdown links with absolute HTTPS targets. Raw HTML is escaped. The builder checks the first line, calendar date, directory year and non-empty body before replacing the weekly feed. A same-day correction uses the same path, GUID and publication date. The marker identifies the series, not the issue. Paper-level deduplication across reports remains part of editorial review.

## Recover a missing issue from a trusted email

Use only a verified original message exported outside the repository. The subject and first visible line must match the H1 above without the Markdown prefix. A leading `# ` is also accepted on the body line. The last two links must point to the dated GitHub archive on `main` and the public weekly feed, in that order, as in the [December 27 issue](2026/2026-12-27.md). This check detects missing footers, but cannot prove the report is complete.

```sh
python -m scripts.import_report /private/issue.eml
python -m scripts.import_report /private/issue.eml --write
python scripts/build_feeds.py --reports-only
```

The first command validates without writing. The second creates only a missing Markdown file. The importer prefers inline Markdown, then HTML converted with Pandoc, then plain text. It ignores attachments and rejects changed HTML link targets, test subjects, replies, missing markers and date mismatches. Identical Markdown after line-ending normalization is a no-op even with a new Message-ID. Different Markdown for the same date, including formatting differences between HTML and Markdown, requires review. It never overwrites the archive.

Review the recovered Markdown and XML locally. Never commit an email, headers or credentials. Only an approved Markdown change on `main` starts the normal weekly workflow. This recovery command neither monitors Gmail nor commits, pushes or sends anything.
