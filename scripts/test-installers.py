"""Exercise both plugin variants without touching real profiles or the network."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


class Installer(unittest.TestCase):
    def test_channels(self):
        for version, name in [('1.2.3', 'aio-crw'), ('0.0.0-nightly.20261227.1', 'aio-crw-nightly')]:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                env = dict(os.environ, HOME=tmp, PATH=tmp + os.pathsep + os.environ['PATH'])
                subprocess.run(['python3', 'scripts/plugin.py', version, tmp], check=True)
                plugin = root / 'plugin'
                (root / name).rename(plugin)
                shutil.copy('release/setup/setup.cjs', root)
                for cli in ['codex', 'agy', 'claude', 'docker']:
                    binary = root / cli
                    binary.write_text('#!/bin/sh\necho "$0 $*" >> "$HOME/calls"\n')
                    binary.chmod(0o755)
                for market in [False, True]:
                    command = ['node', str(root / 'setup.cjs'), '--app=0', '--app=1', '--app=2',
                               '--endpoint=https://crw.example.com']
                    if not market:
                        command.append('--no-marketplace')
                    subprocess.run(command, env=env, check=True, capture_output=True)
                    calls = (root / 'calls').read_text()
                    self.assertEqual('marketplace' in calls, market)
                    self.assertNotIn('/docker ', calls)
                    self.assertIn('agy plugin install', calls)
                    self.assertIn('codex plugin add' if market else 'codex mcp add', calls)
                    profile = root / '.config' / name
                    self.assertEqual((profile / 'refresh.json').exists(), market and name.endswith('nightly'))
                if name.endswith('nightly'):
                    for cli in ['claude', 'codex']:
                        binary = root / cli
                        item = {'enabled': True, 'id' if cli == 'claude' else 'pluginId': name+'@swack-tools-community'}
                        listing = json.dumps([item] if cli == 'claude' else {'installed': [item]})
                        with binary.open('a') as f:
                            f.write("echo '" + listing + "'\n")
                    subprocess.run(['node', str(profile / 'refresh.cjs'), '--refresh'], env=env,
                                   check=True, capture_output=True)
                    calls = (root / 'calls').read_text()
                    self.assertIn('claude plugin update aio-crw-nightly@swack-tools-community', calls)
                    self.assertIn('codex plugin marketplace upgrade swack-tools-community', calls)
                payload = root / 'payload'
                payload.mkdir()
                docker = root / 'docker'
                docker.write_text('#!/bin/sh\ncase "$*" in *--version) echo "Google Chrome 166.1";; '
                                  '*"up -d"*) echo "$CRW_USER_AGENT $CRW_HOST_PORT" > "$HOME/started";; esac\n')
                local = ['node', str(root / 'setup.cjs'), '--app=1', '--no-marketplace']
                subprocess.run(local, env=env, check=True, capture_output=True)
                started = (root / 'started').read_text()
                self.assertIn('Chrome/166.0.0.0', started)
                self.assertIn('3001' if name.endswith('nightly') else '3000', started)
                if name == 'aio-crw':
                    legacy = root / 'old'
                    (legacy / 'bin').mkdir(parents=True)
                    (legacy / '.env').write_text('CRW_HOST_PORT=3012\n')
                    shutil.copy(root / 'agy', legacy / 'bin/crw-aio')
                    subprocess.run(local, env=dict(env, CRW_AIO_HOME=str(legacy)), check=True, capture_output=True)
                    self.assertIn('crw-aio update', (root / 'calls').read_text())
                    self.assertEqual((root / '.config' / name / 'endpoint').read_text(), 'http://127.0.0.1:3012/')
                for conf in ['claude.json', 'codex.json', 'mcp_config.json']:
                    server = json.loads((plugin / conf).read_text())['mcpServers']['crw' if conf == 'mcp_config.json' else name]
                    args = [a.replace('${PLUGIN_ROOT}', str(plugin)).replace('${CLAUDE_PLUGIN_ROOT}', str(plugin))
                            for a in server['args']]
                    requests = ''.join(json.dumps(dict(id=i, method=m))+'\n'
                                       for i, m in enumerate(['initialize', 'tools/list']))
                    output = subprocess.check_output([server['command'], *args], env=env, input=requests, text=True)
                    init, listing = map(json.loads, output.splitlines())
                    self.assertEqual(init['result']['serverInfo'], dict(name=name, version=version))
                    self.assertEqual(len(listing['result']['tools']), 5)


if __name__ == '__main__':
    unittest.main()
