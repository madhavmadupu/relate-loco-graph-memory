# Devpost submission: LOCO Graph Memory

## Title

LOCO Graph Memory: local memory that remembers why things connect

## Short description

Local decision and action memory in one Relate file. It answers what context matters, what breaks if this changes, and where memory is stale or contradicted, with a relationship path and an owner on every answer.

## Differentiation

Graph memory for agents is a crowded category. LOCO is not another fact store.

- **It answers three questions flat memory cannot:** what context matters (recall), what breaks if this changes (impact), and where memory is stale or contradicted (health). Every answer carries relationship paths and owners.
- **It proves the point in the product.** The "Flat vs graph" view runs one query both ways. For "edge gpu", keyword search finds 2 items. The graph also finds 8 more, including the claim that contradicts the power budget the decision rests on, which shares no words with the query.
- **Zero setup for judges.** No server, no API key, no network at runtime. The demo store `data/demo.rl` is committed, so cloning and running shows the graph immediately.
- **One inspectable file, four interfaces.** CLI, local UI, JSON API and an MCP stdio server over the same Relate queries.

## Long description

**The problem.** Builders who work with AI agents end up with piles of notes. Flat notes and vector search return text that looks similar, but lose provenance, decision history, ownership, dependencies and downstream impact. You can find the note that mentions lidar. You cannot find out that the lidar decision was replaced, that the claim behind it was contradicted by a later field log, and that an open action still depends on it.

**What LOCO Graph Memory does.** It stores connected context locally in a single Relate `.rl` file.

- **Recall (context pack).** Ask about a topic, person, document, decision, claim or action. LOCO returns connected people, documents, decisions, actions and claims, each with status, freshness, a plain sentence explaining why it is included, and the exact relationship path.
- **Impact analysis.** Pick a decision, document or claim and see downstream decisions and actions with owners, nearest first.
- **Memory health.** Contradicted claims, superseded decisions that still have open actions, stale open actions, and orphans, each with an evidence path.
- **Flat vs graph.** The same query as keyword search and as a connected context pack, with the graph-only findings listed with their paths.
- **Judge mode.** Four one-click presets (keys 1 to 4) run real Relate queries and trace the relationship path in the graph.
- **Add memory.** CLI, JSON API and MCP tools add notes, decisions, actions, people, topics, claims and typed links. Writes are schema-checked and atomic. Superseding a decision updates its status.
- **Agent ready.** `--json` on every command and `loco mcp` (MCP over stdio, read-only mode available).
- **Local UI.** Minimal dark style with a faint grid, interactive SVG graph, keyboard accessible, no CDN. Design sources are listed in `docs/MOODBOARD.md`.

**How Relate is used and why.** Relate is the only datastore, run embedded in the process on a single file (`data/demo.rl`, 49 nodes and 104 relationships). Embedded and single-file fit local, private, portable memory, and graph traversal is what makes dependencies and ownership queryable. Reads use `read_only=True` opens that never change the file. Writes run in transactions. Everything is Cypher: `MERGE` for idempotent seeding, parameterised multi-hop traversal, negated pattern predicates for orphans, aggregation for stats, indexes on node ids.

**What is next.** Vector search next to the graph (hybrid retrieval), testing the MCP server with more agent hosts, and a write form in the UI.

## Relate capabilities used

- Embedded Python use: `relate.connect(path)` on a persistent single-file store, including `read_only=True`.
- Cypher: `MERGE`, `SET n += $map`, parameters, `IN $list`, `CONTAINS`, `toLower`, `coalesce`, `labels()`, `type()`, `properties()`, `count`, `ORDER BY`, relationship type alternation, negated pattern predicates.
- `CREATE INDEX` on node ids.
- Transactions: `autocommit`, `commit`, `rollback`.
- Relate exceptions and the storage lock, handled with clear errors.

Verified on `relate-db` 1.5.0. Not used: vector or hybrid retrieval, WebAssembly, Bolt or HTTP connections.

## Third-party tools

