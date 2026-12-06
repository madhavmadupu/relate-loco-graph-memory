import json
import threading
import urllib.error
import urllib.request

import pytest

from loco import queries as q
from loco import store
from loco.cli import main
from loco.seed_data import EDGES, NODES, SAMPLES
from loco.server import make_handler

AS_OF = "2026-12-06"


@pytest.fixture
def path(tmp_path):
    p = str(tmp_path / "t.rl")
    with store.open_store(p, create=True) as c:
        store.seed(c)
    return p


def counts(path):
    with store.open_store(path) as c:
        s = q.stats(c, AS_OF)
    return s["nodes"], s["relationships"]


def test_dataset_size_and_relationship_variety(path):
    assert len(NODES) >= 25 and len(EDGES) >= 40
    with store.open_store(path) as c:
        s = q.stats(c, AS_OF)
    assert (s["nodes"], s["relationships"]) == (len(NODES), len(EDGES))
    assert set(s["labels"]) == set(store.KINDS)
    assert set(s["relationship_types"]) == set(store.RULES)


def test_seed_is_idempotent(path):
    before = counts(path)
    with store.open_store(path, create=True) as c:
        store.seed(c)
    assert counts(path) == before


def test_persistence_across_reopen(path):
    with store.open_store(path) as c:
        node = store.add_memory(c, "note", "Persisted note", by="p-maya", about=["t-safety"])
    with store.open_store(path) as c:
        assert q.recall(c, node, as_of=AS_OF)["focus"]["name"] == "Persisted note"
    assert counts(path)[0] == len(NODES) + 1


def test_recall_topic_has_paths_and_reasons(path):
    with store.open_store(path) as c:
        r = q.recall(c, "navigation", as_of=AS_OF)
    assert r["focus"]["id"] == "t-navigation"
    ids = {i["id"] for g in ("people", "documents", "decisions", "actions", "claims") for i in r[g]}
    assert {"dec-vio", "dec-lidar", "act-vio-proto", "claim-lidar-ghost", "doc-nav-survey"} <= ids
    vio = next(i for i in r["decisions"] if i["id"] == "dec-vio")
    assert vio["distance"] == 1 and "is about" in vio["why"] and vio["path"][0]["rel"] == "ABOUT"
    assert all(i["why"] and i["path_text"] for g in ("documents", "decisions", "actions", "claims") for i in r[g])
    assert any(w["type"] == "contradicted_claim" for w in r["warnings"])
    assert {e["rel"] for e in r["graph"]["edges"]} >= {"SUPERSEDES", "CONTRADICTS"}


def test_recall_two_hop_path_and_flags(path):
    with store.open_store(path) as c:
        r = q.recall(c, "dec-lidar", as_of=AS_OF)
    bracket = next(i for i in r["actions"] if i["id"] == "act-lidar-bracket")
    assert bracket["distance"] == 1
    assert {"superseded_open_action", "stale_action"} <= set(bracket["flags"])
    assert r["focus"]["status"] == "superseded"
    assert any(i["id"] == "dec-vio" and "supersedes" in i["why"] for i in r["decisions"])


def test_recall_person_and_freshness(path):
    with store.open_store(path) as c:
        r = q.recall(c, "Devraj", as_of=AS_OF)
    assert r["focus"]["id"] == "p-devraj"
    assert any(i["id"] == "dec-lifepo4" for i in r["decisions"])
    fresh = next(i for i in r["actions"] if i["id"] == "act-speed-limiter")["freshness"]
    assert fresh == {"date": "2026-11-28", "age_days": 8, "label": "fresh"}


def test_recall_unknown_and_empty(path):
    with store.open_store(path) as c:
        with pytest.raises(store.NotFound):
            q.recall(c, "zzz-nothing")
        with pytest.raises(store.LocoError):
            q.recall(c, "   ")


def test_impact_traversal_and_owners(path):
    with store.open_store(path) as c:
        r = q.impact(c, "dec-vio", as_of=AS_OF)
    got = {i["id"]: i for i in r["downstream"]}
    assert set(got) == {"dec-trial", "act-vio-proto", "act-trial-plan"}
    assert got["act-trial-plan"]["distance"] == 2 and got["act-trial-plan"]["owner"]["id"] == "p-maya"
    assert {o["id"] for o in r["owners"]} == {"p-maya", "p-lena"}


def test_impact_from_claim_follows_mixed_directions(path):
    with store.open_store(path) as c:
        r = q.impact(c, "claim-gpu-budget", as_of=AS_OF)
    got = {i["id"]: i for i in r["downstream"]}
    assert {"dec-edge-gpu", "act-thermal", "act-occlusion-data", "act-trial-plan"} <= set(got)
    assert got["act-trial-plan"]["distance"] == 3 and "stale_action" in got["act-thermal"]["flags"]


