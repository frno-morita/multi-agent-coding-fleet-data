#!/bin/sh
# Rebuild every table in analysis/recount/ from the study repository.
#
# Run from the repository root, with the submodule checked out:
#     git submodule update --init
#     sh scripts/recount/run_all.sh
#
# Needs only git and the system python3 (3.9 or later, standard library only).
# The executed-test figures come from the committed cargo log in
# analysis/recount/raw/; to re-measure them, see README.md in analysis/recount/.
set -eu
for s in activity loc growth tests capabilities declared_files; do
    echo "== $s"
    python3 "scripts/recount/$s.py"
done
