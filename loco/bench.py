"""Seed a temp store and time real queries. Usage: loco bench [--repeat N] [--extra N]"""
import random
import statistics
import tempfile
import time
from pathlib import Path

from . import queries as q
from . import store
from .seed_data import SAMPLES


def _ms(fn, repeat):
    t = []
    for _ in range(repeat):
        s = time.perf_counter()
        fn()
        t.append((time.perf_counter() - s) * 1000)
    t.sort()
    return {"median_ms": round(statistics.median(t), 2), "p95_ms": round(t[min(len(t) - 1, int(len(t) * 0.95))], 2)}


def run_bench(repeat=30, extra=0, as_of=None):
    with tempfile.TemporaryDirectory() as d:
        path = str(Path(d) / "bench.rl")
        t0 = time.perf_counter()
        with store.open_store(path, create=True) as conn:
            nodes, edges = store.seed(conn)
            if extra:  # deterministic synthetic load: documents and actions tied to topics and decisions
                rnd = random.Random(7)
                topics = [f"t-{t}" for t in ("navigation", "power", "perception", "compute", "field", "safety")]
                decs = ["dec-vio", "dec-lifepo4", "dec-edge-gpu", "dec-row-speed"]
                with store.transaction(conn):
                    for i in range(extra):
                        kind = "document" if i % 2 else "action"
                        n = store.add_node(conn, kind, f"Synthetic {kind} {i}", id=f"syn-{i}", created="2026-11-15")
                        store.add_link(conn, n, "ABOUT", rnd.choice(topics), at="2026-11-15")
                        if kind == "action":
                            store.add_link(conn, n, "DEPENDS_ON", rnd.choice(decs), at="2026-11-15")
        seed_s = time.perf_counter() - t0
        size = Path(path).stat().st_size
        t0 = time.perf_counter()
        with store.open_store(path, read_only=True) as conn:
            st = q.stats(conn, as_of)
        reopen_ms = (time.perf_counter() - t0) * 1000
        res = {"relate_version": store.relate_version(), "repeat": repeat, "seed_nodes_edges": [nodes, edges],
               "nodes": st["nodes"], "relationships": st["relationships"], "warnings": st["warnings"],
               "seed_seconds": round(seed_s, 3), "file_bytes": size, "open_and_stats_ms": round(reopen_ms, 2)}
        with store.open_store(path, read_only=True) as conn:
            m = {}
            for question, mode, query in SAMPLES:
                key = f"{mode}:{query or 'all'}"
                fn = {"recall": lambda: q.recall(conn, query, as_of=as_of),
                      "impact": lambda: q.impact(conn, query, as_of=as_of),
                      "health": lambda: q.health(conn, as_of)}[mode]
                m[key] = _ms(fn, repeat)
            m["compare:edge gpu"] = _ms(lambda: q.compare(conn, "edge gpu", as_of=as_of), repeat)
            res["latency"] = m
    lines = [f'relate-db {res["relate_version"]}  store: {res["nodes"]} nodes, {res["relationships"]} relationships, '
             f'{res["file_bytes"]} bytes, {res["warnings"]} warnings',
             f'seed {res["seed_seconds"]} s, open + stats {res["open_and_stats_ms"]} ms, {repeat} repeats per query', ""]
    lines += [f"  {k:<32} median {v['median_ms']:>8} ms   p95 {v['p95_ms']:>8} ms" for k, v in res["latency"].items()]
    res["text"] = "\n".join(lines)
    return res
