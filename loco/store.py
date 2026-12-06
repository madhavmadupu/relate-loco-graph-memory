"""Relate connection, schema rules, validation and write operations."""
import os
import re
from contextlib import contextmanager
from datetime import date
from pathlib import Path

try:
    import relate
except ImportError:  # reported as a clear error when a store is opened
    relate = None

DEFAULT_STORE = os.environ.get("LOCO_STORE", "loco.rl")


class LocoError(Exception):
    """User-facing error (bad input, missing store, Relate problem)."""


class NotFound(LocoError):
    pass


KINDS = ("Person", "Document", "Decision", "Action", "Topic", "Claim")
ALIASES = {"person": "Person", "document": "Document", "doc": "Document", "note": "Document",
           "decision": "Decision", "action": "Action", "topic": "Topic", "claim": "Claim"}
PREFIX = {"Person": "p", "Document": "doc", "Decision": "dec", "Action": "act", "Topic": "t", "Claim": "claim"}
STATUS = {
    "Document": ("current", "archived"),
    "Decision": ("proposed", "active", "superseded", "reverted"),
    "Action": ("open", "in_progress", "blocked", "done", "dropped"),
    "Claim": ("asserted", "retracted"),
}
OPEN = ("open", "in_progress", "blocked")

ALL = KINDS
RULES = {  # relationship: (allowed source kinds, allowed target kinds)
    "AUTHORED": (("Person",), ("Document",)),
    "MENTIONS": (("Document",), ALL),
    "ABOUT": (("Document", "Decision", "Action", "Claim"), ("Topic",)),
    "DECIDED_BY": (("Decision",), ("Person",)),
    "BASED_ON": (("Decision",), ("Claim", "Document")),
    "SUPERSEDES": (("Decision", "Document"), ("Decision", "Document")),
    "DEPENDS_ON": (("Decision", "Action"), ("Decision", "Action")),
    "PERFORMED_BY": (("Action",), ("Person",)),
    "PRODUCED": (("Action",), ("Document",)),
    "STATES": (("Document",), ("Claim",)),
    "SUPPORTS": (("Claim", "Document"), ("Claim", "Decision")),
    "CONTRADICTS": (("Claim",), ("Claim",)),
    "BLOCKS": (("Action",), ("Action",)),
    "ENABLES": (("Decision", "Action"), ("Decision", "Action")),
}
ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")


def as_of(value=None):
    """Reference date for freshness: argument, then LOCO_AS_OF, then today."""
    value = value or os.environ.get("LOCO_AS_OF")
    if not value:
        return date.today()
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise LocoError(f"Invalid date '{value}'. Use YYYY-MM-DD.") from None


def relate_version():
    from importlib.metadata import version
    return version("relate-db")


def rows(conn, cypher, **params):
    return (conn.execute(cypher, params) if params else conn.execute(cypher)).data()


@contextmanager
def open_store(path=None, create=False, read_only=False):
    """Open the .rl file for one operation. Writers hold an exclusive file lock, so callers keep it short.

    read_only opens never lock out other readers and leave the file byte-for-byte unchanged.
    """
    if relate is None:
        raise LocoError("relate-db is not installed. Run: pip install relate-db")
    p = Path(path or DEFAULT_STORE)
    if not create and not p.exists():
        raise LocoError(f"No store at {p}. Create the sample store with: loco seed --store {p}")
    if create:
        p.parent.mkdir(parents=True, exist_ok=True)
    try:
        conn = relate.connect(str(p), read_only=read_only)
    except relate.Error as e:
        raise LocoError(f"Cannot open {p}: {e}") from e
    try:
        if create:
            for k in KINDS:
                try:
                    conn.execute(f"CREATE INDEX FOR (n:{k}) ON (n.id)")
                except relate.Error:
                    pass  # index already exists
        yield conn
    except relate.Error as e:
        raise LocoError(f"Relate error: {e}") from e
    finally:
        conn.close()


@contextmanager
def transaction(conn):
    conn.autocommit = False
    try:
        yield
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.autocommit = True


def kind_of(conn, node_id):
    r = rows(conn, "MATCH (n {id:$id}) RETURN labels(n)[0] AS k", id=node_id)
    return r[0]["k"] if r else None


def _kind(kind):
    k = ALIASES.get(str(kind).lower())
    if not k:
        raise LocoError(f"Unknown kind '{kind}'. Use one of: person, note, decision, action, topic, claim.")
    return k


def _date(value, field):
    try:
        return date.fromisoformat(value).isoformat()
    except (TypeError, ValueError):
        raise LocoError(f"Invalid {field} '{value}'. Use YYYY-MM-DD.") from None


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40].strip("-") or "item"


