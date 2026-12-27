"""Offline checks for the workflow dependencies and image planner."""
import io
import json
import os
import re
import runpy
import sys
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
    def test_dependency_review_identity(self):
        sha = 'a'*40
        request = f'@codex review\n\nDependency update at {sha}'
        cases = [('', 'github-actions[bot]', request, False),
                 ('review-token', 'github-actions[bot]', request, True),
                 ('review-token', 'review-user', request, False),
                 ('review-token', 'review-user', request.replace(sha, 'b'*40), True)]
        for token, author, body, posted in cases:
            with self.subTest(token=bool(token), author=author, current=sha in body):
                writes = []
                def response(command, **kwargs):
                    route = next(arg for arg in command if arg.startswith('repos/'))[len('repos/test/repo/'):]
                    if route == 'pulls?state=open&base=main&per_page=100':
                        data = [{'number':70, 'user':{'login':'dependabot[bot]'}}]
                    elif route == 'pulls/70':
                        data = {'head':{'sha':sha, 'repo':{'full_name':'test/repo'}, 'ref':'dependabot/docker/foo'},
                                'base':{'ref':'main'}, 'draft':False, 'state':'open',
                                'user':{'login':'dependabot[bot]'}, 'changed_files':1}
                    elif route.startswith('pulls/70/files'):
                        data = [{'status':'modified', 'filename':'docker/chrome-stealth/Dockerfile'}]
                    elif route == 'issues/70/comments?per_page=100':
                        data = [{'user':{'login':author}, 'body':body}]
                    elif route == 'issues/70/comments':
                        self.assertEqual(kwargs['env']['GH_TOKEN'], 'review-token')
                        self.assertIn('body='+request, command)
                        writes.append(command)
                        data = {}
                    else:
                        raise AssertionError(route)
                    if route != 'issues/70/comments':
                        self.assertEqual(kwargs['env']['GH_TOKEN'], 'workflow-token')
                    return json.dumps(data).encode()
                with patch.dict(os.environ, {'GITHUB_REPOSITORY':'test/repo', 'GH_TOKEN':'workflow-token',
                                             'DEPENDENCY_REVIEW_TOKEN':token}), \
                        patch('subprocess.check_output', side_effect=response), redirect_stdout(io.StringIO()):
                    runpy.run_path(str(ROOT/'scripts/dependency-merge.py'))
                self.assertEqual(bool(writes), posted)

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

    def test_dependency_review_history(self):
        sha = 'a'*40
        for final, merges in [('APPROVED',True),('CHANGES_REQUESTED',False),('DISMISSED',True)]:
            with self.subTest(final=final):
                merged = []
                def response(command,*args,**kwargs):
                    route = next(arg for arg in command if arg.startswith('repos/'))[len('repos/test/repo/'):]
                    if route=='pulls?state=open&base=main&per_page=100':
                        data=[{'number':70,'user':{'login':'dependabot[bot]'}}]
                    elif route=='pulls/70':
                        data={'head':{'sha':sha,'repo':{'full_name':'test/repo'},'ref':'dependabot/docker/foo'},
                              'base':{'ref':'main','sha':'base'},'draft':False,'state':'open',
                              'user':{'login':'dependabot[bot]'},'changed_files':1,'mergeable_state':'clean'}
                    elif route.startswith('pulls/70/files'):
                        data=[{'status':'modified','filename':'docker/chrome-stealth/Dockerfile'}]
                    elif route.startswith('issues/70/comments'):
                        data=[{'user':{'login':'chatgpt-codex-connector[bot]'},'body':
                          '<!-- codex-review-state:v1 '+json.dumps({'code_review':{'commit_sha':sha,
                          'status':'completed','has_any_findings':False,'has_unresolved_findings':False}})+' -->'}]
                    elif '/check-runs?' in route:
                        data={'total_count':2,'check_runs':[{'name':name,'conclusion':'success',
                            'app':{'slug':'github-actions'}} for name in ['patches','kubernetes']]}
                    elif route=='commits/main': data={'sha':'base'}
                    elif route.startswith('actions/workflows/cla.yml/runs?'):
                        data={'workflow_runs':[{'conclusion':'success','pull_requests':[{'number':70,'head':{'sha':sha}}]}]}
                    elif route.startswith('pulls/70/reviews?'):
                        data=[[{'state':'CHANGES_REQUESTED','user':{'login':'reviewer'}},
                               {'state':final,'user':{'login':'reviewer'}}]]
                    elif route=='pulls/70/merge': merged.append(command); data={}
                    else: raise AssertionError(route)
                    return json.dumps(data).encode()
                with patch.dict(os.environ,{'GITHUB_REPOSITORY':'test/repo'}), patch('subprocess.check_output',side_effect=response):
                    runpy.run_path(str(ROOT/'scripts/dependency-merge.py'))
                self.assertEqual(bool(merged),merges)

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
