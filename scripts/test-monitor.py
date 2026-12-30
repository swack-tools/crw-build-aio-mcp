"""Check the dashboard against a local Prometheus fixture and rendered Compose."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit
from urllib.request import urlopen
from urllib.error import HTTPError

root = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("monitor", root / "k8s/monitor/server.py")
monitor = importlib.util.module_from_spec(spec)
spec.loader.exec_module(monitor)


class Fixture(BaseHTTPRequestHandler):
    def do_GET(self):
        params = parse_qs(urlsplit(self.path).query)
        self.server.query = params["query"][0]
        end = int(params["end"][0])
        result = [dict(metric=dict(stat=k), values=[[end, v]]) for k, v in
                  dict(total="0", p50="NaN", p95="+Inf").items()]
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(dict(data=dict(result=result))).encode())


class Tests(unittest.TestCase):
    def serve(self, handler):
        http = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.addCleanup(http.server_close)
        self.addCleanup(http.shutdown)
        threading.Thread(target=http.serve_forever, daemon=True).start()
        return http, "http://127.0.0.1:%d" % http.server_port

    def test_queries(self):
        fixture, monitor.PROM = self.serve(Fixture)
        os.environ["POD_NAMESPACE"] = "demo"
        _, base = self.serve(monitor.Handler)
        for window in monitor.WINDOWS:
            with urlopen(base + "/api?window=" + window) as data:
                series = json.load(data)
            self.assertEqual(series["total"][-1][1], 0)
            for key in ("success", "p50", "p95", "p99"):
                self.assertIsNone(series[key][-1][1])
            for part in ('namespace="demo"', 'code=~"2.."', 'crw_service="crw-api@file"',
                         '[' + window + ']', 'histogram_quantile(0.99'):
                self.assertIn(part, fixture.query)
        for path, status in [("/api?window=7d", 400), ("/server.py", 404)]:
            with self.assertRaises(HTTPError) as error:
                urlopen(base + path)
            self.assertEqual(error.exception.code, status)
            error.exception.close()

    def test_scope(self):
        from unittest.mock import patch
        with patch.dict(os.environ, POD_NAMESPACE="shared", CRW_RELEASE="demo"):
            for name, (_, expr) in monitor.detail_queries("1h").items():
                if name not in ("cpu", "memory"):
                    self.assertIn('namespace="shared",service="demo-metrics"', expr)
            self.assertIn('service="demo-metrics"', monitor.queries("1h")["total"])
        dashboard = json.loads((root / "k8s/monitor/dashboard.json").read_text())
        for panel in dashboard["panels"][10:]:
            for target in panel["targets"]:
                self.assertIn('pod=~"$pod"', target["expr"])
        self.assertTrue((root / "monitoring/stats").is_dir())

    def test_compose(self):
        args = ["docker", "compose", "-f", "docker-compose.yml"]
        for opt in ("", "monitoring", "grafana"):
            if opt:
                args.extend(["-f", f"docker-compose.{opt}.yml"])
            config = subprocess.check_output(args + ["config", "--format", "json"],
                cwd=root, env=dict(os.environ, CRW_GRAFANA_PASSWORD="fixture"))
            services = json.loads(config)["services"]
            self.assertEqual("grafana" in services, opt == "grafana")
            self.assertEqual("crw-monitor" in services, bool(opt))
            if opt:
                self.assertFalse(services["crw"].get("ports"))
                self.assertFalse(services["prometheus"].get("ports"))
                self.assertEqual(services["crw-meter"]["ports"][0]["target"], 3000)
                self.assertEqual(services["crw-monitor"]["ports"][0]["host_ip"], "127.0.0.1")


if __name__ == "__main__":
    unittest.main()
