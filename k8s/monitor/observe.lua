-- Keep only fixed categories. Never export a URL, arbitrary key or header value.
local json = require("cjson.safe")
local counts = ngx.shared.counters
local M = {}
local function add(name, dimension, label, amount)
    counts:incr("crw_" .. name .. '_total{' .. dimension .. '="' .. label .. '"}', amount or 1, 0)
end
local renderers = {http=true, chrome=true, camoufox=true, impersonated=true,
                   ["impersonated-http"]=true, lightpanda=true, other=true}
local fields = {"url","formats","renderJs","renderer","waitFor","timeout","limit",
                "offset","onlyMainContent","query","maxAge","includeTags","excludeTags"}
function M.init()
    for _, outcome in ipairs({"success","failure","unknown"}) do
        add("scrape_results","outcome",outcome,0)
    end
    for renderer in pairs(renderers) do add("scrape_renderer","renderer",renderer,0) end
end
local function field(name)
    add("request_fields","field",name)
end
local function media(value)
    if type(value) ~= "string" then return "none" end
    local mime = value:lower():match("^[^; ]+")
    if mime == "application/json" or mime == "text/html" or mime == "text/plain"
        or mime == "application/x-www-form-urlencoded" then return mime end
    return "other"
end
function M.request()
    local method = ngx.req.get_method()
    ngx.ctx.scrape = method == "POST" and ngx.var.uri:match("/scrape$") ~= nil
    local args = ngx.req.get_uri_args(64)
    local post
    if method == "POST" then
        ngx.req.read_body()
        local raw = ngx.req.get_body_data()
        if raw and #raw <= 131072 then post = json.decode(raw) end
    end
    local labels = {"request content-type: " .. media(ngx.var.content_type),
                    "request accept: " .. media(ngx.var.http_accept)}
    for _, key in ipairs(fields) do
        if args[key] ~= nil then table.insert(labels,"GET " .. key) end
        if type(post) == "table" and post[key] ~= nil then table.insert(labels,"POST " .. key) end
    end
    ngx.ctx.labels = labels
end
function M.chunk()
    local ctx = ngx.ctx
    if not ctx.scrape or ctx.oversize then return end
    local piece = ngx.arg[1] or ""
    ctx.bytes = (ctx.bytes or 0) + #piece
    if ctx.bytes > 2097152 then
        ctx.oversize, ctx.parts = true, nil
    else
        ctx.parts = ctx.parts or {}
        table.insert(ctx.parts,piece)
    end
end
local function target(url)
    if os.getenv("CRW_CAPTURE_HOSTS") ~= "1" or type(url) ~= "string" then return end
    local authority = url:match("^https?://([^/?#]+)")
    if not authority then return end
    local host = authority:lower():gsub(":%d+$",""):gsub("%.$","")
    if #host > 253 or not host:match("^[a-z0-9][a-z0-9.-]*%.[a-z][a-z0-9-]*$") then return end
    if not counts:get("seen:" .. host) then
        if (counts:get("hosts") or 0) >= 128 then
            host = "other"
        elseif counts:add("seen:" .. host,1) then
            counts:incr("hosts",1,0)
        end
    end
    add("scrape_hosts","host",host)
end
function M.finish()
    if ngx.status == 401 or ngx.status == 403 then return end
    for _, label in ipairs(ngx.ctx.labels or {}) do field(label) end
    field("response content-type: " .. media(ngx.header.content_type))
    if not ngx.ctx.scrape then return end
    local body = ngx.ctx.parts and json.decode(table.concat(ngx.ctx.parts))
    if type(body) ~= "table" then body = {} end
    local meta = type(body.data) == "table" and body.data.metadata
    if type(meta) ~= "table" then meta = {} end
    local code = type(meta.statusCode) == "number" and meta.statusCode
    local outcome = "unknown"
    if ngx.status < 200 or ngx.status >= 300 or body.success == false
        or (code and (code < 200 or code >= 300)) then
        outcome = "failure"
    elseif body.success == true and code then
        outcome = "success"
    end
    add("scrape_results","outcome",outcome)
    local renderer = meta.renderedWith
    if type(renderer) == "string" then
        add("scrape_renderer","renderer",renderers[renderer] and renderer or "other")
    end
    target(meta.sourceURL)
end
function M.export()
    for _, key in ipairs(counts:get_keys(512)) do
        if key:find("^crw_") then ngx.say(key," ",counts:get(key)) end
    end
end
return M
