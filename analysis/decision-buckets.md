# Decision buckets: does Product vs Coordination/Fleet hold?

Source: the decision log in `PLAN.md` at the study-end commit `e0324546`
(tag `study-end-2026-08-19`), read row by row, decision and rationale. The current coding is in
`analysis/decision-buckets.tsv` and `analysis/decisions.tsv`. One coder.

**Short answer.** Two buckets hold. 98 of the 101 records fit cleanly into **Product (56)** or
**Coordination/Fleet (42)**. Three do not (D22, D24, D58), and they are better reported as a
named "other" line than given a bucket. Old group B, "process", is coordination done over time
(handing ideas and questions from one session to the next and to the operator) and merges into
Coordination/Fleet without strain.

---

## 1. The scheme as coded today

From the header of `analysis/decision-buckets.tsv`, with the counts from `analysis/decisions.tsv`:

| Code | Definition as written | Count |
| --- | --- | --- |
| A | coordination mechanism (claims, worktrees, board, landing, gate, ids, telemetry, commits) | 32 |
| B | fleet process and operator attention (triage, reporting, hygiene, supply chain) | 14 |
| C | CAD product / domain | 55 |
| | **total** (D1–D103; D82 and D87 do not exist) | **101** |

The current coding breaks its own definitions in three places:

- **D23** (the scope of the `done` gate) is coded B, but A's definition lists "gate".
- **D90** (user attention is the scarce resource; where questions are asked) is coded A, but
  B's definition lists "operator attention".
- **D39** is coded B and **D40** is coded C, yet both answer the same question (IDEA-114: where
  pure logic and its tests may live).

## 2. The rule used for the recode

- **Product (P).** The record changes the CAD application: its behaviour, data model, file
  formats, architecture, the tests of its own code, its dependencies, or its roadmap.
- **Coordination/Fleet (CF).** The record changes how agent sessions divide up work, claim it,
  hand it over, have it checked before it lands, land it, identify themselves, report to the
  operator, or get launched, routed and measured. This covers the shared files they work
  through (the board, the queues, the session and decision logs).
- **Other.** The record governs repository practice that would bind a lone developer in the
  same way and changes neither the product nor the fleet's protocol. It also covers a record
  that decides both equally.

Tie-break: ask "would this record exist if one agent did all the work in one long session?" If
not, it is CF. If it would and it is about the application, it is P.

## 3. Result

| Old → new | P | CF | Other |
| --- | --- | --- | --- |
| A (32) | – | 31 | 1 (D58) |
| B (14) | 1 (D39) | 11 | 2 (D22, D24) |
| C (55) | 55 | – | – |
| **Total 101** | **56** | **42** | **3** |

Only D39 crosses the Product line, and it was miscoded (§1). Every other hard case (⚑ below)
is torn between one bucket and "other", never between P and CF. The one exception is D58,
which genuinely covers both. In other words, the line between A and B was a line *inside*
coordination.

Per day, using the dates in `decisions.tsv`:

| Date | P | CF | Other |
| --- | --- | --- | --- |
| 05 Aug | 11 | 1 | 0 |
| 06 Aug | 8 | 6 | 2 |
| 07 Aug | 5 | 7 | 0 |
| 08 Aug | 10 | 7 | 1 |
| 09 Aug | 1 | 1 | 0 |
| **10 Aug** | 1 | **13** | 0 |
| 11 Aug | 2 | 5 | 0 |
| 12–18 Aug | 18 | 2 (D90, D103) | 0 |

Coordination/Fleet decisions came in **two waves**. There were 22 on 5–9 Aug: the shared-tree
rules, the idea queue, and the rules for commits and session identity, several of them already
enforced by `task.sh`. There were 18 on 10–11 Aug: the move to claims stored as git refs,
worktrees, landing and telemetry. Only **2** followed in the last seven days. A measurement is
cited by 28 of 42 CF records (67%) against 17 of 56 P records (30%). This uses the existing
`cites_measurement` keyword flag. An earlier decision is cited by 32 of 42 CF records (76%)
against 43 of 56 P records (77%), so that share is not a coordination trait.

## 4. Recoded table

⚑ marks a record that is hard to place; the alternative is given in the reason. Dates are those
in `decisions.tsv` (2026-08-dd).