def add_node(conn, kind, name, id=None, summary=None, status=None, confidence=None,
             source=None, created=None, updated=None, due=None):
    """Create or update (MERGE by id) one node. Returns its id."""
    kind = _kind(kind)
    name = (name or "").strip()
    if not name or len(name) > 200:
        raise LocoError("Name is required and must be at most 200 characters.")
    if status is None and kind in STATUS:
        status = STATUS[kind][0] if kind != "Decision" else "active"
    if status is not None and kind in STATUS and status not in STATUS[kind]:
        raise LocoError(f"Invalid status '{status}' for {kind}. Use one of: {', '.join(STATUS[kind])}.")
    if confidence is not None:
        try:
            confidence = float(confidence)
        except (TypeError, ValueError):
            raise LocoError("Confidence must be a number between 0 and 1.") from None
        if not 0 <= confidence <= 1:
            raise LocoError("Confidence must be a number between 0 and 1.")
    created = _date(created, "created") if created else as_of().isoformat()
    updated = _date(updated, "updated") if updated else created
    if id is None:
        base = f"{PREFIX[kind]}-{slug(name)}"
        id, n = base, 1
        while kind_of(conn, id):
            n += 1
            id = f"{base}-{n}"
    elif not ID_RE.match(id):
        raise LocoError(f"Invalid id '{id}'. Use lowercase letters, digits and dashes.")
    existing = kind_of(conn, id)
    if existing and existing != kind:
        raise LocoError(f"Id '{id}' already belongs to a {existing}.")
    props = {"name": name, "summary": summary, "status": status, "confidence": confidence,
             "source": source, "created": created, "updated": updated,
             "due": _date(due, "due") if due else None}
    conn.execute(f"MERGE (n:{kind} {{id:$id}}) SET n += $p",
                 {"id": id, "p": {k: v for k, v in props.items() if v is not None}})
    return id


def add_link(conn, src, rel, dst, note=None, at=None, confidence=None):
    """Create (MERGE) a typed relationship after checking the schema rules."""
    rel = (rel or "").upper()
    if rel not in RULES:
        raise LocoError(f"Unknown relationship '{rel}'. Use one of: {', '.join(RULES)}.")
    ks, kd = kind_of(conn, src), kind_of(conn, dst)
    for ident, k in ((src, ks), (dst, kd)):
        if not k:
            raise NotFound(f"Unknown entity '{ident}'. Find ids with: loco recall <text>")
    if src == dst:
        raise LocoError("A node cannot link to itself.")
    if ks not in RULES[rel][0] or kd not in RULES[rel][1]:
        raise LocoError(f"{rel} must go from {'/'.join(RULES[rel][0])} to {'/'.join(RULES[rel][1])}, "
                        f"not {ks} to {kd}.")
    props = {"note": note, "at": _date(at, "at") if at else as_of().isoformat(), "confidence": confidence}
    conn.execute(f"MATCH (a:{ks} {{id:$s}}), (b:{kd} {{id:$d}}) MERGE (a)-[r:{rel}]->(b) SET r += $p",
                 {"s": src, "d": dst, "p": {k: v for k, v in props.items() if v is not None}})
    if rel == "SUPERSEDES" and kd == "Decision":  # keep status consistent with the link
        conn.execute("MATCH (d:Decision {id:$d}) SET d.status = 'superseded'", {"d": dst})


def add_memory(conn, kind, name, by=None, about=(), links=(), **fields):
    """Add a node plus its common relationships atomically.

    by: person id (AUTHORED for notes, DECIDED_BY for decisions, PERFORMED_BY for actions).
    about: topic ids. links: 'REL:id' strings, outgoing from the new node.
    """
    kind = _kind(kind)
    with transaction(conn):
        node = add_node(conn, kind, name, **fields)
        if by:
            rel = {"Document": "AUTHORED", "Decision": "DECIDED_BY", "Action": "PERFORMED_BY"}.get(kind)
            if not rel:
                raise LocoError(f"'by' does not apply to a {kind}.")
            add_link(conn, *((by, rel, node) if rel == "AUTHORED" else (node, rel, by)))
        for t in about:
            add_link(conn, node, "ABOUT", t)
        for spec in links:
            rel, _, other = spec.partition(":")
            if not other:
                raise LocoError(f"Invalid link '{spec}'. Use REL:id, for example BASED_ON:claim-x.")
            add_link(conn, node, rel, other)
    return node


def seed(conn):
    """Load the deterministic sample dataset. Safe to run repeatedly (MERGE by id)."""
    from .seed_data import EDGES, NODES
    created = {n[1]: n[7] for n in NODES}
    with transaction(conn):
        for kind, id, name, summary, status, confidence, source, cdate, updated in NODES:
            add_node(conn, kind, name, id=id, summary=summary, status=status, confidence=confidence,
                     source=source, created=cdate, updated=updated)
        for src, rel, dst, note in EDGES:
            add_link(conn, src, rel, dst, note=note, at=max(created[src], created[dst]))
    return len(NODES), len(EDGES)
