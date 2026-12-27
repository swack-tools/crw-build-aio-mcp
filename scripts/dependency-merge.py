"""Main-only controller. PR source is API data, never checked out or executed."""
import argparse
import base64
import difflib
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

POLICY = 'codex-subagent-v2'
def api(route, *args, pages=False):
    command = ['gh', 'api'] + (['--paginate', '--slurp'] if pages else [])
    command += [f"repos/{os.environ['GITHUB_REPOSITORY']}/{route}", *args]
    result = json.loads(subprocess.check_output(command))
    return [item for page in result for item in page] if pages else result


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def eligible(pr):
    return (pr['user']['login'] == 'dependabot[bot]'
            and pr['head']['repo']['full_name'] == os.environ['GITHUB_REPOSITORY']
            and pr['base']['ref'] == 'main' and not pr['draft'] and pr['state'] == 'open'
            and pr['head']['ref'].startswith(('dependabot/github_actions/', 'dependabot/docker/')))


def ref_line(line, workflow):
    pattern = (r'(\s*(?:-\s*)?uses:\s*)([\w.-]+/[\w./-]+)@([0-9a-f]{40})(\s*(?:#.*)?)'
               if workflow else
               r'(FROM\s+)([\w./:-]+)@sha256:([0-9a-f]{64})(\s*(?:AS\s+\w+)?)')
    return re.fullmatch(pattern, line, 0 if workflow else re.I)


def image_repository(reference):
    # Only the final path component can carry a tag; registries may have ports.
    return reference.rsplit(':', 1)[0] if ':' in reference.rsplit('/', 1)[-1] else reference


def dependency_only(before, after, workflow):
    old, new = before.splitlines(), after.splitlines()
    changed = False
    for operation, a, b, c, d in difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
        if operation == 'equal':
            continue
        if operation != 'replace' or b-a != d-c:
            return False
        for left, right in zip(old[a:b], new[c:d]):
            previous, current = ref_line(left, workflow), ref_line(right, workflow)
            if not previous or not current or previous[1] != current[1]:
                return False
            if workflow:
                if previous[2] != current[2]:
                    return False
            elif (image_repository(previous[2]) != image_repository(current[2])
                  or previous[4] != current[4]):
                return False
            changed = True
    return changed


def source(path, sha):
    blob = api(f'contents/{path}?ref={sha}')
    if blob.get('encoding') != 'base64' or blob['size'] > 100_000:
        raise ValueError('Unsupported or oversized source')
    return base64.b64decode(blob['content']).decode('utf-8')


def snapshot(number):
    pr = api(f'pulls/{number}')
    if not eligible(pr):
        return None
    files = api(f'pulls/{number}/files?per_page=100', pages=True)
    if not files or len(files) != pr['changed_files'] or len(files) > 20:
        return None
    data = []
    for file in files:
        path = file['filename']
        if file['status'] != 'modified' or not re.fullmatch(
                r'(?:\.github/workflows/[\w-]+\.ya?ml|(?:\.devcontainer|docker/[\w-]+)/Dockerfile)', path):
            return None
        before, after = source(path, pr['base']['sha']), source(path, pr['head']['sha'])
        if not dependency_only(before, after, path.startswith('.github/')):
            return None
        if path.startswith('.github/'):
            for line in after.splitlines():
                match = ref_line(line, True)
                if match and line not in before.splitlines():
                    owner_repo = '/'.join(match[2].split('/')[:2])
                    command = ['gh', 'api', f'repos/{owner_repo}/commits/{match[3]}']
                    if json.loads(subprocess.check_output(command))['sha'] != match[3]:
                        return None
        data.append({'path': path, 'before': before, 'after': after,
                     'diff': ''.join(difflib.unified_diff(before.splitlines(True), after.splitlines(True)))})
    result = {'policy': POLICY, 'repo': os.environ['GITHUB_REPOSITORY'], 'pr': number,
              'base': pr['base']['sha'], 'head': pr['head']['sha'], 'files': data,
              'session': os.environ['CRW_REVIEW_SESSION'],
              'controller': os.environ['CRW_REVIEW_CONTROLLER']}
    return result if len(json.dumps(result)) <= 250_000 else None


def select(directory):
    directory.mkdir(parents=True, exist_ok=True)
    candidates = []
    for pr in api('pulls?state=open&base=main&per_page=100', pages=True):
        if not eligible(pr):
            continue
        payload = snapshot(pr['number'])
        if payload:
            number = payload['pr']
            (directory / f'{number}.json').write_text(json.dumps(payload))
            candidates.append(number)
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'], 'a') as output:
            output.write('prs=' + json.dumps(candidates) + '\n')
    print(json.dumps(candidates))


def verdict(value):
    if (not isinstance(value, dict) or set(value) != {'verdict', 'findings', 'summary'}
            or value['verdict'] not in ('clean', 'blocked')
            or not isinstance(value['findings'], list)
            or any(not isinstance(item, str) or not item.strip() for item in value['findings'])
            or not isinstance(value['summary'], str) or not value['summary'].strip()
            or (value['verdict'] == 'clean' and value['findings'])):
        raise ValueError('Invalid cleanroom verdict')
    return value


