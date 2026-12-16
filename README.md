# Hardening a Multi-Agent Coding Fleet: data and scripts

The data behind the paper *Hardening a Multi-Agent Coding Fleet* by Fredrik Nordlund and Nils Jörgensen: the telemetry of 611 agent sessions, the coded decision records, the derived tables, the scripts that produce the tables and figures, and the logs of the author-written checks.

The application and the coordination layer that the sessions built are in a separate repository, [frno-morita/3d-cad-demo](https://github.com/frno-morita/3d-cad-demo), tagged `study-end-2026-08-19`.

## Contents

| Path | What it is |
| --- | --- |
| `analysis/corpus.tsv` | The corpus: one row per session, 611 rows. `origin` says whether the session stored the row itself (582) or we recovered it (29); `split_source` says the same of its time split |
| `analysis/missing-sessions/` | The recovered rows, including the 53 sessions that the paper reports only as a check, and how they were recovered |
| `stats-all.tsv` | The authors' telemetry export, cut at 19 August 2026: 583 rows, of which one is excluded from the corpus (see below) |
| `analysis/decisions.tsv`, `decision-*.tsv`, `decision-buckets.md` | The 101 decision records with their dates and subjects, the citations between them, and the reasons for the coding |
| `analysis/telemetry-summary.tsv`, `draft-recheck.tsv` | The numbers that the paper quotes |
| `analysis/recount/` | Commits, lines, tests, completions and capabilities at the study-end commit, and the 97 gate and landing events of the trial that survive |
| `checks/` | Scripts, outputs and logs of the author-written checks. `checks/kit/run.sh` repeats those behind Tables 8 and 9 |
| `scripts/` | The scripts behind every table and figure |

Appendix C of the paper defines the fields of a session row. Times are in UTC, durations in seconds, and `-` means that no value was recorded.

## The excluded row

`stats-all.tsv` has one row that is not in the corpus: session `ses_fe6851689ffe…` of 19 August 2026. Of the rows that sessions stored themselves, the corpus takes those that were in the study repository at the study-end commit, and this one was added on 27 August. The session ran an ad hoc benchmark, changed no files and belonged to no task; 3.6 of its 3.8 hours were idle. With it included, the share of time spent waiting on the operator after the question-placement rule would be 6.6% and not 6.7%, and the idle share 13.4% and not 11.1%.

## Running the scripts

The session rows and the history are read from the study repository, which goes in `code/northern-lights`:

```
git clone https://github.com/frno-morita/3d-cad-demo.git code/northern-lights
git -C code/northern-lights checkout study-end-2026-08-19
pip install -r scripts/requirements.txt

python scripts/build_corpus.py                        # analysis/corpus.tsv
python scripts/draft_recheck.py                       # analysis/draft-recheck.tsv
python scripts/telemetry_summary.py                   # analysis/telemetry-summary.tsv
python scripts/make_figures.py --cmap lipari_r        # figures/
sh scripts/recount/run_all.sh                         # analysis/recount/
```

`build_corpus.py`, `draft_recheck.py` and the recount need only Python 3.9 or later and git.

The checks of the application's output need nothing from the steps above. They fetch the study repository, build it, and compare each result with Tables 8 and 9 (see [`checks/`](checks/README.md)):

```
bash checks/kit/run.sh
```

## What is not here

- **Message content.** It was never exported. A row holds numbers, identifiers and the title of the session.
- **Anything from after the study.** The authors' export has 910 rows and runs to 17 September 2026; the 327 rows from after 19 August are left out, as are the logs of later runs of the CI server.
- **Seven sessions from before the first commit**, which are not part of the study.
- **Audits of earlier drafts of the paper.** Where a table still compares a count with "an earlier draft" or "a second count", it refers to these.

Local folder names are replaced by `/work`. `SHA256SUMS` covers the files as published.

## License

Code (`scripts/`, and the scripts and Rust programs in `checks/`): Apache License 2.0, see `LICENSE`. Everything else: Creative Commons Attribution 4.0, see `LICENSE-DATA.md`.
