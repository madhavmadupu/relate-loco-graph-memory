# Intel pass, 9 Dec 2026, applied to the Relate submission

Sources re-checked live 9 Dec 2026 00:01 UTC (05:31 IST):
- https://relate.devpost.com/ (overview, criteria, prizes, checklist)
- https://relate.devpost.com/rules (official rules, updated 27 Nov and 24 Nov 2026)
- https://neo4j.com/blog/graph-database/announcing-the-relate-by-neo4j-hackathon-2026-build-ai-agents-on-an-embedded-graph-database/
- Repo docs/INTEL.md and docs/MOODBOARD.md (collected 6 Dec 2026, still accurate, no corrections needed)

## Verified event facts

- Theme: "Context, connected". Contest 11 Nov to 11 Dec 2026 6:00 PM PST (12 Dec 07:30 IST). Judging 12 to 16 Dec, winners announced 17 Dec 2026.
- Prizes, hardware only, total $6,197: 1st Mac Studio M5 Max 64GB/1TB $3,799, 2nd Mac mini M6 32GB/512GB $1,499, 3rd Mac mini M6 16GB/256GB $899. Neo4j ships at its cost, winner pays taxes, import duties and customs. Winners featured on the Neo4j blog. Public voting / community favorite is separate from judging.
- Judges: Michael Hunger, Andreas Kollegger, William Lyon, Oskar Hane, Yaru Lin, Kate Smith, Jennifer Reif, Stephen Chin.
- Judging criteria, out of 100: Relate and connected context 30, functionality and completeness 25, usefulness 20, documentation and reproducibility 15, creativity 10.
- Rules: project must be new, started on or after 11 Nov 2026 (LOCO started 6 Dec, compliant). Public GitHub repo tagged `relate` is required, `relate-neo4j-hackathon` recommended. Persistent store judges can inspect is required. Demo video up to 2 minutes, or a working demo link, plus screenshots if useful. AI-assisted development is allowed, significant AI use must be described in the submission. Judges supply their own API keys for paid services (rules update 27 Nov). Relate logo and mascot may not be modified (rules update 24 Nov); LOCO uses no Relate logo, so nothing to fix.

## Competitor landscape, gallery

Gallery showed 222 submissions on 6 Dec, and the live gallery still lists the same crowded graph-memory field: CodeContext Graph, GraphMemory, ContextMesh, ContextLoom, ContextWeaver, LocalGraph Core, ToldOnce, plus ContextGraph (flat-vs-graph comparison and read-only MCP, closest direct overlap), ContextLoom (context packs and blind spots, fully offline), and mempr (graph review of agent memory as PRs). Several entries have MCP servers, persistent .rl stores, context packs, supersession and contradiction handling. Feature checklists do not differentiate. LOCO's edge is the combination, not any one feature: impact analysis with owners, memory health with evidence paths, and the flat-vs-graph proof where the graph-only find is a contradicted claim that shares no words with the query. No competitor in the gallery leads with "what breaks if this changes" plus "where is memory stale" as the product.

## Sharpened submission copy (use on Devpost, SUBMISSION.md text is the source)

Short description, sharpened: "Local decision and action memory in one Relate file. No server, no API key, no network. It answers what context matters, what breaks if this changes, and where memory is stale or contradicted, with a relationship path and an owner on every answer. Keyword search for 'edge gpu' finds 2 items. The graph finds 8 more, including the claim that contradicts the power budget the decision rests on."

Differentiation, sharpened for the 30-point criterion: lead with the Relate-only proof, not with "memory". State in the first lines that Relate is the only datastore, embedded, single file, multi-hop Cypher traversal, typed relationships, transactions, read-only opens. Then the flat-vs-graph number (2 vs 10, 8 graph-only). Then impact and health as the two questions no other gallery entry leads with. Then the zero-friction judge point: no API key needed at all, so the judges-supply-keys rule never applies to this entry.

Demo script, sharpened: keep the 90 second structure in SUBMISSION.md, but reorder the spoken lines so the first 10 seconds say "no server, no API key" and name the three questions. Spend the longest beat (0:46 to 1:06) on flat-vs-graph and the contradicted power-budget claim, because that is the 30-point criterion in one shot. Do the "Trace path" click on that claim on camera, the current draft video does not include that click. End on the terminal segment only if time allows, otherwise end on health, as the script already allows.

Screenshots, sharpened order for Devpost: 1) flat-vs-graph (04, the proof), 2) landing (01), 3) impact with owner table (03), 4) health warning (05), 5) judge preset 1 traced path (02), 6) terminal compare (07) and pytest (08). The 04b full-page shot exists because the graph-only list runs below the fold; use it if Devpost crops 04.

## Gaps that would hurt scoring, and status

- No vector or semantic search. Stated openly in README and SUBMISSION.md. Matching is word based. This is the biggest functionality gap against entries with hybrid retrieval, but adding it now, untested, would risk the 25-point functionality score more than it helps. Leave as is, state it plainly.
- MCP server not tested with a real agent client, only hand-written JSON-RPC over stdio. Do not claim a client test on Devpost. The CLI, UI and JSON API are all tested and demonstrated instead.
- Tested on Linux with Python 3.12 and relate-db 1.5.0 only. Judge quickstart is verified from a clean clone (34 passed), which covers the 15-point documentation score, but a macOS judge is the likely machine and has not been tested here.
- Demo store is small by design, 49 nodes and 104 relationships. Some gallery entries show much larger graphs. Do not inflate the store; the small size is the point (inspectable in minutes), and the copy should say so.
- Terminal screenshots 07 and 08 are captured command output rendered to an image, not a real terminal window. Acceptable for Devpost, but a real terminal capture would look better in the video. The draft video's final segment uses the same rendered text.
- The draft video has no voiceover and no cursor. It is a real browser recording with caption overlays, 99.5 seconds, under the 2 minute limit. A voiceover by Madhav, or a live re-record on his machine, would strengthen it, but the captioned draft is submittable as is.
