# Hackathon intel and positioning

Collected for LOCO Graph Memory. Facts come from the official pages listed below, checked on 6 Dec 2026. Competitor notes are brief and fair, and come from public gallery pages.

## Official sources

- Event page: https://relate.devpost.com/
- Rules: https://relate.devpost.com/rules
- Relate documentation index: https://relatedb.ai/llms.txt
- Neo4j announcement: https://neo4j.com/blog/graph-database/announcing-the-relate-by-neo4j-hackathon-2026-build-ai-agents-on-an-embedded-graph-database/

## Event facts

- **Theme:** Context, connected.
- **Deadline:** 11 Dec 2026, 6:00 PM PST (12 Dec 2026, 07:30 IST). Winners announced 17 Dec 2026.
- **Prizes:** first Mac Studio M5 Max 64 GB / 1 TB ($3,799), second Mac mini M6 32 GB / 512 GB ($1,499), third Mac mini M6 16 GB / 256 GB ($899). Winners are featured on the Neo4j blog. Public voting and a community favorite are separate from the judged prizes.
- **Judges:** Michael Hunger, Andreas Kollegger, William Lyon, Oskar Hane, Yaru Lin, Kate Smith, Jennifer Reif, Stephen Chin.
- **Judging criteria:** Relate and connected context 30, functionality 25, usefulness 20, documentation and reproducibility 15, creativity 10.

## What the organisers say they want

From the overview and rules:

- Judges should be able to clone, run and see the graph without asking anything.
- Public repository tagged `relate` (`relate-neo4j-hackathon` recommended).
- A persistent Relate store, as a directory or a single file judges can inspect, included in the repo or shown in the demo.
- Working code with Relate actually running. Prompt-only or AI-text entries will not be considered.
- A 1 to 2 minute demo video.
- A README that says how and why Relate is used, which mode, the graph model, setup, and where data lives.
- New project, meaningful Relate use. AI tools are allowed and significant use must be described. Judges supply their own keys for paid services.

Sponsor technology themes: install and go, no server, in-process traversal, vector search, agent-ready JSON, transactions, one-file graph, MCP, Bolt or HTTP connections, browser WebAssembly.

## Competitor landscape

The public gallery showed 222 submissions. Generic "graph memory for agents" is crowded. Examples seen by name: CodeContext Graph, GraphMemory, LocalGraph Core, ContextMesh, ContextLoom, ContextWeaver, ToldOnce, Xiaoyuan Memory Graph. Public pages found during research:

- https://devpost.com/software/codecontext-graph
- https://devpost.com/software/graphmemory-persistent-graph-memory-for-ai-agents
- https://devpost.com/software/toldonce
- https://devpost.com/software/contextmesh-ruwi3m

Several entries describe MCP servers, persistent `.rl` stores, context packs, supersession or contradiction handling, a browser studio, benchmarks and polished dashboards. These are strong, and nothing here copies their code, text, assets or claims. Feature checklists are not a differentiator, so LOCO does not try to win on them. The summary above is from public descriptions and has not been tested hands-on.

## Past winners

There is no prior Relate hackathon, because this is the launch event, so there are no past Relate winners to study and none are invented here. Adjacent Neo4j and knowledge graph hackathons tend to reward a clear use case, a graph people can explore, reusable tooling, strong documentation, and a demo where relationships do work that tables or keyword search cannot. That is a pattern from limited, indirect evidence and should be read as a hint, not a rule.

## Edge strategy

LOCO is not another fact store. It is local decision and action memory, and it answers three questions flat memory cannot:

1. **What context matters?** Recall returns people, documents, decisions, actions and claims, each with a plain reason and a relationship path.
2. **What breaks if this changes?** Impact follows dependencies to downstream work and names the owner of each item.
3. **Where is memory stale or contradicted?** Health finds contradicted claims, open work on superseded decisions, stale actions and orphans, with evidence paths.

How that maps to the criteria:

| Criterion (weight) | What LOCO shows |
|---|---|
| Relate and connected context (30) | Relate is the only datastore. Multi-hop traversal, typed relationships with enforced schema, transactions, read-only opens, one inspectable file. The "Flat vs graph" tab runs the same query both ways and shows what only paths can find. |
| Functionality (25) | CLI, local UI, JSON API, MCP stdio server, write paths with validation and rollback, 34 tests. |
| Usefulness (20) | Decisions and actions are what teams and agents lose track of. Owners and staleness make the answers actionable. |
| Documentation and reproducibility (15) | Judge quickstart on a committed demo store (`data/demo.rl`), pinned reference date, one-command rebuild, measured metrics with a command to reproduce. |
| Creativity (10) | Impact and health as first-class questions, path tracing in the graph, honest flat versus graph comparison. |

Other deliberate choices: no server, no API key and no network at runtime, which removes the "judges supply their own keys" problem entirely. Agent interfaces are `--json` and MCP over stdio.

## Risks

- **Crowded category.** Mitigation: lead the demo with impact and health, not with "memory".
- **Judges may not run it.** Mitigation: committed `data/demo.rl`, four-command quickstart, demo video, and no keys.
- **Platform differences.** Developed and tested on Linux with Python 3.12 and `relate-db` 1.5.0 only.
- **MCP not tested with a real client.** The server is tested with hand-written JSON-RPC over stdio, not with a specific agent application.
- **No semantic or vector search.** Matching is word based. Stated openly in the README.
- **Time.** Deadline is close, so scope is held to what is tested.
- **Prize logistics.** Hardware prizes may carry shipping or import costs, which the rules page should be checked for.

## Submission implications

- Repo public, topics `relate` and `relate-neo4j-hackathon`, `data/demo.rl` committed.
- README answers the organisers' list directly: how and why Relate is used, mode (embedded, single file), graph model, setup, data location.
- Demo video at most 2 minutes, showing the app running against Relate, judge mode presets, and one flat versus graph moment.
- Devpost text states Relate capabilities, third-party tools and the AI disclosure sentence.
- Mention the public voting and community favorite track when sharing the project, since it is separate from judging.
