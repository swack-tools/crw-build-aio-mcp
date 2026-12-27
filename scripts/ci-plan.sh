#!/usr/bin/env bash
# CI: pin every upstream to the commit its checkout is at, and give each image
# a key derived from its own inputs (upstream commits + the parts of this repo's
# build recipe it uses), so a change to one image's files rebuilds only it.
# An image is pushed as <name>:src-<key>, so a run whose key already exists in
# the registry reuses it instead of rebuilding.
# Prints GITHUB_OUTPUT lines:
#   refs=CRW_REF=<sha> CAMOUFOX_REF=<sha> ...  (export to check out the same commits)
#   keys={"crw": "<key>", ...}
#   camoufox_key=<key>                         (tag prefix of the camoufox-dist image)
#   refresh=<week or run ID>                         (part of every key; pass it to build-images.sh as REFRESH)
# With REGISTRY set, it also checks what already exists there:
#   build=["crw", ...]                         (images with no src-<key> tag yet)
#   camoufox_arches=["arm64", ...]             (Camoufox zips to compile for them;
#                                               all of them with FORCE_CAMOUFOX=1)
# Usage: ci-plan.sh   (after fetch-sources.sh)
source "$(dirname "$0")/lib.sh"

shas=()
for entry in "${SOURCES[@]}"; do
  name="${entry%%|*}"
  shas+=("$name=$(src_sha "$name")")
done

python3 -I "$ROOT/scripts/ci-plan.py" "$ROOT" "${REGISTRY:-}" "$PROJECT" "$(camoufox_key)" "${shas[@]}"
