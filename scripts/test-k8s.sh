#!/usr/bin/env bash
# Render only. Never send a template (including its generated secret) to logs.
set -euo pipefail
args=(--set-file settings=config/searxng/settings.yml)
helm lint ./k8s "${args[@]}"
manifest=$(helm template crw ./k8s "${args[@]}" --set-string timezone=Etc/UTC,tag=test)
expect() {
  grep -Fq -- "$1" <<<"$manifest" || { echo "missing: $1" >&2; exit 1; }
}
for image in chrome-stealth crw camofox searxng; do
  expect "crw-config-$image:test"
done
expect 'kind: NetworkPolicy'
expect 'ingress: []'
expect 'automountServiceAccountToken: false'
expect 'Etc/UTC'
for port in 8080 9222 9377; do
  expect "127.0.0.1:$port"
done
if grep -Eq '^kind: (Service|Ingress)$' <<<"$manifest"; then
  echo 'unexpected network exposure' >&2
  exit 1
fi
expect 'CRW_SERVER__HOST, value: "127.0.0.1"'
manifest=$(helm template crw ./k8s "${args[@]}" -f values.yaml.example --set route.enabled=true)
expect 'kind: Service'
expect 'kind: HTTPRoute'
expect 'crw.example.com'
expect 'CRW_AUTH__API_KEYS'
expect 'secretKeyRef: {name: crw-api, key: key}'
expect 'CRW_SERVER__HOST, value: "0.0.0.0"'
expect 'kubernetes.io/metadata.name: "gateway-system"'
expect 'gateway.networking.k8s.io/gateway-name: internal'
expect 'protocol: TCP, port: 3000'
if helm template crw ./k8s "${args[@]}" --set route.enabled=true &>/dev/null; then
  echo 'accepted an incomplete route' >&2
  exit 1
fi

monitor=(--set monitoring.enabled=true --set monitoring.dashboard.prometheusUrl=http://prometheus.monitoring.svc:9090)
manifest=$(helm template crw ./k8s "${args[@]}" "${monitor[@]}" --set monitoring.grafana.enabled=true)
expect 'kind: ServiceMonitor'
expect 'name: crw-metrics'
expect 'name: crw-monitor'
expect 'name: CRW_SERVER__PORT, value: "3001"'
expect 'name: CRW_SERVER__HOST, value: "127.0.0.1"'
expect 'targetLabel: crw_service'
expect 'crw-aio.json:'
[[ $(grep -c '^  ingress: \[\]' <<<"$manifest") == 2 ]]
expect 'grafana_dashboard: "1"'
if grep -q '^kind: HTTPRoute' <<<"$manifest"; then exit 1; fi
if helm template crw ./k8s "${args[@]}" "${monitor[@]}" --set monitoring.dashboard.route.enabled=true &>/dev/null; then
  echo 'accepted incomplete monitor route' >&2
  exit 1
fi
if helm template crw ./k8s "${args[@]}" "${monitor[@]}" \
  --set 'monitoring.dashboard.route.enabled=true,monitoring.dashboard.route.hostname=status.example.com,monitoring.dashboard.route.gateway=internal,monitoring.dashboard.route.namespace=gateway-system,monitoring.dashboard.route.listener=https' &>/dev/null; then
  echo 'accepted empty gateway pod selector' >&2
  exit 1
fi
manifest=$(helm template crw ./k8s "${args[@]}" "${monitor[@]}" -f values.yaml.example --set route.enabled=true \
  --set monitoring.dashboard.route.proxyLabels.app=example-proxy --set 'monitoring.dashboard.route.enabled=true,monitoring.dashboard.route.hostname=status.example.com,monitoring.dashboard.route.gateway=internal,monitoring.dashboard.route.namespace=gateway-system,monitoring.dashboard.route.listener=https')
expect 'status.example.com'
expect 'app: example-proxy'
expect 'protocol: TCP, port: 8000'
expect 'CRW_AUTH__API_KEYS'
expect 'crw.example.com'
manifest=$(helm template crw ./k8s "${args[@]}" --set monitoring.enabled=true,monitoring.dashboard.enabled=false,monitoring.serviceMonitor.enabled=false)
expect 'name: crw-metrics'
if grep -Eq '^kind: ServiceMonitor|name: crw-monitor|crw-aio.json:' <<<"$manifest"; then exit 1; fi

expect 'name: observer'
expect 'listen 127.0.0.1:3004;'
expect 'name: CRW_CAPTURE_HOSTS, value: "0"'
expect 'protocol: TCP, port: 9200'
manifest=$(helm template crw ./k8s "${args[@]}" "${monitor[@]}" --set monitoring.captureHosts=true)
expect 'name: CRW_CAPTURE_HOSTS, value: "1"'
expect 'port: results'
expect 'regex: crw-observed@file'
