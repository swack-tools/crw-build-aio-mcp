"""Exercise both plugin variants without touching real profiles or the network."""
import json
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def mock_update(root, plugin, extra=None, corrupt=False):
    """Serve an immutable GitHub tree and blobs without any network access."""
    commit, tree = 'a'*40, 'b'*40
    prefix = 'plugins/aio-crw-nightly/'
    files, responses = [], {}
    for file in plugin.rglob('*'):
        if not file.is_file():
            continue
        data = file.read_bytes()
        relative = prefix + file.relative_to(plugin).as_posix()
        files.append(dict(path=relative, type='blob', mode='100644', size=len(data),
                          sha=hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()))
        responses['https://raw.githubusercontent.com/swack-tools/crw-build-aio-mcp/'+commit+'/'+relative] = data.decode()
    if extra:
        files.append(extra)
    if corrupt:
        first = next(iter(responses))
        responses[first] = ('X' if responses[first][0]!='X' else 'Y') + responses[first][1:]
    origin = 'https://api.github.com/repos/swack-tools/crw-build-aio-mcp'
    responses[origin+'/commits/plugins-nightly'] = json.dumps(dict(sha=commit, commit=dict(tree=dict(sha=tree))))
    responses[origin+'/git/trees/'+tree+'?recursive=1'] = json.dumps(dict(tree=files, truncated=False))
    fixture = root / 'network.cjs'
    fixture.write_text('const responses = '+json.dumps(responses)+';\n'+
        "global.fetch = async url => { if(!(url in responses)) throw Error('Unexpected URL '+url); "
        "return new Response(responses[url]); };\n")
    return fixture


