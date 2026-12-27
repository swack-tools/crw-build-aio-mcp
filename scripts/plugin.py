"""Generate one channel's identical plugin tree for release archives and the catalog."""
import json
import shutil
import sys
import os
from pathlib import Path

version, output = sys.argv[1:]
nightly = '-nightly.' in version
name = 'aio-crw' + ('-nightly' if nightly else '')
title = 'AIO CRW' + (' - Nightly' if nightly else '')
root = Path(output) / name
root.mkdir(parents=True)
shutil.copy('release/setup/server.cjs', root)
shutil.copy('LICENSE', root)
skills = Path(os.environ.get('CRW_PLUGIN_SKILLS', str(Path.home() / '.crw/src/crw/skills')))
if skills.is_dir():
    shutil.copytree(skills, root / 'skills', ignore=shutil.ignore_patterns('README.md'))
shutil.copytree('agent-skills', root / 'skills', dirs_exist_ok=True)



def write(filename, obj):
    dest = root / filename
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(obj, indent=2) + '\n')


base = dict(name=name, version=version, description=title + ' connects search, scrape, map, and crawl to your CRW server.',
            author={'name': 'Swack Tools'}, repository='https://github.com/swack-tools/crw-build-aio-mcp',
            license='AGPL-3.0-or-later')
write('.claude-plugin/plugin.json', dict(base, mcpServers='./claude.json'))
write('.codex-plugin/plugin.json', dict(base, interface={'displayName': title}, mcpServers='./codex.json'))
write('.antigravity-plugin/plugin.json', dict(base, displayName=title))
for file, var in [('claude.json', 'CLAUDE_PLUGIN_ROOT'), ('codex.json', 'PLUGIN_ROOT'), ('mcp_config.json', 'PLUGIN_ROOT')]:
    args = ['${'+var+'}/server.cjs']
    if file != 'mcp_config.json':
        # Codex does not expand plugin-root variables in stdio arguments.
        code = (root / 'server.cjs').read_text().replace(
            "require('./.claude-plugin/plugin.json')", json.dumps(dict(name=name, version=version)))
        args = ['-e', code]
    write(file, {'mcpServers': {('crw' if file == 'mcp_config.json' else name): {'command': 'node', 'args': args}}})
(root / 'README.md').write_text(f"""# {title}

Install Node.js 22 or later and start a CRW API. Use the desktop installer
to select an endpoint, or set CRW_API_URL in the environment that launches
your client.

## Try it

In a fresh session ask the agent to scrape https://example.com
and report the page title.
""")
