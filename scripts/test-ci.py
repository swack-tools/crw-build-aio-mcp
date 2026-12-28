"""Offline checks for the workflow dependencies and image planner."""
import io
import json
import os
import re
import runpy
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def plan(run):
    refs = [name + "=abc" for name in ("crw", "camoufox", "camofox-browser", "searxng", "searxng-base")]
    argv = ["ci-plan.py", str(ROOT), "example.org/", "crw-config", "browser", *refs]
    output = io.StringIO()
    with patch.dict(os.environ, {"REBUILD_ID": run, "FORCE_CAMOUFOX": ""}), \
            patch.object(sys, "argv", argv), redirect_stdout(output), \
            patch("urllib.request.urlopen") as index, patch("subprocess.run") as inspect:
        index.return_value.read.return_value = b"Package: google-chrome-stable\nVersion: 100\n"
        inspect.return_value.returncode = 0  # Every registry lookup is a hit.
        runpy.run_path(str(ROOT / "scripts/ci-plan.py"))
    return dict(line.split("=", 1) for line in output.getvalue().splitlines())


class WorkflowTests(unittest.TestCase):
    def test_base_mirror(self):
        with tempfile.TemporaryDirectory() as tmp:
            mirror = Path(tmp) / "mirror"
            primary = "https://codeberg.org/searxng/base.git"
            github = "https://github.com/searxng/base.git"
            env = dict(os.environ, CRW_HOME=tmp, FETCH_RETRY_DELAYS="0",
                       GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
                       GIT_ALLOW_PROTOCOL="file", GIT_CONFIG_COUNT="2",
                       GIT_CONFIG_KEY_0=f"url.{tmp}/missing.insteadOf", GIT_CONFIG_VALUE_0=primary,
                       GIT_CONFIG_KEY_1=f"url.{mirror}.insteadOf", GIT_CONFIG_VALUE_1=github)
            env.pop("SRC_SEARXNG_BASE", None)
            env.pop("SEARXNG_BASE_REF", None)

            def git(directory, *args):
                return subprocess.check_output(["git", "-C", directory, *args],
                                               env=env, text=True).strip()

            def commit():
                git(mirror, "-c", "user.name=Test", "-c", "user.email=test@example.com",
                    "commit", "--quiet", "--allow-empty", "-m", "test")
                return git(mirror, "rev-parse", "HEAD")

            mirror.mkdir()
            git(mirror, "init", "-q", "-b", "main")
            first = commit()
            fetch = [ROOT / "scripts/fetch-sources.sh", "--quiet", "searxng-base"]
            checkout = Path(tmp) / "src/searxng-base"
            subprocess.run(fetch, env=env, check=True, capture_output=True)
            self.assertEqual(git(checkout, "config", "remote.origin.url"), primary)
            self.assertEqual(git(checkout, "rev-parse", "HEAD"), first)
            second = commit()
            subprocess.run(fetch[:1] + ["--update"] + fetch[1:], env=env, check=True, capture_output=True)
            self.assertEqual(git(checkout, "rev-parse", "HEAD"), second)
            env["SEARXNG_BASE_REF"] = first
            subprocess.run(fetch[:1] + ["--update"] + fetch[1:], env=env, check=True, capture_output=True)
            self.assertEqual(git(checkout, "rev-parse", "HEAD"), first)

    def test_cached(self):
        cached = plan("")
        self.assertEqual(cached["build"], "[]")
        self.assertEqual(cached["camoufox_arches"], "[]")

    def test_nightly(self):
        nightly = plan("42-1")
        self.assertCountEqual(json.loads(nightly["build"]), ["crw", "camofox", "chrome-stealth", "searxng"])
        self.assertCountEqual(json.loads(nightly["camoufox_arches"]), ["arm64", "x86_64"])
        retry = plan("42-2")
        self.assertNotEqual(nightly["camoufox_key"], retry["camoufox_key"])
        self.assertEqual(nightly["refs"], retry["refs"])
        for image, key in json.loads(nightly["keys"]).items():
            self.assertNotEqual(key, json.loads(retry["keys"])[image])

    def test_base_images(self):
        for dockerfile in [ROOT / ".devcontainer/Dockerfile", *ROOT.glob("docker/*/Dockerfile")]:
            for base in re.findall(r"^FROM\s+(\S+)", dockerfile.read_text(), re.M | re.I):
                if base != "camofox-browser":  # A local Bake target
                    self.assertRegex(base, r"@sha256:[a-f0-9]{64}$", str(dockerfile))

    def test_actions(self):
        for workflow in (ROOT / ".github/workflows").glob("*.y*ml"):
            for line in workflow.read_text().splitlines():
                match = re.match(r"\s*(?:-\s*)?uses:\s*(\S+)", line)
                if match:
                    ref = match[1].strip("\"'")
                    if not ref.startswith("./"):
                        suffix = r"@sha256:[a-f0-9]{64}$" if ref.startswith("docker://") else r"@[a-f0-9]{40}$"
                        self.assertRegex(ref, suffix, str(workflow))


if __name__ == "__main__":
    unittest.main()
