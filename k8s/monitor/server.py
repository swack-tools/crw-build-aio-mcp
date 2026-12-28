"""Serve the bundled UI and a bounded set of aggregate Prometheus queries."""
import json
import math
import os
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


def queries(window):
    labels = 'crw_service="crw-api@file"'
    if os.getenv("POD_NAMESPACE"):
        labels += ',namespace=' + json.dumps(os.environ["POD_NAMESPACE"])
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


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlsplit(self.path)
        if url.path == '/':
            body, mime = HTML, 'text/html'
        elif url.path == '/api':
            window = parse_qs(url.query).get('window', ['1h'])[0]
            if window not in WINDOWS:
                self.send_error(400)
                return
            try:
                body, mime = read(window), 'application/json'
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
