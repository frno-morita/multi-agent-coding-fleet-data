# Trial sessions that the stored telemetry lacks

The corpus of 582 sessions was collected on two machines, and not equally on both. This folder holds the rows that were left out, in the columns of `stats-all.tsv`. `scripts/build_corpus.py` adds the 29 early sessions and the 31 time splits to the stored rows, which gives `analysis/corpus.tsv`, the corpus of the paper.

- `collect.sh`: runs the study's own collector, as it was at the study-end commit, on the sessions without a row. Only the selection of sessions is changed.
- `mac/missing.tsv`: 56 main sessions from the Mac, 5 to 17 August 2026.
- `mac/timesplit.tsv`: 31 sessions of 13 August that are in the corpus without a time split, derived again. The collector first withheld the split because Kimi K3's tool calls were very short. The fleet lowered that threshold on 14 August (TOOL-162) and refreshed the rows on the other machine only.
- `mac/timesplit-at-cut.tsv`: the splits of the same 31 sessions, but cut at the moment the stored row was cut (`split_at_cut.py`). The corpus uses these, so wall time stays as stored.
- `mac/days.tsv`: main sessions per start day (UTC), in the corpus and missing.

**Left out of the study:** 7 more sessions on the Mac, which started before the repository's first commit (5 August 2026, 14:04 +02:00, which is 12:04 UTC). The authors decided this on 16 December 2026. They are not in this package; `mac/days.tsv` still counts them.

The same for the Steam Machine, run there on a copy of its database backup of 22 August:

- `linux/missing.tsv`: 26 main sessions, 14 to 18 August 2026.
- `linux/timesplit.tsv`: 3 sessions of 14 August without a time split.
- `linux/days.tsv`: typed in from that run's printed table.

With the 7 left out, 82 sessions remain. The 29 that started by 10 August join the corpus (the authors, 16 December 2026), which gives 611. The other 53 are left out of the main figures and reported separately, as a check on all 664 (same decision).

## What the 53 sessions did

Established on 16 December 2026 from counts of tool calls, commit titles and completion markers; no message content was read.

| Group | Sessions |
| --- | --- |
| Changed no files, and made at most 25 tool calls | 28 |
| Contributed work that is in the repository | about 10 |
| Changed something, with no result that could be traced | about 15 |

The ten: three on the Mac whose commit commands carry the title of a commit in the history (`64a4eb19`, `e35885f2`, `c9a2321f`); four on the Steam Machine matched by session id or by being the only session open (TOOL-190 `2773b626`, TOOL-352 `cb86d4a6`, the autostart fix `fea513e2`, and the recovery run that closed TOOL-302); one likely (TOOL-99, 12 August); and two whose work another session finished (TOOL-142 and TOOL-333).

They stay out of the main figures as a group, because they are measured up to their last event and not up to a cut. `scripts/draft_recheck.py` reports the main results with them included (rows "check: …").

## Notes

`done_refusals` is `-` throughout, because the script reads no board.

Check, 16 December 2026: for all 58 Mac sessions that are in the corpus, the tool calls in the database up to the row's cut time match the stored count to within one. Derived again, those rows come out longer, because the original rows were cut before the session's last turns.
