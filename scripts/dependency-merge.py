"""Review Dependabot PRs without running any code from their branches."""
import json
import os
import re
import subprocess

repo = os.environ['GITHUB_REPOSITORY']


def api(route, *args, token=None):
    env = dict(os.environ, GH_TOKEN=token) if token else os.environ
    return json.loads(subprocess.check_output(['gh', 'api', f'repos/{repo}/{route}', *args], env=env))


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
        # Codex review requests need an identity connected to Codex. A workflow's
        # GITHUB_TOKEN identifies github-actions[bot], which cannot start a review.
        if any(c['user']['login'] != 'github-actions[bot]' and c['body'] == request for c in comments):
            return
        token = os.environ.get('DEPENDENCY_REVIEW_TOKEN')
        if token:
            api(f'issues/{number}/comments', '-f', 'body='+request, token=token)
        else:
            print(f'::notice::PR #{number} needs a Codex review. Configure DEPENDENCY_REVIEW_TOKEN '
                  'or request @codex review manually; automerge remains blocked.')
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
    # Dependabot is explicitly allowlisted by cla.yml; the action emits no commit
    # status in that case. Require its successful target-branch workflow instead.
    cla_runs = api(f'actions/workflows/cla.yml/runs?head_sha={sha}&event=pull_request_target&per_page=100')['workflow_runs']
    if not any(run['conclusion']=='success' and any(
            p['number']==number and p['head']['sha']==sha for p in run['pull_requests']) for run in cla_runs):
        return
    reviews = json.loads(subprocess.check_output(
        ['gh', 'api', '--paginate', '--slurp', f'repos/{repo}/pulls/{number}/reviews?per_page=100']))
    latest = {}
    for page in reviews:
        for decision in page:
            if decision['state'] in ('APPROVED','CHANGES_REQUESTED','DISMISSED'):
                latest[decision['user']['login']] = decision['state']
    if 'CHANGES_REQUESTED' in latest.values():
        return
    api(f'pulls/{number}/merge', '-X', 'PUT', '-f', 'merge_method=squash', '-f', 'sha='+sha)


for item in api('pulls?state=open&base=main&per_page=100'):
    if item['user']['login'] == 'dependabot[bot]':
        review(item['number'])
