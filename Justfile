# crw-config — CRW with all three stealth tiers (Google Chrome, impersonated-http,
# Camoufox), every app image built from upstream source.

set shell := ["bash", "-euo", "pipefail", "-c"]

host_arch := if arch() == "aarch64" { "arm64" } else { "amd64" }

# List recipes
default:
    @just --list --unsorted

# ── sources ──────────────────────────────────────────────────────────────

# Clone any missing upstream into ~/.crw/src
fetch *names:
    scripts/fetch-sources.sh {{ names }}

# Pull every upstream (fast-forward) and rebuild what changed
update: && build
    scripts/fetch-sources.sh --update

# ── build ────────────────────────────────────────────────────────────────

# Build every image for this machine's arch
build: (_build host_arch)

# Build every image for linux/arm64
build-arm64: (_build "arm64")

# Build every image for linux/amd64
build-x86: (_build "amd64")

# Build both arches as multi-arch images (Camoufox is compiled twice: hours)
build-all: fetch
    scripts/prep-sources.sh
    scripts/build-camoufox.sh arm64
    scripts/build-camoufox.sh x86_64
    scripts/build-images.sh all

# build-all, then push to $REGISTRY (set it in .env, e.g. docker.io/you/)
push: build-all
    scripts/build-images.sh all --push

# Compile just the Camoufox browser zip into ~/.crw/dist (FORCE=1 to rebuild)
build-camoufox arch=host_arch:
    scripts/build-camoufox.sh {{ arch }}

# Build the native crw-mcp proxy binary into bin/
build-mcp:
    @scripts/build-mcp.sh
    @# Copy to a new file and rename it into place: overwriting a binary macOS
    @# has already run keeps its old signature cached, and the kernel then kills
    @# the new one on launch (exit 137), so the MCP clients fail to connect.
    @source scripts/lib.sh && mkdir -p bin && cp "$(src_dir crw)/target/release/crw-mcp" bin/crw-mcp.new && mv -f bin/crw-mcp.new bin/crw-mcp

[private]
_build arch: fetch
    scripts/prep-sources.sh
    scripts/build-camoufox.sh {{ arch }}
    scripts/build-images.sh {{ arch }}

# ── run ──────────────────────────────────────────────────────────────────

# Build (cached) and start the stealth stack, then print the live renderers
up-stealth: build
    scripts/up.sh

alias run-stealth := up-stealth

# Start without Camoufox: less memory and no Camoufox compile, but no fallback, so a page Chrome is blocked on fails as anti_bot
up-minimal: fetch
    scripts/prep-sources.sh
    scripts/build-images.sh {{ host_arch }} crw chrome-stealth searxng
    scripts/up.sh --minimal

# Stop the stack
down:
    source scripts/lib.sh && compose down

# Show service status
ps:
    source scripts/lib.sh && compose ps

# Follow logs (all services, or the ones named)
logs *services:
    source scripts/lib.sh && compose logs -f --tail=100 {{ services }}

# Print /v1/capabilities
caps:
    source scripts/lib.sh && curl -fsS "$(crw_url)/v1/capabilities" | python3 -m json.tool

# ── MCP ──────────────────────────────────────────────────────────────────

# Install the crw MCP server and crw's agent skills into Claude, Codex and Antigravity (asks first)  [--dry-run] [--yes]
install *flags: build-mcp
    @scripts/install-mcp.sh install all {{ flags }}
    @scripts/install-skills.sh install all {{ flags }}

# Install into Claude Code + Claude Desktop (asks first)  [--dry-run] [--yes]
install-claude *flags: build-mcp
    @scripts/install-mcp.sh install claude {{ flags }}
    @scripts/install-skills.sh install claude {{ flags }}

# Install into Codex CLI + ChatGPT desktop (asks first)  [--dry-run] [--yes]
install-codex *flags: build-mcp
    @scripts/install-mcp.sh install codex {{ flags }}
    @scripts/install-skills.sh install codex {{ flags }}

# Register only the crw MCP server globally with OpenCode (asks first)  [--dry-run] [--yes]
install-opencode *flags: build-mcp
    @scripts/install-mcp.sh install opencode {{ flags }}

