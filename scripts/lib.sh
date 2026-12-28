# Shared helpers, sourced by every script in scripts/.
# shellcheck shell=bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BIN="$ROOT/bin"
BUILD="$ROOT/build"

log()  { printf '\033[1;34m==>\033[0m %s\n' "$*" >&2; }
warn() { printf '\033[1;33mwarn:\033[0m %s\n' "$*" >&2; }
die()  { printf '\033[1;31merror:\033[0m %s\n' "$*" >&2; exit 1; }

# .env is optional; variables already set in the environment win.
load_env() {
  [[ -f "$ROOT/.env" ]] || return 0
  local line key
  while IFS= read -r line || [[ -n "$line" ]]; do
    [[ "$line" =~ ^[[:space:]]*(#|$) ]] && continue
    key="${line%%=*}"
    [[ -n "${!key+x}" ]] || export "$line"
  done < "$ROOT/.env"
}
load_env

# The upstream clones are thousands of files and a Camoufox zip is over a gigabyte,
# so they live outside this folder, which then stays small enough to attach to a
# Claude project. A stamp says which sources built a zip, so it stays with the zip.
CRW_HOME="${CRW_HOME:-$HOME/.crw}"
SRC="$CRW_HOME/src"
DIST="$CRW_HOME/dist"
STAMPS="$CRW_HOME/.stamps"

# A checkout's stack is crw-config, a release install's (no Justfile) crw-aio.
# The install's .env says so too, but its first start runs before that exists.
if [[ -f "$ROOT/Justfile" ]]; then
  export PROJECT="${PROJECT:-crw-config}"
else
  export PROJECT="${PROJECT:-crw-aio}"
fi
export TAG="${TAG:-local}"

# Set KEY=value in .env, replacing an existing line.
set_env_var() {
  local key="$1" value="$2" tmp
  tmp="$(mktemp)"
  touch "$ROOT/.env"
  awk -v k="$key" -v v="$value" '
    index($0, k "=") == 1 { print k "=" v; done = 1; next } { print }
    END { if (!done) print k "=" v }' "$ROOT/.env" > "$tmp"
  cat "$tmp" > "$ROOT/.env"
  rm -f "$tmp"
  export "$key=$value"
}

# First run: copy .env.example and generate the secrets it leaves empty.
ensure_env() {
  [[ -f "$ROOT/.env" ]] || { cp "$ROOT/.env.example" "$ROOT/.env"; log "created .env"; }
  local key
  for key in SEARXNG_SECRET_KEY; do
    grep -q "^$key=." "$ROOT/.env" || set_env_var "$key" "$(openssl rand -hex 24)"
  done
  load_env
}

# name|git url — every upstream checks out its default branch unless
# <NAME>_REF is set (e.g. CAMOUFOX_REF=v152.0.4-beta.28).
SOURCES=(
  "crw|https://github.com/fastcrw/crw.git"
  "camoufox|https://github.com/daijro/camoufox.git"
  "camofox-browser|https://github.com/jo-inc/camofox-browser.git"
  "searxng|https://github.com/searxng/searxng.git"
  "searxng-base|https://codeberg.org/searxng/base.git"
)

env_name() { echo "$1" | tr 'a-z-' 'A-Z_'; }

# Path of a source checkout; SRC_<NAME>=/path points at an existing clone.
src_dir() {
  local var
  var="SRC_$(env_name "$1")"
  echo "${!var:-$SRC/$1}"
}

src_ref() {
  local var
  var="$(env_name "$1")_REF"
  echo "${!var:-}"
}

src_sha() { git -C "$(src_dir "$1")" rev-parse HEAD; }

sha256() { if command -v sha256sum >/dev/null; then sha256sum; else shasum -a 256; fi | cut -d' ' -f1; }

# What a Camoufox compile depends on: upstream's browser/ tree (the builder's
# whole context, minus its tests), our patches/camoufox/, and build-camoufox.sh.
# Upstream commits most days, mostly outside browser/ (README, the Python and
# TypeScript libraries), so keying on the commit would recompile for nothing.
# Prints <browser-hash:12>-<script-hash:8>, the camoufox-dist tag prefix.
camoufox_key() {
  local src tree script patch
  src="$(src_dir camoufox)"
  tree="$({
    git -C "$src" ls-tree -r HEAD -- browser | grep -v $'\tbrowser/tests/'
    for patch in $(patch_files camoufox); do cat "$patch"; done
  } | sha256)"
  script="$(cat "$ROOT/scripts/build-camoufox.sh" "$ROOT/docker/camoufox-builder/Dockerfile" | sha256)"
  echo "${tree:0:12}-${script:0:8}"
}

# Our fixes to upstream source live in patches/<name>/*.patch. prep-sources.sh
# reapplies them on each run; fetch-sources.sh reverts them
# before pulling. A patch that no longer applies stops the build. They apply in
# name order, since a later one can build on an earlier one's lines (compgen
# lists them in directory order).
patch_files() { compgen -G "$ROOT/patches/$1/*.patch" | LC_ALL=C sort || true; }

apply_patches() {
  local name="$1" dir patch override
  dir="$(src_dir "$name")"
  override="SRC_$(env_name "$name")"
  # Start clean: once a later patch has changed an earlier one's lines, the
  # earlier one can't be recognized as applied, so a rerun would stop here.
  [[ -n "${!override:-}" ]] || revert_patches "$name"
  for patch in $(patch_files "$name"); do
    if [[ -n "${!override:-}" ]]; then
      warn "$name: $override is your checkout, so it is not patched; apply $patch yourself"
      return
    fi
    git -C "$dir" apply --check "$patch" 2>/dev/null ||
      die "$(basename "$patch") no longer applies to $name: upstream changed, update patches/$name/"
    git -C "$dir" apply "$patch"
    log "$name: applied $(basename "$patch")"
  done
}

revert_patches() {
  local dir patch
  dir="$(src_dir "$1")"
  [[ -n "$(patch_files "$1")" ]] || return 0
  # Last applied first: a later patch can build on an earlier one's lines.
  for patch in $(patch_files "$1" | LC_ALL=C sort -r); do
    if git -C "$dir" apply --reverse --check "$patch" 2>/dev/null; then
      git -C "$dir" apply --reverse "$patch"
    fi
  done
  # What's left came from an older version of a patch, which these can't undo, or
  # from someone's edits. The patches can't go on top of it, so a stash keeps it.
  if [[ -n "$(git -C "$dir" status --porcelain --untracked-files=no)" ]]; then
    warn "$1: stashed changes the patches couldn't undo, such as an older version of one; see them with: git -C $dir stash show -p"
    git -C "$dir" -c user.name=crw-config -c user.email=crw-config@localhost \
      stash push --quiet -m "crw-config: changes patches/$1 couldn't undo"
  fi
}

# Docker arch of this host: arm64 | amd64
host_arch() {
  case "$(uname -m)" in
    arm64|aarch64) echo arm64 ;;
    x86_64|amd64) echo amd64 ;;
    *) die "unsupported host arch $(uname -m)" ;;
  esac
}

