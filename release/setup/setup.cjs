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
  data.mcpServers[name] = {command:process.execPath,args:[path.join(dest,'plugin','server.cjs')]}
  save(file,JSON.stringify(data,null,2)+'\n')
}
function install(target,marketplace) {
  const skillDir = [path.join(home,'.gemini/config/skills'), path.join(home,'.claude/skills'),
    path.join(home,'.agents/skills')][target]
  const skills = path.join(dest,'plugin','skills')
  if(fs.existsSync(skills)) {
    fs.mkdirSync(skillDir,{recursive:true})
    for(const entry of fs.readdirSync(skills,{withFileTypes:true})) {
      if(entry.isDirectory()) fs.cpSync(path.join(skills,entry.name),path.join(skillDir,entry.name),{recursive:true})
    }
  }
  if(target===0) {
    run('agy','plugin','install',path.join(dest,'plugin'))
    if(marketplace) console.log('Antigravity uses direct installs. See https://ai.swacktech.com/ for more plugins.')
  }
  if(target===1) {
    desktop()
    if(marketplace) {
      console.log('In Claude Desktop open Customize > Plugins > Add marketplace and enter '+market)
      if(!register('claude',market)) return
      run('claude','plugin','install',name+'@'+catalog)
    }
  }
  if(target===2) {
    if(marketplace) {
      register('codex','https://github.com/'+market+'.git')
      run('codex','plugin','add',name+'@'+catalog)
    } else run('codex','mcp','add',name,'--',process.execPath,path.join(dest,'plugin','server.cjs'))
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
    run('docker',...compose,'up','-d','--wait')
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
function refresh() {
  if(!name.endsWith('-nightly') || !fs.existsSync(refreshList)) return
  const clients = JSON.parse(fs.readFileSync(refreshList,'utf8'))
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
if(process.argv[2]==='--refresh') refresh()
else setup().catch(e=>{ console.error(e.message); process.exitCode=1 })
