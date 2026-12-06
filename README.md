# LOCO Graph Memory

**Local memory that remembers why things connect.**

LOCO is not another fact store. It is a local **decision and action memory** that answers three questions flat notes and vector search cannot:

1. **What context matters?** Recall returns people, documents, decisions, actions and claims with a reason and a relationship path for each.
2. **What breaks if this changes?** Impact follows dependencies to downstream work and names the owner of every item.
3. **Where is memory stale or contradicted?** Health finds contradicted claims, open work on superseded decisions, stale actions and orphans, with evidence paths.

Everything lives in one embedded [Relate](https://relatedb.ai) file. No database server, no LLM, no API key, no network calls. Use it from a CLI, a local UI, a JSON API or an MCP server.

## Judge quickstart (about 2 minutes)

The repository ships a ready-made Relate store, `data/demo.rl`, so nothing needs seeding.

```bash
git clone https://github.com/madhavmadupu/relate-loco-graph-memory && cd relate-loco-graph-memory
python3 -m venv .venv && . .venv/bin/activate
pip install -e .                                  # installs relate-db and the `loco` command
loco serve --store data/demo.rl --as-of 2026-12-06   # open http://127.0.0.1:8765
```

In the UI, press **1** to **4** (or click **Judge mode**): recall with a traced path, impact if a decision changes, memory health, and flat search versus graph. Each preset runs real Relate queries.

From a second terminal:

```bash
loco recall navigation --store data/demo.rl --as-of 2026-12-06
loco impact dec-vio    --store data/demo.rl --as-of 2026-12-06
loco health            --store data/demo.rl --as-of 2026-12-06
loco compare "edge gpu" --store data/demo.rl --as-of 2026-12-06   # flat keyword search vs graph
```

`--as-of 2026-12-06` pins the reference date so staleness matches this README. Without it, freshness is computed against today. Set `LOCO_STORE=data/demo.rl` to drop `--store`.

## How Relate is used, and why

- **Mode:** embedded, in-process, single file. `relate.connect("data/demo.rl")` from Python. No server and no Bolt or HTTP connection.
- **Why:** the memory should be local, private, portable and inspectable. One file can be copied, backed up, committed or opened by another tool. Graph traversal is what makes decisions, dependencies and ownership queryable at all.
- **Where data lives:** `data/demo.rl` is the committed demo store (49 nodes, 104 relationships). Your own stores default to `./loco.rl` (or `$LOCO_STORE`) and are git-ignored.
- **Reads are read-only opens** (`read_only=True`): they never lock out other readers and leave the file byte-for-byte unchanged. The tests assert this. Writes open the file normally, inside a transaction.
- **Inspect it yourself:** `loco stats --store data/demo.rl`, or open it from Python:

  ```python
  import relate
  c = relate.connect("data/demo.rl", read_only=True)
  print(c.execute("MATCH (a)-[r]->(b) RETURN labels(a)[0] AS from, type(r) AS rel, labels(b)[0] AS to, count(*) AS n ORDER BY n DESC").data())
  ```
- **Rebuild it:** `rm data/demo.rl && loco seed --store data/demo.rl --as-of 2026-12-06`. Seeding is idempotent (every node and relationship is written with `MERGE` by id).

## What it does

| Feature | CLI | UI |
|---|---|---|
| Recall (context pack) for a topic, person, document, decision, claim or action | `loco recall <text or id>` | Search box, Context pack tab, graph |
| Impact: downstream decisions and actions with owners | `loco impact <text or id>` | Impact tab |
| Memory health with evidence paths | `loco health` | Health tab, "Show in graph" |
| Flat keyword search vs graph, same query | `loco compare <text>` | Flat vs graph tab |
| Judge mode presets and path tracing | | Buttons 1 to 4, "Trace path" |
| Add memory and links | `loco add ...`, `loco add-note`, `loco link` | `POST /api/add`, `POST /api/link` |
| Agent interface | `--json` on every command, `loco mcp` | |
| Stats, latency | `loco stats`, `loco bench` | Stats strip |

Every command accepts `--store PATH`, `--json` and `--as-of YYYY-MM-DD`.

### Why a graph beats flat memory (measured on the sample data)

`loco compare "edge gpu"` runs keyword search over names and summaries, then the context pack:

- Keyword search finds 2 items: the decision and the topic.
- The graph also finds 8 decisions, actions, claims and documents that never contain those words, for example the claim that **contradicts** the power budget the decision rests on (two hops: decision based on claim, contradicted by claim), the stale thermal test that depends on the decision, and the field trial plan that test blocks. Seven memory warnings touch that context, which keyword search cannot know about.

To keep the comparison honest, paths that pass through a person or a topic are not counted as evidence, because those hubs connect almost everything.

### CLI examples

```bash
loco recall dec-lidar          # why did we leave lidar? superseding decision plus the open action still tied to the old one
loco impact claim-gpu-budget   # what is affected if the GPU power claim is wrong?
loco add-note "Trial prep" --by p-maya --about t-field --link MENTIONS:dec-trial
loco add decision "Heater uses 20 W" --by p-devraj --about t-power --link BASED_ON:doc-battery-report
loco add action "Order heater parts" --by p-tomas --link DEPENDS_ON:dec-heater-uses-20-w
loco link act-heater BLOCKS act-trial-plan --note "needs parts"
```

Use your own store for writes (`--store loco.rl`), not the committed demo. Adding a decision that `SUPERSEDES` another sets the older one to `superseded`, so `loco health` flags open actions still tied to it immediately.

### MCP server (stdio)

```bash
loco mcp --store data/demo.rl --as-of 2026-12-06 --read-only
```

Newline-delimited JSON-RPC 2.0 over stdin and stdout, standard library only. Tools: `loco_stats`, `loco_recall`, `loco_impact`, `loco_health`, `loco_compare`, plus `loco_add` and `loco_link` unless `--read-only`. Example client config for any MCP host that launches stdio servers:

```json
{"mcpServers": {"loco": {"command": "loco", "args": ["mcp", "--store", "data/demo.rl", "--read-only"]}}}
```

Tested with hand-written JSON-RPC messages (initialize, tools/list, tools/call, error cases, end to end over a subprocess). Not yet tested against a specific MCP host application.

## Sample dataset

A fictional five-person team building a greenhouse scouting rover: 49 nodes, 104 relationships (5 people, 6 topics, 9 documents, 7 decisions, 9 claims, 13 actions). It deliberately contains a decision superseded while an action still depends on it, two pairs of contradicting claims, stale open actions blocking a planned trial, and two orphans.

Sample questions: What do we know about navigation? Who is affected if the navigation decision changes? What is Devraj working on, and why? What rests on the edge GPU power claim? Why did we leave lidar? What memory needs attention?

## Graph schema

```mermaid
graph LR
  Person -- AUTHORED --> Document
  Document -- STATES --> Claim
  Document -- MENTIONS --> Any["any node"]
  Document & Decision & Action & Claim -- ABOUT --> Topic
  Decision -- DECIDED_BY --> Person
  Decision -- BASED_ON --> Claim
  Decision -- BASED_ON --> Document
  Decision -- SUPERSEDES --> Decision
  Claim -- CONTRADICTS --> Claim
  Claim & Document -- SUPPORTS --> Decision
  Decision & Action -- DEPENDS_ON --> Decision
  Decision -- ENABLES --> Action
  Action -- BLOCKS --> Action
  Action -- PERFORMED_BY --> Person
  Action -- PRODUCED --> Document
```

Labels: `Person`, `Document`, `Decision`, `Action`, `Topic`, `Claim`. Common properties: `id`, `name`, `summary`, `status`, `created`, `updated`, plus `confidence` and `source` on claims and `due` on actions. Relationships carry `at` and optionally `note` and `confidence`. Allowed source and target labels per relationship are enforced on write (`RULES` in `loco/store.py`).

Statuses: documents `current|archived`, decisions `proposed|active|superseded|reverted`, actions `open|in_progress|blocked|done|dropped`, claims `asserted|retracted`.

## Architecture

```mermaid
graph TD
  CLI["loco CLI"] --> Q
  MCP["loco mcp, JSON-RPC on stdio"] --> Q
  UI["Local web UI<br/>HTML, CSS, JS, SVG graph, no CDN"] -->|JSON| API["http.server API"]
  API --> Q["queries.py<br/>recall, impact, compare, health, stats"]
  CLI --> S["store.py<br/>validation, schema rules, writes"]
  MCP --> S
  API --> S
  Q -->|Cypher, read-only| R[("Relate embedded<br/>one .rl file")]
  S -->|Cypher, transactions| R
```

- `loco/store.py`: opens the file, validates input, enforces relationship rules, writes with `MERGE` in transactions (a failed add rolls back completely).
- `loco/queries.py`: all reads. Recall and impact are breadth-first traversals with one Cypher query per hop, so mixed edge directions are handled in one place. On equal path length, paths that avoid people and topics are preferred, so explanations point at decisions, claims and actions. Health uses negated pattern predicates, label and property filters.
- `loco/server.py`: standard library HTTP server. It opens the store per request. POST needs `Content-Type: application/json`, which blocks cross-site form posts.
- `loco/mcp.py`: MCP over stdio.
- `loco/static/`: the UI, moodboard in [docs/MOODBOARD.md](docs/MOODBOARD.md).

**Recall:** resolve text to the best entity, walk outward (default depth 2, max 4) keeping the shortest path, rank by closeness with a small boost for active, open or fresh items, return up to 6 per group with status, freshness (`fresh` up to 14 days, `aging` up to 45, then `old`), health flags, a plain sentence and the arrow path.

**Impact:** influence flows forward along `ENABLES`, `BLOCKS`, `SUPPORTS`, `PRODUCED`, `STATES` and backward along `DEPENDS_ON`, `BASED_ON`. Owners come from `PERFORMED_BY`, `DECIDED_BY`, `AUTHORED`.

## Relate capabilities used

Verified against `relate-db` 1.5.0 (Python, imported as `relate`):

- Embedded serverless use: `relate.connect(path)` on a persistent single file, including `read_only=True` opens.
- Cypher through `execute(query, params)` and `.data()`: `MERGE`, `SET n += $map`, parameters, `IN $list`, `CONTAINS`, `toLower`, `coalesce`, `labels()`, `type()`, `properties()`, `count`, `ORDER BY`, relationship type alternation, negated pattern predicates.
- `CREATE INDEX FOR (n:Label) ON (n.id)`.
- Transactions (`autocommit`, `commit`, `rollback`) for atomic seed and adds.
- `relate.Error` mapped to friendly CLI, API and MCP errors, including the storage lock.

Not used: vector or hybrid retrieval, WebAssembly, Bolt or HTTP connections, the Relate CLI.

## Tests

```bash
pip install -e ".[dev]"
python -m pytest -q
```

34 tests on temporary stores: seed idempotency, persistence across reopen, recall paths and flags, hub-avoiding paths, impact traversal and owners, every health check, add flow and rollback, flat versus graph comparison, judge presets resolve and trace, read-only opens leave the file unchanged, the committed `data/demo.rl` matches the seed and opens from a copy, CLI text and JSON, HTTP API and static UI (no external URLs), MCP protocol and stdio end to end.

Last run in this environment: `34 passed in 5.37s`.

## Metrics

```bash
loco bench --as-of 2026-12-06
loco bench --repeat 20 --extra 2000 --as-of 2026-12-06    # plus 2000 synthetic nodes
```

`loco bench` seeds a temporary store and times each query end to end (Cypher plus Python processing, store opened once). Measured on a 4 CPU Linux machine, Python 3.12.3, relate-db 1.5.0, one run each, numbers vary by run.

Sample data (49 nodes, 104 relationships, 90112 byte file, 8 warnings), 30 repeats:

| Query | Median | p95 |
|---|---|---|
| recall navigation | 6.12 ms | 9.34 ms |
| recall Devraj | 5.51 ms | 6.61 ms |
| recall dec-lidar | 5.42 ms | 6.23 ms |
| impact dec-vio | 8.50 ms | 11.30 ms |
| impact claim-gpu-budget | 9.11 ms | 15.09 ms |
| health (all checks) | 2.26 ms | 3.38 ms |
| compare "edge gpu" | 5.81 ms | 7.56 ms |

Seed took 0.066 s, open plus stats 9.28 ms. With 2000 extra synthetic nodes (2049 nodes, 3104 relationships, 1.56 MB), 20 repeats: recall 99 to 107 ms median, impact 119 to 121 ms, compare 119 ms, health 39 ms. The synthetic nodes link only to topics and decisions, so this shows hub scaling, not a realistic corpus.

## Limitations

- Search is word matching on names, summaries and ids. No semantic or vector search yet.
- Writes take Relate's exclusive file lock. Reads are read-only opens, but a read during a write can still report "storage locked"; retry.
- Recall and health load node properties for the whole graph on each call. Fine for thousands of nodes (see metrics), should move into Cypher filters for much larger stores.
- The UI is read-only. Writing is through the CLI, API and MCP.
- Server binds to 127.0.0.1 with no authentication. Do not expose it to a network. `loco mcp` without `--read-only` lets the connected agent write to the store.
- Staleness depends on the reference date unless `--as-of` is set.
- Developed and tested on Linux with Python 3.12. The UI was checked in headless Chromium only. MCP was not tested against a real MCP host.

## Project layout

```
data/demo.rl        committed demo store (rebuild with loco seed)
docs/MOODBOARD.md   UI inspiration sources and design decisions
docs/INTEL.md       hackathon facts, competitor landscape, positioning
loco/               store, queries, cli, server, mcp, bench, seed_data, static UI
tests/test_loco.py  test suite
SUBMISSION.md       Devpost text, demo script, checklist
```

## License

MIT, see `LICENSE`. Copyright Madhav Madupu.

AI coding assistance was used during development, and the project was reviewed and tested by Madhav Madupu.
