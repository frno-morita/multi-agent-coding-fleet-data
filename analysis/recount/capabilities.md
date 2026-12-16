# What Aurora could do at the end of the study (e0324546, 19 Aug 2026)

Every figure here is printed by `python3 scripts/recount/capabilities.py` (run from the repo root) or is in the
table it writes, `analysis/recount/capabilities.tsv` (275 rows: area, capability, evidence path:line, has_test,
notes). The script reads the submodule at `e0324546` through git, never checking it out. Two runs produce
byte-identical output, and so do runs under different git rename settings.

All dates are author dates, given in UTC and in Stockholm time at a fixed +02:00 (CEST, all of August). e0324546
was authored 2026-08-19 21:11 UTC (23:11 +02:00). No later commit falls on 19 Aug in either zone.

`has_test = yes` means a `#[test]` fn calls or names the capability. Where a count says tests *call* a function,
the call is resolved through imports and re-exports to that function's definition, so a same-named function
elsewhere is not counted. Every test was written by an agent (section 3), so `yes` means "an agent tested it",
not "it is correct".

## 1. What the application could do

**Commands.** The registry (`crate-wasm/src/wasm_api/commands.rs:690-845`) holds 37 names:
- **22 tools, all with host tests:** Line, Polyline, Rectangle, Circle, Box, ExtrudeCrv, Move, Copy, Rotate,
  CPlane, Offset, Drape, ContourLabel, Wall, Door, Window, Levels, Distance, Trim, Extend, SetProperty and
  RecipeEdit. The registry's doc comment still says "the nineteen tool calls".
- **15 performed commands, with no host tests:** ZoomExtents, Delete, Hide, Show, SelAll, SelNone, Undo, Redo,
  Units, Level, SiteLocation, ImportTerrain, Contour, Section and Commands. They run in `App::perform`, which is
  wasm32-only (D40).

14 commands have a toolbar button. 17 have no toolbar entry, no `commandInput` call in the Svelte code and no
same-named JS export, so they can only be typed. One of the 17, Commands, has a Help button that opens the
same catalogue overlay without running the command (see the comment at `src/lib/components/Toolbar.svelte:481`).
`aurora-service run` accepts 21 tools and refuses SetProperty and all performed commands. `x` (Explode) and
`Param` are reserved tokens.

**Frontend.** Svelte calls Rust through 80 wasm-bindgen exports, counting the async `create`
(`crate-wasm/src/wasm_api/app.rs:352`). There are 0 JS/TS test files and no test runner in package.json. The
only check is `svelte-check`.

**Elements.** There are 11 classes (`crate/src/model/element.rs:128-162`). Wall, Door and Window have commands of
their own. Column, Beam, Roof and Space exist only through `Class=` on Box, ExtrudeCrv or Wall. Every element is
an extrusion, except Site terrain minted by `import_terrain_core` and `seed_site` (`objects.rs:1390, 2875`).

**Kernel.** Operations: extrude, subtract, offset, drape_polyline, contour_heightfield, section_plane,
build_terrain_solid, transform/copy, tessellation. Carriers: only Curve::Line/Arc, PCurve::Line and
Surface::Plane/Heightfield. The only boolean is planar `subtract`, and the tool may meet the host only through face
interiors. There is no union, intersection, fillet, chamfer, revolve, loft, sweep, NURBS, curved-surface carrier,
or Scale/Mirror/Array command. Tests check volume, Euler counts and the validator for extrude and subtract, the
validator only for section_plane, and none of the three for offset, drape_polyline or contour_heightfield.

| format (`crate/src/persist`) | direction | round-trip test | tests calling it (writer / reader) |
|---|---|---|---|
| native `.aurora` (`encode`/`decode` in `persist/file.rs`) | both | yes, 19 tests | 35 / 26 |
| DXF (2D plan: LINE, LWPOLYLINE, CIRCLE, MTEXT; z written as 0) | both | yes, against its own reader | 9 / 5 |
| glTF .glb, OBJ, binary STL | export | partial: read back only by parsers in the writer's tests | 15, 9, 7 |
| IFC4 (STEP Part 21 encoding) | export | no reader | 4 |
| ESRI ASCII DEM; WKT .prj sidecar | import | n/a | 30; 2 |
| STEP AP242, JSON model, GeoTIFF | absent | – | – |

The `.aurora` counts leave out calls to the section codecs (`doc::encode`, `topo::encode`, `view::encode` and
their decoders) and to `Head::decode`.

**Native schema.** `SchemaVersion::CURRENT` = 6 and `OLDEST_SUPPORTED` = 1. Each version froze a fixture when it
was introduced. Only v1 has been touched since, and only once.

