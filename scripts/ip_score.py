#!/usr/bin/env python3
import argparse
import concurrent.futures
import datetime as dt
import html
import ipaddress
import json
import re
import math
import os
from pathlib import Path
import shutil
import statistics
import subprocess
import sys
import time
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
TARGETS = (
    ("ChatGPT 检测页", "https://chatgpt.com/cdn-cgi/trace", 200, True),
    ("Cloudflare", "https://www.cloudflare.com/cdn-cgi/trace", 200, True),
    ("OpenAI API", "https://api.openai.com/v1/models", 401, False),
    ("Codex", "https://chatgpt.com/backend-api/codex/models", 401, False),
)
PRODUCTS = (
    ("Gemini", "https://gemini.google.com/", 200, False),
    ("ChatGPT", "https://chatgpt.com/", 200, False),
    TARGETS[3],
    ("Claude", "https://claude.ai/", 200, False),
)
COLORS = ("#bd1031", "#f36a59", "#751539", "#8a696e")
RULE = """在你实际想测的设备和代理环境运行：
python3 scripts/ip_score.py --live --output ip-health.html

不改设备或代理设置，不带登录凭证，不跟随跳转。
每个主要入口最多 20 次，间隔 3 秒，单次超时 9 秒；403 或 429 停止该组。
401 对模型列表是预期匿名响应，不代表登录、调用模型或 Codex 任务已通过。
仅从 trace 识别出口；无法观测的 IP、风险和真实产品体验留空，不沿用旧数据。"""

def extract_ip(body):
    for line in body.splitlines():
        if line.startswith("ip="):
            try:
                value = ipaddress.ip_address(line[3:].strip())
                return str(value) if value.is_global else None
            except ValueError:
                return None
    return None

def probe(target, runner=subprocess.run):
    _, url, _, trace = target
    sink = "-" if trace else os.devnull
    cmd = ["curl", "-q", "-sS", "--proto", "=https", "--connect-timeout", "5",
           "--max-time", "9", "--max-filesize", "2097152", "-o", sink,
           "-w", "\n%{http_code} %{time_starttransfer} %{time_total}", url]
    try:
        result = runner(cmd, capture_output=True, text=True, errors="replace", timeout=11)
        body, _, metrics = result.stdout.rpartition("\n")
        status, first, total = metrics.split()
        status = int(status)
        return (status, round(float(first) * 1000) if status else None,
                round(float(total) * 1000), extract_ip(body) if trace and status == 200 else None,
                "超时" if result.returncode == 28 else ("传输未完成" if result.returncode else ""))
    except subprocess.TimeoutExpired:
        return 0, None, None, None, "超时"
    except ValueError:
        return 0, None, None, None, "无有效响应"

def group(target, attempts, delay):
    records = []
    for i in range(attempts):
        if i:
            time.sleep(delay)
        records.append(probe(target))
        if records[-1][0] in (403, 429):
            break
    return records

def demo():
    sequence = "BBABAABBBABBBBAAAABB"
    groups = []
    for j, (_, _, status, trace) in enumerate(TARGETS):
        rows = []
        for i, letter in enumerate(sequence):
            first = (520 if letter == "A" else 880) + (i * 97 + j * 53) % 310
            # Standalone fixture uses only documentation-range addresses.
            ip = ("192.0.2.1" if letter == "A" else "192.0.2.2") if j == 0 else ("192.0.2.3" if trace else None)
            rows.append((status, first, first + 36, ip, ""))
        groups.append(rows)
    return groups, [(200, 650, 700, None, ""), (200, 880, 960, None, ""),
                    (401, 990, 1060, None, ""), (403, 730, 800, None, "")]

def expected(row, target):
    return row[0] == target[2] and not row[4] and (not target[3] or bool(row[3]))

def pct(num, den):
    return f"{num / den:.0%}" if den else "未测"

def fmt(value):
    return f"{value:g} ms" if value is not None else "—"

def valid_times(rows, target):
    return [r[1] for r in rows if r[1] is not None and expected(r, target)]

