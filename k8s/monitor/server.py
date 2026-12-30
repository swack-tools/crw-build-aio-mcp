"""Serve the bundled UI and a bounded set of aggregate Prometheus queries."""
import json
import math
import os
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import urlopen

PROM = os.getenv("PROMETHEUS_URL", "http://prometheus:9090").rstrip("/")
WINDOWS = {"15m": 900, "1h": 3600, "6h": 21600, "24h": 86400}
HTML = Path(__file__).with_name("index.html").read_bytes()
CACHE = {}
LOCK = threading.Lock()


def service_scope():
    if not os.getenv("POD_NAMESPACE"):
        return ""
    service = os.getenv("CRW_RELEASE", "crw") + "-metrics"
    return 'namespace=' + json.dumps(os.environ["POD_NAMESPACE"]) + ',service=' + json.dumps(service)


def queries(window):
    labels = 'crw_service="crw-api@file"'
    if os.getenv("POD_NAMESPACE"):
        labels += "," + service_scope()
    counter = 'traefik_service_requests_total'
    total = f'sum(increase({counter}{{{labels}}}[{window}]))'
    good = f'sum(increase({counter}{{{labels},code=~"2.."}}[{window}]))'
    buckets = f'sum by (le) (rate(traefik_service_request_duration_seconds_bucket{{{labels}}}[{window}]))'
    return dict(total=total, success=f'100 * ({good} or vector(0)) / ({total} > 0)',
                **{f'p{q}': f'histogram_quantile(0.{q}, {buckets})' for q in (50, 95, 99)})


def read(window):
    with LOCK:
        end = int(time.time() // 15) * 15
        if CACHE.get(window, (0,))[0] == end:
            return CACHE[window][1]
        span = WINDOWS[window]
        expressions = queries(window)
        query = ' or '.join(f'label_replace(({expr}), "stat", "{key}", "", "")'
                            for key, expr in expressions.items())
        step = max(15, span // 60)
        params = urlencode(dict(query=query, start=end-span, end=end, step=step, timeout='7s'))
        with urlopen(PROM+'/api/v1/query_range?'+params, timeout=9) as response:
            result = json.load(response)['data']['result']
        series = {item['metric']['stat']: dict(item['values']) for item in result}
        output = {}
        for key in expressions:
            output[key] = []
            for t in range(end-span, end+1, step):
                value = float(series.get(key, {}).get(t, 'nan'))
                output[key].append([t, value if math.isfinite(value) else None])
        body = json.dumps(output).encode()
        CACHE[window] = end, body
        return body


def detail_queries(window):
    namespace = os.getenv("POD_NAMESPACE")
    scope = 'namespace=' + json.dumps(namespace) if namespace else ''
    prefix = re.escape(os.getenv("CRW_RELEASE", "crw"))
    pod = json.dumps(prefix + r"-(monitor-)?[a-z0-9]+-[a-z0-9]+")
    resources = (f'{scope},container!="",container!="POD",pod=~{pod}'
                 if namespace else 'pod=~"crw-.*"')
    cpu = (f'100 * rate(container_cpu_usage_seconds_total{{{resources}}}[2m])'
           if namespace else f'crw_container_cpu_percent{{{resources}}}')
    expressions = {
        "cpu": ("container", f"sum by(container) ({cpu})"),
        "memory": ("container", f"sum by(container) (container_memory_working_set_bytes{{{resources}}})"),
    }
    # Some kubelets publish only the parent cgroup for the monitor pod.
    if namespace:
        for key, metric in [("cpu", "container_cpu_usage_seconds_total"),
                            ("memory", "container_memory_working_set_bytes")]:
            base = f'{scope},pod=~{pod}'
            raw = f'{metric}{{{base},container="",image=""}}'
            usage = f'100 * rate({raw}[2m])' if key == "cpu" else raw
            fallback = (f'({usage} and on(namespace,pod) kube_pod_container_info{{{base},container="dashboard"}} '
                        f'unless on(namespace,pod) {metric}{{{base},container="dashboard"}})')
            expressions[key] = ("container", expressions[key][1] +
                f' or label_replace(sum({fallback}), "container", "dashboard (pod)", "", "")')
    for key, metric, label in [
        ("renderer", "scrape_renderer", "renderer"),
        ("scrape", "scrape_results", "outcome"),
        ("hosts", "scrape_hosts", "host"),
        ("metadata", "request_fields", "field"),
    ]:
        expr = f'sum by({label})(increase(crw_{metric}_total{{{service_scope()}}}[{window}]))'
        expressions[key] = (label, expr)
    return expressions


def details(window):
    with LOCK:
        end = int(time.time() // 15) * 15
        key = ("details", window)
        if CACHE.get(key, (0,))[0] == end:
            return CACHE[key][1]
        expressions = detail_queries(window)
        query = ' or '.join(f'label_replace(({expr}), "stat", "{name}", "", "")'
                            for name, (_, expr) in expressions.items())
        params = urlencode(dict(query=query, time=end, timeout="7s"))
        with urlopen(PROM + '/api/v1/query?' + params, timeout=9) as response:
            result = json.load(response)["data"]["result"]
        output = {name: [] for name in expressions}
        for row in result:
            name = row["metric"]["stat"]
            label = row["metric"][expressions[name][0]]
            value = float(row["value"][1])
            if math.isfinite(value):
                output[name].append({"label": label, "value": value})
        body = json.dumps(output).encode()
        CACHE[key] = end, body
        return body


def docker_metrics():
    path = Path("/stats/containers.prom")
    try:
        if time.time() - path.stat().st_mtime >= 60:
            return b""
        return path.read_bytes()
    except FileNotFoundError:
        # Host collection is optional and starts after Compose.
        return b""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlsplit(self.path)
        if url.path == '/':
            body, mime = HTML, 'text/html'
        elif url.path == '/metrics' and not os.getenv("POD_NAMESPACE"):
            body, mime = docker_metrics(), 'text/plain; version=0.0.4'
        elif url.path in ('/api', '/details'):
            window = parse_qs(url.query).get('window', ['1h'])[0]
            if window not in WINDOWS:
                self.send_error(400)
                return
            try:
                body, mime = (details if url.path == '/details' else read)(window), 'application/json'
            except (OSError, ValueError, KeyError, TypeError):
                self.send_error(502, 'Metrics unavailable')
                return
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header('Content-Type', mime+'; charset=utf-8')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == '__main__':
    ThreadingHTTPServer(('', 8000), Handler).serve_forever()
