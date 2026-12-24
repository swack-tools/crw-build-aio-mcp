# CI and releases

GitHub Actions publishes multi-architecture images for amd64 and arm64 to Docker Hub
as `<DOCKERHUB_USERNAME>/crw-config-<NAME>`, signed with cosign.

## Workflows

| Workflow | When it runs | What it does |
|---|---|---|
| `images.yml` | When `nightly.yml` or `release.yml` calls it, or by hand | Builds each architecture on a native runner and pushes by digest, and then joins the digests into multi-architecture tags and signs them. |
| `nightly.yml` | Daily | Rebuilds what changed upstream, and every image on the first run of each week, and tags `nightly` and `nightly-YYYYMMDD`. |
| `test.yml` | On pull requests and pushes to `main` | Applies `patches/crw/` to CRW's head and runs the unit tests that they add with `scripts/test-patches.sh`, such as eBay's reload on a 403 and Camoufox reading eBay's empty shell again. It uses only mock servers, no live sites. |
| `docs.yml` | On pull requests and pushes to `main` that change docs | Runs `scripts/lint-docs.sh`, which checks the docs against the Google style with Vale. |
| `release.yml` | On a `v*` tag | Tags the images `<VERSION>` and `latest`. Builds, signs, and notarizes the disk image, which holds `crw-mcp` and a compose bundle pinned to those images, and then publishes the draft release. |

## What gets rebuilt

- **Unchanged images.** `scripts/ci-plan.sh` pins each upstream to its current
  commit. Each image gets a key from its own inputs: its upstreams' commits, their
  `patches/`, its `docker/<NAME>/` files, and the shared bake recipe. CI pushes
  the image as `src-<KEY>`. A run whose key already exists only retags, so a change to
  one image rebuilds only that image.
- **Weekly refresh.** Every key also includes the calendar week, so the first run of each
  week rebuilds every image and picks up new base images and distro packages even if
  upstream was quiet. CI doesn't recompile Camoufox for this.
- **Camoufox.** CI compiles it on a free x86_64 runner when its build inputs
  change. Each architecture takes about 2 hours and 10 minutes. The key, from `camoufox_key` in
  `scripts/lib.sh`, hashes upstream's `browser/` tree minus its tests,
  `patches/camoufox/`, and `build-camoufox.sh`. Upstream's README, docs, and Python
  and TypeScript libraries change most days and don't trigger a compile. Docker Hub
  keeps the zips as `crw-config-camoufox-dist:<KEY>-<ARCH>`. A manual Nightly
  or Images run with `force_camoufox` compiles anyway, to time the ccache, and leaves
  a zip already published for that key in place.
- **CRW build cache.** CI caches CRW's cargo-chef dependency layer per architecture
  in `crw-config-buildcache` on Docker Hub, so a CRW change that leaves its
  dependencies alone skips recompiling them.
- **Chrome.** The `chrome-stealth` key includes Google's current Chrome stable
  version, so the nightly build picks up each Chrome release, and
  `build-images.sh` installs that exact version, so the rebuilt layer is a new
  one rather than the cached install of the release before.

## Secrets

The workflows use the swack-tools organization secrets `DOCKERHUB_USERNAME`,
`DOCKERHUB_TOKEN`, and `APPLE_*`. Without the Apple secrets, a release still ships,
unsigned. If Apple refuses the notarization login, for example because the
app-specific password in `APPLE_APP_PASSWORD` expired, the release ships signed
but not notarized, and the run shows a warning.

## Create a release

On an up-to-date `main`, run the following command, using your version number:

```sh
just release 0.1.0
```

The recipe creates a signed tag and a draft GitHub release. `release.yml` does the
rest. Its notes come from `.github/release-notes.md`, and the disk image's README
comes from `release/README.txt`.

Every `v*` tag you push starts a release, even without the recipe. To retry a failed
run, or to replace a release that shipped without notarization, build the same tag
again:

```sh
gh workflow run release.yml -f tag=v0.1.0
```

That run replaces the release's disk image and notes, and moves the `latest` image
tags to that version, so use it only for the newest tag.
