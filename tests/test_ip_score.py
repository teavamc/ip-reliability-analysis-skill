import importlib.util
import os
import re
from pathlib import Path
import subprocess
import sys
import tempfile
import types
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("ip_score", ROOT / "scripts/ip_score.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

class IpScoreTest(unittest.TestCase):
    def test_trace_and_safe_curl(self):
        def run(cmd, **kwargs):
            self.assertEqual(cmd[:2], ["curl", "-q"])
            for bad in ("-H", "--header", "--cookie", "-L", "--location", "--user", "--netrc"):
                self.assertNotIn(bad, cmd)
            return types.SimpleNamespace(returncode=0, stdout="ip=8.8.8.8\n\n200 0.5 0.7")
        self.assertEqual(m.probe(m.TARGETS[0], runner=run), (200, 500, 700, "8.8.8.8", ""))

    def test_missing_trace_is_not_success(self):
        self.assertFalse(m.expected((200, 1, 1, None, ""), m.TARGETS[0]))
        self.assertTrue(m.expected((401, 1, 1, None, ""), m.TARGETS[2]))
        self.assertIsNone(m.extract_ip("ip=10.0.1.2"))
        self.assertIsNone(m.extract_ip("ip=not-an-ip"))

    def test_stops_on_rate_limit(self):
        from unittest.mock import patch
        row = (429, 11, 12, None, "")
        with patch.object(m, "probe", return_value=row) as probe:
            self.assertEqual(m.group(m.TARGETS[0], 20, 0), [row])
            self.assertEqual(probe.call_count, 1)

    def test_redaction_and_missing(self):
        groups, products = m.demo()
        groups[0][0] = (200, 10, 11, "8.8.8.8", "")
        groups[0][1] = (0, None, 9000, None, "超时")
        report = m.report(groups, products, False, 20)
        for expected in ("出口结构", "首字节耗时", "P95", "四款 AI 产品入口", "样本明细", "超时"):
            self.assertIn(expected, report)
        for secret in ("8.8.8.8", "192.0.2.1", "192.0.2.2", "192.0.2.3"):
            self.assertNotIn(secret, report)

    def test_bilingual_report(self):
        groups, products = m.demo()
        h = m.report(groups, products, True, 20)
        english = h.split('id="report-en">', 1)[1].split('</main>', 1)[0]
        chinese = h.split('id="report-zh" hidden>', 1)[1].split('</main>', 1)[0]
        self.assertIsNone(re.search(r"[\u3400-\u9fff]", english))
        self.assertIn("Offline demo", english)
        self.assertIn("模拟示例", chinese)
        self.assertIn('href="#samples-zh"', chinese)
        self.assertIn('id="samples-zh"', chinese)
        ids = re.findall(r' id="([^"]+)"', h)
        self.assertEqual(len(ids), len(set(ids)))

    def test_live_entrypoint_fake_transport(self):
        with tempfile.TemporaryDirectory() as work:
            p = Path(work)
            curl = p / "curl"
            curl.write_text("""#!/bin/sh
case "$*" in
  *cdn-cgi/trace) printf 'ip=8.8.4.4\\n\\n200 0.500 0.700';;
  *models) printf '\\n401 0.250 0.400';;
  *) printf '\\n200 0.100 0.400';;
esac
""")
            curl.chmod(0o755)
            out = p / "report.html"
            env = {k:v for k,v in os.environ.items() if "TOKEN" not in k and "KEY" not in k}
            env["PATH"] = work + os.pathsep + env.get("PATH","")
            subprocess.run([sys.executable, str(ROOT/"scripts/ip_score.py"), "--live", "--rounds", "1", "--output", str(out)], env=env, check=True, capture_output=True)
            report = out.read_text()
            self.assertIn("出口 A", report)
            self.assertIn("401", report)
            self.assertNotIn("8.8.4.4", report)
            self.assertNotIn("模拟示例", report)
