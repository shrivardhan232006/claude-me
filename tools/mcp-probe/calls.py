"""Run the MCP tool calls listed in a JSON file against a streamable-HTTP server and save the results."""
import json, sys, urllib.request, urllib.error

URL, CALLS, OUT = sys.argv[1:4]
session, next_id = None, 0

def rpc(method, params=None, notify=False):
    global session, next_id
    msg = {"jsonrpc": "2.0", "method": method}
    if params is not None:
        msg["params"] = params
    if not notify:
        next_id += 1
        msg["id"] = next_id
    headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream",
               "MCP-Protocol-Version": "2025-06-18", "User-Agent": "Mozilla/5.0 (compatible; mcp-probe/1.0)"}
    if session:
        headers["Mcp-Session-Id"] = session
    req = urllib.request.Request(URL, data=json.dumps(msg).encode(), headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=90) as r:
        session = r.headers.get("Mcp-Session-Id") or session
        body, ctype = r.read().decode(), r.headers.get("Content-Type", "")
    if notify or not body.strip():
        return None
    if "text/event-stream" in ctype:
        for line in body.splitlines():
            if line.startswith("data:"):
                d = json.loads(line[5:].strip())
                if d.get("id") == msg["id"]:
                    return d
        return {"raw": body}
    return json.loads(body)

rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                   "clientInfo": {"name": "mcp-probe", "version": "1.0"}})
rpc("notifications/initialized", notify=True)
results = []
for c in json.load(open(CALLS)):
    try:
        if c.get("resource"):
            r = rpc("resources/read", {"uri": c["resource"]})
        else:
            r = rpc("tools/call", {"name": c["tool"], "arguments": c.get("args", {})})
    except urllib.error.HTTPError as e:
        r = {"http_error": e.code, "body": e.read().decode(errors="replace")[:2000]}
    except Exception as e:
        r = {"error": str(e)}
    results.append({"call": c, "result": r})
json.dump(results, open(OUT, "w"), indent=2)
print(f"{len(results)} calls done")
