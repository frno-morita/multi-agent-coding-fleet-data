# Author-written checks

## Repeat them

```
bash checks/kit/run.sh
```

This repeats the checks behind Tables 8 and 9 of the paper and prints one line per row of the tables: the result in the paper, the result of this run, and whether they are the same. It needs git, Python 3.9 or later, and Rust (the paper used 1.97.1). It fetches the study repository at the study-end commit and the Rust crates pinned in the lock files, works in a new folder of about 1.3 GB, and takes a few minutes. `--help` lists the options.

On 16 December 2026 all 20 rows came out as in the paper, on the machine on which the checks were written. We have not run it on another machine or operating system.

Three things differ from the original run:

- The two importers get 10 seconds of random input each, and not 60. `--fuzz-seconds 60` restores the original time.
- The crash in the tessellation is triggered by a program written for this kit, `kit/outside-grid`. The paper's figure for how often the fleet's tests had run the lines at fault comes from the coverage log in `A5` and is not repeated.
- The fleet's own test suite is run only with `--tests`.

## The original run

Run on 2 and 3 December 2026 against the study-end commit `e0324546`, on an Apple M4 Pro with rustc 1.97.1. The authors wrote these checks with the assistance of LLM agents, which the paper declares. A folder ending in `-review` holds the second pass over the same question.

| Folder | What was checked |
| --- | --- |
| `A1`, `A1-review` | The fleet's own gate, run again: tests, lints, self-test, forced completions, and the record of the CI server |
| `A2`, `A2-review` | Geometry against closed forms: solids, 300 random walls, openings, sections, contours, and refusals of bad input |
| `A3`, `A3-review` | The exported files (IFC, DXF, glTF, OBJ, STL), read back with separate parsers |
| `A4`, `A4-review` | Scripted runs without the interface, the WebAssembly build, documented features against the command registry, and coordinates far from the origin |
| `A5`, `A5-review` | Test coverage, fuzzing of the importers, and the cost of mutation testing |
| `baseline.log` | The full test suite at the study-end commit |

Apart from `kit`, the scripts are records of what was run: they expect the folder layout of the original run, which is written as `/work`. The definition of the IFC quantity set that `A2-review` compares with is published by buildingSMART and is not included.
