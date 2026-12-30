# Install AIO CRW

Choose **AIO CRW** for stable releases or **AIO CRW - Nightly** for daily builds.
Open [Releases](https://github.com/swack-tools/crw-build-aio-mcp/releases).
Use the latest stable tag or the newest nightly prerelease. Download one package
for your processor into an empty folder. Compare its SHA-256 hash with `SHA256SUMS`
from the same release. Use `Get-FileHash` on Windows, `shasum -a 256` on macOS,
or `sha256sum` on Linux.

Install Node.js 22 or later. For Linux, install a distribution package that
provides `nodejs` 22 or later. Install the command-line tools for the apps
you want to use. Quit the desktop apps before setup.

## Choose a server and apps

Enter your existing CRW base URL, such as `https://crw.example.com`, to use
Kubernetes without starting local containers. Leave the field blank to pull about 10 GB
of images and start Docker Compose. Start Docker first for this option.
Stable uses port 3000 and nightly uses 3001. Both listen on the loopback address.

Keep all apps selected or choose a subset. The marketplace option starts
checked. Clear it to skip marketplace registration and use the bundled
plugin or a direct MCP connection. On Linux, press Enter for each checked
choice or type `n` to skip it. Setup stores your selection of server under
`~/.config/aio-crw/endpoint` or `~/.config/aio-crw-nightly/endpoint`. Enter an API key
if your server requires one. Setup stores it in the same profile's `api-key`
file in your user profile. On macOS and Linux, the file mode is 0600. The GUI hides the field, and terminal
setup hides your input. A blank key preserves the saved key for the same URL;
changing the URL clears it. Delete `api-key` to remove a saved credential.
For unattended setup, pass the key through `CRW_SETUP_API_KEY`; avoid putting
secrets in command arguments. `CRW_API_KEY` overrides the saved key at runtime.

## Set up macOS on Apple silicon

Open the signed disk image on macOS 14 or later. Double-click **Install AIO CRW**,
choose your apps, enter the server address, and click **Install**. Wait for
the result before ejecting the disk.

![Mac installer with the three apps and marketplace selected](images/mac.png)

The installer selects all three apps and the marketplace by default.
Clear `Add the Swack Tools marketplace where supported` for direct setup.
This leaves existing catalogs in place.

![Direct setup with the same three apps selected](images/mac-direct.png)

## Windows

Choose the ARM64 MSI for Windows on Arm or the AMD64 MSI for Intel and AMD
computers. Double-click the MSI. Open **AIO CRW Setup** from Start if the
setup window doesn't appear. Select the apps and marketplace checkbox as your usual user.

![Windows installer with the three apps and marketplace selected](images/windows.png)

## Ubuntu and Debian

Choose the DEB matching `dpkg --print-architecture`. In the download folder,
install the package and run setup as your own user. For a nightly package,
replace `aio-crw-setup` with `aio-crw-nightly-setup` on either Linux distribution.

```sh
sudo apt install ./aio-crw-*.deb
aio-crw-setup
```

![Example of choosing Codex on Debian](images/ubuntu.gif)

## Other Linux distributions

On RHEL or Fedora, choose the RPM matching `uname -m`, either `x86_64` or `aarch64`.
Run the following commands in the download folder.

```sh
sudo dnf install ./aio-crw-*.rpm
aio-crw-setup
```

![Installing the nightly RPM and choosing Codex on Fedora](images/fedora.gif)

## Set up Claude

Setup adds a local MCP server to `claude_desktop_config.json`.
With the marketplace option, setup also uses the Claude Code command-line tool if available.
In Claude Desktop 20.5529.0, open **Plugins → Add → Add marketplace →
Add from a repository**. Enter `swack-tools/ai-plugin-marketplace`.
Select the repository and click **Sync**.

![Check the GitHub address before you click Sync](images/claude-sync.png)

Open **Plugins** and select **swack-tools-community** under **Marketplaces added with Claude Code**
if it appears there. Choose `Aio crw` or `Aio crw nightly`.
Click **Add to this computer** if available. Your organization might require approval.

![Added shows the two installed versions in Claude](images/claude-catalog.png)

For the local connection, open **Plugins** and choose `aio-crw` or
`aio-crw-nightly` under your installed plugins. Expand the server under
**Overview → Local MCP servers**. Check for `crw_scrape` in **Tools**.

![Claude lists nine tools for the local nightly server](images/claude-tools.png)

To test a local connection, start a new chat in **Claude**. Ask “Use only
`aio-crw` to call `crw_scrape` with just the URL `https://example.com`.
Return the page title, server, and tool.” If Claude asks, check the server
and URL before you choose **Allow once**.

![Claude returns Example Domain through the stable server](images/claude-stable.png)

AIO CRW 0.0.11 shows `aio-crw` as the server. For AIO CRW - Nightly,
start another chat and replace `aio-crw` with `aio-crw-nightly`.

![Claude returns Example Domain through the nightly server](images/claude-nightly.png)

Nightly `0.0.0-nightly.20261228.52340826389.1` returned the same title
through `aio-crw-nightly`. Both tests used local MCP servers.

## Set up Codex

The installer calls this option **ChatGPT Desktop (Codex)**.
It configures local Codex. To add the catalog manually, run the following command.

```sh
codex plugin marketplace add https://github.com/swack-tools/ai-plugin-marketplace.git
```

Open **Plugins** and select `Swack Tools Community`. Choose **AIO CRW**
for stable or **AIO CRW - Nightly** for nightly. If you prefer the command
line, run the command for your channel.

```sh
# Stable
codex plugin add aio-crw@swack-tools-community

# Nightly
codex plugin add aio-crw-nightly@swack-tools-community
```

If you skipped the catalog, run `codex mcp list` to
check the direct connection. For a managed workspace, ask an administrator about
[marketplace import](https://help.openai.com/en/articles/20001504).
A local installation can't grant workspace permissions.

![Illustration of the Codex marketplace and nightly option](images/codex.svg)

*Illustration of the marketplace. Your plugin list may differ.*

Start a new local chat for each channel. For stable, ask “Use only
`crw_scrape` from `aio-crw` to fetch `https://example.com` with
`renderJs` set to false. Report the page title, HTTP status, and server.”
For nightly, replace `aio-crw` with `aio-crw-nightly`.

If Codex asks for approval, check the server and URL first. Expand the tool
call and check the server name. Both channels use `crw_scrape`, so the tool
name alone can't tell you which channel ran.

In ChatGPT Desktop (Codex 26.1218.102019) on macOS, both tests returned
**Example Domain** with HTTP 200. Your installed versions may differ.

- **AIO CRW** version `0.0.14` used `aio-crw`.
- **AIO CRW - Nightly** version `0.0.0-nightly.20261229.52590434058.1`
  used `aio-crw-nightly`.

## Antigravity

Setup runs `agy plugin install` on the bundled directory. The command-line tool supports
direct installation. To browse more plugins, visit the [marketplace](https://ai.swacktech.com/).
For manual installation, extract your channel's Antigravity ZIP from Releases,
open the extracted folder in a terminal and run `agy plugin install .`

Restart Antigravity. Open **Plugins → Installed**, choose **This computer**,
and search for `aio-crw`. Open a card to check its version and MCP server.
If necessary, run `agy plugin enable aio-crw` or `agy plugin enable aio-crw-nightly`.

![Both channels in Antigravity 2.43.1](images/agy-installed.png)

Start a new conversation on **This computer**. Ask the agent to use only
`crw_scrape` from `aio-crw_crw` to fetch `https://example.com` and report
the title. Expand **Worked for** and **Explored** to check the tool and server.

![Stable 0.0.11 returns Example Domain](images/agy-stable.png)

For nightly, repeat the request with `aio-crw-nightly_crw`.
Both channels can run together. The tool name alone doesn't identify the channel.

![Nightly 0.0.0-nightly.20261228.52221715452.1 returns Example Domain](images/agy-nightly.png)

## Verify and update

Restart the selected apps. In a new conversation, ask the agent to use
`crw_scrape` on `https://example.com` and report the title. Expect **Example Domain**.
If tools are missing, check that the app can run `node` and reach your endpoint.

On macOS, if a Homebrew Node.js upgrade broke an older setup, rerun the
latest installer once for each affected channel. Keep your previous app and
endpoint choices, then restart the apps. For Claude Desktop and direct Codex
connections, the installer uses Homebrew’s stable `opt` path when it points to
the same Node.js executable.

Each successful nightly publishes a new plugin version and moves the
`plugins-nightly` branch. Stable follows `plugins-stable`. With the marketplace checked, the
nightly installer updates its local plugin copy, including Claude Desktop, and checks
for updates to enabled Claude Code, Codex, and Antigravity plugins on the first
connection each day. The local update uses one published commit and verifies each file. Restart the app to load updates. Delete
`~/.config/aio-crw-nightly/refresh.json` to stop these checks. For standalone
plugins, enable automatic updates in your client where available. To refresh manually, run the pair of
commands for your client. Substitute `aio-crw` for stable.

```sh
claude plugin marketplace update swack-tools-community
claude plugin update aio-crw-nightly@swack-tools-community

codex plugin marketplace upgrade swack-tools-community
codex plugin add aio-crw-nightly@swack-tools-community
```

Extract the new Antigravity archive and install it again. Restart the client after an update.
For direct installations with marketplace setup turned off, or new Docker images,
run the latest installer again.

## Switch or remove a channel

Install the other channel and check its server in a new conversation.
The channels have separate settings but copy skills to the same names.
To remove stable, run only the command for your installation.
Replace `aio-crw` with `aio-crw-nightly` to remove nightly.

```sh
agy plugin uninstall aio-crw
claude plugin uninstall aio-crw@swack-tools-community
codex plugin remove aio-crw@swack-tools-community
codex mcp remove aio-crw
```

The last command applies to a direct Codex connection.
For Claude Desktop, quit the app, back up `claude_desktop_config.json`,
and remove only the channel's entry under `mcpServers`. Restart the app.
Removing a plugin leaves the server, copied skills, and local settings in place.

## Monitor API requests

The optional monitor counts completed HTTP requests to `/v1/` and `/v2/`.
Traefik sits on the usual API port and sends each request to CRW.
Prometheus collects counters and latency histograms every 15 seconds.
The monitor and Grafana use the same measurements. Health checks and
direct calls to the backend don't count.

![CRW Monitor with synthetic requests and latency trends](images/monitor-overview.png)

The example uses synthetic data. A success means an HTTP 2xx response.
It doesn't guarantee that a page contains the content you want.
P50 is the median. P95 and P99 estimate the time within which 95% and
99% of requests finish. For a queued crawl, this measures the response
that accepts the job. It excludes the time the job spends in the queue.

### Run the monitor locally

Start with a local installation or a source checkout with built images.
Use Docker Compose 2.24.4 or later. In the stack directory, add
`CRW_MONITORING=1` to `.env`. To include Grafana, also set
`CRW_GRAFANA=1` and set `CRW_GRAFANA_PASSWORD` to a unique password
before the first start. Keep this file private.

Run `crw-aio up` for the command-line installation or `scripts/up.sh`
from the repository. For a new setup with the Node.js installer, export
the same variables in your shell before running setup. Keep them set
when you repeat setup. Choose different values for `CRW_MONITOR_PORT`
and `CRW_GRAFANA_PORT` if you run two channels.

![Docker Compose configuration check with both options on](images/monitor-docker.png)

Open [CRW Monitor](http://127.0.0.1:3002/) or sign in to
[Grafana](http://127.0.0.1:3003/d/crw-aio) as `admin`.
Both ports bind to localhost. Prometheus has no published port.
Named volumes keep metrics and Grafana settings across restarts.
Changing the password variable doesn't reset an existing account.

![Grafana with local test requests](images/monitor-grafana.png)

To turn monitoring off, stop the stack with the same options, remove
the monitoring settings, and start it again.

### Kubernetes with kube-prometheus-stack

The chart uses an existing Prometheus Operator and Grafana dashboard
sidecar. Start with the [Kubernetes guide](https://github.com/swack-tools/crw-build-aio-mcp/blob/main/k8s/README.md).
Copy the `monitoring` section from
[the example](https://github.com/swack-tools/crw-build-aio-mcp/blob/main/monitoring/values.example.yaml)
into your private `values.yaml`. Keep the existing API settings.

- Match `serviceMonitor.labels` to the selector on your Prometheus resource.
  Set `serviceMonitor.namespace` and `serviceMonitor.podLabels` to the namespace
  and labels of the Prometheus pods. Allow Prometheus to discover the CRW namespace.
- Set `dashboard.prometheusUrl` to your internal Prometheus service URL.
  The monitor queries only its own namespace.
- Set `grafana.enabled` to publish a dashboard ConfigMap. The default label
  is `grafana_dashboard: "1"`. Match `grafana.labels` to your sidecar and
  make sure it watches the CRW namespace. Select your Prometheus data
  source and namespace in **CRW AIO · API performance**.

Preview the resources without printing their contents. The example
includes an optional route.

![Helm preview of the optional monitoring resources](images/monitor-helm.png)

Run `just k8s-up`. The deployment replaces the CRW pod, so expect a
brief interruption. Check the target in Prometheus and open the
monitor through a local connection.

```sh
kubectl -n crw get servicemonitor,deployments
kubectl -n crw port-forward service/crw-monitor 3002:8000
```

To use a private hostname, set `monitoring.dashboard.route.enabled` to
`true`. Set `hostname`, `gateway`, `namespace`, and `listener` in that
section. Set `proxyLabels` to match the gateway pods. Use a cluster
that enforces NetworkPolicy. Point DNS at a Gateway API listener with a matching TLS
certificate. Allow routes from the CRW namespace. Run `just k8s-up` again
and check `kubectl -n crw describe httproute crw-monitor` for
`Accepted` and `ResolvedRefs`. The dashboard has no built-in sign-in.
Use a private gateway or enforce authentication there. Keep Prometheus private.

### Verify the measurements

Call `/v1/capabilities` through your usual API connection. Wait for two
scrapes, repeat the request, and refresh the dashboard after another scrape.
Prometheus estimates counts from changes between samples. The first request
for a new status and method can precede the first sample. Counts can vary
slightly from exact totals. An idle window has no latency or success rate.
A dash indicates a missing measurement.

### Scrape outcomes and container resources

Both dashboards distinguish API success from synchronous scrape success.
For a POST to `/v1/scrape` or `/v2/scrape`, the observer checks CRW's
`success` flag and the target status in `data.metadata.statusCode`.
A successful scrape requires both a true flag and a 2xx target status.
HTTP errors count as failures except for 401 and 403 responses, which
the observer excludes. The rate excludes unknown results, including
incomplete metadata and successful HTTP responses over 2 MiB. The
observer streams the full response to the client. It counts the final
renderer when CRW reports one. These measurements exclude batch jobs
and don't assess content quality.

The observer reports categories for the request and response content
types and the request's `Accept` header. It counts recognized query and
JSON field names on the scrape, search, and capabilities routes. It
doesn't store field values, authorization headers, cookies, or bodies.
The observer sees plain HTTP behind the TLS endpoint.

To include target hostnames from scrape responses, set
`CRW_CAPTURE_HOSTS=1` in Docker or `monitoring.captureHosts: true` in
Helm. The default is off. Anyone with access to the dashboards or
Prometheus can see these names. Limit access before enabling this
option. Each observer tracks up to 128 distinct names per process and
groups additional names under **other**. The first sample can miss a
single request. Turning off collection doesn't delete existing history.

Kubernetes uses kubelet container metrics. If only the dashboard pod
has measurements, the **dashboard (pod)** entry includes pod overhead.
The default Grafana pod filter matches names starting with `crw-`.
Adjust it for other release names.

For Docker, run the collector on the host from the stack directory
with Python 3. It uses the Docker command-line tool and leaves the Docker socket
outside the monitoring containers. Use your project's name from
`docker compose ls`. The source checkout defaults to `crw-config`.

```sh
python3 scripts/monitor-stats.py --project crw-config
```

Keep the collector running or schedule it with `--once` every 15 seconds.
It writes only CPU and memory measurements with container labels to
`monitoring/stats/containers.prom`. Samples expire after a minute.