def median(values):
    return statistics.median(values) if values else None

def quantile(values):
    return sorted(values)[math.ceil(.95 * len(values)) - 1] if values else None

def chart(groups):
    traces = [[r[1] if expected(r,t) else None for r in rows] for t, rows in zip(TARGETS, groups)]
    values = [v for row in traces for v in row if v is not None]
    if not values:
        return "<p>没有可绘制的预期响应。</p>"
    top = max(1000, math.ceil(max(values) / 500) * 500)
    count = max(len(row) for row in traces)
    def point(i, v):
        return 55 + i * 880 / max(1, count - 1), 242 - v * 205 / top
    svg = ['<svg id="chart" viewBox="0 0 970 298" role="img" aria-label="各轮首字节耗时折线">']
    for i in range(5):
        tick = top * i / 4
        yy = 242 - i * 205 / 4
        svg.append(f'<path d="M55 {yy}H935" stroke="#ecdcdc"/><text x="49" y="{yy+4}" text-anchor="end" font-size="11">{tick:g}</text>')
    for i in range(count):
        xx, _ = point(i, 0)
        if count <= 20 or not i % 5:
            svg.append(f'<text x="{xx}" y="260" text-anchor="middle" font-size="11">{i+1}</text>')
    svg.append('<text x="495" y="285" text-anchor="middle" font-size="12">各入口的请求序号</text>')
    for target, line, color in zip(TARGETS, traces, COLORS):
        prev = None
        for i, v in enumerate(line):
            if v is None:
                prev = None
                continue
            x, y = point(i, v)
            if prev:
                svg.append(f'<line x1="{prev[0]}" y1="{prev[1]}" x2="{x}" y2="{y}" stroke="{color}" stroke-width="2"/>')
            svg.append(f'<circle cx="{x}" cy="{y}" r="4" fill="{color}" tabindex="0"><title>{target[0]} · 第 {i+1} 轮 · {v} ms</title></circle>')
            prev = (x, y)
    return "".join(svg) + "</svg><div class='legend'>" + "".join(
        f"<b style='--c:{c}'>{t[0]}</b>" for t, c in zip(TARGETS, COLORS)) + "</div>"

def table(heads, rows):
    def cells(tag, values):
        return "".join(f"<{tag}>{html.escape(str(v))}</{tag}>" for v in values)
    return "<div class='scroll'><table><thead><tr>" + cells("th", heads) + "</tr></thead><tbody>" + "".join(
        "<tr>" + cells("td", row) + "</tr>" for row in rows) + "</tbody></table></div>"

def score(row):
    status, first, _, _, err = row
    if not status or err:
        return "未评分"
    return 40 + {200: 40, 401: 10}.get(status, 0) + (
        (20 if first <= 1000 else 10 if first <= 2000 else 0)
        if status in (200, 401) and first is not None else 0)

