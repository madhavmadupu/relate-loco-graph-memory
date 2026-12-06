"""Read side: search, recall (context pack), impact analysis, memory health, stats.

Every function takes an open Relate connection and runs Cypher against it.
"""
from datetime import date

from .store import KINDS, OPEN, LocoError, NotFound, as_of as _as_of, rows

STALE_DAYS = 14
PHRASE = {
    "AUTHORED": "authored", "MENTIONS": "mentions", "ABOUT": "is about", "DECIDED_BY": "was decided by",
    "BASED_ON": "is based on", "SUPERSEDES": "supersedes", "DEPENDS_ON": "depends on",
    "PERFORMED_BY": "is performed by", "PRODUCED": "produced", "STATES": "states", "SUPPORTS": "supports",
    "CONTRADICTS": "contradicts", "BLOCKS": "blocks", "ENABLES": "enables",
}
GROUPS = {"Person": "people", "Document": "documents", "Decision": "decisions",
          "Action": "actions", "Claim": "claims", "Topic": "topics"}
# Influence flows along these edges in their stored direction, and against these ones.
FLOW_FWD = {"ENABLES", "BLOCKS", "SUPPORTS", "PRODUCED", "STATES"}
FLOW_REV = {"DEPENDS_ON", "BASED_ON"}
HUBS = ("Person", "Topic")  # connect almost everything, so they are weak evidence in a path
ORPHAN_LINKS = "ABOUT|MENTIONS|STATES|SUPPORTS|PRODUCED|SUPERSEDES|BASED_ON|DEPENDS_ON|ENABLES"


# ---------- helpers ----------

def _flat(kind, p):
    return {"kind": kind, **p}


def all_nodes(conn):
    # shortcut: loads every node per call; fine to tens of thousands, then page or filter in Cypher
    return {r["p"]["id"]: _flat(r["k"], r["p"])
            for r in rows(conn, "MATCH (n) RETURN labels(n)[0] AS k, properties(n) AS p")}


def hop(conn, ids):
    """All relationships touching any of ids, in a stable order."""
    return rows(conn, "MATCH (a)-[r]->(b) WHERE a.id IN $ids OR b.id IN $ids "
                      "RETURN a.id AS src, type(r) AS rel, b.id AS dst, r.at AS at, r.note AS note, "
                      "labels(a)[0] AS sk, labels(b)[0] AS dk ORDER BY src, rel, dst", ids=list(ids))


def subgraph(conn, ids):
    return rows(conn, "MATCH (a)-[r]->(b) WHERE a.id IN $ids AND b.id IN $ids "
                      "RETURN a.id AS src, type(r) AS rel, b.id AS dst, r.note AS note "
                      "ORDER BY src, rel, dst", ids=list(ids))


def walk(conn, start, depth, step=lambda e, fwd: True):
    """Breadth-first traversal, one Cypher query per hop. Returns (distance, parent) maps."""
    dist, parent, frontier = {start: 0}, {}, [start]
    for d in range(1, depth + 1):
        fs, new = set(frontier), []
        moves = [(a, b, fwd, e, ka) for e in hop(conn, frontier)
                 for a, b, fwd, ka in ((e["src"], e["dst"], True, e["sk"]), (e["dst"], e["src"], False, e["dk"])) if a in fs]
        moves.sort(key=lambda m: m[4] in HUBS)  # stable: on equal length, prefer paths that avoid people and topics
        for a, b, fwd, e, _ in moves:
            if b not in dist and step(e, fwd):
                dist[b], parent[b] = d, (a, e)
                new.append(b)
        frontier = new
        if not frontier:
            break
    return dist, parent


def chain(parent, node):
    out = []
    while node in parent:
        a, e = parent[node]
        out.append((a, node, e))
        node = a
    return out[::-1]


def sentence(e, nodes):
    s = f'"{nodes[e["src"]]["name"]}" {PHRASE[e["rel"]]} "{nodes[e["dst"]]["name"]}"'
    return s + (f' ({e["note"]})' if e.get("note") else "")


def freshness(node, today):
    d = node.get("updated") or node.get("created")
    if not d or node["kind"] in ("Person", "Topic"):
        return None
    age = (today - _date(d)).days
    return {"date": d, "age_days": age, "label": "fresh" if age <= STALE_DAYS else "aging" if age <= 45 else "old"}


def _date(s):
    return date.fromisoformat(s)


