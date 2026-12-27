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
