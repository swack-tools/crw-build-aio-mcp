from pathlib import Path
import glob, hashlib, json, os, re, subprocess, sys, time, urllib.request
root, registry, project, camoufox_key, pairs = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5:]
sha = dict(p.split("=", 1) for p in pairs)

def digest(*parts):
    return hashlib.sha256("\n".join(parts).encode()).hexdigest()

def recipe(*files):
    return digest(*((Path(root) / f).read_text() for f in files))

# Image -> the upstreams it is built from. Camoufox counts through
# camoufox_key (its browser/ build inputs), not its commit.
IMAGES = {
    "crw": ["crw"],
    "camofox": ["camofox-browser"],
    "chrome-stealth": [],
    "searxng": ["searxng", "searxng-base"],
}
def files(pattern):
    return sorted(os.path.relpath(p, root) for p in glob.glob(f"{root}/{pattern}", recursive=True) if os.path.isfile(p))
common = recipe("docker-bake.hcl", "scripts/prep-sources.sh", "scripts/build-images.sh")

# chrome-stealth installs the current Chrome stable from Google's repository,
# so a new Chrome release is what changes it.
def chrome_stable(arch):
    url = f"https://dl.google.com/linux/chrome/deb/dists/stable/main/binary-{arch}/Packages"
    index = urllib.request.urlopen(url, timeout=30).read().decode()
    return re.search(r"^Package: google-chrome-stable\n(?:.+\n)*?Version: (.+)$", index, re.M).group(1)
chrome = [f"chrome-{arch}={chrome_stable(arch)}" for arch in ("amd64", "arm64")]
# Keys say nothing about base images or distro packages, so a quiet upstream
# would keep shipping old ones. The ISO week in every key rebuilds everything on
# the first run of each week; Camoufox itself is not recompiled.
# A run-specific archive prevents a full rebuild from consuming an old zip.
rebuild = os.environ.get("REBUILD_ID")
if rebuild:
    camoufox_key += "-" + rebuild
refresh = rebuild or time.strftime("%G-W%V", time.gmtime())
keys = {}
for image, sources in IMAGES.items():
    # Its own docker/<image>/ files and the patches to its upstreams.
    ours = files(f"docker/{image}/**/*") + [p for s in sources for p in files(f"patches/{s}/*.patch")]
    parts = [image, common, f"refresh={refresh}"] + [f"{s}={sha[s]}" for s in sources]
    if ours:
        parts.append(recipe(*ours))
    if image == "camofox":
        parts.append(f"camoufox={camoufox_key}")
    if image == "chrome-stealth":
        parts += chrome
    keys[image] = digest(*parts)[:16]

refs = " ".join(f"{name.upper().replace('-', '_')}_REF={value}" for name, value in sha.items())
print(f"refs={refs}")
print(f"keys={json.dumps(keys)}")
print(f"camoufox_key={camoufox_key}")
print(f"refresh={refresh}")

if registry:
    def exists(ref):
        return subprocess.run(["docker", "buildx", "imagetools", "inspect", ref],
                              capture_output=True).returncode == 0
    build = [i for i, k in keys.items() if rebuild or not exists(f"{registry}{project}-{i}:src-{k}")]
    # FORCE_CAMOUFOX=1 compiles both arches anyway, e.g. to time a warm ccache.
    force = rebuild or os.environ.get("FORCE_CAMOUFOX") == "1"
    arches = [a for a in ("arm64", "x86_64")
              if force or ("camofox" in build and not exists(f"{registry}{project}-camoufox-dist:{camoufox_key}-{a}"))]
    print(f"build={json.dumps(build)}")
    print(f"camoufox_arches={json.dumps(arches)}")
