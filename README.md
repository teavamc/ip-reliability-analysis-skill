# IP Reliability Analysis Skill

A local network check for AI tooling. See which public egress routes your process uses, how often they switch, and how long anonymous service endpoints take to respond. Generates a standalone HTML report. **No API key, account login, IP reputation API, or Python dependencies.**

在要检测的电脑上跑，沿用当前网络和代理，生成红白 HTML 报告，默认英文，可切中文。看出口是否切换、入口是否可达，以及哪一轮变慢。

## Run

Requires Python 3.9+ and system `curl`. Run from the repository root:

```sh
python3 scripts/ip_score.py --live
```

Open `ip-health.html` locally. On Windows use `py -3` if that is how Python is installed. For a quick check, add `--rounds 3`; the default is 20 rounds per main endpoint. Use `--output another-report.html` if a report already exists. Exit code 2 means none of the main endpoints returned an expected response; the report is still written.

For a quick check in Windows PowerShell, use the Python launcher and open the report in your default browser. If `quick-check.html` already exists, change the filename in both commands.

~~~powershell
py -3 scripts/ip_score.py --live --rounds 3 --output quick-check.html
Start-Process .\quick-check.html
~~~

## Report preview

![Screenshot of the English offline demo report showing egress routes, latency, and AI endpoint results](docs/report-preview.png)

[Download the complete HTML example](demo.html) and open it in a browser. The example is generated offline from synthetic data and marked as a demo. The report opens in English; use the top-right button to switch to Simplified Chinese.

| Section | What it shows |
| --- | --- |
| Route and IP switching | A/B exit labels, primary share, and changes between adjacent successful trace samples. |
| Network performance | Four latency lines, expected response rate, median, P95, maximum, and timeouts. |
| Exit comparison | Which detection endpoints saw each exit, and per-exit ChatGPT trace latency. |
| AI product endpoints | Anonymous HTTP response and time to first byte for Gemini, ChatGPT, Codex, and Claude. |
| Details and rerun | Per-request evidence and a copyable prompt for your Agent Harness. |

Regenerate the offline preview with `python3 scripts/ip_score.py --demo --output demo-local.html`.

## What it tests and what it doesn't

Anonymous GET requests go to ChatGPT and Cloudflare trace pages, the OpenAI and Codex model endpoints, and the AI product URLs listed above. It does not follow redirects or use cookies or authorization headers. It stops requests to a host when it observes a 403 or 429. This measures the route of the process running it, which can differ from your browser or cloud runner.

A 401 from a model endpoint is an expected anonymous response. It does **not** verify sign-in, model access, or whether a real task works. The report does not infer geolocation, residential status, reputation, or bans. It does not perform ICMP probes. Only anonymized exit labels are written to the report, and reports are not uploaded by the skill.

## Use with an agent

Give your agent [SKILL.md](SKILL.md) from the checked-out repository. Run it on the device you want to measure, not in a remote agent environment unless that is the network you want tested.

Run the offline test suite with `python3 -m unittest discover -s tests -v`.
