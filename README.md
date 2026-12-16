# jwvakanajs

Automation shell for a private NSE F&O research and paper-trading project.

This public repository holds only:
- `.github/workflows/` - the scheduled and on-demand jobs (read-only market data, paper trading, reports);
- `tools/` - small helpers (data encryption, release storage, linking the private core);
- `data/` - market data, **encrypted** (unreadable without the project's key);
- `research_public/` - pre-registered studies that failed and were killed.

The strategy code, tests, configuration and results are private. Each job links them at run time
(`tools/core.sh`). There is no order-placement code anywhere: market data is read-only and all trading is on paper.