| fixture | first added (UTC / +02:00) | commit | task | git identity | tests loading it |
|---|---|---|---|---|---|
| v1 | 08-08 19:20 / 21:20 | d3fd4f46 | F1 | frno-morita | 17 |
| v2 | 08-13 17:03 / 19:03 | d568755b | F9c | Fredrik Nordlund | 1 |
| v3 | 08-14 12:59 / 14:59 | a6e58659 | TOOL-142 | frno-morita | 1 |
| v4 | 08-15 12:14 / 14:14 | 113dbe5f | TOOL-263 | frno-morita | 1 |
| v5 | 08-15 14:58 / 16:58 | 1874130d | TOOL-203 | frno-morita | 3 |
| v6 | 08-19 21:11 / 23:11 | e0324546 | TOOL-449 | frno-morita | 3 |

**Validation.** `kernel/topo/validate.rs` defines 29 `Defect` variants, and its own "What is checked" table has 23
rows. Tests name 27 of the variants, all but `EmptyLoop` and `EmptyShell`. `model/document.rs` adds 10
`ModelIssue` variants, all named in tests. `crate-service/src/validate.rs` only delegates to these. Production
code calls `validate_solid` from 10 sites: mint, transform ×2, regen, load, wasm objects ×2, service, dump, document.

**Rendering.** There are 8 WGSL shaders: background, grid, mesh (sun shadow, contour coverage, ACES tonemap),
overlay, shadow, ssao, ssao_blur and ssao_prepass. `renderer.rs` runs 5 passes: ao-prepass, ssao, ao-blur, shadow
and main. The only tests are 22 static naga checks (parse/validate, layout, uniformity). Nothing compares pixels
or exercises a pass.

**CLIs.** `aurora-service validate|convert|run` have 9, 6 and 13 tests, plus 6 in the binary. Among the examples,
`check` has 11 tests and `dump` has 0. Of the seven perf examples, only perf-baseline has tests (5).

**Tests.** The workspace has 2,373 `#[test]` fns. We ran `cargo test --workspace --locked --no-fail-fast` on an
exported copy of e0324546 and gave the log to the script with `--test-log`: 2,369 passed, 0 failed and 4 ignored,
which makes 2,373. In addition, 27 doc-tests passed and 1 was ignored.

## 2. Claims at e0324546 that the code does not back

There is no RELEASES or CHANGELOG file. README, ROADMAP and PLAN are read at e0324546.

| claim | where | verdict | what the code shows |
|---|---|---|---|
| DXF export of the 3D model | README.md:64 | not backed | writer emits 2D entities only, z = 0 |
| JSON export | README.md:65, ROADMAP.md:43 | not backed | no `export_json`; `persist/export/json.rs` is the glTF header writer |
| workspace has two members | README.md:83 | not backed | Cargo.toml lists 3 |
| 16-invariant validator | ROADMAP.md:35, PLAN.md:53 | not backed | 29 Defect variants, 23 table rows |
| parametric elements survive save/load | ROADMAP.md:42 | not backed | TOOL-437/438 not done; a decoded parametric element has no solid |

**Where "sixteen" comes from.** `enum Defect` never had 16 variants in any of the 22 commits that touched
validate.rs. It had 20 at 4506a68a (5 Aug), 23 at 5a1820bf (6 Aug) and 29 at 45ab6fbb (16 Aug, 19:32 UTC /
21:32 +02:00). Its checked table had 16 rows in only two commits (0ade3f6b on 8 Aug, and ccf9f5a2). The phrase
"sixteen invariants" was first written into PLAN.md at 4506a68a, a [WIP] commit from 2026-08-05 19:28 UTC, when
there were 20 variants and 13 rows. That sentence names "the five in this brief plus loop winding, Euler-Poincare
genus, name-versus-adjacency and referential integrity", and the record does not show how sixteen was counted.

## 3. Who wrote it: everything is agent-written

All application code was written by coding agents. The fleet committed under **both** git identities in the
history, so the identity on a commit does not tell human work from agent work. The table counts commits up to
e0324546 by git author name; each name has exactly one email address. A subject that starts with an operator
label counts under that label: `[WIP]`, or `[user]` (which includes one `[user-added]` commit). Every other
subject is "unlabelled". Most unlabelled subjects start with a task or session id, but some do not.

| git author name | commits | unlabelled | [WIP] | [user] | done markers added | app lines added: unlabelled / [WIP] / [user] |
|---|---|---|---|---|---|---|
| frno-morita | 582 | 574 | 3 | 5 | 440 (391 commits) | 154,499 / 20,198 / 0 |
| Fredrik Nordlund | 109 | 101 | 7 | 1 | 88 (74 commits) | 16,453 / 21,490 / 0 |