# Install into the Antigravity app, IDE and agy (asks first)  [--dry-run] [--yes]
install-antigravity *flags: build-mcp
    @scripts/install-mcp.sh install antigravity {{ flags }}
    @scripts/install-skills.sh install antigravity {{ flags }}

# Remove the crw MCP server and skills from Claude, Codex and Antigravity (asks first)  [--dry-run] [--yes]
uninstall *flags:
    @scripts/install-mcp.sh uninstall all {{ flags }}
    @scripts/install-skills.sh uninstall all {{ flags }}

# Remove from Claude Code + Claude Desktop (asks first)  [--dry-run] [--yes]
uninstall-claude *flags:
    @scripts/install-mcp.sh uninstall claude {{ flags }}
    @scripts/install-skills.sh uninstall claude {{ flags }}

# Remove from Codex CLI + ChatGPT desktop (asks first)  [--dry-run] [--yes]
uninstall-codex *flags:
    @scripts/install-mcp.sh uninstall codex {{ flags }}
    @scripts/install-skills.sh uninstall codex {{ flags }}

# Remove from the Antigravity app, IDE and agy (asks first)  [--dry-run] [--yes]
uninstall-antigravity *flags:
    @scripts/install-mcp.sh uninstall antigravity {{ flags }}
    @scripts/install-skills.sh uninstall antigravity {{ flags }}

# Install only the skills (when to search, scrape, map, crawl, parse, extract)  [claude|codex|antigravity|all] [--dry-run] [--yes]
install-skills target="all" *flags: fetch
    @scripts/install-skills.sh install {{ target }} {{ flags }}

# Remove only the skills  [claude|codex|antigravity|all] [--dry-run] [--yes]
uninstall-skills target="all" *flags:
    @scripts/install-skills.sh uninstall {{ target }} {{ flags }}

# ── release ──────────────────────────────────────────────────────────────

# Assemble the DMG's contents from local images into build/bundle (to test install.sh)
bundle prefix="crw-config/" tag="local":
    rm -rf build/bundle
    scripts/release-bundle.sh {{ prefix }} {{ tag }} build/bundle

# Tag v<version> (signed), push it and open a draft release; CI builds and publishes it
release version:
    scripts/release.sh {{ version }}

# ── tests ────────────────────────────────────────────────────────────────

# Scrape through each stealth tier over HTTP, plus a bot-check report
test-stealth:
    scripts/test-stealth.sh

# Apply patches/crw and run the offline unit tests they add (needs cargo)
test-patches:
    scripts/test-patches.sh

# Check the docs against the Google style with Vale (needs vale)
lint-docs *files:
    scripts/lint-docs.sh {{ files }}

# Ask Claude Code to scrape through each tier via the crw MCP server
test-stealth-claude:
    scripts/test-agent.sh claude

# Ask Codex to scrape through each tier via the crw MCP server
test-stealth-codex:
    scripts/test-agent.sh codex

# Ask agy to scrape through each tier via the crw MCP server (needs an allow rule, see docs/build-from-source.md)
test-stealth-antigravity:
    scripts/test-agent.sh antigravity

# Install or upgrade the full stack in the current Kubernetes context
k8s-up:
    #!/usr/bin/env bash
    set -euo pipefail
    args=(--set-file settings=config/searxng/settings.yml)
    if [[ -n "${CRW_K8S_VALUES:-}" ]]; then
      args+=(-f "$CRW_K8S_VALUES")
    elif [[ -f values.yaml ]]; then
      args+=(-f values.yaml)
    fi
    if [[ -n "${CRW_TZ:-}" ]]; then args+=(--set-string "timezone=$CRW_TZ"); fi
    helm upgrade --install crw ./k8s --namespace "${CRW_NAMESPACE:-crw}" --create-namespace \
      "${args[@]}" --wait --timeout 15m

# Connect local MCP clients to the pod until interrupted
k8s-forward:
    kubectl -n "${CRW_NAMESPACE:-crw}" port-forward --address 127.0.0.1 deployment/crw "${CRW_HOST_PORT:-3000}:3000"

# Remove only the Helm release, keeping its namespace
k8s-down:
    helm uninstall crw --namespace "${CRW_NAMESPACE:-crw}" --wait

# Validate the chart without a cluster
k8s-test:
    scripts/test-k8s.sh
