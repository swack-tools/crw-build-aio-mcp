<!-- vale Google.Headings = NO -->
# crw-build-aio-mcp
<!-- vale Google.Headings = YES -->

[![Latest release](https://img.shields.io/github/v/release/swack-tools/crw-build-aio-mcp)](https://github.com/swack-tools/crw-build-aio-mcp/releases/latest)
[![Tests](https://github.com/swack-tools/crw-build-aio-mcp/actions/workflows/test.yml/badge.svg)](https://github.com/swack-tools/crw-build-aio-mcp/actions/workflows/test.yml)
[![License: AGPL-3.0-or-later](https://img.shields.io/badge/license-AGPL--3.0--or--later-blue)](LICENSE)

crw-build-aio-mcp runs [CRW](https://github.com/fastcrw/crw), a
Firecrawl-compatible web scraper, on your own machine with all three of its
stealth tiers turned on. It also registers CRW's Model Context Protocol (MCP)
server, so Claude, Codex, and Antigravity can scrape and search the web through
your local stack, and installs CRW's agent skills, which teach them which tool a
task needs: search, scrape, map, crawl, parse, or extract.

| Tier | Description | Where it runs |
|---|---|---|
| `chrome` | Google Chrome on a virtual display, driven over the Chrome DevTools Protocol (CDP) | `chrome-stealth` container |
| `camoufox` | Camoufox, a fingerprint-spoofing Firefox fork, behind the camofox-browser REST server | `camofox` container |
| `impersonated-http` | No browser. Mimics Chrome's TLS and HTTP/2 fingerprint | Inside `crw` |

You can leave `renderer` unset. CRW first checks the URL over HTTP, then
renders pages in Chrome and falls back to Camoufox when configured. A destination
policy refusal stops the request from switching renderers.

On a machine short on memory, `just up-minimal` starts the stack without
Camoufox, so a page that Chrome is blocked on fails instead of falling back. See
[Run with less memory](docs/build-from-source.md#run-with-less-memory).

CRW processes PDFs from the HTTP response. See the historical
[anti-bot results](docs/anti-bot-results.md) for earlier tests.

Rendering in Chrome costs a second or more per page. When speed matters more
than stealth, set `renderer: "impersonated-http"` to fetch the page without a
browser in well under a second, or `renderJs: false` to use plain HTTP. Either
returns a page that draws its content with JavaScript, such as a shop's product
grid, as an empty shell, so check that the result carries what you need.

## Install AIO CRW

Choose **AIO CRW** for stable releases or **AIO CRW - Nightly** for daily builds.
Open [Releases](https://github.com/swack-tools/crw-build-aio-mcp/releases).
Use the latest stable tag or the newest nightly prerelease. Download one package
for your processor into an empty folder. Compare its SHA-256 hash with `SHA256SUMS`
from the same release. Use `Get-FileHash` on Windows, `shasum -a 256` on macOS,
or `sha256sum` on Linux.

Install Node.js 22 or later. For Linux, install a distribution package that
provides `nodejs` 22 or later. Install the command-line tools for the apps
you want to use. Quit the desktop apps before setup.

### Choose a server and apps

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

### Set up macOS on Apple silicon

Open the signed disk image on macOS 14 or later. Double-click **Install AIO CRW**,
choose your apps, enter the server address, and click **Install**. Wait for
the result before ejecting the disk.

![Mac installer with the three apps and marketplace selected](docs/images/mac.png)

The installer selects all three apps and the marketplace by default.
Clear `Add the Swack Tools marketplace where supported` for direct setup.
This leaves existing catalogs in place.

![Direct setup with the same three apps selected](docs/images/mac-direct.png)

### Windows

Choose the ARM64 MSI for Windows on Arm or the AMD64 MSI for Intel and AMD
computers. Double-click the MSI. Open **AIO CRW Setup** from Start if the
setup window doesn't appear. Select the apps and marketplace checkbox as your usual user.

![Windows installer with the three apps and marketplace selected](docs/images/windows.png)

### Ubuntu and Debian

Choose the DEB matching `dpkg --print-architecture`. In the download folder,
install the package and run setup as your own user. For a nightly package,
replace `aio-crw-setup` with `aio-crw-nightly-setup` on either Linux distribution.

```sh
sudo apt install ./aio-crw-*.deb
aio-crw-setup
```

![Example of choosing Codex on Debian](docs/images/ubuntu.gif)

### Other Linux distributions

On RHEL or Fedora, choose the RPM matching `uname -m`, either `x86_64` or `aarch64`.
Run the following commands in the download folder.

```sh
sudo dnf install ./aio-crw-*.rpm
aio-crw-setup
```

![Installing the nightly RPM and choosing Codex on Fedora](docs/images/fedora.gif)

### Set up Claude

Setup adds a local MCP server to `claude_desktop_config.json`.
With the marketplace option, setup also uses the Claude Code command-line tool if available.
In Claude Desktop 20.5529.0, open **Plugins → Add → Add marketplace →
Add from a repository**. Enter `swack-tools/ai-plugin-marketplace`.
Select the repository and click **Sync**.

![Check the GitHub address before you click Sync](docs/images/claude-sync.png)

Open **Plugins** and select **swack-tools-community** under **Marketplaces added with Claude Code**
if it appears there. Choose `Aio crw` or `Aio crw nightly`.
Click **Add to this computer** if available. Your organization might require approval.

![Added shows the two installed versions in Claude](docs/images/claude-catalog.png)

For the local connection, open **Plugins** and choose `aio-crw` or
`aio-crw-nightly` under your installed plugins. Expand the server under
**Overview → Local MCP servers**. Check for `crw_scrape` in **Tools**.

![Claude lists nine tools for the local nightly server](docs/images/claude-tools.png)

To test a local connection, start a new chat in **Claude**. Ask “Use only
`aio-crw` to call `crw_scrape` with just the URL `https://example.com`.
Return the page title, server, and tool.” If Claude asks, check the server
and URL before you choose **Allow once**.

![Claude returns Example Domain through the stable server](docs/images/claude-stable.png)

AIO CRW 0.0.11 shows `aio-crw` as the server. For AIO CRW - Nightly,
start another chat and replace `aio-crw` with `aio-crw-nightly`.

![Claude returns Example Domain through the nightly server](docs/images/claude-nightly.png)

Nightly `0.0.0-nightly.20261228.52340826389.1` returned the same title
through `aio-crw-nightly`. Both tests used local MCP servers.

### Set up Codex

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

![Illustration of the Codex marketplace and nightly option](docs/images/codex.svg)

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

### Antigravity

Setup runs `agy plugin install` on the bundled directory. The command-line tool supports
direct installation. To browse more plugins, visit the [marketplace](https://ai.swacktech.com/).
For manual installation, extract your channel's Antigravity ZIP from Releases,
open the extracted folder in a terminal and run `agy plugin install .`

Restart Antigravity. Open **Plugins → Installed**, choose **This computer**,
and search for `aio-crw`. Open a card to check its version and MCP server.
If necessary, run `agy plugin enable aio-crw` or `agy plugin enable aio-crw-nightly`.

![Both channels in Antigravity 2.43.1](docs/images/agy-installed.png)

Start a new conversation on **This computer**. Ask the agent to use only
`crw_scrape` from `aio-crw_crw` to fetch `https://example.com` and report
the title. Expand **Worked for** and **Explored** to check the tool and server.

![Stable 0.0.11 returns Example Domain](docs/images/agy-stable.png)

For nightly, repeat the request with `aio-crw-nightly_crw`.
Both channels can run together. The tool name alone doesn't identify the channel.

![Nightly 0.0.0-nightly.20261228.52221715452.1 returns Example Domain](docs/images/agy-nightly.png)

### Verify and update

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

### Switch or remove a channel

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

[Illustrated installation guide](https://swack-tools.github.io/crw-build-aio-mcp/) · [Build from source](docs/build-from-source.md)

## Run on Kubernetes

See the [Kubernetes guide](k8s/README.md) for localhost, private HTTPS with
cert-manager, and self-signed certificates.

Use Helm, kubectl, and just with a Linux cluster that enforces network
policies. Use a dedicated namespace with no other policies that grant
access. The chart runs all four release images in one pod. Allow about
6 GiB of memory and space for the images. The browsers have no authentication.
The chart allows DNS to the system namespace and public IPv4 web traffic
on ports 80 and 443.

```sh
kubectl config current-context
cp values.yaml.example values.yaml
just k8s-test
```

Edit the root `values.yaml` to set the browser time zone. Git ignores
this file. Leave [the chart defaults](k8s/values.yaml) unchanged.
Set `CRW_K8S_VALUES` to use a different file or `CRW_TZ` to override the
time zone. Set `CRW_NAMESPACE` for all commands to change the namespace
from `crw`.

### Connect through a private gateway

Use a Gateway API v1 controller with an HTTPS listener that accepts routes
from the CRW namespace. Point a private DNS name at the gateway and check
that the listener certificate covers it. In `values.yaml`, set
`route.enabled` to `true` and fill in the hostname, gateway name, namespace,
listener name, and proxy pod labels. The chart allows only matching pods
in that namespace to reach the API on port 3000.

Create an API key once. Keep the key outside the repository.

```sh
umask 077
mkdir -p "$HOME/.config/crw"
openssl rand -hex 32 | tr -d '\n' > "$HOME/.config/crw/api-key"
kubectl create namespace "${CRW_NAMESPACE:-crw}" --dry-run=client -o yaml | kubectl apply -f -
kubectl -n "${CRW_NAMESPACE:-crw}" create secret generic crw-api \
  --from-file=key="$HOME/.config/crw/api-key"
just k8s-up
kubectl -n "${CRW_NAMESPACE:-crw}" describe httproute crw
```

Check that the gateway accepts the route and resolves the backend.
Use `just build-mcp` if you need the local proxy. In your MCP client's
stdio settings, set the command to the absolute path to `bin/crw-mcp`.
Set `CRW_API_URL` to your origin, such as `https://crw.example.com`, and
supply the file contents as `CRW_API_KEY`. For example, you can use a
private executable script as the command to load the key at startup.

```sh
#!/bin/sh
set -eu
export CRW_API_URL=https://crw.example.com
CRW_API_KEY=$(cat "$HOME/.config/crw/api-key")
export CRW_API_KEY
exec /absolute/path/to/bin/crw-mcp "$@"
```

Restart the client and ask it to scrape `https://example.com` with
`crw_scrape`. The route serves the CRW HTTP API. The local proxy speaks MCP.

### Connect without a gateway

Leave `route.enabled` off. Run `just k8s-up` and keep `just k8s-forward`
running. The chart creates no Service or `HTTPRoute`. The proxy uses
`http://127.0.0.1:3000` by default. Stop the Docker stack first or set
`CRW_HOST_PORT` and update `CRW_API_URL`. Restart the forward if the pod changes.

### Upgrade or remove the stack

Repeat `just k8s-up` with the same settings to upgrade. Run `just k8s-down`
to remove the release. The namespace and any API key you created remain.

## Scrape and search

Ask your MCP client to scrape a page or search the web. The server provides
`crw_scrape`, `crw_search`, `crw_crawl`, `crw_map`, `crw_extract`, and
`crw_parse_file`.

CRW also serves Firecrawl's API on `http://127.0.0.1:3000`. If that port is busy
when the stack starts, you can choose the next free one. Leave `renderer` unset
to get the stealth order.

To scrape one page:

```sh
curl -s localhost:3000/v1/scrape -H 'content-type: application/json' \
  -d '{"url":"https://example.com","formats":["markdown"]}'
```

To search, with the hits in `data.results`:

```sh
curl -s localhost:3000/v1/search -H 'content-type: application/json' \
  -d '{"query":"crw scraper","limit":5}'
```

To search and scrape each hit, with the content in `data.results[].markdown`:

```sh
curl -s localhost:3000/v1/search -H 'content-type: application/json' \
  -d '{"query":"crw scraper","limit":3,"scrapeOptions":{"formats":["markdown"]}}'
```

A search goes through SearXNG to public search engines without a browser, so
only the scrape of each hit uses the stealth tiers.

With `renderJs: false`, a scrape uses plain HTTP with a Chrome User-Agent, then
the `impersonated-http` tier if the site blocks that.

## Documentation

| Page | Read it to |
|---|---|
| [Install from a release](docs/install.md) | Install, upgrade, manage, and remove the Mac release |
| [Build from source](docs/build-from-source.md) | Build the stack, run it on Linux, and look up `just` recipes |
| [How it works](docs/how-it-works.md) | Understand the services, the stealth settings, and each patch to CRW |
| [Anti-bot results](docs/anti-bot-results.md) | See which sites and fingerprint tests it passes, and its known limits |
| [CI and releases](docs/ci-and-releases.md) | Understand how images and releases get built and published |
| [Contributing](CONTRIBUTING.md) | Send a change, run the tests, and check the docs |

## License

This project is licensed under the
[GNU Affero General Public License v3.0 or later](LICENSE)
(`AGPL-3.0-or-later`). If you modify it and distribute it, or let people use
your modified version over a network, such as a hosted MCP or scraping service,
you must offer those users the complete source of your version under the same
license.

The bundled upstream projects keep their own licenses. CRW and SearXNG are
AGPL-3.0, Camoufox is MPL-2.0, and Google Chrome is under Google's terms of
service. The patches in `patches/crw/` are modifications of CRW, so CRW's AGPL
covers them as well as this project's.

Building and running these projects locally is fine. Publishing the images with
`just push` or offering the stack as a service carries their terms.
