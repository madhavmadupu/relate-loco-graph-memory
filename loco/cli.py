"""Command line interface: loco seed | stats | recall | impact | health | add | link | serve | bench."""
import argparse
import json
import sys
from pathlib import Path

from . import queries as q
from . import store
from .store import LocoError


def _out(args, data, text):
    print(json.dumps(data, indent=2, default=str) if args.json else text)


def _chip(i):
    bits = [i.get("status"), (i.get("freshness") or {}).get("label"), *i.get("flags", [])]
    return " ".join(f"[{b}]" for b in bits if b)


def render_recall(r):
    f = r["focus"]
    lines = [f'{f["kind"].upper()}  {f["name"]}  ({f["id"]})  {_chip(f)}', r["matched"], r["explanation"], ""]
    for g in ("people", "documents", "decisions", "actions", "claims", "topics"):
        if r[g]:
            lines.append(f'{g.upper()} ({len(r[g])} of {r["counts"][g]})')
            for i in r[g]:
                lines += [f'  - {i["name"]}  ({i["id"]})  {_chip(i)}', f'      why: {i["why"]}', f'      path: {i["path_text"]}']
            lines.append("")
    if r["warnings"]:
        lines.append("WARNINGS IN THIS CONTEXT")
        lines += [f'  ! [{w["severity"]}] {w["title"]}' for w in r["warnings"]]
    return "\n".join(lines).rstrip()


def render_impact(r):
    lines = [f'{r["focus"]["kind"].upper()}  {r["focus"]["name"]}  {_chip(r["focus"])}', r["summary"], ""]
    for i in r["downstream"]:
        o = i["owner"]
        lines += [f'  {"  " * (i["distance"] - 1)}+ {i["kind"]}: {i["name"]}  {_chip(i)}  owner: {o["name"] if o else "none"}',
                  f'  {"  " * (i["distance"] - 1)}    path: {i["path_text"]}']
    if r["owners"]:
        lines += ["", "OWNERS"] + [f'  - {o["name"]}: {len(o["items"])} item(s), {o["open"]} open' for o in r["owners"]]
    return "\n".join(lines)


def render_compare(r):
    lines = [r["verdict"], "", f'FLAT KEYWORD SEARCH ({r["flat"]["count"]})  {r["flat"]["note"]}']
    lines += [f'  - {i["kind"]}: {i["name"]}' for i in r["flat"]["items"]]
    lines += ["", f'ONLY THE GRAPH FINDS ({len(r["graph"]["only"])})']
    for i in r["graph"]["only"]:
        lines += [f'  - {i["kind"]}: {i["name"]}  {_chip(i)}', f'      path: {i["path_text"]}']
    return "\n".join(lines)


def render_health(ws):
    if not ws:
        return "Memory is healthy: no warnings."
    lines = [f"{len(ws)} warning(s)", ""]
    for w in ws:
        lines += [f'[{w["severity"].upper()}] {w["title"]}', f'  {w["detail"]}'] + [f'    evidence: {e}' for e in w["evidence"]] + [""]
    return "\n".join(lines).rstrip()


def render_stats(s):
    return "\n".join([f'nodes: {s["nodes"]}   relationships: {s["relationships"]}   open actions: {s["open_actions"]}   '
                      f'warnings: {s["warnings"]}   as of: {s["as_of"]}',
                      "labels: " + ", ".join(f"{k} {v}" for k, v in s["labels"].items()),
                      "relationships: " + ", ".join(f"{k} {v}" for k, v in s["relationship_types"].items())])


