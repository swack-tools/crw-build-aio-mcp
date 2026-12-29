const fs = require('node:fs')
const path = require('node:path')
const os = require('node:os')
const {spawnSync} = require('node:child_process')
const {createInterface} = require('node:readline/promises')
const home = os.homedir()
const win = process.platform === 'win32'
const market = 'swack-tools/ai-plugin-marketplace'
const catalog = 'swack-tools-community'
const plugin = path.join(__dirname,'plugin')
const {name,version} = require('./plugin/.claude-plugin/plugin.json')
const dest = path.join(home,'.config',name)
const refreshFile = path.join(dest,'refresh.cjs')
const refreshList = path.join(dest,'refresh.json')
const choices = ['Antigravity','Claude Desktop','ChatGPT Desktop']
// Node resolves Homebrew links to a Cellar revision that upgrades can remove.
// Persist the formula's opt link only when it selects this exact executable.
function registeredNode() {
  const executable = process.execPath
  if (process.platform !== 'darwin') return executable
  const keg = executable.match(/^(.+)\/Cellar\/(node(?:@\d+)?)\/[^/]+\/bin\/node$/)
  if (!keg) return executable
  const link = path.join(keg[1],'opt',keg[2],'bin','node')
  try {
    if (fs.realpathSync(link) === executable) return link
  } catch { /* Missing or inaccessible opt link. */ }
  return executable
}

