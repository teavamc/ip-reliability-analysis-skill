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
        return ("192.0.2.42", "Demo fixture; no network", 24, 3, "Synthetic score", {})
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
        meta = {}
        for label, field in (("country", "countryCode"), ("network", "usageType"), ("last", "lastReportedAt")):
            item = data.get(field)
            if isinstance(item, str) and item.strip():
                meta[label] = item.strip()[:120]
        return (ip, source, score, reports, "AbuseIPDB · last 30 days", meta)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return (ip, source, None, None, "AbuseIPDB: " + failure(exc))

def render(result, reveal=False, demo=False):
    ip, source, score, reports, status, *optional = result
    meta = optional[0] if optional else {}
    now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    def esc(value):
        return html.escape(str(value))
    def missing(label="Not available"):
        return f'<span class="skeleton" aria-hidden="true"></span><span class="missing">{esc(label)}</span>'
    def value(x):
        return esc(x) if x is not None and x != "" else missing()
    def rows(items):
        return "".join(f"<dt>{esc(k)}</dt><dd>{v}</dd>" for k, v in items)
    if score is None:
        conclusion = "Reputation could not be assessed"
        summary = "No score was returned. Missing evidence is not a score of zero."
        followup = "Review the lookup status. Run the reputation check with an authorized key if it was not requested or configured."
    elif score == 0:
        conclusion = "Provider returned an abuse score of zero"
        summary = "A zero from this source does not certify safety or decide whether a service will accept the IP."
        followup = "Use another independently verified signal if you need to make a consequential decision."
    else:
        conclusion = "Provider returned a non-zero abuse score"
        summary = "Read the score together with the report count and date. It is a provider signal, not a verdict about the current operator."
        followup = "Check the latest report date before drawing a conclusion. Shared or reassigned addresses can reflect earlier users."
    scope = rows((
        ("Address", esc(masked(ip, reveal)) if ip else missing("Not detected")),
        ("IP version", f"IPv{ipaddress.ip_address(ip).version}" if ip else missing()),
        ("Address source", esc(source)),
        ("Country", value(meta.get("country"))),
        ("Network type", value(meta.get("network"))),
        ("Generated (UTC)", esc(now)),
    ))
    evidence = rows((
        ("Reputation source / status", esc(status)),
        ("Lookback", "30 days (scenario)" if demo else ("30 days (requested)" if score is not None else missing("No result"))),
        ("Most recent report", value(meta.get("last"))),
    ))
    unmeasured = rows((k, missing("Not measured in this version")) for k in (
        "Routing / ASN", "Latency and packet loss", "Multi-run egress stability", "Cross-provider comparison",
    ))
    score_content = missing("No score") if score is None else f'{score}<small> / 100</small><meter aria-label="Provider-reported abuse score" min="0" max="100" value="{score}">{score}</meter>'
    count_content = missing("No count") if reports is None else str(reports)
    mode = "DEMO · Synthetic data · No network" if demo else "Live · Recorded observations"
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>IP Reliability Report</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#f4f6fa;color:#182538;font:16px/1.55 system-ui,sans-serif}}
main{{width:min(calc(100% - 36px),1000px);margin:48px auto}}h1{{font-size:clamp(36px,6vw,64px);letter-spacing:-.05em;line-height:1.05;margin:.2em 0 .3em}}h2{{font-size:22px;line-height:1.3;margin:0 0 .7em}}p{{margin:.4em 0;color:#455671}}
.kicker{{font-size:13px;font-weight:750;letter-spacing:.12em;text-transform:uppercase;color:#365485}}
.hero,.card{{padding:26px;border:1px solid #dbe4f0;border-radius:18px;background:#fff}}
.hero{{background:linear-gradient(145deg,#edf3ff,#fff 78%);margin-bottom:16px}}.hero>p{{max-width:66ch}}
.grid{{display:grid;grid-template-columns:1fr 1fr;gap:16px}}.wide{{grid-column:1/-1}}
.metrics{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin:14px 0}}
.tile{{background:#f3f6fb;border-radius:12px;padding:16px;min-width:0}}.tile span:first-child{{display:block;color:#455671;font-size:13px}}.tile strong{{display:block;font-size:28px;margin-top:6px}}.tile small{{font-size:14px;color:#455671}}
meter{{width:100%;height:9px;display:block;margin-top:8px;accent-color:#365485}}
dl{{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.15fr);margin:0;gap:0}}
dt,dd{{padding:10px 0;margin:0;border-bottom:1px solid #e7edf4;overflow-wrap:anywhere}}dt{{font-weight:620;padding-right:10px}}dd{{color:#455671}}
.skeleton{{display:inline-block;width:48px;height:9px;border-radius:20px;background:#e0e7f1;margin-right:8px;vertical-align:middle}}.missing{{font:500 13px/1.4 system-ui,sans-serif;color:#53637b}}
@media(max-width:680px){{main{{margin:18px auto}}.grid{{grid-template-columns:1fr}}.hero,.card{{padding:19px}}}}
</style></head><body><main>
<header class="hero"><div class="kicker">{mode}</div><h1>IP Reliability Report</h1>
<h2>{conclusion}</h2><p>{summary}</p></header>
<div class="grid">
<section class="card"><h2>01 · Address and network context</h2><dl>{scope}</dl></section>
<section class="card"><h2>02 · Reputation evidence</h2><div class="metrics">
<div class="tile"><span>Abuse confidence</span><strong>{score_content}</strong></div>
<div class="tile"><span>Reports in window</span><strong>{count_content}</strong></div></div><dl>{evidence}</dl></section>
<section class="card"><h2>03 · Coverage gaps</h2><p>These placeholder blocks are deliberate. No values were collected.</p><dl>{unmeasured}</dl></section>
<section class="card"><h2>04 · Interpretation &amp; next step</h2><p>{followup}</p>
<p>This report does not establish speed, geographic accuracy, account eligibility, or service availability. Egress IP detection represents the route of the running Python process only.</p></section>
</div></main></body></html>"""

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