def report_body(groups, products, synthetic, rounds):
    now = None if synthetic else dt.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M %Z (%z)")
    stamp = f" · {html.escape(now)}" if now else ""
    mapping = {}
    for rows in groups:
        for row in rows:
            if row[3] and row[3] not in mapping:
                mapping[row[3]] = f"出口 {chr(65+len(mapping))}" if len(mapping) < 26 else f"出口 {len(mapping)+1}"
    rows = groups[0]
    primary = [r[3] if expected(r,TARGETS[0]) else None for r in rows]
    distinct = list(dict.fromkeys(ip for ip in primary if ip))
    counts = {ip: primary.count(ip) for ip in distinct}
    main_ip = max(counts, key=counts.get) if counts else None
    valid = sum(counts.values())
    paired = sum(bool(a and b) for a, b in zip(primary, primary[1:]))
    switches = sum(bool(a and b and a != b) for a, b in zip(primary, primary[1:]))
    fast = sum(expected(r,TARGETS[0]) and r[1] is not None and r[1] <= 1000 for r in rows)
    exits = []
    for ip, label in mapping.items():
        times = [r[1] for r in rows if r[3] == ip and expected(r,TARGETS[0]) and r[1] is not None]
        exits.append((label, counts.get(ip,0), sum(r[3] == ip and expected(r,TARGETS[1]) for r in groups[1]),
                      fmt(median(times)), fmt(quantile(times))))
    overview, detail = [], []
    for target, samples in zip(TARGETS, groups):
        good = valid_times(samples, target)
        overview.append((target[0], target[2], f"{len(samples)}/{rounds}", pct(sum(expected(r,target) for r in samples), len(samples)),
                         fmt(median(good)), fmt(quantile(good)), fmt(max(good) if good else None), sum(r[4]=="超时" for r in samples)))
        for i, (status, first, total, ip, note) in enumerate(samples, 1):
            detail.append((target[0], i, status or "无响应", fmt(first), fmt(total), mapping.get(ip, "—"), note or "—"))
    prod = [(t[0], r[0] or "无响应", fmt(r[1]), score(r)) for t,r in zip(PRODUCTS,products)]
    status = "模拟示例 · 非实测" if synthetic else "本次运行环境 · 匿名实测"
    topology = f"{len(distinct)} 个可观测出口" if distinct else "出口未取得"
    track = "".join(f'<b class="{"B" if ip != main_ip else ""}" title="第 {i} 轮">{mapping.get(ip,"—").split()[-1]}</b>' for i,ip in enumerate(primary,1))
    hero = """<svg viewBox="0 0 370 215" role="img" aria-label="出口拓扑示意">
    <defs><pattern id="grid" width="16" height="16" patternUnits="userSpaceOnUse"><path d="M16 0H0V16" fill="none" stroke="#fff" opacity=".13"/></pattern></defs>
    <rect x="18" y="20" width="330" height="175" rx="16" fill="url(#grid)" stroke="#fff" stroke-opacity=".35"/>
    <path d="M96 109H177C213 109 201 65 243 65H288M177 109C213 109 201 153 243 153H288" fill="none" stroke="#fff" stroke-opacity=".85" stroke-width="2" stroke-dasharray="5 6"/>
    <g fill="#ffe7e3"><circle cx="177" cy="109" r="6"/><circle cx="288" cy="65" r="9"/><circle cx="288" cy="153" r="9"/></g>
    <rect x="54" y="90" width="42" height="30" rx="4" fill="none" stroke="#fff" stroke-width="2"/><path d="M65 127h20" stroke="#fff" stroke-width="2"/></svg>"""
    labels = ", ".join(mapping[ip] for ip in distinct) or "—"
    return f"""<nav><b>IP 安全性检测</b><div class="row"><a href="#samples">样本明细</a><a href="#review">复测指令</a><button type="button" data-language>English</button></div></nav>
<header><div><small>{status}{stamp}</small><h1>一台设备，<br>{topology}</h1><p>看出口有没有切换、AI 入口通不通、慢在哪一轮。</p></div>{hero}</header>
<div class="metrics"><div>ChatGPT 检测页出口数<b>{len(distinct) if valid else "—"}</b></div><div>主出口占比<b>{pct(counts.get(main_ip,0),valid)}</b></div><div>相邻有效轮次切换<b>{switches if paired else "—"}</b></div><div>首字节中位数<b>{fmt(median(valid_times(rows,TARGETS[0])))}</b></div></div>
<section><h2><em>01</em>出口结构 · 请求从哪儿出去？</h2><div class="flow"><span>当前运行设备</span><em>→</em><span>沿用当前网络 / 代理<small>代理配置未读取</small></span><em>→</em><span>{labels}<small>由 ChatGPT trace 观察</small></span></div>
<p>相邻两轮均取得出口才纳入切换计算，可比较 {paired} 对。路径图是示意，不推断中间网络拓扑。</p><div class="track">{track}</div></section>
<section><h2><em>02</em>网络表现 · 慢在哪一轮？</h2><p>ChatGPT 检测页：1 秒内预期响应 {pct(fast,len(rows))}。曲线只画预期响应的首字节耗时，失败或未跑的轮次不补点。</p><div class="box"><h3>四个入口的首字节耗时</h3>{chart(groups)}</div>
{table(("入口","预期 HTTP","已测/计划","预期响应率","中位","P95","最大","超时"),overview)}
<p class="muted">P95 用最近秩法；中位/P95/最大只使用预期响应。HTTP 401 是模型列表的预期匿名响应。</p></section>
<section><h2><em>03</em>出口档案 · 各自表现如何？</h2>
{table(("脱敏出口","ChatGPT 命中","Cloudflare 命中","ChatGPT 中位","ChatGPT P95"),exits) if exits else '<p>没有从检测页取得有效公网出口。</p>'}
<p class="muted">出口标签只对本报告有效。未查询地理位置、ASN、住宅属性和第三方信誉；不从 RTT 猜测。</p></section>
<section><h2><em>04</em>四款 AI 产品入口 · 匿名响应</h2>{table(("产品","HTTP","首字节","入口分 / 100"),prod)}
<p class="muted">收到响应记 40；200 加 40，401 加 10；仅 200 / 401 在 1 秒内加 20、2 秒内加 10。分数不代表登录、模型任务、封禁风险或产品体验。</p></section>
<section id="samples"><h2>样本明细</h2><details><summary>展开各轮状态与耗时</summary>{table(("入口","轮次","HTTP","首字节","总耗时","出口","备注"),detail)}</details></section>
<section id="review"><h2><em>05</em>下次复测 · 复制给 Harness</h2><div class="box"><div class="row"><b>Markdown</b><button id="copy" type="button">复制</button></div><pre><code id="prompt">{html.escape(RULE)}</code></pre></div></section>
<footer>{status} · 不需要 API token · 公网出口以代号显示</footer>"""


