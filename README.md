# Research Literature RSS

- [Daily papers](https://rinstopeng.github.io/research-literature-rss/papers.xml) contain newly discovered metadata. The collector searches arXiv and Crossref using `config/queries.json`. A match does not imply full-text review.
- [Weekly reports](https://rinstopeng.github.io/research-literature-rss/reports.xml) contain the latest 100 dated reports. Both RSS `description` and `content:encoded` carry full HTML, including headings, paragraphs, tables and links. The archive keeps the original Markdown.

## Publication order

The external weekly task should write Markdown to GitHub first, verify publication, then send a copy via Gmail. Its instructions are independent of this repository. No Action reads a mailbox, exports chats or sends mail. A successful repository build alone does not prove public delivery.

1. Read the existing [archive](reports/README.md) and write the approved report to one dated path on `main`. Skip identical content. Review changes before replacing a same-day edition. Use a push that triggers Actions. A push made with a workflow's own `GITHUB_TOKEN` does not trigger the push workflow.
2. **Build weekly reports** tests and rebuilds only `docs/reports.xml`. The GUID stays equal to the Markdown path. Replaying an unchanged build leaves the file and build time untouched. Some readers cache old content for a stable GUID.
3. Check that the public feed matches the expected edition, including its date, full body, final links and GUID. If publication is pending or failed, record that status and avoid sending a success notice.
4. Mail delivery belongs to the external task. Before a retry, search Sent for the exact recipient and exact marked subject including date. Compare the full subject, excluding test messages, replies and forwards. If the send result is uncertain, reconcile Sent before retrying. This repository cannot enforce exactly-once Gmail delivery.

**Collect literature and publish feeds** still runs daily at 00:17 UTC, on demand and on collector/configuration changes. It installs only `requirements-daily.txt`, collects papers and writes only the paper database and feed. Report-only changes do not run the collector. The two writers share a concurrency group and check out current `main`. If a concurrent external edit prevents a push, rerun the affected workflow on the latest revision. Never force-push generated output.

## Pages publication

The repository retains its existing Pages publication from `main` and `docs/`. Check the Pages deployment result and public XML after each report update. GitHub documents that [branch-based Pages builds are not triggered by a workflow token push](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site#troubleshooting-publishing-from-a-branch). If a builder commit does not start a Pages deployment, publish the generated feed with an ordinary authorized push, or configure explicit Pages deployment from Actions. Do not send a success notice until the public feed matches the committed report. Do not enable two deployment mechanisms at once.

## Local checks (Python 3.11+)

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python scripts/build_feeds.py --reports-only
git diff --check
```

Tests use temporary directories and do not contact GitHub, Gmail or literature sources. HTML mail recovery requires Pandoc with `--sandbox` support, tested with 3.1.11.1. Only that test is skipped if Pandoc is absent. The default builder without options regenerates both feeds from local data. Use `--papers-only` for the daily feed alone. Neither builder command runs the collector or publishes anything.