def test_impact_on_person_explains_nothing_downstream(path):
    with store.open_store(path) as c:
        r = q.impact(c, "p-maya", as_of=AS_OF)
    assert r["downstream"] == [] and "No downstream" in r["summary"]


def test_health_detects_every_kind(path):
    with store.open_store(path) as c:
        ws = {w["id"]: w for w in q.health(c, AS_OF)}
    assert ws["contradicted:claim-gpu-budget"]["severity"] == "high"
    assert ws["contradicted:claim-lidar-ok"]["severity"] == "medium"
    assert "superseded:act-lidar-bracket:dec-lidar" in ws
    assert {k for k in ws if k.startswith("stale:")} == {"stale:act-lidar-bracket", "stale:act-heater", "stale:act-thermal"}
    assert {k for k in ws if k.startswith("orphan:")} == {"orphan:doc-whiteboard", "orphan:dec-metric-logs"}
    assert all(w["evidence"] for w in ws.values())
    assert any("-[BASED_ON]->" in e and "<-[CONTRADICTS]-" in e for e in ws["contradicted:claim-gpu-budget"]["evidence"])


def test_health_staleness_depends_on_reference_date(path):
    with store.open_store(path) as c:
        early = {w["id"] for w in q.health(c, "2026-11-15")}
    assert "stale:act-heater" not in early and "stale:act-lidar-bracket" in early


def test_add_flow_links_and_supersede_updates_status(path):
    with store.open_store(path) as c:
        claim = store.add_memory(c, "claim", "Heater draws 30 W", confidence=0.7, source="doc-sync-dec", links=["ABOUT:t-power"])
        dec = store.add_memory(c, "decision", "Use a 20 W heater", by="p-devraj", about=["t-power"],
                               links=[f"BASED_ON:{claim}", "SUPERSEDES:dec-lifepo4"])
        act = store.add_memory(c, "action", "Order heater parts", by="p-tomas", status="open", links=[f"DEPENDS_ON:{dec}"])
        store.add_link(c, act, "BLOCKS", "act-trial-plan", note="needs parts")
    with store.open_store(path) as c:
        assert q.recall(c, "dec-lifepo4", as_of=AS_OF)["focus"]["status"] == "superseded"
        ids = {i["id"] for i in q.impact(c, dec, as_of=AS_OF)["downstream"]}
        assert act in ids and "act-trial-plan" in ids
        assert "superseded:act-heater:dec-lifepo4" in {w["id"] for w in q.health(c, AS_OF)}


def test_add_validation_and_atomicity(path):
    n = counts(path)
    with store.open_store(path) as c:
        for kwargs in (dict(kind="vehicle", name="x"), dict(kind="note", name="  "), dict(kind="action", name="x", status="nope"),
                       dict(kind="claim", name="x", confidence=2), dict(kind="note", name="x", created="12/01"),
                       dict(kind="note", name="x", by="p-ghost"), dict(kind="note", name="x", by="p-maya", links=["BAD:t-safety"]),
                       dict(kind="note", name="x", links=["MENTIONS"]), dict(kind="person", name="x", by="p-maya")):
            with pytest.raises(store.LocoError):
                store.add_memory(c, **kwargs)
        for args in (("p-maya", "BLOCKS", "dec-vio"), ("p-maya", "AUTHORED", "p-maya"), ("nope", "ABOUT", "t-safety")):
            with pytest.raises(store.LocoError):
                store.add_link(c, *args)
    assert counts(path) == n  # failed adds roll back, no half-written nodes


def test_auto_ids_do_not_collide(path):
    with store.open_store(path) as c:
        a = store.add_memory(c, "note", "Same title")
        b = store.add_memory(c, "note", "Same title")
    assert a != b


def test_missing_store_and_unreadable_store(tmp_path):
    with pytest.raises(store.LocoError, match="loco seed"):
        with store.open_store(str(tmp_path / "missing.rl")):
            pass
    bad = tmp_path / "bad.rl"
    bad.write_text("not a database")
    with pytest.raises(store.LocoError):
        with store.open_store(str(bad)):
            pass


def test_samples_all_resolve(path):
    with store.open_store(path) as c:
        for _, mode, query in SAMPLES:
            if mode == "recall":
                assert q.recall(c, query, as_of=AS_OF)["focus"]
            elif mode == "impact":
                assert q.impact(c, query, as_of=AS_OF)["downstream"]