def build_parser():
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--store", default=store.DEFAULT_STORE, help="path to the .rl store (default: ./loco.rl or $LOCO_STORE)")
    common.add_argument("--json", action="store_true", help="machine-readable JSON output")
    common.add_argument("--as-of", help="reference date YYYY-MM-DD for freshness (default: today or $LOCO_AS_OF)")
    p = argparse.ArgumentParser(prog="loco", description="Local memory that remembers why things connect.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("seed", parents=[common], help="load the sample dataset (idempotent)")
    sub.add_parser("stats", parents=[common], help="counts and warnings")
    s = sub.add_parser("recall", parents=[common], help="context pack for a topic, person, document or decision")
    s.add_argument("query")
    s.add_argument("--depth", type=int, default=2)
    s.add_argument("--limit", type=int, default=6, help="items per group")
    s = sub.add_parser("impact", parents=[common], help="downstream items and owners")
    s.add_argument("query")
    s.add_argument("--depth", type=int, default=4)
    sub.add_parser("health", parents=[common], help="contradictions, superseded-but-open, stale, orphans")
    s = sub.add_parser("add", parents=[common], help="add a person, note, decision, action, topic or claim")
    s.add_argument("kind", choices=["person", "note", "decision", "action", "topic", "claim"])
    s.add_argument("name", help="title, or the claim text")
    s.add_argument("--id")
    s.add_argument("--summary", "--text", dest="summary")
    s.add_argument("--status")
    s.add_argument("--confidence", type=float)
    s.add_argument("--source")
    s.add_argument("--due")
    s.add_argument("--by", help="person id: author, decider or owner depending on kind")
    s.add_argument("--about", action="append", default=[], help="topic id (repeatable)")
    s.add_argument("--link", action="append", default=[], metavar="REL:ID", help="outgoing relationship, e.g. BASED_ON:claim-x")
    s = sub.add_parser("add-note", parents=[common], help="shortcut for: add note")
    s.add_argument("name")
    s.add_argument("--summary", "--text", dest="summary")
    s.add_argument("--by")
    s.add_argument("--about", action="append", default=[])
    s.add_argument("--link", action="append", default=[], metavar="REL:ID")
    s = sub.add_parser("link", parents=[common], help="add a relationship between two existing ids")
    s.add_argument("src")
    s.add_argument("rel")
    s.add_argument("dst")
    s.add_argument("--note")
    s = sub.add_parser("serve", parents=[common], help="local web UI and JSON API")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=8765)
    s = sub.add_parser("compare", parents=[common], help="same query as flat keyword search and as a graph context pack")
    s.add_argument("query")
    s = sub.add_parser("mcp", parents=[common], help="MCP server on stdio for agents")
    s.add_argument("--read-only", action="store_true", help="expose only the read tools")
    s = sub.add_parser("bench", parents=[common], help="measure counts and query latency on a temp store")
    s.add_argument("--repeat", type=int, default=30)
    s.add_argument("--extra", type=int, default=0, help="add N synthetic nodes to test larger graphs")
    return p


def run(args):
    c = args.cmd
    if c == "seed":
        with store.open_store(args.store, create=True) as conn:
            n, e = store.seed(conn)
            s = q.stats(conn, args.as_of)
        _out(args, {"store": args.store, "seeded": {"nodes": n, "relationships": e}, "stats": s},
             f'Seeded {args.store}: {s["nodes"]} nodes, {s["relationships"]} relationships (relate-db {store.relate_version()}).')
    elif c == "serve":
        from .server import serve
        if not Path(args.store).exists():
            raise LocoError(f"No store at {args.store}. Create the sample store with: loco seed --store {args.store}")
        serve(args.store, args.host, args.port, args.as_of)
    elif c == "mcp":
        if not Path(args.store).exists():
            raise LocoError(f"No store at {args.store}. Create the sample store with: loco seed --store {args.store}")
        from .mcp import serve_stdio
        serve_stdio(args.store, args.as_of, args.read_only)
    elif c == "bench":
        from .bench import run_bench
        r = run_bench(args.repeat, args.extra, args.as_of)
        _out(args, {k: v for k, v in r.items() if k != "text"}, r["text"])
    elif c in ("add", "add-note"):
        kind = "note" if c == "add-note" else args.kind
        extra = {} if c == "add-note" else {k: getattr(args, k) for k in ("id", "status", "confidence", "source", "due")}
        with store.open_store(args.store, create=True) as conn:
            node = store.add_memory(conn, kind, args.name, by=args.by, about=args.about, links=args.link,
                                    summary=args.summary, **extra)
        _out(args, {"id": node}, f"Added {kind} {node}")
    elif c == "link":
        with store.open_store(args.store) as conn:
            with store.transaction(conn):
                store.add_link(conn, args.src, args.rel, args.dst, note=args.note)
        _out(args, {"linked": [args.src, args.rel.upper(), args.dst]}, f"Linked {args.src} -[{args.rel.upper()}]-> {args.dst}")
    else:
        with store.open_store(args.store, read_only=True) as conn:
            if c == "stats":
                r = q.stats(conn, args.as_of)
                _out(args, r, render_stats(r))
            elif c == "recall":
                r = q.recall(conn, args.query, args.depth, args.limit, args.as_of)
                _out(args, r, render_recall(r))
            elif c == "impact":
                r = q.impact(conn, args.query, args.depth, args.as_of)
                _out(args, r, render_impact(r))
            elif c == "compare":
                r = q.compare(conn, args.query, as_of=args.as_of)
                _out(args, r, render_compare(r))
            elif c == "health":
                r = q.health(conn, args.as_of)
                _out(args, r, render_health(r))


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        run(args)
    except LocoError as e:
        if args.json:
            print(json.dumps({"error": str(e)}))
        print(f"error: {e}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
