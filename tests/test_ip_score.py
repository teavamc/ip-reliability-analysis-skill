import argparse
import importlib.util
from pathlib import Path
import tempfile
import unittest
from urllib.error import HTTPError

spec = importlib.util.spec_from_file_location("ip_score", Path(__file__).resolve().parents[1] / "scripts/ip_score.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

class ScoreTests(unittest.TestCase):
    def args(self, **kwargs):
        return argparse.Namespace(**{"demo":False,"ip":None,"reputation":False,**kwargs})
    def test_demo(self):
        def no_network(*args):
            self.fail("offline demo tried the network")
        self.assertEqual(m.collect(self.args(demo=True), no_network)[2], 24)
    def test_live_zero_and_masking(self):
        def fake(url, headers=None):
            if "ipify" in url:
                return {"ip":"8.8.8.8"}
            self.assertIn("maxAgeInDays=30", url)
            self.assertEqual(headers, {"Key":"mock-key"})
            return {"data":{"abuseConfidenceScore":0,"totalReports":0}}
        result=m.collect(self.args(reputation=True),fake,lambda name:"mock-key")
        output=m.render(result)
        self.assertIn('max="100" value="0"',output)
        self.assertIn("8.8.8.x",output)
        self.assertNotIn("8.8.8.8",output)
        self.assertNotIn("mock-key",output)
    def test_failure_does_not_invent_score(self):
        def rate_limited(url, headers):
            raise HTTPError(url,429,"limited",None,None)
        result=m.collect(self.args(reputation=True,ip="8.8.8.8"),rate_limited,lambda name:"mock-key")
        self.assertIsNone(result[2])
        self.assertIn("HTTP 429",m.render(result))
    def test_missing_key(self):
        result=m.collect(self.args(reputation=True,ip="8.8.8.8"),getenv=lambda name:None)
        self.assertIsNone(result[2])
        self.assertIn("Missing",result[4])
    def test_reject_private(self):
        with self.assertRaises(ValueError):
            m.public_ip("192.168.1.1")
    def test_html_escaped(self):
        self.assertNotIn("<script>",m.render((None,"<script>",None,None,"unknown")))
    def test_missing_metrics_use_labeled_placeholders(self):
        output=m.render((None, "No source", None, None, "not requested"))
        self.assertIn("No score",output)
        self.assertIn("Not measured in this version",output)
        self.assertNotIn('<meter',output)
    def test_provider_metadata_is_escaped(self):
        output=m.render(("8.8.8.8","fixture",4,1,"fixture",{"country":"ZZ","network":"<em>unsafe</em>","last":"2026-12-13"}))
        self.assertIn("ZZ",output)
        self.assertIn("&lt;em&gt;unsafe&lt;/em&gt;",output)
        self.assertIn("2026-12-13",output)
        self.assertNotIn("<em>unsafe</em>",output)
    def test_demo_cli(self):
        with tempfile.TemporaryDirectory() as d:
            target=Path(d)/"report.html"
            self.assertEqual(m.main(["--demo","--output",str(target)]),0)
            self.assertIn("DEMO",target.read_text(encoding="utf-8"))
