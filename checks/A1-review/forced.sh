#!/bin/bash
# Count done markers and forced ones at the tag extract (read-only).
D=/work/study-end/.aurora/done
echo "markers: $(find "$D" -type f | wc -l)"
echo "forced:  $(grep -l '^forced: yes' -r "$D" | wc -l)"
grep -h '^forced_failure:' -r "$D" | sort | uniq -c