def test_cli_json_flow(path, capsys):
    assert main(["stats", "--store", path, "--json", "--as-of", AS_OF]) == 0
    assert json.loads(capsys.readouterr().out)["nodes"] == len(NODES)
    assert main(["recall", "navigation", "--store", path, "--json", "--as-of", AS_OF]) == 0
    assert json.loads(capsys.readouterr().out)["focus"]["id"] == "t-navigation"
    assert main(["impact", "dec-vio", "--store", path, "--as-of", AS_OF]) == 0
    assert "owner: Lena Fischer" in capsys.readouterr().out
    assert main(["health", "--store", path, "--as-of", AS_OF]) == 0
    assert "evidence:" in capsys.readouterr().out
    assert main(["add-note", "CLI note", "--by", "p-maya", "--about", "t-safety", "--store", path]) == 0
    assert main(["add", "decision", "CLI decision", "--by", "p-maya", "--link", "BASED_ON:doc-safety", "--store", path]) == 0
    assert main(["link", "p-lena", "authored", "doc-roadmap", "--store", path]) == 0
    capsys.readouterr()
    assert counts(path)[0] == len(NODES) + 2


def test_cli_errors_exit_nonzero(path, tmp_path, capsys):
    assert main(["stats", "--store", str(tmp_path / "none.rl")]) == 1
    assert "loco seed" in capsys.readouterr().err
    assert main(["recall", "zzz-nothing", "--store", path]) == 1
    assert main(["link", "p-maya", "BLOCKS", "dec-vio", "--store", path]) == 1
    assert main(["stats", "--store", path, "--as-of", "yesterday"]) == 1


def test_cli_seed_creates_store(tmp_path, capsys):
    p = str(tmp_path / "sub" / "new.rl")
    assert main(["seed", "--store", p]) == 0 and main(["seed", "--store", p]) == 0
    assert "49 nodes" in capsys.readouterr().out


@pytest.fixture
def server(path):
    from http.server import ThreadingHTTPServer
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(path, AS_OF))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_port}"
    httpd.shutdown()
    httpd.server_close()


def call(url, body=None, ctype="application/json"):
    req = urllib.request.Request(url, data=None if body is None else json.dumps(body).encode(),
                                 headers={"Content-Type": ctype} if body is not None else {})
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, r.headers["Content-Type"], r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers["Content-Type"], e.read()


def test_api_endpoints(server):
    code, _, body = call(server + "/api/recall?q=navigation")
    r = json.loads(body)
    assert code == 200 and r["focus"]["id"] == "t-navigation" and r["graph"]["edges"]
    assert json.loads(call(server + "/api/impact?q=dec-vio")[2])["downstream"]
    assert len(json.loads(call(server + "/api/health")[2])) == 8
    assert json.loads(call(server + "/api/stats")[2])["nodes"] == len(NODES)
    assert json.loads(call(server + "/api/search?q=lidar")[2])
    assert call(server + "/api/recall?q=zzzz")[0] == 404
    assert call(server + "/api/recall")[0] == 400
    assert call(server + "/nope")[0] == 404 and call(server + "/../pyproject.toml")[0] == 404


def test_api_serves_local_ui(server):
    code, ctype, html = call(server + "/")
    assert code == 200 and "text/html" in ctype and b"LOCO Graph Memory" in html
    assert b"http://" not in html and b"https://" not in html  # no CDN or external assets
    assert call(server + "/app.js")[0] == 200 and call(server + "/style.css")[0] == 200


def test_api_add_and_link(server):
    code, _, body = call(server + "/api/add", {"kind": "note", "name": "HTTP note", "by": "p-aiko", "about": ["t-navigation"]})
    nid = json.loads(body)["id"]
    assert code == 200
    assert json.loads(call(server + "/api/recall?q=" + nid)[2])["focus"]["name"] == "HTTP note"
    assert call(server + "/api/link", {"src": nid, "rel": "MENTIONS", "dst": "dec-vio"})[0] == 200
    assert call(server + "/api/add", {"kind": "note", "name": "x", "by": "p-ghost"})[0] == 404
    assert call(server + "/api/add", {"kind": "bogus", "name": "x"})[0] == 400
    assert call(server + "/api/add", {"kind": "note", "name": "x"}, ctype="text/plain")[0] == 415


# ---------- compare, presets, read-only, demo store, MCP ----------

import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

from loco import mcp
from loco.seed_data import PRESETS

DEMO = Path(__file__).resolve().parent.parent / "data" / "demo.rl"


