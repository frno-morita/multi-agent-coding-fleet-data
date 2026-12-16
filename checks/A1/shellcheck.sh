#!/bin/bash
# Run shellcheck over scripts/*.sh at the tag (read-only), as CI's scripts job does.
R=/work/study-end
O=/work/probes/A1
cd "$R" || exit 9
shellcheck --version > "$O/shellcheck.log"
shellcheck scripts/*.sh >> "$O/shellcheck.log" 2>&1
echo "## exit $?" >> "$O/shellcheck.log"
shellcheck -f gcc scripts/*.sh 2>/dev/null | sed -E 's/.*\[(SC[0-9]+)\]$/\1/' | sort | uniq -c > "$O/shellcheck-codes.txt"
shellcheck -f gcc scripts/*.sh 2>/dev/null | cut -d: -f1,4 | sort | uniq -c > "$O/shellcheck-by-file.txt"