def _item(node, dist, steps, nodes, today, flags):
    sents = [sentence(e, nodes) for _, _, e in steps]
    why = "Directly linked: " + sents[0] + "." if len(sents) == 1 else \
        f"{len(sents)} hops: " + "; then ".join(sents) + "."
    text = f'"{nodes[steps[0][0]]["name"]}"' if steps else ""
    for a, b, e in steps:
        text += f' -[{e["rel"]}]-> "{nodes[b]["name"]}"' if e["src"] == a else f' <-[{e["rel"]}]- "{nodes[b]["name"]}"'
    return {**node, "distance": dist, "freshness": freshness(node, today), "flags": flags, "why": why,
            "path_text": text,
            "path": [{"from": a, "to": b, "rel": e["rel"], "forward": e["src"] == a, "sentence": sentence(e, nodes)}
                     for a, b, e in steps]}


def _flags(warns):
    out = {}
    for w in warns:
        out.setdefault(w["subject"], []).append(w["type"])
    return out


# ---------- search ----------

def find(conn, text, limit=8):
    """Entities whose id, name or summary match every word of text, best first."""
    text = (text or "").strip().lower()
    if not text:
        raise LocoError("Enter something to search for.")
    words = text.split()[:6]
    params = {f"w{i}": w for i, w in enumerate(words)}
    cond = " AND ".join(f"(toLower(n.name) CONTAINS $w{i} OR toLower(coalesce(n.summary, '')) CONTAINS $w{i} "
                        f"OR n.id CONTAINS $w{i})" for i in range(len(words)))
    found = rows(conn, f"MATCH (n) WHERE n.id = $q OR ({cond}) RETURN labels(n)[0] AS k, properties(n) AS p",
                 q=text, **params)

    def score(r):
        p, name = r["p"], r["p"]["name"].lower()
        return (100 if p["id"] == text else 90 if name == text else 70 if text in name else
                50 if all(w in name for w in words) else 30)
    found.sort(key=lambda r: (-score(r), KINDS.index(r["k"]), r["p"]["name"]))
    return [{"id": r["p"]["id"], "kind": r["k"], "name": r["p"]["name"], "status": r["p"].get("status")}
            for r in found[:limit]]


def resolve(conn, text):
    hits = find(conn, text)
    if not hits:
        raise NotFound(f'Nothing in memory matches "{text}". Try a topic, a person, or run: loco stats')
    return hits


# ---------- recall ----------

def recall(conn, text, depth=2, limit=6, as_of=None):
    """Context pack: connected items around the best match, each with a path and a reason."""
    today = _as_of(as_of)
    depth = max(1, min(int(depth), 4))
    hits = resolve(conn, text)
    focus_id = hits[0]["id"]
    dist, parent = walk(conn, focus_id, depth)
    nodes = all_nodes(conn)
    warns = health(conn, as_of)
    flags = _flags(warns)
    focus = {**nodes[focus_id], "freshness": freshness(nodes[focus_id], today), "flags": flags.get(focus_id, [])}
    items = [_item(nodes[i], dist[i], chain(parent, i), nodes, today, flags.get(i, [])) for i in dist if i != focus_id]
    for it in items:  # nearer, active and fresh first
        it["score"] = round(1 / it["distance"] + (0.2 if it.get("status") in ("active", "open", "in_progress", "current", "asserted") else 0)
                            + (0.1 if it["freshness"] and it["freshness"]["label"] == "fresh" else 0), 3)
    items.sort(key=lambda i: (-i["score"], i["name"]))
    pack = {g: [] for g in GROUPS.values()}
    counts = {g: 0 for g in GROUPS.values()}
    for it in items:
        g = GROUPS[it["kind"]]
        counts[g] += 1
        if len(pack[g]) < limit:
            pack[g].append(it)
    shown = {focus_id} | {i["id"] for g in pack.values() for i in g}
    for g in pack.values():  # keep intermediate path nodes so every path can be drawn
        for i in g:
            shown.update(s["from"] for s in i["path"])
    relevant = [w for w in warns if shown & set(w["ids"])]
    graph_nodes = [{**nodes[i], "distance": dist[i], "flags": flags.get(i, [])} for i in sorted(shown)]
    return {
        "query": text, "as_of": today.isoformat(), "focus": focus,
        "matched": f'Best match for "{text}" among {len(hits)} candidate(s): {focus["kind"]} "{focus["name"]}".',
        "alternatives": hits[1:6], **pack, "counts": counts,
        "explanation": _explain(focus, counts, relevant),
        "warnings": relevant,
        "graph": {"nodes": graph_nodes, "edges": subgraph(conn, shown)},
    }


