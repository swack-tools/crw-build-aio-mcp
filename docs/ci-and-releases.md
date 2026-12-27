# CI and releases

GitHub Actions publishes multi-architecture images for amd64 and arm64 to Docker Hub
as `<DOCKERHUB_USERNAME>/crw-config-<NAME>`, signed with cosign.

## Workflows

| Workflow | When it runs | What it does |
|---|---|---|
| `images.yml` | When `nightly.yml` or `release.yml` calls it, or by hand | Builds each architecture on a native runner and pushes by digest, and then joins the digests into multi-architecture tags and signs them. |
| `nightly.yml` | Daily | Rebuilds all four images and both Camoufox archives and tags `nightly` and `nightly-YYYYMMDD`. |
| `test.yml` | On pull requests and pushes to `main` | Applies `patches/crw/` to the commit in `patches/crw/UPSTREAM` and runs the unit tests that they add with `scripts/test-patches.sh`, such as eBay's reload on a 403 and Camoufox reading eBay's empty shell again. It uses only mock servers, no live sites. |
| `docs.yml` | On pull requests and pushes to `main` that change docs | Runs `scripts/lint-docs.sh`, which checks the docs against the Google style with Vale. |
| `release.yml` | On a `v*` tag | Tags the images `<VERSION>` and `latest`. Builds, signs, and notarizes the disk image, which holds `crw-mcp` and a compose bundle pinned to those images, and then publishes the draft release. |

## What gets rebuilt

- **Nightly.** The plan takes the latest commit from each upstream's default
  branch and uses those commits for both architectures. Each run gets a
  unique key so it builds all eight images and compiles Camoufox for both
  platforms even when Docker Hub has every previous image. Each browser
  build can take more than two hours. CI restores the compiler cache.
- **Releases and manual Images runs.** Releases use the CRW commit in
  `patches/crw/UPSTREAM`. These workflows reuse `src-<KEY>` tags when the
  inputs and calendar week match. A change to the browser source, patches,
  builder image or build script changes the Camoufox archive key.
  Use `force_camoufox` in Images to time a compile.
- **Dependency updates.** [Dependabot](https://docs.github.com/en/code-security/reference/supply-chain-security/dependabot-options-reference)
  checks the Docker base images and GitHub Actions daily and opens pull
  requests for review. Use a full commit SHA for external actions and a
  SHA-256 digest alongside each Docker base image tag.
- **CRW build cache.** CI caches CRW's cargo-chef dependency layer per architecture
  in `crw-config-buildcache` on Docker Hub, so a CRW change that leaves its
  dependencies alone skips recompiling them.
- **Chrome.** The `chrome-stealth` key includes Google's current Chrome stable
  version, so the nightly build picks up each Chrome release, and
  `build-images.sh` installs that exact version, so the rebuilt layer is a new
  one rather than the cached install of the release before.

## Secrets

The workflows use the swack-tools organization secrets `DOCKERHUB_USERNAME`,
`DOCKERHUB_TOKEN`, and `APPLE_*`. A release requires the Apple signing certificate,
its password, team name and ID, Apple ID, and app-specific password. Missing or
expired credentials stop publication. CI signs and notarizes the ARM64 disk
image, staples its ticket, and checks it with Gatekeeper before uploading it.

## Review and merge dependency updates

The hourly `dependencies.yml` workflow gives each Dependabot update to an
independent reviewer in a clean room. It uses the organization secret
`CLAUDE_CODE_OAUTH_TOKEN` to run Claude Code in a new, empty directory. No personal
GitHub token or review-request comment is needed. Results appear in the Actions
summary and the `cleanroom-*` artifacts, under the Actions workflow identity.

The reviewer receives complete before and after files and their diff, without
the original conversation. It has no shell, file, network, or MCP tools.
The workflow never checks out or executes a pull request. A separate job holds
merge permissions and requires a completed review with no findings, passing
checks, and the same base and head commits. The result is bound to the policy,
workflow run, attempt, and payload checksum. Comments cannot approve a merge.

Automatic merging accepts only pinned action-reference or image-reference
substitutions from Dependabot. It preserves the action or image repository and
checks action commits against that upstream repository. Other changes need the
normal review process. Missing compatibility evidence can block an update,
including a major version change; inspect the review artifact before proceeding.

Enable an active branch ruleset for `main` with the required checks `patches`
and `kubernetes`, and require branches to be up to date. The merge job reads
the active rules through the metadata API and refuses to run without this rule. It also respects outstanding change requests. One
update can merge per run; other updates get a fresh review against the new base.
Dependabot must rebase outdated branches before their checks can qualify.

## Create a release

On an up-to-date `main`, run the following command, using your version number:

```sh
just release 0.1.0
```

The recipe creates a signed tag and a draft GitHub release. `release.yml` does the
rest. Its notes come from `.github/release-notes.md`, and the disk image's README
comes from `release/README.txt`.

Every `v*` tag you push starts a release, even without the recipe. To retry a failed
run whose release remains a draft, build the same tag again:

```sh
gh workflow run release.yml -f tag=v0.1.0
```

Publication checks all seven native installers, three plugin archives, and their
checksums. Published releases are immutable: use a new version for a correction.
Nightly runs create a unique prerelease tag and release, leave the stable release
marked as latest, and advance `plugins-nightly` after publication. Stable releases
advance `plugins-stable`.
