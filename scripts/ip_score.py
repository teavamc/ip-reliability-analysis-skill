#!/usr/bin/env python3
"""Report public egress IP and a provider-reported abuse score."""
import argparse
import datetime as dt
import html
import ipaddress
import json
import os
from pathlib import Path
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def get_json(url, headers=None):
    request = Request(url, headers={"Accept": "application/json", **(headers or {})})
    with build_opener(NoRedirect()).open(request, timeout=8) as response:
        payload = response.read(65537)
        if len(payload) > 65536:
            raise ValueError("provider response exceeds size cap")
        data = json.loads(payload)
        if not isinstance(data, dict):
            raise ValueError("invalid provider response")
        return data

def public_ip(text):
    ip = ipaddress.ip_address(text)
    if not ip.is_global or ip.is_multicast:
        raise ValueError("not a public unicast IP")
    return str(ip)

def masked(ip, reveal):
    if not ip or reveal:
        return ip or "Unknown"
    value = ipaddress.ip_address(ip)
    if value.version == 4:
        return ip.rsplit(".", 1)[0] + ".x"
    return ipaddress.ip_network(ip + "/48", strict=False).with_prefixlen + " (masked)"

def failure(exc):
    if isinstance(exc, HTTPError):
        return f"HTTP {exc.code}"
    if isinstance(exc, (TimeoutError, URLError)):
        return "Connection failed or timed out"
    return "Unexpected provider response"

def collect(args, fetch=get_json, getenv=os.getenv):
    if args.demo:
        return ("192.0.2.42", "Demo fixture; no network", 24, 3, "Synthetic score")
    try:
        ip = args.ip or public_ip(fetch("https://api64.ipify.org?format=json")["ip"])
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return (None, "ipify: " + failure(exc), None, None, "Not checked")
    source = "User-supplied IP" if args.ip else "ipify: IP seen from this process"
    if not args.reputation:
        return (ip, source, None, None, "Not requested")
    key = getenv("ABUSEIPDB_API_KEY")
    if not key:
        return (ip, source, None, None, "Missing ABUSEIPDB_API_KEY")
    try:
        data = fetch(
            "https://api.abuseipdb.com/api/v2/check?" +
            urlencode({"ipAddress": ip, "maxAgeInDays": 30}),
            {"Key": key},
        )["data"]
        score, reports = data["abuseConfidenceScore"], data["totalReports"]
        if type(score) is not int or not 0 <= score <= 100 or type(reports) is not int or reports < 0:
            raise ValueError("invalid score")
        return (ip, source, score, reports, "AbuseIPDB · last 30 days")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return (ip, source, None, None, "AbuseIPDB: " + failure(exc))

def render(result, reveal=False, demo=False):
    ip, source, score, reports, status = result
    now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    score_text = "Unknown" if score is None else f"{score}/100"
    rows = (
        ("Mode", "DEMO · synthetic only" if demo else "LIVE"),
        ("Exit or target IP", masked(ip, reveal)),
        ("IP source", source),
        ("Reported abuse score", score_text),
        ("Report count", "Unknown" if reports is None else str(reports)),
        ("Reputation source / status", status),
        ("Generated (UTC)", now),
    )
    details = "".join(f"<tr><th scope='row'>{html.escape(k)}</th><td>{html.escape(v)}</td></tr>" for k, v in rows)
    return f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>IP Score Report</title>
<style>
body{{background:#f5f7fb;color:#192234;font:16px/1.55 system-ui,sans-serif;margin:0}}
main{{max-width:720px;margin:8vh auto;padding:24px}}h1{{font-size:clamp(32px,8vw,52px);margin:.1em 0}}
table{{border-collapse:collapse;width:100%;background:white;border:1px solid #e0e5ed}}
td,th{{padding:12px;text-align:left;border-bottom:1px solid #e0e5ed;overflow-wrap:anywhere}}
p{{color:#44516c}}
</style><main><p>NETWORK REPUTATION SNAPSHOT</p><h1>IP Score Report</h1>
<table aria-label="Measurement summary">{details}</table>
<p>Higher scores indicate more provider-reported abuse. Zero is not a safety certification.
This does not assess account eligibility, service availability, or all traffic routes.</p></main></html>"""

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--demo", action="store_true", help="offline example with synthetic results")
    mode.add_argument("--live", action="store_true", help="allow the requested external HTTPS lookups")
    parser.add_argument("--ip", help="public IP you manage; skip egress detection")
    parser.add_argument("--reputation", action="store_true", help="send the IP to AbuseIPDB")
    parser.add_argument("--show-ip", action="store_true", help="write the unmasked IP to the local report")
    parser.add_argument("--output", type=Path, default=Path("ip-score-report.html"))
    args = parser.parse_args(argv)
    if args.demo and (args.ip or args.reputation):
        parser.error("--demo cannot be combined with --ip or --reputation")
    if args.ip:
        try:
            args.ip = public_ip(args.ip)
        except ValueError:
            parser.error("--ip must be a public unicast IPv4 or IPv6 address")
    result = collect(args)
    args.output.write_text(render(result, args.show_ip, args.demo), encoding="utf-8")
    print(f"Report written: {args.output}")
    return 2 if not result[0] or (args.reputation and result[2] is None) else 0

if __name__ == "__main__":
    sys.exit(main())
