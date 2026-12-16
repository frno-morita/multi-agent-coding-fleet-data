# Recount of what the fleet produced

Every table here is written by a script in `scripts/recount/`, which states its rules in its docstring. `sh scripts/recount/run_all.sh` rebuilds them all from the study repository.

| Figure at the study-end commit `e0324546` | Value | Table |
| --- | --- | --- |
| Commits, 5 to 19 August 2026 | 691 | `commits-by-day.tsv`, `activity-summary.tsv` |
| Rust lines | 182,346 in 157 files: 92,166 production, 85,585 tests, 4,595 examples and benchmarks | `loc-headlines.tsv`, `loc-by-file.tsv` |
| Orchestration shell | 22,306 lines in 10 scripts | `loc-by-component.tsv` |
| `#[test]` functions | 2,373 | `tests-static.tsv`, `tests-summary.tsv` |
| `cargo test --workspace` | 2,396 passed, 0 failed, 5 ignored | `tests-executed.tsv`, `raw/` |
| Completion markers | 528, of which 25 were forced past a failing gate | `completions-by-day.tsv` |

Other tables: `gate-legs.tsv` (what the gate ran), `selftest-summary.tsv` (checks of the coordination layer), `declared-*.tsv` (declared files against changed files), and `capabilities.md` with `capabilities.tsv` (what the application could do).

Rows named `draft-*` or `check:*` compare a count with an earlier draft of the paper or with a second count. They are kept because the scripts print them.