def _explain(focus, counts, warns):
    parts = [f'{n} {g}' for g, n in counts.items() if n]
    s = f'{focus["kind"]} "{focus["name"]}" is connected to ' + (", ".join(parts) if parts else "nothing yet") + \
        ", each included because a recorded relationship path leads to it."
    if warns:
        s += f' {len(warns)} memory warning(s) touch this context.'
    return s


# ---------- flat keyword search versus graph ----------

def compare(conn, text, limit=8, as_of=None):
    """Same query two ways: keyword match on text only, versus the connected context pack."""
    words = (text or "").strip().lower().split()[:6]
    if not words:
        raise LocoError("Enter something to search for.")
    cond = " AND ".join(f"(toLower(n.name) CONTAINS $w{i} OR toLower(coalesce(n.summary, '')) CONTAINS $w{i})"
                        for i in range(len(words)))
    hits = rows(conn, f"MATCH (n) WHERE {cond} RETURN labels(n)[0] AS k, properties(n) AS p",
                **{f"w{i}": w for i, w in enumerate(words)})
    hits.sort(key=lambda r: (-sum(w in r["p"]["name"].lower() for w in words), r["p"]["name"]))
    flat = [{"id": r["p"]["id"], "kind": r["k"], "name": r["p"]["name"], "status": r["p"].get("status")} for r in hits]
    pack = recall(conn, text, as_of=as_of)
    flat_ids = {f["id"] for f in flat}
    items = [i for g in GROUPS.values() for i in pack[g]]
    kinds = {n["id"]: n["kind"] for n in pack["graph"]["nodes"]}
    only = [i for i in items if i["id"] not in flat_ids and i["id"] != pack["focus"]["id"] and i["kind"] not in HUBS
            and not any(kinds[s["to"]] in HUBS for s in i["path"][:-1])]
    only.sort(key=lambda i: (i["distance"], -i["score"], i["name"]))
    return {
        "query": text, "as_of": pack["as_of"],
        "flat": {"count": len(flat), "items": flat[:limit],
                 "note": "Keyword match on names and summaries. No relationships, so no paths, owners or warnings."},
        "graph": {"focus": pack["focus"], "count": len(items), "only": only, "warnings": pack["warnings"],
                  "graph": pack["graph"]},
        "verdict": (f'Keyword search found {len(flat)} item(s) that mention "{text}". The graph found {len(items)} connected item(s); '
                    f'{len(only)} decision, action, claim or document item(s) never mention it and are reachable only through relationship paths'
                    + (f', and {len(pack["warnings"])} memory warning(s) touch the context.' if pack["warnings"] else ".")),
    }


# ---------- impact ----------

def _downstream(e, fwd):
    return (fwd and e["rel"] in FLOW_FWD) or (not fwd and e["rel"] in FLOW_REV)


def impact(conn, text, depth=4, as_of=None):
    """Everything downstream of a decision, document, claim or action, with owners."""
    today = _as_of(as_of)
    depth = max(1, min(int(depth), 6))
    focus_id = resolve(conn, text)[0]["id"]
    dist, parent = walk(conn, focus_id, depth, _downstream)
    nodes = all_nodes(conn)
    ids = list(dist)
    owner = {}
    for e in rows(conn, "MATCH (x)-[r:PERFORMED_BY|DECIDED_BY]->(p:Person) WHERE x.id IN $ids "
                        "RETURN x.id AS x, p.id AS p, type(r) AS rel", ids=ids):
        owner[e["x"]] = {"id": e["p"], "name": nodes[e["p"]]["name"], "role": "owner" if e["rel"] == "PERFORMED_BY" else "decided by"}
    for e in rows(conn, "MATCH (p:Person)-[:AUTHORED]->(x) WHERE x.id IN $ids RETURN x.id AS x, p.id AS p", ids=ids):
        owner[e["x"]] = {"id": e["p"], "name": nodes[e["p"]]["name"], "role": "author"}
    warns = health(conn, as_of)
    flags = _flags(warns)
    focus = {**nodes[focus_id], "freshness": freshness(nodes[focus_id], today), "flags": flags.get(focus_id, [])}
    downstream = [{**_item(nodes[i], dist[i], chain(parent, i), nodes, today, flags.get(i, [])), "owner": owner.get(i)}
                  for i in dist if i != focus_id]
    downstream.sort(key=lambda i: (i["distance"], KINDS.index(i["kind"]), i["name"]))
    by_person = {}
    for it in downstream:
        o = it["owner"]
        if o:
            d = by_person.setdefault(o["id"], {"id": o["id"], "name": o["name"], "items": [], "open": 0})
            d["items"].append({"id": it["id"], "name": it["name"], "kind": it["kind"], "status": it.get("status")})
            d["open"] += it.get("status") in OPEN
    owners = sorted(by_person.values(), key=lambda d: (-d["open"], -len(d["items"]), d["name"]))
    n_open = sum(it.get("status") in OPEN for it in downstream)
    if downstream:
        summary = (f'Changing "{focus["name"]}" reaches {len(downstream)} downstream item(s) owned by '
                   f'{len(owners)} person(s); {n_open} still open.')
    else:
        summary = (f'No downstream dependencies are recorded for {focus["kind"]} "{focus["name"]}". '
                   "Impact works best from a decision, claim, document or action.")
    shown = set(dist) | {s["from"] for it in downstream for s in it["path"]}
    return {"query": text, "as_of": today.isoformat(), "focus": focus, "summary": summary, "downstream": downstream,
            "owners": owners, "open_count": n_open,
            "graph": {"nodes": [{**nodes[i], "distance": dist.get(i, 0), "flags": flags.get(i, [])} for i in sorted(shown)],
                      "edges": subgraph(conn, shown)}}


