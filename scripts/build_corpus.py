#!/usr/bin/env python3
"""Build the session corpus of the paper: analysis/corpus.tsv, 611 rows.

    python scripts/build_corpus.py [--repo code/northern-lights]

The rows come from two places (see analysis/missing-sessions/README.md):

  recorded    the 582 rows in the study repository at the study-end commit;
  recovered   29 sessions from the repository's first commit to 10 August that ran on the second
              machine, where the collector was never run over finished sessions. The 165 recorded
              rows of those days were derived afterwards in the same way.

For 31 recorded rows of 13 August the collector had withheld the time split; it is filled in here from
the session database, cut at the moment the row was cut (column ``split_source``). The 53 sessions from
12 August on that never stored a row are not in the corpus; draft_recheck.py reports them as a check.
"""

from __future__ import annotations

import argparse
import csv
import io
import subprocess
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MISSING = ROOT / "analysis" / "missing-sessions"
OUTPUT = ROOT / "analysis" / "corpus.tsv"
STUDY_END = "e0324546"
FIRST_COMMIT = "2026-08-05T12:04:44Z"   # d2836004, the first commit of the study repository
RECOVERED_UNTIL = "2026-08-11"           # sessions from this day on were to store their own row
SPLIT = ["llm_active_s", "tool_s", "tool_question_s", "stall_s", "stall_n"]


def read_tsv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t", quoting=csv.QUOTE_NONE))


def recorded_rows(repo: Path) -> list[dict]:
    """The rows at the study-end commit, whatever is checked out."""
    tar = subprocess.run(["git", "-C", str(repo), "archive", STUDY_END, ".aurora/stats.d"],
                         capture_output=True, check=True).stdout
    rows = []
    with tarfile.open(fileobj=io.BytesIO(tar)) as archive:
        for member in archive.getmembers():
            if member.name.endswith(".tsv"):
                text = archive.extractfile(member).read().decode("utf-8")
                rows.append(dict(line.split("\t", 1) for line in text.splitlines() if "\t" in line))
    return rows


def late_rows() -> list[dict]:
    """The 53 sessions from 12 August on without a row, from both machines."""
    rows = read_tsv(MISSING / "mac" / "missing.tsv") + read_tsv(MISSING / "linux" / "missing.tsv")
    return [r for r in rows if r["started"] >= RECOVERED_UNTIL]


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--repo", default=str(ROOT / "code" / "northern-lights"))
    args = parser.parse_args(argv)

    early = [r for r in read_tsv(MISSING / "mac" / "missing.tsv") if FIRST_COMMIT <= r["started"] < RECOVERED_UNTIL]
    fields = [f for f in read_tsv(MISSING / "mac" / "missing.tsv")[0]]
    splits = {r["session"]: r for r in read_tsv(MISSING / "mac" / "timesplit-at-cut.tsv")}
    recorded = recorded_rows(Path(args.repo))

    out = []
    for row in recorded:
        row = {f: row.get(f, "-") for f in fields} | {"origin": "recorded", "split_source": "recorded"}
        if row["tool_s"] == "-":
            row["split_source"] = "-"
            if row["session"] in splits:
                found = splits[row["session"]]
                if found["wall_s"] != row["wall_s"]:
                    sys.exit(f"{row['session']}: wall time differs from the stored row")
                row |= {f: found[f] for f in SPLIT} | {"split_source": "recovered"}
        out.append(row)
    for row in early:
        # session_kind exists from 14 August only; blank, as in the other rows of these days
        out.append(row | {"session_kind": "-", "origin": "recovered", "split_source": "recorded"})
    out.sort(key=lambda r: (r["started"], r["session"]))
    if len({r["session"] for r in out}) != len(out):
        sys.exit("a session appears twice")

    with OUTPUT.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, [*fields, "origin", "split_source"], delimiter="\t", lineterminator="\n",
                                quoting=csv.QUOTE_NONE, quotechar=None)
        writer.writeheader()
        writer.writerows(out)
    print(f"wrote {OUTPUT.relative_to(ROOT)}: {len(recorded)} recorded + {len(early)} recovered = {len(out)} rows; "
          f"{sum(r['split_source'] == 'recovered' for r in out)} splits filled in, "
          f"{sum(r['split_source'] == '-' for r in out)} rows without one")


if __name__ == "__main__":
    main()
