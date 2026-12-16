#!/bin/bash
# Compare per-test outcome lines of the kernel unit-test binary between the
# baseline log (lines 89..2279) and the re-execution log. Order is not
# deterministic under parallel libtest, so both are sorted.
S=/work
O=$S/probes/A1
sed -n '89,2279p' "$S/baseline.log" | grep -E '^test .* \.\.\. ' | sort > "$O/kernel_lib.base.sorted"
grep -E '^test .* \.\.\. ' "$O/rerun_kernel_lib.log" | sort > "$O/kernel_lib.rerun.sorted"
wc -l "$O/kernel_lib.base.sorted" "$O/kernel_lib.rerun.sorted"
echo "outcome kinds (baseline):"
sed -E 's/.* \.\.\. //' "$O/kernel_lib.base.sorted" | sort | uniq -c
echo "diff lines:"
diff "$O/kernel_lib.base.sorted" "$O/kernel_lib.rerun.sorted" | wc -l
echo "ignored tests (baseline):"
grep -E 'ignored' "$O/kernel_lib.base.sorted"