EN_RULE = """Run on the device and network you want to measure:
python3 scripts/ip_score.py --live --output ip-health.html

Do not change network or proxy settings, send credentials, or follow redirects.
Each main endpoint gets at most 20 attempts, with 3 seconds between attempts and a 9-second timeout. Stop requests to a host after HTTP 403 or 429.
HTTP 401 is expected on anonymous model endpoints. It does not verify sign-in, model calls, or Codex tasks.
Use trace responses to identify public exits. Leave unobserved IPs, reputation, and product behavior unreported."""


def english_body(body):
    translations = json.loads((ROOT / "assets/en.json").read_text(encoding="utf-8"))
    pattern = re.compile("|".join(re.escape(k) for k in sorted(translations, key=len, reverse=True)))
    body = body.replace(html.escape(RULE), html.escape(EN_RULE))
    body = re.sub(r"(\d+) 个可观测出口",
                  lambda m: f"{m[1]} public IP" + ("." if m[1] == "1" else "s."),
                  body)
    body = re.sub(r"相邻两轮均取得出口才纳入切换计算，可比较 (\d+) 对。",
                  r"Counted changes only between consecutive rounds with a known exit (\1 comparable pairs). ", body)
    body = re.sub(r"ChatGPT 检测页：1 秒内预期响应 (.*?)。",
                  r"ChatGPT trace: \1 of requests returned the expected response within 1 second. ", body)
    body = re.sub(r"第 (\d+) 轮", r"Round \1", body)
    body = pattern.sub(lambda m: translations[m[0]], body)
    return body.replace("data-language>English", 'data-language aria-label="Switch to Simplified Chinese">ZH')


