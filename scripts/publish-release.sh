#!/bin/bash
set -euo pipefail
channel=stable
name=aio-crw
flags=(--latest)
if [[ "$VERSION" == *-nightly.* ]]; then
  channel=nightly
  name=aio-crw-nightly
  flags=(--prerelease --latest=false)
fi
shopt -s nullglob
for ext in msi deb rpm dmg; do
  files=(out/*."$ext")
  count=2
  if [[ $ext == dmg ]]; then count=1; fi
  [[ ${#files[@]} == "$count" ]] || { echo "Missing $ext package"; exit 1; }
done
tar -xzf setup.tgz setup/plugin
mkdir -p catalog/plugins
mv setup/plugin "catalog/plugins/$name"
for app in claude codex antigravity; do
  (cd "catalog/plugins/$name" && zip -qr "../../../out/$name-$app.zip" .)
done
cp upstream-commits.txt out/
(cd out && sha256sum -- *.dmg > "$(echo *.dmg).sha256" && sha256sum -- * > SHA256SUMS)
cat > notes.md <<NOTES
AIO CRW $VERSION ($channel)

[Installer guide](https://github.com/$GITHUB_REPOSITORY/blob/$GITHUB_SHA/docs/install.md) · [Swack Tools marketplace](https://ai.swacktech.com/)

Choose the signed and notarized Apple silicon DMG, a Windows MSI, or a Linux DEB or RPM.
Verify downloads with SHA256SUMS. The four Linux images support amd64 and arm64.
See upstream-commits.txt for the exact upstream revisions.
NOTES
if gh release view "$TAG" >/dev/null 2>&1; then
  if [[ $(gh release view "$TAG" --json isDraft --jq .isDraft) == true ]]; then
    gh release upload "$TAG" out/* --clobber
  else
    echo "Refusing to overwrite an already published release" >&2
    exit 1
  fi
else
  gh release create "$TAG" --draft --target "$(git rev-parse HEAD)" --notes-file notes.md out/*
fi
gh release edit "$TAG" --title "AIO CRW $VERSION" --notes-file notes.md "${flags[@]}" --draft=false

# Publish only the plugin directory and its guide on the moving distribution ref.
branch="plugins-$channel"
cp docs/install.md catalog/README.md
cp -R docs/images catalog/
export GIT_INDEX_FILE="$RUNNER_TEMP/channel.index"
git read-tree --empty
git --work-tree="$PWD/catalog" add -f -- README.md images plugins
set --
if git ls-remote --exit-code origin "refs/heads/$branch" >/dev/null; then
  git fetch origin "refs/heads/$branch"
  current=$(git show "FETCH_HEAD:plugins/$name/.claude-plugin/plugin.json" | jq -r .version)
  if [[ $(printf '%s\n' "$current" "$VERSION" | sort -V | tail -1) != "$VERSION" ]]; then
    echo "Keeping newer $channel plugin $current"
    exit 0
  fi
  set -- -p FETCH_HEAD
fi
git config user.name github-actions
git config user.email '41898282+github-actions[bot]@users.noreply.github.com'
commit=$(git commit-tree "$(git write-tree)" "$@" -m "Publish $name $VERSION")
git push origin "$commit:refs/heads/$branch"