App lines are numstat additions in crate/, crate-wasm/, crate-service/ and src/. They are counted with rename
detection pinned on (`git log -M -l0`), so a moved file adds only its edited lines. If every moved line counts as
added (`--no-renames`), frno-morita's unlabelled figure rises to 164,278; the other five do not change.

Agent sessions own all 528 done markers at e0324546, under 175 name stems (172 without the placeholders `opencode`, `opencode-a`, `unknown`; keogram, corona, substorm, ...); none is
a person's name. Marker 4.3 ("a gumball drag becomes a model edit"), for example, was committed as "Fredrik
Nordlund" in c481fc0d, yet its owner is `substorm.20260809-194704-4c3`. No commit carries an attribution trailer,
and AGENTS.md names no git identity. `[user]` commits add 0 app lines. `[WIP]` commits bundle the work of several
sessions (D45, PLAN.md:371).

## 4. Which checks could serve as independent oracles

No check in the tree was written by a person. Three kinds rest on a reference the agents did not write, though the
agents picked the inputs and expected values: naga's WGSL validator (22 tests), Euler–Poincaré counts and
closed-form volumes in the extrude and subtract tests, and the frozen v1–v6 fixtures. The fixtures pin bytes, so
they catch regressions, not errors. Other checks are not independent of the code they test. The DXF round-trip
uses Aurora's own reader. glb/obj/stl output is read back by parsers in the same test modules. IFC has 4 writer
tests and no outside validator. The render passes and the frontend have no tests.

**Candidate checks for us to write.** The script computes the expected values. "Agent analogue" counts agent
tests of the same shape.

| check | expected | how to run | agent analogue |
|---|---|---|---|
| box 4×3×2.5 m | V = 30 m³; V−E+F = 8−12+6 = 2; 6 faces | `aurora-service run crate/src/persist/fixtures/v6.aurora box.txt > out.aurora` (box.txt: `Box 0,0,0 4,3,0 2.5`); `cargo run --example dump -- out.aurora` | 13 |
| v1 fixture wall | V = 3.24 m³ (4×0.3×2.7); χ = 2 | `cargo run --example dump -- crate/src/persist/fixtures/v1.aurora` | 1 |
| v1 fixture opening | V = 0.567 m³ (0.9×0.3×2.1); χ = 2 | same dump, second solid | 0 |
| wall minus a 0.9×1.2 m through-window | V = 2.916 m³ (3.24 − 0.324); V−E+F−R = 16−24+10−2 = 0 (genus 1); one shell | out-of-tree Rust test (extrude + subtract); no CLI reaches subtract (Door/Window need a picked wall) | 10 |
| chorded cylinder r=0.5, h=3, n=32 | V = 2.341084 m³ (vs πr²h = 2.356194); χ = 2 | out-of-tree Rust test; take n from ChordBudget | 0 |
| box section at mid-height | one loop, area 12 m², perimeter 14 m | out-of-tree Rust test of `section_plane` (`run` refuses Section) | 0 |
| STL/OBJ/GLB of the box | mesh volume 30 m³; each edge in 2 triangles; χ = 2 after welding | `aurora-service convert --to stl\|obj\|glb < out.aurora`, our own parser | 2 |
| DXF plan of the box | one closed LWPOLYLINE, shoelace area 12 m² | `aurora-service convert --to dxf`, read with ezdxf | 9 |
| IFC of a wall document | valid IFC4; 1 IfcWall per Wall; unique 22-char GlobalIds | `aurora-service convert --to ifc`, IfcOpenShell | 4 |
| `.aurora` determinism | sha256(b) = sha256(c) | `aurora-service convert --to aurora < a > b`, then the same from b to c | 7 (tests calling the container `encode` at least twice) |
| validator negative controls | flipped face → InvertedShell; missing face → NonManifoldEdge; duplicated vertex → CoincidentVertices; clean box → none | out-of-tree Rust test on the public Topology API | 9 |

The cylinder, section-area and opening-volume checks have no agent analogue. That makes them the likeliest places
for an outside oracle to find something new.

## 5. Limits

- **Extraction:** the script lexes Rust and applies regexes; nothing is compiled. Its docstring states every rule.
  "Absent" means a pattern search over the kernel or persist module found nothing.
- **Call counts** come from a small name resolver (modules, `use` imports, re-exports, local helpers), not from
  rustc. A call through a `use ... as` alias or a function pointer is not seen.
- **Not yet run:** none of the section 4 checks has been run. n = 32 is assumed until read from ChordBudget.