- Relate (`relate-db` 1.5.0), Neo4j's embedded Cypher graph database: the data layer.
- Python 3 standard library: `argparse`, `http.server`, `json`, `statistics`, `tempfile`.
- pytest: test runner (development only). setuptools: packaging (build only).
- Playwright with headless Chromium was used on a development machine to check the UI. It is not part of the repository or its dependencies.
- Pinterest idea pages were used for visual inspiration only. No assets were copied. See `docs/MOODBOARD.md`.

No hosted services, no external APIs, no CDN assets, no analytics.

## AI disclosure

AI coding assistance was used during development, and the project was reviewed and tested by Madhav Madupu.

## 90 second demo script

Setup before recording, off camera:

```bash
loco serve --store data/demo.rl --as-of 2026-12-06      # browser: http://127.0.0.1:8765, window about 1440 px wide
```

Keep a second terminal in the repo with the virtual environment active.

| Time | Action | Say |
|---|---|---|
| 0:00 to 0:10 | Landing view shows the stats strip (49 nodes, 104 relationships, 8 warnings) and the Navigation graph. | "LOCO is local decision and action memory in one Relate file. No server, no API key." |
| 0:10 to 0:28 | Press **1** (Recall context). A path lights up from Navigation to the field log. Open **Relationship path** on one item. | "Recall returns people, documents, decisions, actions and claims, and every item says why it is here and shows the path." |
| 0:28 to 0:46 | Press **2** (Impact if a decision changes). Point at the owner table and the traced path to the field trial plan. | "If the navigation decision changes, these decisions and actions are affected, and these people own them." |
| 0:46 to 1:06 | Press **4** (Flat search vs graph). Point at "2" on the left and the list on the right. Click **Trace path** on the claim that contradicts the power budget. | "Keyword search for edge GPU finds two items. The graph also finds the claim that contradicts the power budget, in two hops, with no words in common." |
| 1:06 to 1:20 | Press **3** (Memory health). Show the first high warning and its evidence lines. | "Health finds contradicted claims, open work on superseded decisions, stale actions and orphans, with evidence paths." |
| 1:20 to 1:30 | Switch to the terminal and run `ls -l data/demo.rl && python -m pytest -q`. | "The whole memory is this one file, and it is covered by 34 passing tests. CLI, JSON and MCP use the same queries." |

Fallback if time runs short: drop the final terminal segment and end on health.

## Screenshot checklist

Keep screenshots outside the repo, or commit only small intentional images.

- [ ] Landing view: stats strip, judge mode, Navigation graph, context pack
- [ ] Judge mode preset 1 with a traced two-hop path
- [ ] Impact tab with owner table
- [ ] Flat vs graph tab showing 2 flat items against the graph-only list
- [ ] Health tab with a warning highlighted in the graph
- [ ] Terminal: `loco compare "edge gpu" --store data/demo.rl`
- [ ] Terminal: `python -m pytest -q` passing
- [ ] Mobile width view (optional)

## Final submission checklist

- [ ] Repository public at https://github.com/madhavmadupu/relate-loco-graph-memory
- [ ] Repository topics set: `relate` and `relate-neo4j-hackathon`
- [ ] `data/demo.rl` committed and opens from a clean clone (`loco stats --store data/demo.rl`)
- [ ] README quickstart works from a clean clone: venv, `pip install -e .`, `loco serve --store data/demo.rl --as-of 2026-12-06`
- [ ] README states how and why Relate is used, the mode (embedded, single file), the graph model, setup and where data lives
- [ ] `python -m pytest -q` passes on the final commit
- [ ] No virtual environment, cache or local `.rl` store other than `data/demo.rl` is committed
- [ ] Demo video is 2 minutes or less and shows the working app against Relate
- [ ] Devpost text lists Relate capabilities, third-party tools and the AI disclosure sentence
- [ ] Project was started within the contest period and is original work
- [ ] Repository link, video link and screenshots added on Devpost
- [ ] Submit before the deadline: 11 Dec 2026, 6:00 PM PST (12 Dec 2026, 07:30 IST)
- [ ] Public voting and community favorite are separate from judging, so share the project link and video once it is live