// Windows cannot exec npm's .cmd launchers directly. Use the package's Node entry point.
function invoke(command,args,options) {
  if(win && (command==='codex'||command==='claude')) {
    const pkg = command==='codex' ? '@openai/codex' : '@anthropic-ai/claude-code'
    for(const dir of process.env.PATH.split(path.delimiter)) {
      if(!path.isAbsolute(dir)) continue
      if(fs.existsSync(path.join(dir,command+'.exe'))) break
      const base = path.join(dir,'node_modules',pkg)
      const manifest = path.join(base,'package.json')
      if(!fs.existsSync(manifest)) continue
      const bin = JSON.parse(fs.readFileSync(manifest,'utf8')).bin
      const script = typeof bin==='string' ? bin : bin?.[command]
      if(script) return spawnSync(process.execPath,[path.join(base,script),...args],options)
    }
  }
  return spawnSync(command,args,options)
}
function run(command,...args) {
  const result = invoke(command,args,{stdio:'inherit',windowsHide:true})
  if(result.status !== 0) throw Error(command+' '+args.join(' ')+' failed. Check the CLI and PATH.')
}
function register(command,source) {
  const list = invoke(command,['plugin','marketplace','list'],{encoding:'utf8'})
  if(list.error?.code === 'ENOENT' && command === 'claude') return false
  if(list.stdout?.includes(catalog)) run(command,'plugin','marketplace',command==='claude'?'update':'upgrade',catalog)
  else run(command,'plugin','marketplace','add',source)
  return true
}
function save(file,text) {
  fs.mkdirSync(path.dirname(file),{recursive:true})
  const tmp = file+'.'+process.pid+'.tmp'
  fs.writeFileSync(tmp,text,{mode:0o600,flag:'wx'})
  fs.renameSync(tmp,file)
}
function desktop() {
  const dir = win ? process.env.APPDATA : path.join(home,process.platform === 'darwin' ?
    'Library/Application Support' : '.config')
  const file = path.join(dir,'Claude','claude_desktop_config.json')
  const data = fs.existsSync(file) ? JSON.parse(fs.readFileSync(file,'utf8')) : {}
  data.mcpServers ??= {}
  data.mcpServers[name] = {command:registeredNode(),args:[path.join(dest,'plugin','server.cjs')]}
  save(file,JSON.stringify(data,null,2)+'\n')
}
function copySkills(target) {
  const skillDir = [path.join(home,'.gemini/config/skills'), path.join(home,'.claude/skills'),
    path.join(home,'.agents/skills')][target]
  const skills = path.join(dest,'plugin','skills')
  if(fs.existsSync(skills)) {
    fs.mkdirSync(skillDir,{recursive:true})
    for(const entry of fs.readdirSync(skills,{withFileTypes:true})) {
      if(entry.isDirectory()) fs.cpSync(path.join(skills,entry.name),path.join(skillDir,entry.name),{recursive:true})
    }
  }
}
function install(target,marketplace) {
  copySkills(target)
  if(target===0) {
    run('agy','plugin','install',path.join(dest,'plugin'))
    if(marketplace) console.log('Antigravity uses direct installs. See https://ai.swacktech.com/ for more plugins.')
  }
  if(target===1) {
    desktop()
    if(marketplace) {
      console.log('In Claude Desktop open Plugins > Add > Add marketplace > Add from a repository and sync '+market)
      if(!register('claude',market)) return
      run('claude','plugin','install',name+'@'+catalog)
    }
  }
  if(target===2) {
    if(marketplace) {
      register('codex','https://github.com/'+market+'.git')
      run('codex','plugin','add',name+'@'+catalog)
    } else run('codex','mcp','add',name,'--',registeredNode(),path.join(dest,'plugin','server.cjs'))
  }
}
async function setup() {
  let hidden = false
  const output = new (require('node:stream').Writable)({write(chunk,encoding,done) {
    if(!hidden) process.stdout.write(chunk,encoding)
    done()
  }})
  const ui = createInterface({input:process.stdin,output,terminal:!!process.stdin.isTTY})
  const args = process.argv.slice(2)
  const selected = []
  let marketplace = !args.includes('--no-marketplace')
  let apiKey = process.env.CRW_SETUP_API_KEY
  delete process.env.CRW_SETUP_API_KEY
  let endpoint = args.find(a=>a.startsWith('--endpoint='))?.slice(11)
  console.log('AIO CRW  '+version+'    •    Desktop setup')
  try {
    for(const [i,title] of choices.entries()) {
      if(args.length ? args.includes('--app='+i) :
          !/^n/i.test(await ui.question('[x] '+title+'  [Y/n] '))) selected.push(i)
    }
    if(!selected.length) throw Error('Select at least one app.')
    if(!args.length) {
      marketplace = !/^n/i.test(await ui.question('[x] Add Swack Tools marketplace where supported  [Y/n] '))
      endpoint = await ui.question('Existing CRW URL (blank starts local Docker)  ')
      if(endpoint) {
        process.stdout.write('API key (hidden; blank keeps the key for the same server)  ')
        hidden = true
        try { apiKey = await ui.question('') }
        finally { hidden = false; process.stdout.write('\n') }
      }
    }
  } finally { ui.close() }
  const legacy = process.env.CRW_AIO_HOME || path.join(home,'Library/Application Support/crw-build-aio-mcp')
  const envFile = path.join(legacy,'.env')
  if(!endpoint && name==='aio-crw' && fs.existsSync(envFile) && fs.existsSync(path.join(legacy,'bin/crw-aio'))) {
    // Keep the existing project, port, generated secrets and CLI symlink on upgrades.
    fs.cpSync(path.join(__dirname,'payload'),legacy,{recursive:true})
    run(path.join(legacy,'bin/crw-aio'),'update')
    const port = fs.readFileSync(envFile,'utf8').match(/^CRW_HOST_PORT=(\d+)/m)?.[1] || '3000'
    endpoint = 'http://127.0.0.1:'+port
  }
  if(!endpoint) {
    const payload = path.join(dest,'payload')
    fs.cpSync(path.join(__dirname,'payload'),payload,{recursive:true})
    const compose = ['compose','-p',name,'-f',path.join(payload,'docker-compose.yml')]
    if (process.env.CRW_MONITORING === '1') {
      compose.push('-f',path.join(payload,'docker-compose.monitoring.yml'))
      if (process.env.CRW_GRAFANA === '1') compose.push('-f',path.join(payload,'docker-compose.grafana.yml'))
    }
    const port = name.endsWith('-nightly') ? '3001' : '3000'
    Object.assign(process.env,{CRW_HOST_PORT:port,CRW_BIND_ADDRESS:'127.0.0.1',
      CRW_TZ:Intl.DateTimeFormat().resolvedOptions().timeZone})
    const key = path.join(dest,'searxng-key')
    if(!fs.existsSync(key)) save(key,require('node:crypto').randomBytes(32).toString('hex'))
    process.env.SEARXNG_SECRET_KEY = fs.readFileSync(key,'utf8')
    run('docker',...compose,'pull')
    const chrome = spawnSync('docker',[...compose,'run','--rm','--no-deps','--entrypoint',
      'google-chrome-stable','chrome-stealth','--version'],{encoding:'utf8'})
    const major = chrome.stdout?.match(/Chrome (\d+)\./)?.[1]
    if(!major || chrome.status !== 0) throw Error('Could not read the Chrome version.')
    process.env.CRW_USER_AGENT = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/'+major+'.0.0.0 Safari/537.36'
    run('docker',...compose,'up','-d','--wait','--remove-orphans')
    endpoint = 'http://127.0.0.1:'+port
  }
  const url = new URL(endpoint)
  if(!['http:','https:'].includes(url.protocol)||url.username||url.password||url.search||url.hash)
    throw Error('Use an HTTP or HTTPS base URL without credentials, query or fragment.')
  const endpointFile = path.join(dest,'endpoint')
  const keyFile = path.join(dest,'api-key')
  const previous = fs.existsSync(endpointFile) ? fs.readFileSync(endpointFile,'utf8') : ''
  apiKey = apiKey?.trim()
  if(apiKey && /[\r\n]/.test(apiKey)) throw Error('The API key must be a single line.')
  // An old server's credential must never follow an endpoint change.
  if(apiKey) save(keyFile,apiKey)
  else if(previous !== url.href) fs.rmSync(keyFile,{force:true})
  save(endpointFile,url.href)
  // Setup replaces the plugin, so a previous download marker no longer describes it.
  fs.rmSync(path.join(dest,'plugin-commit'),{force:true})
  fs.cpSync(plugin,path.join(dest,'plugin'),{recursive:true})
  if(name.endsWith('-nightly')) {
    const clients = marketplace ? selected.map(i=>['agy','claude','codex'][i]) : []
    if(clients.length) {
      fs.copyFileSync(__filename,refreshFile)
      save(refreshList,JSON.stringify(clients))
      console.log('Checking installed marketplace plugins daily on first use. Remove refresh.json to stop.')
    } else fs.rmSync(refreshList,{force:true})
  }
  for(const target of selected) {
    try { install(target,marketplace) }
    catch(e) { console.error(choices[target]+': '+e.message); process.exitCode = 1 }
  }
  console.log('Restart the selected apps and check for '+name+'.')
}
// Pin every download to one immutable published commit, and verify Git blob IDs.
// This also updates Claude Desktop when the Claude Code CLI is not installed.
async function refreshLocal(clients) {
  const origin = 'https://api.github.com/repos/swack-tools/crw-build-aio-mcp'
  async function read(url,max) {
    const response = await fetch(url,{redirect:'error',signal:AbortSignal.timeout(30000),
      headers:{'user-agent':'aio-crw-nightly-updater'}})
    if(!response.ok) throw Error('Nightly update HTTP '+response.status)
    const chunks = []
    let size = 0
    for await(const chunk of response.body) {
      size += chunk.length
      if(size>max) throw Error('Nightly update exceeds its size limit.')
      chunks.push(chunk)
    }
    return Buffer.concat(chunks)
  }
  const commit = JSON.parse(await read(origin+'/commits/plugins-nightly',1048576))
  if(!/^[a-f0-9]{40}$/.test(commit.sha) || !/^[a-f0-9]{40}$/.test(commit.commit?.tree?.sha))
    throw Error('Invalid nightly commit.')
  const installed = path.join(dest,'plugin','.claude-plugin/plugin.json')
  if(fs.existsSync(path.join(dest,'plugin-commit')) &&
      fs.readFileSync(path.join(dest,'plugin-commit'),'utf8')===commit.sha && fs.existsSync(installed)) return
  const tree = JSON.parse(await read(origin+'/git/trees/'+commit.commit.tree.sha+'?recursive=1',8388608))
  if(tree.truncated || !Array.isArray(tree.tree)) throw Error('Incomplete nightly file list.')
  const prefix = 'plugins/'+name+'/'
  const files = tree.tree.filter(entry=>entry.path.startsWith(prefix) && entry.type!=='tree')
  if(!files.length || files.length>1024) throw Error('Invalid nightly file count.')
  let total = 0
  for(const entry of files) {
    const relative = entry.path.slice(prefix.length)
    if(entry.type!=='blob' || !['100644','100755'].includes(entry.mode) ||
        !relative || relative.split('/').some(part=>!part || part==='.' || part==='..') ||
        /[\\:\x00-\x1f]/.test(relative) || !/^[a-f0-9]{40}$/.test(entry.sha) ||
        !Number.isSafeInteger(entry.size) || entry.size<0 || entry.size>2097152)
      throw Error('Unsafe nightly file.')
    total += entry.size
  }
  if(total>20971520) throw Error('Nightly plugin exceeds its size limit.')
  fs.mkdirSync(dest,{recursive:true})
  const stage = fs.mkdtempSync(path.join(dest,'plugin-stage-'))
  const current = path.join(dest,'plugin')
  const backup = stage+'-old'
  let switched = false
  try {
    for(const entry of files) {
      const data = await read('https://raw.githubusercontent.com/swack-tools/crw-build-aio-mcp/'+
        commit.sha+'/'+entry.path.split('/').map(encodeURIComponent).join('/'),entry.size)
      const digest = require('node:crypto').createHash('sha1')
        .update(Buffer.from('blob '+data.length+'\0')).update(data).digest('hex')
      if(data.length!==entry.size || digest!==entry.sha) throw Error('Nightly file integrity check failed.')
      const target = path.join(stage,entry.path.slice(prefix.length))
      fs.mkdirSync(path.dirname(target),{recursive:true})
      fs.writeFileSync(target,data,{mode:entry.mode==='100755'?0o755:0o644,flag:'wx'})
    }
    const metadata = JSON.parse(fs.readFileSync(path.join(stage,'.claude-plugin/plugin.json'),'utf8'))
    if(metadata.name!==name || !/^0\.0\.0-nightly\.\d{8}\.\d+(?:\.\d+)?$/.test(metadata.version) ||
        !fs.statSync(path.join(stage,'server.cjs')).isFile()) throw Error('Invalid nightly plugin metadata.')
    if(fs.existsSync(current)) fs.renameSync(current,backup)
    try { fs.renameSync(stage,current); switched = true }
    catch(error) { if(fs.existsSync(backup)) fs.renameSync(backup,current); throw error }
    save(path.join(dest,'plugin-commit'),commit.sha)
    for(const [i,cli] of ['agy','claude','codex'].entries()) if(clients.includes(cli)) copySkills(i)
  } finally {
    fs.rmSync(stage,{recursive:true,force:true})
    if(switched) fs.rmSync(backup,{recursive:true,force:true})
  }
}
async function refresh() {
  if(!name.endsWith('-nightly') || !fs.existsSync(refreshList)) return
  const clients = JSON.parse(fs.readFileSync(refreshList,'utf8'))
  try { await refreshLocal(clients) }
  catch(error) { console.error(error.message) }
  const id = name+'@'+catalog
  for(const cli of ['agy','claude','codex']) {
    if(!clients.includes(cli)) continue
    try {
      const list = invoke(cli,['plugin','list','--json'],{encoding:'utf8',timeout:30000})
      if(list.status!==0) continue
      const data = JSON.parse(list.stdout)
      if(cli==='agy') {
        if(data.some(p=>p.name===name && p.enabled !== false))
          run(cli,'plugin','install','https://github.com/swack-tools/crw-build-aio-mcp/tree/plugins-nightly/plugins/'+name)
        continue
      }
      const plugins = cli==='claude' ? data : data.installed
      if(!plugins.some(p=>(p.id||p.pluginId)===id && p.enabled !== false)) continue
      run(cli,'plugin','marketplace',cli==='claude'?'update':'upgrade',catalog)
      run(cli,'plugin',cli==='claude'?'update':'add',id)
    } catch(e) { console.error(e.message) }
  }
}
if(require.main===module) {
  const action = process.argv[2]==='--refresh' ? refresh : setup
  action().catch(e=>{ console.error(e.message); process.exitCode=1 })
}
module.exports = {refreshLocal}