# Normalise any arch spelling to Docker's (arm64 | amd64) or Camoufox's (arm64 | x86_64).
docker_arch() {
  case "$1" in
    arm64|aarch64) echo arm64 ;;
    amd64|x86_64|x86) echo amd64 ;;
    *) die "unknown arch: $1" ;;
  esac
}
camoufox_arch() {
  case "$(docker_arch "$1")" in
    arm64) echo arm64 ;;
    amd64) echo x86_64 ;;
  esac
}

# The stack is docker-compose.yml: this repo's, or the one a release bundle
# (scripts/release-bundle.sh) generates from it with pinned registry images.
compose() {
  ensure_env
  local files=(-f "$ROOT/docker-compose.yml")
  # up.sh --minimal: the stack without Camoufox (docker-compose.minimal.yml).
  [[ -z "${CRW_MINIMAL:-}" ]] || files+=(-f "$ROOT/docker-compose.minimal.yml")
  if [[ "${CRW_MONITORING:-0}" == 1 && "${CRW_BASE_ONLY:-0}" != 1 ]]; then
    files+=(-f "$ROOT/docker-compose.monitoring.yml")
    [[ "${CRW_GRAFANA:-0}" != 1 ]] || files+=(-f "$ROOT/docker-compose.grafana.yml")
  fi
  docker compose -p "$PROJECT" --env-file "$ROOT/.env" "${files[@]}" "$@"
}

crw_url() { echo "http://127.0.0.1:${CRW_HOST_PORT:-3000}"; }

# Whether Antigravity (the app, the IDE or agy) is on this machine.
antigravity_present() {
  command -v agy >/dev/null || [[ -x "$HOME/.local/bin/agy" || -d "$HOME/.gemini" ]] && return 0
  [[ "$(uname -s)" == Darwin ]] &&
    [[ -d /Applications/Antigravity.app || -d "/Applications/Antigravity IDE.app" ]]
}

# Name a command in messages: `just <recipe>` in a checkout, `crw-aio <cmd>` in
# a release bundle (which has no Justfile).
hint() {
  if [[ -f "$ROOT/Justfile" ]]; then echo "just $1"; else echo "crw-aio $2"; fi
}
