---
name: ip-score
description: Check a user-authorized public IP or current process egress for reported abuse reputation and produce a standalone HTML report. Use for IP score or egress reputation checks, not access control or service eligibility tests.
---

1. Use `scripts/ip_score.py` from this skill's root. Use `--demo` for offline verification.
2. For an authorized live run, state which services receive the IP. `--live` without `--ip` detects this process's egress via ipify. Add `--reputation` only when requested or authorized; this sends the IP to AbuseIPDB and requires the existing `ABUSEIPDB_API_KEY` environment variable. Do not request the key in chat or print it.
3. Use `--output` with an approved local path. Keep default masking unless the user requests a full address. Treat status 2 as incomplete; do not infer a low score from missing data or retry through other services.
4. Share the local report path and summarize source, time window, and limitations. Do not upload live reports or alter network settings.