def no_duplicate_keys(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError('Duplicate JSON field')
        value[key] = item
    return value


def load(path):
    return json.loads(path.read_text(), object_pairs_hook=no_duplicate_keys)


def record(payload_file, output, result_file, agent_id):
    """Record a coordinator-supplied Codex result; this does not launch a reviewer.

    The coordinator is trusted to obtain the result from the named fresh Codex
    subagent. Metadata and checksums are bindings, not identity attestations.
    Never accept result files or agent IDs from PR source, comments, or CI artifacts.
    """
    if not agent_id or not agent_id.strip():
        raise ValueError('A Codex subagent ID is required')
    payload = load(payload_file)
    result = verdict(load(result_file))
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps({'payload': payload, 'digest': digest(payload),
                                 'result': result, 'reviewer': {
                                     'kind': 'codex-subagent', 'agent_id': agent_id}}))
    print(f"PR #{payload['pr']}: {result['verdict']} ({len(result['findings'])} findings)")


def checks_pass(number, sha):
    checks = api(f'commits/{sha}/check-runs?per_page=100')
    if checks['total_count'] != len(checks['check_runs']) or not checks['check_runs'] or any(
            check['conclusion'] not in ('success', 'skipped') for check in checks['check_runs']):
        return False
    runs = api(f'actions/workflows/test.yml/runs?head_sha={sha}&event=pull_request&per_page=100')['workflow_runs']
    runs = [run for run in runs if run['head_repository']['full_name'] == os.environ['GITHUB_REPOSITORY']
            and run['head_sha'] == sha and any(pr['number'] == number for pr in run['pull_requests'])]
    if not runs:
        return False
    run = max(runs, key=lambda item: (item['run_number'], item['run_attempt']))
    if run['status'] != 'completed' or run['conclusion'] != 'success':
        return False
    jobs = api(f"actions/runs/{run['id']}/attempts/{run['run_attempt']}/jobs?per_page=100")
    return (len(jobs['jobs']) == jobs['total_count'] and {'patches', 'kubernetes'} <= {
        job['name'] for job in jobs['jobs'] if job['conclusion'] == 'success'})


def merge(directory):
    # The merge API guards head only. Strict protection prevents an outdated-base merge.
    rules = api('rules/branches/main?per_page=100', pages=True)
    protected = [rule for rule in rules if rule['type'] == 'required_status_checks'
               and rule.get('parameters', {}).get('strict_required_status_checks_policy') is True
               and {'patches', 'kubernetes'} <= {check['context'] for check in
                   rule['parameters'].get('required_status_checks', [])}
               ]
    if not protected or any(api(f"rulesets/{rule['ruleset_id']}").get('bypass_actors', [])
                            for rule in protected):
        raise ValueError('Automerge requires strict patches/kubernetes rules with no bypass actors')
    for path in sorted(directory.glob('*.json')):
        receipt = load(path)
        payload, result = receipt['payload'], verdict(receipt['result'])
        if (receipt.get('reviewer', {}).get('kind') != 'codex-subagent'
                or not receipt.get('reviewer', {}).get('agent_id')
                or digest(payload) != receipt['digest'] or result['verdict'] != 'clean'
                or payload['policy'] != POLICY
                or any(payload[field] != os.environ[env] for field, env in (
                    ('repo', 'GITHUB_REPOSITORY'), ('session', 'CRW_REVIEW_SESSION'),
                    ('controller', 'CRW_REVIEW_CONTROLLER')))):
            continue
        number, sha = payload['pr'], payload['head']
        if snapshot(number) != payload or not checks_pass(number, sha):
            continue
        latest = {}
        for decision in api(f'pulls/{number}/reviews?per_page=100', pages=True):
            if decision['state'] in ('APPROVED', 'CHANGES_REQUESTED', 'DISMISSED'):
                latest[decision['user']['login']] = decision['state']
        if 'CHANGES_REQUESTED' in latest.values():
            continue
        pr = api(f'pulls/{number}')
        comparison = api(f"compare/{payload['base']}...{sha}")
        if (pr['head']['sha'] != sha or pr['base']['sha'] != payload['base']
                or api('commits/main')['sha'] != payload['base']
                or comparison['status'] not in ('ahead', 'identical')
                or pr['mergeable_state'] != 'clean'):
            continue
        response = api(f'pulls/{number}/merge', '-X', 'PUT', '-f', 'merge_method=squash', '-f', 'sha='+sha)
        if response.get('merged') is not True:
            raise ValueError('Merge rejected')
        break  # Main changed; every remaining PR needs a new review.


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=['select', 'record', 'merge'])
    parser.add_argument('path', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--result', type=Path)
    parser.add_argument('--agent-id')
    args = parser.parse_args()
    if args.mode == 'record':
        if not all((args.output, args.result, args.agent_id)):
            parser.error('record requires --output, --result and --agent-id')
        record(args.path, args.output, args.result, args.agent_id)
    else:
        {'select': select, 'merge': merge}[args.mode](args.path)


if __name__ == '__main__':
    main()
