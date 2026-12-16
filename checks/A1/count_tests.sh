#!/bin/bash
# Count #[test] attributes at the tag by directory, from the exact extract.
R=/work/study-end
echo "total #[test] lines (grep -E '^\s*#\[test\]' all .rs):"
grep -rE '^\s*#\[test\]' --include='*.rs' "$R" | wc -l
echo "any '#[test]' substring occurrences:"
grep -ro '#\[test\]' --include='*.rs' "$R" | wc -l
echo "by top dir:"
grep -rE '^\s*#\[test\]' --include='*.rs' "$R" | sed -E "s#^$R/##; s#^([^/]+/[^/]+)/.*#\1#" | sort | uniq -c
echo "ignore attrs:"
grep -rnE '#\[ignore' --include='*.rs' "$R" | sed "s#^$R/##"
echo "should_panic count:"
grep -rE '#\[should_panic' --include='*.rs' "$R" | wc -l
echo "test-generating macros (macro_rules containing #[test]):"
grep -rlE 'macro_rules!' --include='*.rs' "$R" | xargs grep -l '#\[test\]' | sed "s#^$R/##"
echo "cfg(target_arch wasm32) test modules:"
grep -rnE 'cfg\(all\(test|cfg\(.*wasm32.*test|wasm_bindgen_test' --include='*.rs' "$R" | sed "s#^$R/##" | head