def test_compare_flat_versus_graph(path):
    with store.open_store(path, read_only=True) as c:
        r = q.compare(c, "edge gpu", as_of=AS_OF)
    assert {i["id"] for i in r["flat"]["items"]} == {"dec-edge-gpu", "t-compute"}
    only = {i["id"]: i for i in r["graph"]["only"]}
    assert not set(only) & {i["id"] for i in r["flat"]["items"]}
    thr = only["claim-gpu-throttle"]  # contradicts the claim the decision rests on: two hops, no keyword overlap
    assert thr["distance"] == 2 and "CONTRADICTS" in thr["path_text"] and "BASED_ON" in thr["path_text"]
    assert all(i["kind"] not in ("Person", "Topic") for i in only.values())
    assert r["graph"]["warnings"] and "never mention it" in r["verdict"]
    with store.open_store(path, read_only=True) as c:
        with pytest.raises(store.LocoError):
            q.compare(c, "  ")


def test_presets_run_and_trace_paths(path):
    with store.open_store(path, read_only=True) as c:
        for label, mode, query, trace, blurb in PRESETS:
            assert label and blurb
            if mode == "health":
                assert q.health(c, AS_OF)
                continue
            r = {"recall": q.recall, "impact": q.impact}.get(mode, q.compare)(c, query, as_of=AS_OF)
            found = ([i for g in ("people", "documents", "decisions", "actions", "claims") for i in r[g]] if mode == "recall"
                     else r["downstream"] if mode == "impact" else r["graph"]["only"])
            assert any(i["id"] == trace and i["path"] for i in found), (label, trace)


def test_recall_prefers_paths_that_avoid_hubs(path):
    with store.open_store(path, read_only=True) as c:
        r = q.recall(c, "dec-edge-gpu", as_of=AS_OF)
    throttle = next(i for i in r["claims"] if i["id"] == "claim-gpu-throttle")
    assert [s["rel"] for s in throttle["path"]] == ["BASED_ON", "CONTRADICTS"]


def test_read_only_open_never_changes_file(path):
    before = hashlib.sha256(Path(path).read_bytes()).hexdigest()
    with store.open_store(path, read_only=True) as a, store.open_store(path, read_only=True) as b:  # readers do not lock each other
        assert q.stats(a, AS_OF)["nodes"] == q.stats(b, AS_OF)["nodes"] == len(NODES)
        q.recall(a, "navigation", as_of=AS_OF), q.impact(b, "dec-vio", as_of=AS_OF), q.health(a, AS_OF)
        with pytest.raises(Exception):
            a.execute("CREATE (:Person {id:'x'})")
    assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == before


def test_committed_demo_store_matches_seed_and_opens_from_a_copy(tmp_path):
    assert DEMO.exists(), "run: loco seed --store data/demo.rl --as-of 2026-12-06"
    copy = tmp_path / "copy.rl"
    shutil.copy(DEMO, copy)
    with store.open_store(str(copy), read_only=True) as c:
        s = q.stats(c, AS_OF)
        assert (s["nodes"], s["relationships"], s["warnings"]) == (len(NODES), len(EDGES), 8)
        assert q.recall(c, "navigation", as_of=AS_OF)["focus"]["id"] == "t-navigation"


def test_cli_compare_and_demo_store_untouched(capsys):
    before = hashlib.sha256(DEMO.read_bytes()).hexdigest()
    assert main(["compare", "edge gpu", "--store", str(DEMO), "--as-of", AS_OF]) == 0
    out = capsys.readouterr().out
    assert "ONLY THE GRAPH FINDS" in out and "CONTRADICTS" in out
    assert main(["recall", "navigation", "--store", str(DEMO), "--as-of", AS_OF, "--json"]) == 0
    assert hashlib.sha256(DEMO.read_bytes()).hexdigest() == before


def test_api_compare_presets_and_judge_ui(server):
    c = json.loads(call(server + "/api/compare?q=edge%20gpu")[2])
    assert c["graph"]["only"] and c["flat"]["count"] == 2
    assert call(server + "/api/compare")[0] == 400
    assert len(json.loads(call(server + "/api/presets")[2])) == len(PRESETS)
    assert b"Judge mode" in call(server + "/")[2] and b"Flat vs graph" in call(server + "/")[2]


def rpc(method, params=None, id=1, **kw):
    return {"jsonrpc": "2.0", "id": id, "method": method, **({"params": params} if params is not None else {})}


