// Dependency-free stdio adapter for a local or Kubernetes CRW API.
const fs = require('node:fs')
const path = require('node:path')
const {name,version} = require('./.claude-plugin/plugin.json')
const settings = path.join(require('node:os').homedir(), '.config', name, 'endpoint')
const configured = fs.existsSync(settings) ? fs.readFileSync(settings,'utf8').trim() :
  'http://127.0.0.1:'+(name.endsWith('-nightly')?'3001':'3000')
const endpoint = process.env.CRW_API_URL || configured
const storedKey = path.join(path.dirname(settings),'api-key')
const sameServer = new URL(endpoint).href === new URL(configured).href
const apiKey = process.env.CRW_API_KEY ??
  (sameServer && fs.existsSync(storedKey) ? fs.readFileSync(storedKey,'utf8').trim() : '')
// Only installer opt-ins have a refresh list. Never block the MCP handshake on a CLI.
function checkUpdates() {
  if(!name.endsWith('-nightly')) return
  const dir = path.dirname(settings)
  if(!fs.existsSync(path.join(dir,'refresh.json'))) return
  try {
    const day = new Date().toISOString().slice(0,10)
    const stamp = path.join(dir,'checked-'+day)
    fs.writeFileSync(stamp,'',{flag:'wx'})
    for(const f of fs.readdirSync(dir)) {
      if(/^checked-\d{4}-\d{2}-\d{2}$/.test(f) && f<'checked-'+day) fs.rmSync(path.join(dir,f),{force:true})
    }
    const child = require('node:child_process').spawn(process.execPath,['refresh.cjs','--refresh'],
      {cwd:dir,detached:true,stdio:'ignore',windowsHide:true})
    child.on('error',()=>{})
    child.unref()
  } catch { /* Another app already started today's check, or the profile is read-only. */ }
}
const tools = ['scrape','search','map','crawl'].map(method => {
  const field = method === 'search' ? 'query' : 'url'
  const properties = {[field]:{type:'string'}}
  if (method === 'scrape') properties.renderJs = {type:'boolean'}
  return {name: 'crw_'+method, description: 'CRW '+method+' using the configured API',
    inputSchema: {type:'object',properties,required:[field],additionalProperties:true}}
})
for(const operation of ['check_crawl_status','check_extract_status','cancel_extract']) {
  tools.push({name:'crw_'+operation,description:'CRW '+operation+' using a job ID',
    inputSchema:{type:'object',properties:{id:{type:'string'}},required:['id']}})
}
tools.push({name:'crw_extract',description:'Start structured extraction from URLs; poll crw_check_extract_status for results',
  inputSchema:{type:'object',properties:{urls:{type:'array',items:{type:'string'}},prompt:{type:'string'},
    schema:{type:'object'}},required:['urls'],additionalProperties:true}})
tools.push({name:'crw_parse_file',description:'Parse a PDF supplied as base64 to markdown or structured content',
  inputSchema:{type:'object',properties:{contentBase64:{type:'string'},filename:{type:'string'},
    formats:{type:'array',items:{type:'string'}}},required:['contentBase64'],additionalProperties:true}})
async function respond(line) {
  let id = null
  const write = payload => console.log(JSON.stringify({jsonrpc:'2.0',id,...payload}))
  try {
    const req = JSON.parse(line)
    if (!Object.hasOwn(req,'id')) return
    id = req.id
    const params = req.params || {}
    if (req.method === 'initialize') checkUpdates()
    if (req.method === 'initialize') return write({result:{
      protocolVersion: '2025-06-18',capabilities:{tools:{}},serverInfo:{name,version}}})
    if (req.method === 'ping') return write({result:{}})
    if (req.method === 'tools/list') return write({result:{tools}})
    if (req.method !== 'tools/call') return write({error:{code:-32601,message:'Unknown method'}})
    const tool = tools.find(t => t.name === params.name)
    const args = params.arguments || {}
    if (!tool || (tool.name==='crw_extract' ?
        !Array.isArray(args.urls) || !args.urls.length || args.urls.some(u=>typeof u!=='string') :
        typeof args[tool.inputSchema.required[0]] !== 'string'))
      return write({error:{code:-32602,message:'Invalid tool or arguments'}})
    const job = tool.name.match(/^crw_(check_(crawl|extract)_status|cancel_extract)$/)
    const parsing = tool.name === 'crw_parse_file'
    const route = job ? '/v1/'+(job[2]||'extract')+'/'+encodeURIComponent(args.id) :
      parsing ? '/v2/parse' : '/v1/'+tool.name.slice(4)
    const headers = apiKey ? {authorization:'Bearer '+apiKey} : {}
    let body
    if(parsing) {
      const {contentBase64,filename,...options} = args
      body = new FormData()
      body.append('file',new Blob([Buffer.from(contentBase64,'base64')],{type:'application/pdf'}),filename||'document.pdf')
      body.append('options',JSON.stringify(options))
    } else if(!job) {
      headers['content-type'] = 'application/json'
      body = JSON.stringify(args)
      if(tool.name==='crw_extract') headers.prefer = 'respond-async'
    }
    const res = await fetch(endpoint.replace(/\/$/,'')+route,{
      method:job?(tool.name==='crw_cancel_extract'?'DELETE':'GET'):'POST',
      redirect:'error',signal:AbortSignal.timeout(120000),headers,body})
    write({result:{isError:!res.ok,content:[{type:'text',text:await res.text()}]}})
  } catch (e) { write({error:{code:-32603,message:e.message}}) }
}
require('node:readline').createInterface({input:process.stdin}).on('line',respond)
