# Run CRW on Kubernetes

Run the commands from the repository root. You need just, Helm, kubectl,
a Linux node with about 6 GiB free, and a cluster that enforces NetworkPolicy.
Keep the browser ports private. Only the CRW API needs a client connection.

```sh
kubectl config current-context
cp -n values.yaml.example values.yaml
just k8s-test
```

Set `timezone` in the root `values.yaml` to your IANA time zone. Git ignores
this file. Leave the chart defaults in `k8s/values.yaml` alone. Kubernetes
chooses a Linux node. The examples use the default `crw` namespace.

| Connection | When to use it | MCP setting for `CRW_API_URL` |
|---|---|---|
| [Localhost](#localhost) | You have kubectl access and no certificate. | `http://127.0.0.1:3000` |
| [Private HTTPS](#get-a-trusted-certificate) | You own a domain and can edit its DNS records. | `https://crw.example.com` |
| [Self-signed HTTPS](#use-a-self-signed-certificate) | You control client trust or need a temporary test. | `https://crw.home.arpa` |

## Localhost

Leave `route.enabled` off. Stop any local stack that uses port 3000.

```sh
just k8s-up
just k8s-forward
```

Keep the second command running. In another terminal, run
`curl -fsS http://127.0.0.1:3000/health`. Set the MCP client URL from the
table and leave `CRW_API_KEY` unset. Restart the forward when the pod changes.
The browsers run in the cluster. This option creates no Service or `HTTPRoute`.

## Get a trusted certificate

Replace `crw.example.com` with a name under your domain. Point its private
DNS record at your internal gateway. Keep ports 80 and 443 closed to the
internet. [The DNS-01 challenge](https://letsencrypt.org/docs/challenge-types/#dns-01-challenge)
checks a public TXT record at `_acme-challenge.crw.example.com`. With split
DNS, make sure cert-manager can see that public record too. Public certificate
logs can reveal the name.

[Install cert-manager](https://cert-manager.io/docs/installation/helm/) and
use the namespace of your existing Gateway. This example uses `gateway-system`.
For [Cloudflare](https://cert-manager.io/docs/configuration/acme/dns01/cloudflare/),
give a token DNS edit and zone read access only for your zone. Save it without
a trailing newline in a private file outside the repository. For other
providers, change the [DNS solver](https://cert-manager.io/docs/configuration/acme/dns01/).

```sh
kubectl -n gateway-system create secret generic crw-dns \
  --from-file=token="$HOME/.config/crw/dns-token"
```

Save the following as `certificate.yaml` outside the repository. Replace the
email address and DNS name. The Issuer and Certificate share the Gateway's
namespace so the listener can read the TLS Secret.

```yaml
apiVersion: cert-manager.io/v1
kind: Issuer
metadata:
  name: crw-acme
  namespace: gateway-system
spec:
  acme:
    email: admin@example.com
    server: https://acme-v02.api.letsencrypt.org/directory
    privateKeySecretRef:
      name: crw-acme-account
    solvers:
      - dns01:
          cloudflare:
            apiTokenSecretRef:
              name: crw-dns
              key: token
---
apiVersion: cert-manager.io/v1
kind: Certificate
metadata:
  name: crw
  namespace: gateway-system
spec:
  secretName: crw-tls
  dnsNames: [crw.example.com]
  issuerRef:
    name: crw-acme
    kind: Issuer
```

```sh
kubectl apply -f /path/to/certificate.yaml
kubectl -n gateway-system wait --for=condition=Ready certificate/crw --timeout=10m
```

Continue with [the gateway](#connect-the-gateway). cert-manager handles renewal.

## Use a self-signed certificate

Use private DNS to point `crw.home.arpa` at the internal gateway. In a private
directory outside the repository, generate a certificate with OpenSSL.
Use this option only if cert-manager doesn't manage `crw-tls`.

```sh
umask 077
openssl req -x509 -newkey rsa:3072 -nodes -days 90 \
  -keyout crw.key -out crw.crt -subj /CN=crw.home.arpa \
  -addext subjectAltName=DNS:crw.home.arpa
kubectl -n gateway-system create secret tls crw-tls --cert=crw.crt --key=crw.key
```

[Connect the gateway](#connect-the-gateway) with `crw.home.arpa` throughout.
After deployment, test with the public certificate. Keep `crw.key` private.

```sh
curl --cacert crw.crt https://crw.home.arpa/health
```

For an insecure HTTPS check, run `curl -k https://crw.home.arpa/health`.
This skips server identity checks. Anyone on the network path could pose as
the server. Never send the API key this way. For MCP, add the certificate to
the trust store your client uses or choose localhost. Replace the certificate
before it expires and update client trust.

## Connect the gateway

Use a private Gateway API v1 controller. Add this entry under `spec.listeners`
on the `internal` Gateway in `gateway-system`, or reuse a listener that covers
the same hostname. Preserve existing listeners.

```yaml
- name: https
  protocol: HTTPS
  port: 443
  hostname: crw.example.com
  tls:
    mode: Terminate
    certificateRefs:
      - name: crw-tls
  allowedRoutes:
    namespaces:
      from: Selector
      selector:
        matchLabels:
          kubernetes.io/metadata.name: crw
```

Run `kubectl -n gateway-system get pods --show-labels`. Copy labels that
identify the gateway proxy pods into the root `values.yaml`. The network
policy uses these labels to allow requests on port 3000. Check that the
proxy pods and Gateway share a namespace.

```yaml
route:
  enabled: true
  hostname: crw.example.com
  gateway: internal
  namespace: gateway-system
  listener: https
  proxyLabels:
    gateway.networking.k8s.io/gateway-name: internal
```

[Create the API key and configure the MCP command](../README.md#connect-through-a-private-gateway).
Create the `crw-api` Secret once before you run `just k8s-up`. Check
`kubectl -n crw describe httproute crw` for `Accepted=True` and
`ResolvedRefs=True`. Test `/health` at the chosen URL, then restart the
client and ask `crw_scrape` to read `https://example.com`. The gateway
serves HTTP requests. Run `bin/crw-mcp` locally for the MCP connection.

Run `just k8s-up` again to apply changes. Use `just k8s-down` to remove
the release. Manage the Gateway, certificates, and API key separately.

See [Monitor API requests](https://swack-tools.github.io/crw-build-aio-mcp/#monitor-api-requests) for the optional Prometheus and Grafana setup.
