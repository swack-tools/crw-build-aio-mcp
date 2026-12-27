#!/usr/bin/env bash
# Build the Camoufox browser for Linux from ~/.crw/src/camoufox → ~/.crw/dist/camoufox-*-lin.<arch>.zip
# Usage: build-camoufox.sh [arm64|x86_64]   (default: host arch)
#
# With REGISTRY set (or CAMOUFOX_DIST_REGISTRY, e.g. docker.io/you/), it first
# fetches the zip CI built for the same inputs from <registry>crw-config-
# camoufox-dist:<key>-<arch>, which takes about a minute instead of hours.
# CAMOUFOX_PULL=0 or FORCE=1 skips that and compiles.
#
# Uses upstream's own builder image (browser/Dockerfile) on linux/amd64, the
# host upstream tests and cross-compiles from. Set CAMOUFOX_BUILDER_PLATFORM to
# try another. A cold build takes hours under emulation; toolchains persist in
# a named volume per Firefox version, and ccache in one that outlives versions,
# so later builds are incremental. CAMOUFOX_CCACHE=<absolute dir> keeps ccache
# in that directory instead (CI saves it to the GitHub cache between runs).
source "$(dirname "$0")/lib.sh"

arch="$(camoufox_arch "${1:-$(host_arch)}")"
src="$(src_dir camoufox)"
[[ -d "$src/browser" ]] || die "missing $src — run: just fetch"
key="$(camoufox_key)"
stamp="$STAMPS/camoufox-$arch"
mkdir -p "$DIST" "$STAMPS"

zip_for_arch() {
  { compgen -G "$DIST/camoucat-*-lin.$arch.zip" || compgen -G "$DIST/camoufox-*-lin.$arch.zip"; } | head -1 || true
}

exit_if_up_to_date() {
  if [[ -f "$stamp" && "$(cat "$stamp")" == "$key" && -n "$(zip_for_arch)" ]]; then
    log "camoufox $arch is up to date ($(basename "$(zip_for_arch)"))"
    exit 0
  fi
}

# Copy the zips out of the camoufox-dist image CI pushed for this key.
pull_from_registry() {
  local registry="${CAMOUFOX_DIST_REGISTRY:-${REGISTRY:-}}" ref out
  [[ -n "$registry" && "${CAMOUFOX_PULL:-1}" != 0 ]] || return 1
  ref="${registry}${PROJECT}-camoufox-dist:$key-$arch"
  docker buildx imagetools inspect "$ref" >/dev/null 2>&1 || {
    log "no prebuilt camoufox at $ref; compiling"
    return 1
  }
  log "fetching prebuilt camoufox $arch from $ref"
  out="$(mktemp -d)"
  printf 'FROM %s\n' "$ref" |
    docker buildx build --quiet --platform "linux/$(docker_arch "$arch")" -o "type=local,dest=$out" - >/dev/null ||
    { rm -rf "$out"; warn "could not fetch $ref; compiling"; return 1; }
  local z
  z="$({ compgen -G "$out/camoucat-*-lin.$arch.zip" || compgen -G "$out/camoufox-*-lin.$arch.zip"; } | head -1 || true)"
  [[ -n "$z" ]] || { rm -rf "$out"; warn "$ref holds no zip; compiling"; return 1; }
  rm -f "$DIST"/camoucat-*-lin."$arch".zip "$DIST"/camoufox-*-lin."$arch".zip
  mv "$z" "$DIST/"
  rm -rf "$out"
  echo "$key" > "$stamp"
  log "fetched $(basename "$(zip_for_arch)")"
}

if [[ -z "${FORCE:-}" ]]; then
  exit_if_up_to_date
  # A compile already running is re-attached to below rather than replaced.
  if [[ "$(docker inspect -f '{{.State.Running}}' "$PROJECT-camoufox-$arch" 2>/dev/null)" != true ]] &&
    pull_from_registry; then
    exit 0
  fi
fi

