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

## Set up Codex

The installer calls this option **ChatGPT Desktop (Codex)**.
It configures local Codex. To add the catalog manually, run the following command.

```sh
codex plugin marketplace add https://github.com/swack-tools/ai-plugin-marketplace.git
```

Open **Plugins**, select `Swack Tools Community`,
and check your channel. If you skipped the catalog, run `codex mcp list` to
check the direct connection. For a managed workspace, ask an administrator about
[marketplace import](https://help.openai.com/en/articles/20001504).
A local installation can't grant workspace permissions.

![Illustration of the Codex marketplace and nightly option](images/codex.svg)

*Illustration of the marketplace. Your plugin list may differ.*

In Codex 26.1218.51550, start a new local chat for each channel.
For stable, ask “Use only `crw_scrape` from `aio-crw` to fetch
`https://example.com` and report the first heading.”
For nightly, replace `aio-crw` with `aio-crw-nightly`.
If Codex asks for approval, check the server and URL before you allow the call.
Look for **Example Domain** in the response.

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