def test_mcp_protocol(path):
    r = mcp.handle(rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}}), path, AS_OF)["result"]
    assert r["protocolVersion"] == "2025-06-18" and "tools" in r["capabilities"] and r["serverInfo"]["name"] == "loco-graph-memory"
    assert mcp.handle(rpc("initialize", {"protocolVersion": "1999-01-01"}), path)["result"]["protocolVersion"] == mcp.SUPPORTED[0]
    assert mcp.handle({"jsonrpc": "2.0", "method": "notifications/initialized"}, path) is None
    assert mcp.handle(rpc("ping"), path)["result"] == {}
    names = {t["name"] for t in mcp.handle(rpc("tools/list"), path)["result"]["tools"]}
    assert names == {"loco_stats", "loco_recall", "loco_impact", "loco_health", "loco_compare", "loco_add", "loco_link"}
    ro = {t["name"] for t in mcp.handle(rpc("tools/list"), path, read_only=True)["result"]["tools"]}
    assert ro == names - {"loco_add", "loco_link"}
    assert all(t["inputSchema"]["type"] == "object" for t in mcp.handle(rpc("tools/list"), path)["result"]["tools"])


def call_tool(path, name, args, **kw):
    res = mcp.handle(rpc("tools/call", {"name": name, "arguments": args}), path, AS_OF, **kw)["result"]
    return res["isError"], json.loads(res["content"][0]["text"]) if not res["isError"] else res["content"][0]["text"]


def test_mcp_tools_read_write_and_errors(path):
    err, stats = call_tool(path, "loco_stats", {})
    assert not err and stats["nodes"] == len(NODES)
    assert call_tool(path, "loco_recall", {"query": "navigation"})[1]["focus"]["id"] == "t-navigation"
    assert {d["id"] for d in call_tool(path, "loco_impact", {"query": "dec-vio"})[1]["downstream"]} >= {"act-trial-plan"}
    assert len(call_tool(path, "loco_health", {})[1]) == 8
    assert call_tool(path, "loco_compare", {"query": "edge gpu"})[1]["graph"]["only"]
    err, added = call_tool(path, "loco_add", {"kind": "decision", "name": "MCP decision", "by": "p-maya", "links": ["BASED_ON:doc-safety"]})
    assert not err and call_tool(path, "loco_recall", {"query": added["id"]})[1]["focus"]["name"] == "MCP decision"
    assert not call_tool(path, "loco_link", {"src": added["id"], "rel": "ABOUT", "dst": "t-safety"})[0]
    for name, args in (("loco_recall", {"query": "zzz-nothing"}), ("loco_recall", {}), ("loco_add", {"kind": "bogus", "name": "x"}),
                       ("loco_link", {"src": "p-maya", "rel": "BLOCKS", "dst": "dec-vio"}), ("loco_recall", {"query": "x", "depth": "deep"})):
        err, text = call_tool(path, name, args)
        assert err and text.startswith("Error:")
    assert counts(path)[0] == len(NODES) + 1
    assert mcp.handle(rpc("tools/call", {"name": "loco_add", "arguments": {}}), path, read_only=True)["error"]["code"] == -32602


def test_mcp_json_rpc_errors(path):
    assert mcp.handle(rpc("nope"), path)["error"]["code"] == -32601
    assert mcp.handle(rpc("tools/call", {"name": "nope"}), path)["error"]["code"] == -32602
    assert mcp.handle({"id": 1, "method": "ping"}, path)["error"]["code"] == -32600
    assert mcp.handle([1], path)["error"]["code"] == -32600


def test_mcp_stdio_end_to_end(tmp_path):
    shutil.copy(DEMO, tmp_path / "m.rl")
    lines = [rpc("initialize", {"protocolVersion": "2025-06-18"}), {"jsonrpc": "2.0", "method": "notifications/initialized"},
             rpc("tools/list", id=2), rpc("tools/call", {"name": "loco_recall", "arguments": {"query": "navigation"}}, id=3)]
    p = subprocess.run([sys.executable, "-m", "loco", "mcp", "--store", str(tmp_path / "m.rl"), "--as-of", AS_OF, "--read-only"],
                       input="\n".join(json.dumps(m) for m in lines) + "\nnot json\n", capture_output=True, text=True, timeout=60)
    out = [json.loads(l) for l in p.stdout.splitlines()]
    assert [o["id"] for o in out] == [1, 2, 3, None] and out[3]["error"]["code"] == -32700  # stdout is protocol only
    assert json.loads(out[2]["result"]["content"][0]["text"])["focus"]["id"] == "t-navigation"
    assert len(out[1]["result"]["tools"]) == 5
    bad = subprocess.run([sys.executable, "-m", "loco", "mcp", "--store", str(tmp_path / "none.rl")], capture_output=True, text=True, input="")
    assert bad.returncode == 1 and "loco seed" in bad.stderr