# ---------- health ----------

def health(conn, as_of=None):
    """Warnings with evidence paths: contradictions, superseded-but-open, stale actions, orphans."""
    today = _as_of(as_of)
    nodes = all_nodes(conn)
    nm = lambda i: f'"{nodes[i]["name"]}"'
    out = []

    for r in rows(conn, "MATCH (a:Claim)-[:CONTRADICTS]->(b:Claim) RETURN a.id AS a, b.id AS b ORDER BY b, a"):
        a, b = r["a"], r["b"]
        decs = [d["id"] for d in rows(conn, "MATCH (d:Decision)-[:BASED_ON]->(c:Claim {id:$c}) RETURN d.id AS id ORDER BY id", c=b)]
        states = rows(conn, "MATCH (d:Document)-[:STATES]->(c:Claim) WHERE c.id IN $ids "
                            "RETURN d.id AS doc, c.id AS claim ORDER BY doc, claim", ids=[a, b])
        docs = [s["doc"] for s in states]
        live = [d for d in decs if nodes[d].get("status") in ("active", "proposed")]
        ev = [f'{nm(d)} -[BASED_ON]-> {nm(b)} <-[CONTRADICTS]- {nm(a)}' for d in decs] or \
             [f'{nm(a)} -[CONTRADICTS]-> {nm(b)}']
        ev += [f'{nm(s["doc"])} -[STATES]-> {nm(s["claim"])}' for s in states]
        out.append({"id": f"contradicted:{b}", "type": "contradicted_claim", "severity": "high" if live else "medium",
                    "title": f'Contradicted claim: {nodes[b]["name"]}',
                    "detail": f'{nm(a)} (confidence {nodes[a].get("confidence")}, {nodes[a]["created"]}) contradicts '
                              f'{nm(b)} (confidence {nodes[b].get("confidence")}, {nodes[b]["created"]}). '
                              + (f'Live decisions still rest on it: {", ".join(nm(d) for d in live)}.' if live else
                                 "No live decision rests on it."),
                    "subject": b, "ids": [b, a, *decs, *docs], "evidence": ev})

    owner = {r["a"]: r["p"] for r in rows(conn, "MATCH (a:Action)-[:PERFORMED_BY]->(p:Person) RETURN a.id AS a, p.id AS p")}
    for r in rows(conn, "MATCH (a:Action)-[r:DEPENDS_ON|ENABLES]-(d:Decision {status:'superseded'}) "
                        "WHERE a.status IN $open RETURN a.id AS a, d.id AS d, type(r) AS rel ORDER BY a, d", open=list(OPEN)):
        a, d = r["a"], r["d"]
        new = [x["n"] for x in rows(conn, "MATCH (n:Decision)-[:SUPERSEDES]->(d:Decision {id:$d}) RETURN n.id AS n", d=d)]
        ev = [f'{nm(a)} -[{r["rel"]}]- {nm(d)} (status: superseded)'] + \
             [f'{nm(n)} -[SUPERSEDES]-> {nm(d)}' for n in new] + \
             ([f'{nm(a)} -[PERFORMED_BY]-> {nm(owner[a])}'] if a in owner else [])
        out.append({"id": f"superseded:{a}:{d}", "type": "superseded_open_action", "severity": "high",
                    "title": f'Open action follows a superseded decision: {nodes[a]["name"]}',
                    "detail": f'{nm(a)} is {nodes[a]["status"]} but {nm(d)} was replaced'
                              + (f' by {", ".join(nm(n) for n in new)}' if new else "") + ". Re-point it or close it."
                              + (f' Owner: {nodes[owner[a]]["name"]}.' if a in owner else ""),
                    "subject": a, "ids": [a, d, *new, *([owner[a]] if a in owner else [])], "evidence": ev})

    waiting = {}
    for r in rows(conn, "MATCH (a:Action)-[:BLOCKS]->(b:Action) RETURN a.id AS a, b.id AS b"):
        waiting.setdefault(r["a"], []).append((r["b"], "BLOCKS", True))
    for r in rows(conn, "MATCH (b:Action)-[:DEPENDS_ON]->(a:Action) RETURN a.id AS a, b.id AS b"):
        waiting.setdefault(r["a"], []).append((r["b"], "DEPENDS_ON", False))
    for r in rows(conn, "MATCH (a:Action) WHERE a.status IN $open RETURN a.id AS a, a.updated AS u ORDER BY a", open=list(OPEN)):
        a = r["a"]
        age = (today - _date(r["u"])).days if r["u"] else None
        if age is None or age <= STALE_DAYS:
            continue
        w = waiting.get(a, [])
        ev = ([f'{nm(a)} -[PERFORMED_BY]-> {nm(owner[a])}'] if a in owner else []) + \
             [f'{nm(a)} -[BLOCKS]-> {nm(b)}' if f else f'{nm(b)} -[DEPENDS_ON]-> {nm(a)}' for b, _, f in w]
        out.append({"id": f"stale:{a}", "type": "stale_action", "severity": "medium" if w else "low",
                    "title": f'Stale open action: {nodes[a]["name"]}',
                    "detail": f'No update for {age} days (limit {STALE_DAYS}), status {nodes[a]["status"]}.'
                              + (f' {len(w)} other action(s) wait on it.' if w else "")
                              + (f' Owner: {nodes[owner[a]]["name"]}.' if a in owner else ""),
                    "subject": a, "ids": [a, *([owner[a]] if a in owner else []), *[b for b, _, _ in w]], "evidence": ev})

    for r in rows(conn, f"MATCH (n) WHERE (n:Document OR n:Decision) AND NOT (n)-[:{ORPHAN_LINKS}]-() "
                        "RETURN n.id AS id ORDER BY id"):
        i = r["id"]
        links = rows(conn, "MATCH (n {id:$i})-[r]-(m) RETURN type(r) AS t, m.id AS m", i=i)
        out.append({"id": f"orphan:{i}", "type": "orphan", "severity": "low",
                    "title": f'Orphan {nodes[i]["kind"].lower()}: {nodes[i]["name"]}',
                    "detail": f'{nm(i)} has no topic, claim, decision or action links, so recall cannot place it in context.',
                    "subject": i, "ids": [i, *[l["m"] for l in links]],
                    "evidence": [f'{nm(i)} has only: ' + (", ".join(f'{l["t"]} {nm(l["m"])}' for l in links) or "no relationships")]})

    out.sort(key=lambda w: ({"high": 0, "medium": 1, "low": 2}[w["severity"]], w["id"]))
    return out


# ---------- stats ----------

def stats(conn, as_of=None):
    labels = {r["k"]: r["c"] for r in rows(conn, "MATCH (n) RETURN labels(n)[0] AS k, count(*) AS c ORDER BY k")}
    rels = {r["t"]: r["c"] for r in rows(conn, "MATCH ()-[r]->() RETURN type(r) AS t, count(*) AS c ORDER BY t")}
    warns = health(conn, as_of)
    by_type = {}
    for w in warns:
        by_type[w["type"]] = by_type.get(w["type"], 0) + 1
    return {"nodes": sum(labels.values()), "relationships": sum(rels.values()), "labels": labels,
            "relationship_types": rels, "open_actions": rows(conn, "MATCH (a:Action) WHERE a.status IN $o RETURN count(a) AS c", o=list(OPEN))[0]["c"],
            "warnings": len(warns), "warnings_by_type": by_type, "as_of": _as_of(as_of).isoformat()}
