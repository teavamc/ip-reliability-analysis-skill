---
name: ip-reliability-analysis
description: Measure the current device's outbound routes and anonymous AI endpoint connectivity, and generate a self-contained HTML report without API keys. Reports open in English and can switch to Simplified Chinese. Use for 出口 IP 检测, 出口切换, AI 入口连通性, or network latency; not for account eligibility, reputation, or ban prediction.
---

- Run on the device and with the proxy settings the user actually wants measured. Do not silently substitute a cloud host or change proxy settings.
- Use `python3 scripts/ip_score.py --live`. It uses anonymous GETs to the listed first-party endpoints, without login, cookies, API tokens, or reputation APIs. Default: 20 attempts per primary endpoint, 3 seconds between attempts, 9 seconds per attempt. Stops the affected group on HTTP 403 or 429. Reports retain no raw IP by default.
- Run `python3 scripts/ip_score.py --demo --output demo-local.html` for an offline, explicitly synthetic preview. For a live report, do not substitute demo data for blocked or missing checks.
- Keep reports local unless separately asked to share. Give the file path and summarize observed variation, response rates and timing. An expected 401 proves the anonymous endpoint replied, not that the account or model works.