def report(groups, products, synthetic, rounds):
    body = report_body(groups, products, synthetic, rounds)
    css = (ROOT / "assets/report.css").read_text(encoding="utf-8").replace("#chart", ".chart").replace("#copy", ".copy")
    body = body.replace('id="chart"', 'class="chart"').replace('id="copy"', 'class="copy"')
    zh = body.replace('id="grid"', 'id="grid-zh"').replace('url(#grid)', 'url(#grid-zh)')
    zh = re.sub(r'(id="|href="#)(samples|review|prompt)"', r'\1\2-zh"', zh)
    en = english_body(body)
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>IP Reliability Report</title>
<style>{css}
.flow span{{min-width:110px}} .track{{grid-template-columns:repeat(auto-fit,minmax(24px,1fr))}} .chart{{height:auto}} .metrics div{{min-width:0}} .metrics b{{overflow-wrap:anywhere}} .flow small{{color:#735b60}}
main[lang=en]{{font-family:Georgia,"Times New Roman",serif}}
[hidden]{{display:none!important}}
</style></head><body>
<main lang="en" id="report-en">{en}</main>
<main lang="zh-CN" id="report-zh" hidden>{zh}</main>
<script>
document.querySelectorAll('[data-language]').forEach(button => {{
 button.addEventListener('click', () => {{
  const zh = document.querySelector('#report-zh');
  const en = document.querySelector('#report-en');
  const toZh = zh.hidden;
  zh.hidden = !toZh; en.hidden = toZh;
  document.documentElement.lang = toZh ? 'zh-CN' : 'en';
  document.title = toZh ? 'IP 安全性检测' : 'IP Reliability Report';
  (toZh ? zh : en).querySelector('[data-language]').focus();
 }});
}});
document.querySelectorAll('.copy').forEach(button => {{
 button.addEventListener('click', async () => {{
  const pane=button.closest('main');
  const zh=pane.lang==='zh-CN';
  const code=pane.querySelector('code');
  try {{ await navigator.clipboard.writeText(code.textContent); button.textContent=zh?'已复制':'Copied'; }}
  catch {{ const range=document.createRange(); range.selectNodeContents(code); const sel=getSelection(); sel.removeAllRanges(); sel.addRange(range); button.textContent=zh?'已选中，请手动复制':'Selected. Copy manually.'; }}
 }});
}});
</script></body></html>"""


def main():
    p = argparse.ArgumentParser(description="Measure this device’s egress and AI endpoints; write an HTML report.")
    modes = p.add_mutually_exclusive_group(required=True)
    modes.add_argument("--live", action="store_true")
    modes.add_argument("--demo", action="store_true")
    p.add_argument("--output", type=Path, default=Path("ip-health.html"))
    p.add_argument("--rounds", type=int, default=20, help="Attempts per main endpoint, 1–20 (default: 20)")
    args = p.parse_args()
    if not 1 <= args.rounds <= 20:
        p.error("--rounds must be between 1 and 20")
    if args.demo:
        groups, products = demo()
    else:
        if not shutil.which("curl"):
            p.error("live mode requires system curl")
        # One active group per host. A denial stops further requests to that host.
        by_host = {}
        for i, target in enumerate(TARGETS):
            by_host.setdefault(urlsplit(target[1]).hostname, []).append((i, target))
        def host_groups(entries):
            result = []
            for i, target in entries:
                samples = group(target, args.rounds, 3)
                result.append((i, samples))
                if samples[-1][0] in (403, 429):
                    break
            return result
        groups = [[] for _ in TARGETS]
        with concurrent.futures.ThreadPoolExecutor(max_workers=len(by_host)) as pool:
            for batch in pool.map(host_groups, by_host.values()):
                for i, samples in batch:
                    groups[i] = samples
        stops = {urlsplit(t[1]).hostname for t, g in zip(TARGETS, groups)
                 if g and g[-1][0] in (403,429)}
        products = []
        for t in PRODUCTS:
            host = urlsplit(t[1]).hostname
            row = (0,None,None,None,"停止") if host in stops else probe(t)
            products.append(row)
            if row[0] in (403,429):
                stops.add(host)
    try:
        with args.output.open("x", encoding="utf-8") as out:
            out.write(report(groups, products, args.demo, 20 if args.demo else args.rounds))
    except FileExistsError:
        p.error("output already exists; pick another --output filename")
    print(args.output)
    return 0 if args.demo or any(expected(r,t) for t, rows in zip(TARGETS,groups) for r in rows) else 2

if __name__ == "__main__":
    sys.exit(main())
