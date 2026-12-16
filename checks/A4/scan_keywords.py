"""A4 probe: text-scan prompt keywords per source file at the study-end tag.

Reads (never writes) crate/src/command/tools/*.rs and
crate-wasm/src/wasm_api/commands.rs under the extract root given as argv[1].
For each `.keyword(X)` / `.default_to(X)` call outside a `#[cfg(test)]`
module, resolve X when it is a string literal or a same-file
`const NAME: &str = "...";`. Prints TSV: file, keyword, resolved?.
Also cross-checks the performed-command names in commands.rs against the
transcription used by the Rust registry probe.
Stdlib only; run with python3 -I.
"""
import os
import re
import sys

root = sys.argv[1]
files = sorted(
    os.path.join(root, "crate/src/command/tools", f)
    for f in os.listdir(os.path.join(root, "crate/src/command/tools"))
    if f.endswith(".rs")
) + [os.path.join(root, "crate-wasm/src/wasm_api/commands.rs")]

CONST = re.compile(r'^\s*(?:pub(?:\([a-z]+\))?\s+)?const\s+([A-Z_][A-Z0-9_]*)\s*:\s*&(?:\'static\s+)?str\s*=\s*"([^"]*)"\s*;')
CALL = re.compile(r'\.(keyword|default_to)\(\s*("([^"]*)"|[A-Za-z_][A-Za-z0-9_:]*)\s*\)')

print("file\tcall\tkeyword\tresolved")
for path in files:
    text = open(path, encoding="utf-8").read()
    # cut at the first `#[cfg(test)]` (test modules sit at the end of each file here)
    cut = text.find("#[cfg(test)]")
    body = text if cut < 0 else text[:cut]
    consts = {}
    for line in body.splitlines():
        m = CONST.match(line)
        if m:
            consts[m.group(1)] = m.group(2)
    seen = []
    for line in body.splitlines():
        s = line.strip()
        if s.startswith("//"):
            continue
        for m in CALL.finditer(line):
            call, raw, lit = m.group(1), m.group(2), m.group(3)
            if lit is not None:
                val, ok = lit, "literal"
            else:
                key = raw.split("::")[-1]
                val, ok = consts.get(key, raw), ("const" if key in consts else "UNRESOLVED")
            if (call, val) not in seen:
                seen.append((call, val))
                print(f"{os.path.relpath(path, root)}\t{call}\t{val}\t{ok}")

# cross-check performed names
cmd = open(os.path.join(root, "crate-wasm/src/wasm_api/commands.rs"), encoding="utf-8").read()
consts = {m.group(1): m.group(2) for m in (CONST.match(l) for l in cmd.splitlines()) if m}
fn_start = cmd.find("pub(super) fn command_registry()")
fn_body = cmd[fn_start: cmd.find("\n}\n", fn_start)]
performed = []
for m in re.finditer(r'CommandSpec::new\(([A-Z_]+)\)', fn_body):
    performed.append(consts.get(m.group(1), "?" + m.group(1)))
registered = re.findall(r'runner\.register::<([A-Za-z]+)>', fn_body)
print("\n# command_registry(): %d register::<T> calls, %d performed specs" % (len(registered), len(performed)))
print("# tools: " + ",".join(registered))
print("# performed: " + ",".join(performed))