# shellcheck disable=SC1091
version="$(. "$src/browser/upstream.sh" && echo "$version")"
platform="${CAMOUFOX_BUILDER_PLATFORM:-linux/amd64}"
# Upstream's Dockerfile says `FROM ubuntu:latest`; pin what that resolves to.
# 24.04 matches upstream's release CI, and 26.04's tar can't extract the
# Firefox source under Rosetta amd64 emulation ("Cannot open: Function not implemented").
stage="${CAMOUFOX_BUILDER_STAGE:-local}"
base="${CAMOUFOX_BUILDER_BASE:-$(awk -v stage="$stage" '$1=="FROM" && $4==stage {print $2}' "$ROOT/docker/camoufox-builder/Dockerfile")}"
[[ -n "$base" ]] || die "unknown Camoufox builder stage: $stage"
image="$PROJECT/camoufox-builder:$key"
volume="$PROJECT-camoufox-mozbuild-$version-${platform//\//-}"
ccache_volume="${CAMOUFOX_CCACHE:-$PROJECT-camoufox-ccache-${platform//\//-}}"
# The compile runs detached in a container named per arch, so it outlives this
# shell: Ctrl-C or a closed terminal leaves it running, and the next run
# re-attaches to it instead of starting a second compile.
name="$PROJECT-camoufox-$arch"
ccache_cmd() {
  docker run --rm --platform "$platform" -v "$ccache_volume:/root/.ccache" -e CCACHE_DIR=/root/.ccache \
    --entrypoint ccache "$image" "$@"
}

if [[ "$(docker inspect -f '{{.State.Running}}' "$name" 2>/dev/null)" == true ]]; then
  [[ "$(docker inspect -f '{{.Config.Image}}' "$name")" == "$image" ]] ||
    die "$name is compiling another camoufox revision; stop it first: docker stop $name"
  log "re-attaching to the camoufox $arch compile already running ($name)"
  tail=20
else
  docker rm -f "$name" >/dev/null 2>&1 || true
  log "building camoufox builder image $image ($platform, FROM $base)"
  docker buildx build --load --platform "$platform" \
    --build-context "ubuntu:latest=docker-image://$base" \
    -t "$image" "$src/browser"

  log "compiling camoufox $version for linux/$arch in container $name (volume $volume)"
  rm -f "$DIST"/camoucat-*-lin."$arch".zip "$DIST"/camoufox-*-lin."$arch".zip
  ccache_cmd --zero-stats >/dev/null
  # The source dir is named for the Firefox version, so BASEDIR makes paths
  # relative; the bootstrapped clang is new in each fresh mozbuild volume, so
  # check it by content, not mtime. Without either, CI would never hit.
  docker run -d --rm --name "$name" --platform "$platform" \
    -v "$DIST:/app/dist" \
    -v "$volume:/root/.mozbuild" \
    -v "$ccache_volume:/root/.ccache" \
    -e CCACHE_DIR=/root/.ccache -e CCACHE_MAXSIZE="${CCACHE_MAXSIZE:-15G}" \
    -e CCACHE_BASEDIR=/app -e CCACHE_COMPILERCHECK=content \
    -e CARGO_BUILD_JOBS -e MOZ_PARALLEL_BUILD -e CAMOUFOX_UBO \
    "$image" --target linux --arch "$arch" >/dev/null
  tail=all
fi

trap 'echo; log "detached; the compile keeps running in $name (rerun to re-attach, or: docker stop $name)"; exit 130' INT
status="$(mktemp)"
docker wait "$name" > "$status" & # started first: --rm removes the container on exit
waiter=$!
docker logs -f --tail "$tail" "$name" || true
wait "$waiter" || true
code="$(cat "$status")"
rm -f "$status"
# How much ccache saved this compile (C/C++ only: it can't cache Rust).
ccache_cmd --show-stats || true
[[ "$code" == 0 ]] || die "camoufox compile failed (exit ${code:-unknown}); see the log above"

zip="$(zip_for_arch)"
[[ -n "$zip" ]] || die "build finished but no $DIST/camou{cat,fox}-*-lin.$arch.zip was produced"
echo "$key" > "$stamp"
log "built $(basename "$zip")"
