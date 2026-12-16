# Author-written checks

Run on 2 and 3 December 2026 against the study-end commit `e0324546`, on an Apple M4 Pro with rustc 1.97.1. The authors wrote these checks with the assistance of LLM agents, which the paper declares. A folder ending in `-review` holds the second pass over the same question.

| Folder | What was checked |
| --- | --- |
| `A1`, `A1-review` | The fleet's own gate, run again: tests, lints, self-test, forced completions, and the record of the CI server |
| `A2`, `A2-review` | Geometry against closed forms: solids, 300 random walls, openings, sections, contours, and refusals of bad input |
| `A3`, `A3-review` | The exported files (IFC, DXF, glTF, OBJ, STL), read back with separate parsers |
| `A4`, `A4-review` | Scripted runs without the interface, the WebAssembly build, documented features against the command registry, and coordinates far from the origin |
| `A5`, `A5-review` | Test coverage, fuzzing of the importers, and the cost of mutation testing |
| `baseline.log` | The full test suite at the study-end commit |

The scripts are records of what was run, and not a ready-made kit: they expect the folder layout of the original run, which is written as `/work`. The definition of the IFC quantity set that `A2-review` compares with is published by buildingSMART and is not included.
