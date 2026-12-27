# Research Literature RSS

Two feeds for coupled variational data assimilation research:

- `papers.xml`: daily newly discovered papers.
- `reports.xml`: weekly deep-dive reports saved as Markdown in `reports/`.

## Setup

1. Enable GitHub Actions workflows (if prompted).
2. In **Settings → Pages**, choose **Deploy from a branch**, branch `main`, folder `/docs`.
3. Run **Collect literature and publish feeds** manually in Actions once.
4. Subscribe to `https://rinstopeng.github.io/research-literature-rss/papers.xml` and `/reports.xml` after Pages deployment.

The weekly ChatGPT scheduled task is **not yet connected** to this repository. Save an approved Markdown report to `reports/YYYY/YYYY-MM-DD.md` to publish it automatically on the next workflow run.

See `config/queries.json` for search queries. Sources: arXiv API and Crossref REST API. Collection does not imply full-text review or validation of paper relevance.
