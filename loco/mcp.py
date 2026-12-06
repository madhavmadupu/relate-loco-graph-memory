"""MCP server over stdio: newline-delimited JSON-RPC 2.0, standard library only.

Run with `loco mcp --store data/demo.rl`. stdout carries protocol messages only.
"""
import json
import sys

from . import __version__, queries as q, store
from .store import LocoError

SUPPORTED = ("2025-06-18", "2025-03-26", "2024-11-05")
_s = lambda d: {"type": "string", "description": d}
_obj = lambda props, req=(): {"type": "object", "properties": props, "required": list(req)}
_text = _obj({"query": _s("Topic, person, document, decision or id, for example navigation or dec-vio")}, ["query"])
READ_TOOLS = {
    "loco_stats": ("Counts of nodes, relationships, open actions and memory warnings.", _obj({})),
    "loco_recall": ("Context pack for a topic, person, document, decision, claim or action: connected people, documents, "
                    "decisions, actions and claims with status, freshness, reason and relationship path.", _text),
    "loco_impact": ("Downstream decisions and actions that depend on an entity, with owners.", _text),
    "loco_health": ("Memory warnings with evidence paths: contradicted claims, open actions on superseded decisions, "
                    "stale actions, orphans.", _obj({})),
    "loco_compare": ("The same query as flat keyword search and as a graph context pack.", _text),
}
WRITE_TOOLS = {
    "loco_add": ("Add a person, note, decision, action, topic or claim, optionally linked.", _obj({
        "kind": _s("person, note, decision, action, topic or claim"), "name": _s("Title, or the claim text"),
        "summary": _s("Longer text"), "status": _s("Valid for the kind, for example open or active"),
        "confidence": {"type": "number"}, "source": _s("Source document id"), "due": _s("YYYY-MM-DD"),
        "by": _s("Person id: author, decider or owner depending on kind"),
        "about": {"type": "array", "items": {"type": "string"}, "description": "Topic ids"},
        "links": {"type": "array", "items": {"type": "string"}, "description": "REL:id strings, for example BASED_ON:claim-x"},
    }, ["kind", "name"])),
    "loco_link": ("Link two existing entities with a typed relationship.", _obj({
        "src": _s("Source id"), "rel": _s("One of: " + ", ".join(store.RULES)), "dst": _s("Target id"), "note": _s("Why")},
        ["src", "rel", "dst"])),
}


def tools(read_only):
    t = {**READ_TOOLS, **({} if read_only else WRITE_TOOLS)}
    return [{"name": n, "description": d, "inputSchema": s} for n, (d, s) in t.items()]


def run_tool(name, a, path, as_of):
    def read(fn):
        with store.open_store(path, read_only=True) as c:
            return fn(c)
    if name == "loco_stats":
        return read(lambda c: q.stats(c, as_of))
    if name == "loco_health":
        return read(lambda c: q.health(c, as_of))
    if name in ("loco_recall", "loco_impact", "loco_compare"):
        text = a.get("query")
        if not isinstance(text, str):
            raise LocoError("'query' must be a string.")
        fn = {"loco_recall": lambda c: q.recall(c, text, int(a.get("depth", 2)), int(a.get("limit", 6)), as_of),
              "loco_impact": lambda c: q.impact(c, text, int(a.get("depth", 4)), as_of),
              "loco_compare": lambda c: q.compare(c, text, as_of=as_of)}[name]
        return read(fn)
    with store.open_store(path) as c:
        if name == "loco_add":
            fields = {k: a[k] for k in ("id", "summary", "status", "confidence", "source", "due") if a.get(k) is not None}
            return {"id": store.add_memory(c, a.get("kind"), a.get("name"), by=a.get("by"),
                                           about=a.get("about") or [], links=a.get("links") or [], **fields)}
        with store.transaction(c):
            store.add_link(c, a.get("src"), a.get("rel"), a.get("dst"), note=a.get("note"))
        return {"linked": [a["src"], a["rel"].upper(), a["dst"]]}


def handle(msg, path, as_of=None, read_only=False):
    """One JSON-RPC message in, response dict out (None for notifications)."""
    if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0":
        return _err(None, -32600, "Invalid request")
    mid, method, params = msg.get("id"), msg.get("method"), msg.get("params") or {}
    if "id" not in msg:
        return None
    ok = lambda r: {"jsonrpc": "2.0", "id": mid, "result": r}
    if method == "initialize":
        want = params.get("protocolVersion")
        return ok({"protocolVersion": want if want in SUPPORTED else SUPPORTED[0], "capabilities": {"tools": {}},
                   "serverInfo": {"name": "loco-graph-memory", "version": __version__},
                   "instructions": "Local decision and action memory. Use loco_recall for context, loco_impact before changing "
                                   "a decision, loco_health to find stale or contradicted memory."})
    if method == "ping":
        return ok({})
    if method == "tools/list":
        return ok({"tools": tools(read_only)})
    if method == "tools/call":
        name = params.get("name")
        if name not in {t["name"] for t in tools(read_only)}:
            return _err(mid, -32602, f"Unknown tool: {name}")
        try:
            out = run_tool(name, params.get("arguments") or {}, path, as_of)
            return ok({"content": [{"type": "text", "text": json.dumps(out, default=str)}], "isError": False})
        except (LocoError, ValueError, TypeError, AttributeError) as e:
            return ok({"content": [{"type": "text", "text": f"Error: {e}"}], "isError": True})
    return _err(mid, -32601, f"Method not found: {method}")


def _err(mid, code, message):
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": message}}


def serve_stdio(path, as_of=None, read_only=False, stdin=sys.stdin, stdout=sys.stdout):
    for line in stdin:
        if not line.strip():
            continue
        try:
            resp = handle(json.loads(line), path, as_of, read_only)
        except json.JSONDecodeError:
            resp = _err(None, -32700, "Parse error")
        if resp is not None:
            stdout.write(json.dumps(resp) + "\n")
            stdout.flush()
