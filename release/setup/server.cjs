// Dependency-free stdio adapter for a local or Kubernetes CRW API.
const fs = require('node:fs')
const path = require('node:path')
const {name,version} = require('./.claude-plugin/plugin.json')
const settings = path.join(require('node:os').homedir(), '.config', name, 'endpoint')
const endpoint = process.env.CRW_API_URL ||
  (fs.existsSync(settings) ? fs.readFileSync(settings,'utf8').trim() : 'http://127.0.0.1:'+(name.endsWith('-nightly')?'3001':'3000'))
const tools = ['scrape','search','map','crawl'].map(method => {
  const field = method === 'search' ? 'query' : 'url'
  return {name: 'crw_'+method, description: 'CRW '+method+' using the configured API',
    inputSchema: {type:'object',properties:{[field]:{type:'string'}},required:[field],additionalProperties:true}}
})
async function respond(line) {
  let id = null
  const write = payload => console.log(JSON.stringify({jsonrpc:'2.0',id,...payload}))
  try {
    const req = JSON.parse(line)
    if (!Object.hasOwn(req,'id')) return
    id = req.id
    const params = req.params || {}
    if (req.method === 'initialize') return write({result:{
      protocolVersion: '2025-06-18',capabilities:{tools:{}},serverInfo:{name,version}}})
    if (req.method === 'ping') return write({result:{}})
    if (req.method === 'tools/list') return write({result:{tools}})
    if (req.method !== 'tools/call') return write({error:{code:-32601,message:'Unknown method'}})
    const tool = tools.find(t => t.name === params.name)
    if (!tool || typeof params.arguments?.[tool.inputSchema.required[0]] !== 'string')
      return write({error:{code:-32602,message:'Invalid tool or arguments'}})
    const res = await fetch(endpoint.replace(/\/$/,'')+'/v1/'+tool.name.slice(4),{
      method:'POST',redirect:'error',signal:AbortSignal.timeout(120000),
      headers:{'content-type':'application/json',...(process.env.CRW_API_KEY ?
        {authorization:'Bearer '+process.env.CRW_API_KEY}:{})},body:JSON.stringify(params.arguments)})
    write({result:{isError:!res.ok,content:[{type:'text',text:await res.text()}]}})
  } catch (e) { write({error:{code:-32603,message:e.message}}) }
}
require('node:readline').createInterface({input:process.stdin}).on('line',respond)
