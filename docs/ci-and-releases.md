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

The hourly `dependencies.yml` workflow checks Dependabot pull requests. It merges
only a clean Codex review of the exact commit, passing tests, and an unchanged
base. A review that requests changes blocks merging. The workflow accepts only
updates to workflow files and Dockerfiles from repository branches owned by Dependabot.

To request reviews automatically, create a fine-grained GitHub personal access
token from a user connected to Codex. Limit it to this repository with
`Pull requests: Read and write` and `Contents: Read`. Store it as the Actions
secret `DEPENDENCY_REVIEW_TOKEN`. Keep its expiration current. See GitHub's
[token setup instructions](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens).
This token posts review requests only; the workflow token performs merges.
The default Actions bot identity can't start Codex reviews. Without the secret,
the workflow reports which pull requests need a manual `@codex review` comment.
It still merges updates after their reviews and checks pass.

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