| ID | Date | Was | Now | Reason |
| --- | --- | --- | --- | --- |
| D1 | 05 | C | P | Command framework and tool state machines in Rust: product architecture |
| D2 | 05 | C | P | Phase 0 foundations before features: product build order |
| D3 | 05 | C | P | Top-5 feature list: product scope |
| D4 | 05 | C | P | SubD rejected as substrate: geometry representation |
| D5 | 05 | C | P | Own B-rep kernel |
| D6 | 05 | C | P | BIM element model from Phase 0: data model |
| D7 | 05 | C | P | Kernel f64, renderer f32 |
| D8 | 05 | C | P | Georeferencing is a `Document` concern |
| D9 | 05 | C | P | Port `extrude.rs` test invariants, delete the module |
| D10 | 05 | C | P | `EntityId` lands with a frozen API; reorders 0.6 behind SETUP-2. Edits the task graph, but for a product reason |
| D11 | 05 | A | CF | 2–3 agents share one tree; interference is managed by scheduling |
| D12 | 05 | C | P | Prefer the design that needs no breaking change later (invariant 8). Its one fleet clause, "never … wider file ownership", is a limit, not the subject |
| D13 | 06 | B | CF | Triage pass over the shared idea queue; a "decide" outcome routes questions to the user |
| D14 | 06 | B | CF | Order of work inside a triage pass (repairs D13) |
| D15 | 06 | B | CF | "settled" status as the exit for answered user questions (repairs D13) |
| D16 | 06 | C | P | CPlane derived from a planar face |
| D17 | 06 | C | P | `EdgeUse.pcurve` stays `Option` |
| D18 | 06 | B | CF | Every session re-reports open questions to the user: the operator channel |
| D19 | 06 | C | P | `extrude_polygon` gains no holes parameter |
| D20 | 06 | C | P | No Layer entity |
| D21 | 06 | C | P | `topo/` tests may not depend on `kernel/ops`: structure of product tests |
| D22 | 06 | B | Other ⚑ | pnpm settings, a 3-day release-age floor, no `npx`: supply-chain policy. It limits the agents' tools, but it would bind a lone developer equally |
| D23 | 06 | B | CF ⚑ | Scope of the `done` gate, keyed to the files a task owns; a missing tool refuses. A lone developer would also need a gate (so Other is possible); CF because the gate is how the fleet admits work |
| D24 | 06 | B | Other ⚑ | `PLAN.md` cites code by `file#anchor`: documentation hygiene. Line-number drift would hit a lone author too |
| D25 | 06 | C | P | One product, two object kinds |
| D26 | 06 | C | P | Mark-and-sweep topological deletion |
| D27 | 06 | C | P | Names over a bounded FaceSet |
| D28 | 06 | A | CF | Stay single-tree; revisit at the fourth concurrent agent |
| D29 | 07 | C | P | A pure module never carries `wasm_bindgen` |
| D30 | 07 | C | P | `addExtrusion` footprint widens to f64 |
| D31 | 07 | A | CF | A row's `files:` entry declares intent to edit, not a reservation |
| D32 | 07 | B | CF ⚑ | Baseline moves to `BASELINE.md` and no row may name `PLAN.md` in its `files:`. The second half is a file-ownership rule; the first half is doc hygiene |
| D33 | 07 | A | CF | `raised-by` names a session, not an agent |
| D34 | 07 | B | CF | Idea rows carry corrections, and `done` finds the rows that need one |
| D35 | 07 | A | CF | Detached-worktree escape hatch for a blocked agent |
| D36 | 07 | B | CF | Length caps on the columns of the shared idea queue |
| D37 | 07 | A | CF | `claim` checks the owner string |
| D38 | 07 | C | P | CPlane and last point stay outside the undo ring |
| D39 | 07 | B | **P** | **Moved.** Tests inside a wasm32-gated module are compiled by nothing: decides where product tests may live. Same question as D40 |
| D40 | 07 | C | P | Pure logic stays out of wasm32-gated modules |
| D41 | 08 | B | CF | User caps process overhead: idea bar, prose caps, process rows off the board, file order as priority |
| D42 | 08 | B | CF | Idea queue archived, no standing triage, session log capped |
| D43 | 08 | C | P | Placement is relative to the level frame |
| D44 | 08 | C | P | Seed scene has one source, in Rust. "Gate" here is `crate/tests/gate.rs`, a product test |
| D45 | 08 | A | CF | Each session commits its own files in a shared tree |
| D46 | 08 | C | P | No browser test until 1.3: product test strategy |
| D47 | 08 | C | P | `ChordBudget` for tessellation |
| D48 | 08 | C | P | A drawn curve is session context and cannot be undone |
| D49 | 08 | C | P | Drawing tools author in model coordinates |
| D50 | 08 | C | P | ElementClass read from thickness and length |
| D51 | 08 | C | P | Encoding of the colour override |
| D52 | 08 | C | P | Right click is Enter |
| D53 | 08 | A | CF | `claim` refuses an owner naming nobody |
| D54 | 08 | A | CF | Commit by pathspec, because the git index is shared |
| D55 | 08 | B | CF | Triage passes run only on Fable-family models: assigns a fleet role to a model |
| D56 | 08 | A | CF | D54's exception for the `done` marker |
| D57 | 08 | C | P | Selection set lives in app state |
| D58 | 08 | A | Other ⚑ | Tracks `PERSISTENCE.md` (a product design record) and `opencode.json` (the agents' git-permission config). Genuinely both |
| D59 | 09 | A | CF | Commit helper refuses paths that another session's claim holds |
| D60 | 09 | C | P | Rhino gesture map |
| D61 | 10 | C | P | Shift is pan-and-extend |
| D62 | 10 | A | CF | Migrate to per-agent workspaces, ref claims and branch landing |
| D63 | 10 | A | CF | Board remote is a bare sibling repo |
| D64 | 10 | A | CF | Rebase and fast-forward landing |
| D65 | 10 | A | CF | Lander re-runs the gate after rebase; compare-and-swap ref update |
| D66 | 10 | A | CF | `files:` overlap lint survives |
| D67 | 10 | A | CF | Ids allocated by ref-CAS |
| D68 | 10 | A | CF | One session write-up per file |
| D69 | 10 | A | CF | Task and idea queues as one-row files |
| D70 | 10 | A | CF | Board order derived from the dependency graph |
| D71 | 10 | A | CF | Per-task briefs move to `PLAN.d/` |
| D72 | 10 | A | CF | Decision numbers are minted |
| D73 | 10 | A | CF | Claims as create-only refs on the board |
| D74 | 10 | A | CF | Session refs on the board |
| D75 | 11 | A | CF | One worktree and build cache per agent |
| D76 | 11 | A | CF | Per-session telemetry. Clearly CF, but also this study's own instrument (§5) |
| D77 | 11 | A | CF | Gate and land events as board refs; the 10-agent soak. Same note as D76 |
| D78 | 11 | A | CF | Stage D not built; landing queue deferred |
| D79 | 11 | A | CF ⚑ | `sccache` machine-locally, plus staggered fleet launches. Build tooling (so Other is possible); CF because it pays D75's per-worktree cache cost |
| D80 | 11 | C | P | `ToolContext::selected_curves` |
| D81 | 11 | C | P | Cargo workspace split into kernel and wasm crates |
| D83 | 12 | C | P | Named-CPlane store derived from levels |
| D84 | 12 | C | P | Which boolean subtract cases are accepted |
| D85 | 12 | C | P | Stored named frames and their wire format |
| D86 | 13 | C | P | `FaceRole::Boolean` |
| D88 | 13 | C | P | Imported terrain Site minted AUTHORED |
| D89 | 14 | C | P | GeoTIFF codec deferred; the reason is D22's quarantine applied to a product dependency |
| D90 | 14 | A | CF | Flat-rate seat; user attention is the scarce resource; where questions are asked |
| D91 | 15 | C | P ⚑ | Perf-capture harness lives in its own repo. Product performance tooling, but motivated by D22 and flaky CI, so Other is possible |
| D92 | 15 | C | P | `cp` aliases to Copy |
| D93 | 15 | C | P | `e` aliases to Delete |
| D94 | 15 | C | P | Terrain-import report shown as the prompt message |
| D95 | 16 | C | P | BIMvision is the named IFC consumer |
| D96 | 16 | C | P | Paper space is a typed frame |
| D97 | 14 | C | P | Heightfield samples are absolute z |
| D98 | 16 | C | P | Unit readout in the viewport legend (its rationale cites D90 only for when the question was asked) |
| D99 | 16 | C | P | wasm32-only address-space contract |
| D100 | 17 | C | P | Heightfields anchored at the origin |
| D101 | 18 | C | P | Rendering ambition |
| D102 | 18 | C | P | Long-term ambition. "AGENTIC" is a *product* pillar (every change to the model can be written as a typed command that LLM front ends compile to), not the fleet |
| D103 | 18 | A | CF | `task.sh` split rejected on measured churn and collisions: upkeep of the coordination tool |

## 5. Recommendation

**Use two buckets, Product and Coordination/Fleet, and list the 3 others by ID.** None of the
candidate third categories earns a bucket of its own:

| Candidate | Records whose *subject* it is | Why it is not a bucket |
| --- | --- | --- |
| Process / tooling | D22, D23, D24, D58, D79, D91, D103 (7) | Four of the seven have a clear home under the rule; the other three are the "other" line |
| Telemetry / measurement | D76, D77 (2) | Both are fleet mechanisms (refs on the board). The real issue is method, not topic: the instrument is itself a decision inside the corpus it measures. Say so in §4 of the paper ("How we observed it") |
| Operator / human | D18, D90 (+ D41, D42 as caps the user imposed) | By topic these are fleet records. "User-directed" is a property that cuts across every bucket (about 48 records name the user as ordering, choosing or accepting), so it belongs in a column, not a bucket |
| Supply chain | D22 (1) | D46, D89, D91 and D99 apply it to product choices; only D22 is *about* it |

## 6. The user-directed flag

`scripts/decision_timeline.py:114` matches only "user-directed" in
the rationale, which flags 28 records. About 48 name the user as ordering, choosing or
accepting, including D41 (said in its decision text), D62, D76–D79, D90–D93, D95, D101 and D102.
Any "user-directed" share therefore undercounts.
