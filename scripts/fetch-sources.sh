#!/usr/bin/env bash
# Clone each missing upstream into ~/.crw/src/<name>. With --update, also fast-forward
# existing clones (and re-apply <NAME>_REF). --quiet skips the summary table;
# errors and warnings still print.
# Usage: fetch-sources.sh [--update] [--quiet] [name...]   (default: all)
source "$(dirname "$0")/lib.sh"

update= quiet=
while [[ "${1:-}" == --* ]]; do
  case "$1" in
    --update) update=1 ;;
    --quiet) quiet=1 ;;
    *) die "unknown option $1" ;;
  esac
  shift
done
mkdir -p "$SRC"

# Try a git network command again when the host is briefly down (a 504 from
# Codeberg once failed a release). A failed clone removes its own directory.
retry() {
  local delay
  for delay in ${FETCH_RETRY_DELAYS:-15 30 60 120}; do
    ! "$@" || return 0
    warn "failed; trying again in ${delay}s: $*"
    sleep "$delay"
  done
  "$@"
}

# A partial clone could still need Codeberg for a pinned checkout. Keep the
# small base repository complete and retain the canonical origin for updates.
base_mirror=https://github.com/searxng/base.git
clone_base() {
  if git clone --quiet "$url" "$dir"; then return 0; fi
  warn "Codeberg clone failed; trying the SearXNG GitHub mirror"
  git clone --quiet "$base_mirror" "$dir" &&
    git -C "$dir" remote set-url origin "$url"
}

fetch_base() {
  if git -C "$dir" fetch --quiet --tags --force origin; then return 0; fi
  warn "Codeberg fetch failed; trying the SearXNG GitHub mirror"
  git -C "$dir" fetch --quiet --tags --force "$base_mirror" '+refs/heads/*:refs/remotes/origin/*'
}

wanted=("$@")
summary=()

for entry in "${SOURCES[@]}"; do
  name="${entry%%|*}"
  url="${entry#*|}"
  if ((${#wanted[@]})) && [[ ! " ${wanted[*]} " =~ " $name " ]]; then
    continue
  fi
  dir="$(src_dir "$name")"
  ref="$(src_ref "$name")"
  override="SRC_$(env_name "$name")"

  if [[ -n "${!override:-}" ]]; then
    [[ -d "$dir/.git" ]] || die "$override=$dir is not a git checkout"
    summary+=("$name|$(git -C "$dir" rev-parse --short HEAD)|local checkout, not updated")
    continue
  fi

  old="-"
  if [[ -d "$dir/.git" ]]; then
    old="$(git -C "$dir" rev-parse --short HEAD)"
    if [[ -z "$update" ]]; then
      summary+=("$name|$old|already cloned (just update to pull)")
      continue
    fi
    revert_patches "$name"
    if [[ "$name" == searxng-base && "$(git -C "$dir" config --get remote.origin.url)" == "$url" ]]; then
      retry fetch_base
    else
      retry git -C "$dir" fetch --quiet --tags --force origin
    fi
  else
    log "cloning $name"
    if [[ "$name" == searxng-base ]]; then
      retry clone_base
    else
      retry git clone --quiet --filter=blob:none "$url" "$dir"
    fi
  fi

  if [[ -n "$ref" ]] && ! git -C "$dir" show-ref --verify --quiet "refs/remotes/origin/$ref"; then
    git -C "$dir" checkout --quiet --detach "$ref" || die "$name: unknown ref $ref"
  else
    branch="${ref:-$(git -C "$dir" symbolic-ref --short refs/remotes/origin/HEAD)}"
    branch="${branch#origin/}"
    git -C "$dir" checkout --quiet "$branch"
    git -C "$dir" merge --quiet --ff-only "origin/$branch" ||
      die "$name: local branch $branch has diverged from origin; reset $dir or remove it"
  fi
  new="$(git -C "$dir" rev-parse --short HEAD)"
  summary+=("$name|$old -> $new|${ref:-default branch}")
done

if [[ -z "$quiet" ]]; then
  if command -v column >/dev/null 2>&1; then
    printf '%s\n' "${summary[@]}" | column -t -s'|' >&2
  else
    printf '%s\n' "${summary[@]}" >&2
  fi
fi