class Installer(unittest.TestCase):
    def test_adapter_routes(self):
        received = []
        class API(BaseHTTPRequestHandler):
            def handle_request(self):
                body = self.rfile.read(int(self.headers.get('Content-Length',0)))
                received.append((self.command,self.path,{k.lower():v for k,v in self.headers.items()},body))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'{"success":true}')
            do_POST = do_GET = do_DELETE = handle_request
            def log_message(self,*args): pass
        api = ThreadingHTTPServer(('127.0.0.1',0),API)
        worker = threading.Thread(target=api.serve_forever,daemon=True)
        worker.start()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root / '.claude-plugin').mkdir()
                (root / '.claude-plugin/plugin.json').write_text('{"name":"aio-crw","version":"1.2.3"}')
                shutil.copy('release/setup/server.cjs',root)
                scrape_args = [{'url':'https://example.com', **options}
                               for options in ({}, {'renderJs':False}, {'renderJs':True})]
                calls = [('crw_scrape',args) for args in scrape_args]
                calls += [('crw_extract',{'urls':['https://example.com'],'schema':{'type':'object'}}),
                         ('crw_check_extract_status',{'id':'job/1'}),
                         ('crw_cancel_extract',{'id':'job/1'}),
                         ('crw_check_crawl_status',{'id':'job/2'}),
                         ('crw_parse_file',{'contentBase64':'JVBERi0=','filename':'test.pdf','formats':['markdown']})]
                requests = json.dumps({'id':'list','method':'tools/list'})+'\n'
                requests += ''.join(json.dumps({'id':i,'method':'tools/call',
                    'params':{'name':name,'arguments':args}})+'\n' for i,(name,args) in enumerate(calls))
                env = dict(os.environ,HOME=tmp,CRW_API_URL=f'http://127.0.0.1:{api.server_port}',CRW_API_KEY='test-key')
                output = subprocess.check_output(['node',str(root/'server.cjs')],env=env,input=requests,text=True)
                results = {reply['id']:reply['result'] for reply in map(json.loads,output.splitlines())}
                schemas = {tool['name']:tool['inputSchema'] for tool in results.pop('list')['tools']}
                self.assertEqual(schemas['crw_scrape']['properties']['renderJs']['type'],'boolean')
                self.assertEqual(schemas['crw_scrape']['required'],['url'])
                self.assertEqual(set(results),set(range(len(calls))))
                self.assertTrue(all(not result['isError'] for result in results.values()))
                bodies = [json.dumps(json.loads(body),sort_keys=True) for method,route,_,body in received
                          if (method,route)==('POST','/v1/scrape')]
                self.assertCountEqual(bodies,[json.dumps(args,sort_keys=True) for args in scrape_args])
                routes = {(method,route):(headers,body) for method,route,headers,body in received}
                self.assertEqual(set(routes),{('POST','/v1/scrape'),('POST','/v1/extract'),('GET','/v1/extract/job%2F1'),
                    ('DELETE','/v1/extract/job%2F1'),('GET','/v1/crawl/job%2F2'),('POST','/v2/parse')})
                self.assertEqual(routes[('POST','/v1/extract')][0]['prefer'],'respond-async')
                headers,body = routes[('POST','/v2/parse')]
                self.assertTrue(headers['content-type'].startswith('multipart/form-data;'))
                self.assertIn(b'%PDF-',body)
                self.assertIn(b'"formats":["markdown"]',body)
                self.assertTrue(all(headers['authorization']=='Bearer test-key' for headers,_ in routes.values()))
        finally:
            api.shutdown()
            api.server_close()
            worker.join()

    def test_persisted_auth(self):
        received = []
        class API(BaseHTTPRequestHandler):
            def do_POST(self):
                received.append(self.headers.get('Authorization'))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'{"success":true}')
            def log_message(self,*args): pass
        api = ThreadingHTTPServer(('127.0.0.1',0),API)
        worker = threading.Thread(target=api.serve_forever,daemon=True)
        worker.start()
        try:
            for version,name in [('1.2.3','aio-crw'),('0.0.0-nightly.20261227.1','aio-crw-nightly')]:
                with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                    root = Path(tmp)
                    env = dict(os.environ,HOME=tmp)
                    for key in ['CRW_API_KEY','CRW_SETUP_API_KEY','CRW_API_URL']:
                        env.pop(key,None)
                    subprocess.run(['python3','scripts/plugin.py',version,tmp],check=True)
                    (root/name).rename(root/'plugin')
                    shutil.copy('release/setup/setup.cjs',root)
                    endpoint = f'http://127.0.0.1:{api.server_port}'
                    command = ['node',str(root/'setup.cjs'),'--app=1','--no-marketplace','--endpoint='+endpoint]
                    result = subprocess.run(command,env=dict(env,CRW_SETUP_API_KEY='stored-secret'),
                                            check=True,capture_output=True,text=True)
                    self.assertNotIn('stored-secret',result.stdout+result.stderr)
                    profile = root/'.config'/name
                    self.assertEqual((profile/'api-key').read_text(),'stored-secret')
                    if os.name != 'nt':
                        self.assertEqual((profile/'api-key').stat().st_mode & 0o777,0o600)
                    # Blank input preserves a same-server credential on upgrades.
                    subprocess.run(command,env=env,check=True,capture_output=True)
                    request = json.dumps({'id':1,'method':'tools/call','params':{
                        'name':'crw_scrape','arguments':{'url':'https://example.com'}}})+'\n'
                    for extra,expected in [({},'Bearer stored-secret'),({'CRW_API_KEY':'override'},'Bearer override'),
                                           ({'CRW_API_URL':endpoint+'/other'},None)]:
                        subprocess.run(['node',str(profile/'plugin/server.cjs')],env=dict(env,**extra),
                                       input=request,text=True,check=True,capture_output=True)
                        self.assertEqual(received[-1],expected)
                    subprocess.run(command[:-1]+['--endpoint=https://different.example.com'],env=env,
                                   check=True,capture_output=True)
                    self.assertFalse((profile/'api-key').exists())
        finally:
            api.shutdown()
            api.server_close()
            worker.join()

    def test_local_nightly_update(self):
        for failure in [None, 'corrupt', 'traversal', 'symlink']:
            with self.subTest(failure=failure), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                env = dict(os.environ, HOME=tmp)
                subprocess.run(['python3','scripts/plugin.py','0.0.0-nightly.20261228.2',tmp],check=True)
                plugin = root / 'plugin'
                (root / 'aio-crw-nightly').rename(plugin)
                shutil.copy('release/setup/setup.cjs',root)
                profile = root / '.config/aio-crw-nightly'
                (profile / 'plugin/.claude-plugin').mkdir(parents=True)
                (profile / 'plugin/.claude-plugin/plugin.json').write_text('{"version":"old"}')
                (profile / 'endpoint').write_text('https://private.example.com')
                (profile / 'api-key').write_text('private-key')
                extra = None
                if failure in ['traversal','symlink']:
                    extra = dict(path='plugins/aio-crw-nightly/'+('../escape' if failure=='traversal' else 'link'),
                                 type='blob',mode='120000' if failure=='symlink' else '100644',size=1,sha='c'*40)
                preload = mock_update(root,plugin,extra, failure=='corrupt')
                command = ['node','--require',str(preload),'-e',
                           "require(process.argv[1]).refreshLocal(['claude']).catch(e=>{console.error(e.message);process.exitCode=1})",
                           str(root/'setup.cjs')]
                result = subprocess.run(command,env=env,capture_output=True,text=True)
                self.assertEqual(result.returncode, 1 if failure else 0, result.stderr)
                metadata = json.loads((profile/'plugin/.claude-plugin/plugin.json').read_text())
                self.assertEqual(metadata['version'],'old' if failure else '0.0.0-nightly.20261228.2')
                self.assertEqual((profile/'endpoint').read_text(),'https://private.example.com')
                self.assertEqual((profile/'api-key').read_text(),'private-key')
                self.assertFalse((profile/'escape').exists())
                self.assertEqual(list(profile.glob('plugin-stage-*')),[])
                if not failure:
                    self.assertEqual((profile/'plugin-commit').read_text(),'a'*40)
                    self.assertTrue((root/'.claude/skills/crw-browser-act/SKILL.md').is_file())
                    # Reconfiguring from an older installer invalidates the downloaded commit.
                    (profile/'plugin-commit').write_text('a'*40)
                    subprocess.run(['node',str(root/'setup.cjs'),'--app=1','--no-marketplace',
                                    '--endpoint=https://private.example.com'],env=env,check=True,capture_output=True)
                    self.assertFalse((profile/'plugin-commit').exists())
                    subprocess.run(command,env=env,check=True,capture_output=True)
                    self.assertEqual((profile/'plugin-commit').read_text(),'a'*40)
                    # An unchanged published commit needs no second tree or blob fetch.
                    preload.write_text("global.fetch=async()=>new Response("+json.dumps(json.dumps(dict(sha='a'*40,
                        commit=dict(tree=dict(sha='b'*40)))))+");")
                    subprocess.run(command,env=env,check=True,capture_output=True)

    def test_homebrew_node_registration(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            env = dict(os.environ, HOME=str(root), PATH=str(root)+os.pathsep+os.environ['PATH'])
            codex = root/'codex'
            codex.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > "$HOME/codex-args"\n')
            codex.chmod(0o755)
            shutil.copy('release/setup/setup.cjs',root)
            config = root/'Library/Application Support/Claude/claude_desktop_config.json'
            config.parent.mkdir(parents=True)
            other = {'command':'unrelated','args':['keep']}
            config.write_text(json.dumps({'mcpServers':{'other':other},'theme':'dark'}))
            (root/'bin').mkdir()
            shutil.copy(codex,root/'bin/node')
            preload = root/'node-path.cjs'
            preload.write_text("Object.defineProperty(process,'platform',{value:'darwin'})\n"
                               "Object.defineProperty(process,'execPath',{value:process.env.TEST_NODE})\n")
            for prefix,formula,version,name in [
                ('opt/homebrew','node','1.2.3','aio-crw'),
                ('usr/local','node@22','0.0.0-nightly.20261227.1','aio-crw-nightly')
            ]:
                with self.subTest(prefix=prefix):
                    subprocess.run(['python3','scripts/plugin.py',version,tmp],check=True)
                    plugin = root/'plugin'
                    if plugin.exists():
                        shutil.rmtree(plugin)
                    (root/name).rename(plugin)
                    brew = root/prefix
                    keg = brew/'Cellar'/formula/'22.0.0'
                    node = keg/'bin/node'
                    node.parent.mkdir(parents=True)
                    node.write_text('fixture')
                    node.chmod(0o755)
                    link = brew/'opt'/formula
                    link.parent.mkdir(parents=True)
                    command = ['node','--require',str(preload),str(root/'setup.cjs'),'--app=1','--app=2',
                               '--no-marketplace','--endpoint=https://crw.example.com']
                    for target,expected in [(None,node),(root,node),(keg,link/'bin/node')]:
                        if target:
                            link.unlink(missing_ok=True)
                            link.symlink_to(target)
                        subprocess.run(command,env=dict(env,TEST_NODE=str(node)),check=True,capture_output=True)
                        data = json.loads(config.read_text())
                        self.assertEqual(data['theme'],'dark')
                        self.assertEqual(data['mcpServers']['other'],other)
                        self.assertEqual(data['mcpServers'][name]['command'],str(expected))
                        self.assertEqual((root/'codex-args').read_text().splitlines()[4],str(expected))
                    newer = keg.with_name('22.0.1')
                    keg.rename(newer)
                    link.unlink()
                    link.symlink_to(newer)
                    self.assertFalse(node.exists())
                    self.assertTrue(Path(data['mcpServers'][name]['command']).samefile(newer/'bin/node'))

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
                    subprocess.run(['node', '--require', str(mock_update(root, plugin)),
                                    str(profile / 'refresh.cjs'), '--refresh'], env=env,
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
                    self.assertEqual(len(listing['result']['tools']), 9)


if __name__ == '__main__':
    unittest.main()
