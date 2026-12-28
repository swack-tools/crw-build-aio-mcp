#!/usr/bin/env bash
# Exercise the streaming response filter against an isolated HTTP fixture.
set -euo pipefail
dir=$(mktemp -d)
id=
cleanup() {
  if [[ -n "$id" ]]; then docker rm -f "$id" >/dev/null; fi
  rm -rf "$dir"
}
trap cleanup EXIT
cp k8s/monitor/observe.lua "$dir/"
sed -e 's/set \$backend crw:3000;/set $backend 127.0.0.1:9300;/' -e '$d' k8s/monitor/nginx.conf > "$dir/nginx.conf"
cat >> "$dir/nginx.conf" <<'NGINX'
  server {
    listen 127.0.0.1:9300;
    location / {
      default_type application/json;
      content_by_lua_block {
        if ngx.var.arg_limit == '1' then
          ngx.say('{"success":true,"data":{"metadata":{"statusCode":200,"renderedWith":"http","sourceURL":"https://news.example.com/private?password=secret"}}}')
        elseif ngx.var.arg_limit == '2' then
          ngx.say('{"success":false,"error":"secret"}')
        elseif ngx.var.arg_limit == '3' then
          ngx.say('{"success":true,"data":{"metadata":{"statusCode":404}}}')
        else
          ngx.say('{"success":true}')
        end
      }
    }
  }
}
NGINX
chmod 755 "$dir"
chmod 644 "$dir"/*
id=$(docker run -d --network none --read-only --user 65534:65534 --tmpfs /tmp \
  -e CRW_CAPTURE_HOSTS=1 -v "$dir:/config:ro" --entrypoint /usr/local/openresty/bin/openresty \
  openresty/openresty:1.27.1.2-alpine -c /config/nginx.conf -g 'daemon off;')
for _ in {1..15}; do
  if docker exec "$id" wget -qO- http://127.0.0.1:9200/metrics >/dev/null; then break; fi
  sleep 1
done
for n in 1 2 3 4; do
  docker exec "$id" wget -qO- --header 'Content-Type: application/json' --header 'Cookie: secret' \
    --post-data='{"url":"https://example.com/secret","renderJs":false,"token":"secret"}' \
    "http://127.0.0.1:3004/v1/scrape?limit=$n&apiKey=secret" > "$dir/response"
  grep -q '"success"' "$dir/response"
done
metrics=$(docker exec "$id" wget -qO- http://127.0.0.1:9200/metrics)
for line in 'results_total{outcome="success"} 1' 'results_total{outcome="failure"} 2' \
  'results_total{outcome="unknown"} 1' 'renderer_total{renderer="http"} 1' \
  'hosts_total{host="news.example.com"} 1' 'fields_total{field="GET limit"} 4' \
  'fields_total{field="POST renderJs"} 4'; do
  grep -Fq "$line" <<<"$metrics" || { echo "Missing $line" >&2; exit 1; }
done
if grep -Ei 'cookie|token|secret|password|private|apiKey' <<<"$metrics"; then exit 1; fi
echo 'Scrape outcomes and metadata checks passed'
