# IP Reliability Analysis Skill

A Python CLI and reusable Agent Skill for public IP reputation checks, abuse score lookups, and outbound (egress) IP diagnostics. It generates a standalone HTML report with a masked address, provider score, report count, and source status.

中文：检测公网出口 IP、查询 AbuseIPDB IP 信誉分，并生成本地 HTML 报告。适合 Codex 或支持 `SKILL.md` 的 Agent Harness。欢迎提 Issue 或 PR，示例请用模拟或已遮盖的地址。

## One-command run

From the checked-out repository (Python 3.9+, no packages required):

```sh
python3 scripts/ip_score.py --live --reputation
```

Set `ABUSEIPDB_API_KEY` in your environment first to get a score. On Windows, replace `python3` with `py -3` if needed. Open `ip-score-report.html` after the command finishes. Exit code 2 means a requested check was unavailable; the report still contains its status. Exit code 0 with `--live` alone only means IP detection succeeded.

- Offline preview: `python3 scripts/ip_score.py --demo --output demo.html`.
- Detect egress only: `python3 scripts/ip_score.py --live`.
- Check an IP you manage: add `--ip YOUR_PUBLIC_IP` to the one-command run. This skips ipify.
- Live auto-detection queries [ipify](https://www.ipify.org/). `--reputation` sends the selected IP to [AbuseIPDB](https://docs.abuseipdb.com/). No upload of reports and no third-party lookup in demo mode. The report masks IPs by default; `--show-ip` is opt-in.
- A score is a provider's 30-day signal, not a guarantee. Unknown is never treated as zero. A test reflects the network route of the process running it, not necessarily your browser's route.

## Report preview

![Example HTML report showing a masked IP, abuse score, report count, source and timestamp](docs/report-preview.svg)

Shown with synthetic data. To see the actual output, [download the offline example](demo.html) and open it in your browser.

## Use with Codex or another agent

Clone or download the repository. Give your agent [SKILL.md](SKILL.md) together with `scripts/ip_score.py` (or point it at the whole repository). In a skill-aware harness, install the folder using that harness's usual skill mechanism and select `ip-reliability-analysis`.

> Read `SKILL.md` and use `ip-reliability-analysis` to generate a local HTML report. Start with `--demo`; use live third-party lookups only if I authorize them. Keep the IP masked and do not upload the report.

### What does the score measure?

It is the provider's reported abuse confidence (0–100), not a universal reliability, network speed, VPN detection, or service-eligibility score. Without a live reputation lookup the score is unknown. A zero is not a safety certification.

The example and the runner contain no traffic captured from a real machine.
