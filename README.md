# IP Score Skill

A small, harness-friendly CLI that checks a public IP's reported abuse reputation and produces a standalone HTML report. Contributions and bug reports are welcome. Please use synthetic or masked addresses in issues.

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

## Give this to your harness

Point it at [SKILL.md](SKILL.md) together with the repository folder:

> Use the ip-score skill to check my current egress IP and generate an HTML report. Ask before a live third-party lookup if I have not already authorized one. Never upload the report.

The example and the runner contain no traffic captured from a real machine.
