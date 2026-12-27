"""Review Dependabot PRs without running any code from their branches."""
import json
import os
import re
import subprocess

repo = os.environ['GITHUB_REPOSITORY']


def api(route, *args):
    return json.loads(subprocess.check_output(['gh', 'api', f'repos/{repo}/{route}', *args]))


def review(number):
    pr = api(f'pulls/{number}')
    sha = pr['head']['sha']
    if (pr['user']['login'] != 'dependabot[bot]' or pr['head']['repo']['full_name'] != repo
            or pr['base']['ref'] != 'main' or pr['draft'] or pr['state'] != 'open'
            or not pr['head']['ref'].startswith(('dependabot/github_actions/', 'dependabot/docker/'))):
        return
    files = api(f'pulls/{number}/files?per_page=100')
    if not files or len(files) != pr['changed_files'] or any(
        f['status'] != 'modified' or not re.fullmatch(
            r'(?:\.github/workflows/[\w-]+\.ya?ml|(?:\.devcontainer|docker/[\w-]+)/Dockerfile)',
            f['filename']) for f in files):
        return
    comments = api(f'issues/{number}/comments?per_page=100')
    verdict = None
    for comment in comments:
        if comment['user']['login'] != 'chatgpt-codex-connector[bot]':
            continue
        match = re.search(r'<!-- codex-review-state:v1 (.+?) -->', comment['body'])
        if match:
            verdict = json.loads(match[1])['code_review']
    if not verdict or verdict['commit_sha'] != sha:
        request = f'@codex review\n\nDependency update at {sha}'
        if not any(c['user']['login'] == 'github-actions[bot]' and c['body'] == request for c in comments):
            api(f'issues/{number}/comments', '-f', 'body='+request)
        return
    if (verdict['status'] != 'completed' or verdict['has_any_findings'] is not False
            or verdict['has_unresolved_findings'] is not False):
        return
    checks = api(f'commits/{sha}/check-runs?per_page=100')
    runs = checks['check_runs']
    passed = {c['name'] for c in runs if c['conclusion'] == 'success' and c['app']['slug'] == 'github-actions'}
    if (checks['total_count'] != len(runs) or not {'patches', 'kubernetes'} <= passed
            or any(c['conclusion'] not in ('success', 'skipped') for c in runs)
            or pr['mergeable_state'] != 'clean' or pr['base']['sha'] != api('commits/main')['sha']):
        return
    # CLA action records a commit status, independently of its target-branch workflow.
    statuses = api(f'commits/{sha}/status')['statuses']
    latest = {}
    for status in statuses:
        latest.setdefault(status['context'], status['state'])
    if not any('cla' in context.lower() and state == 'success' for context, state in latest.items()):
        return
    if any(r['state'] == 'CHANGES_REQUESTED' for r in api(f'pulls/{number}/reviews')):
        return
    api(f'pulls/{number}/merge', '-X', 'PUT', '-f', 'merge_method=squash', '-f', 'sha='+sha)


for item in api('pulls?state=open&base=main&per_page=100'):
    if item['user']['login'] == 'dependabot[bot]':
        review(item['number'])
