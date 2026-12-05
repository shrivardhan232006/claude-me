"""List what an MCP server (streamable HTTP) exposes: tools, resources, prompts."""
import json, sys, urllib.request, urllib.error

URL = sys.argv[1]
OUT = sys.argv[2]
session = None
next_id = 0

def call(method, params=None, notify=False):
    global session, next_id
    msg = {"jsonrpc": "2.0", "method": method}
    if params is not None:
        msg["params"] = params
    if not notify:
        next_id += 1
        msg["id"] = next_id
    headers = {"Content-Type": "application/json",
               "Accept": "application/json, text/event-stream",
               "MCP-Protocol-Version": "2025-06-18",
               "User-Agent": "Mozilla/5.0 (compatible; mcp-probe/1.0)"}
    if session:
        headers["Mcp-Session-Id"] = session
    req = urllib.request.Request(URL, data=json.dumps(msg).encode(), headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=60) as r:
        session = r.headers.get("Mcp-Session-Id") or session
        body = r.read().decode()
        ctype = r.headers.get("Content-Type", "")
    if notify or not body.strip():
        return None
    if "text/event-stream" in ctype:
        for line in body.splitlines():
            if line.startswith("data:"):
                data = json.loads(line[5:].strip())
                if data.get("id") == msg["id"]:
                    return data
        return {"raw": body}
    return json.loads(body)

result = {}
try:
  result["initialize"] = call("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                           "clientInfo": {"name": "mcp-probe", "version": "1.0"}})
except urllib.error.HTTPError as e:
  result["initialize"] = {"http_error": e.code, "headers": dict(e.headers), "body": e.read().decode(errors="replace")[:3000]}
  json.dump(result, open(OUT, "w"), indent=2); print(json.dumps(result, indent=2)); sys.exit(0)
call("notifications/initialized", notify=True)
for m in ("tools/list", "resources/list", "resources/templates/list", "prompts/list"):
    try:
        result[m] = call(m, {})
    except Exception as e:
        result[m] = {"error": str(e)}
with open(OUT, "w") as f:
    json.dump(result, f, indent=2)
print(json.dumps(result, indent=2)[:3000])
