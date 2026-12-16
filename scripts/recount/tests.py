#!/usr/bin/env python3
"""Recount the study repository's test suite: statically from git, and as executed.

Reads everything from the study repository (a submodule of this one) at one
commit, through git, and never checks anything out; the executed figures come
from a committed `cargo test` log of that commit. Writes five tables:

    analysis/recount/tests-static.tsv    one row per test (Rust #[test] fn, or
                                         rustdoc doc-test block) at --rev
    analysis/recount/tests-summary.tsv   long format: package x kind counts, the
                                         static-vs-executed reconciliation, the
                                         headline figures (2,373 / 2,381 / 2,385)
                                         and the validator's check count by day
    analysis/recount/tests-executed.tsv  one row per test binary in a cargo test
                                         log, plus totals; provenance (command,
                                         toolchain, machine) in leading '#' lines
    analysis/recount/selftest-summary.tsv  scripts/task_selftest.sh: how it counts
                                         a check, a static count, and the totals
                                         the sessions reported (831, 865, ...)
    analysis/recount/gate-legs.tsv       every leg of the `done` gate and of CI,
                                         with its trigger and file:line evidence

Definitions
-----------
Test function. A `fn` carrying an attribute whose last path segment is `test`,
`wasm_bindgen_test`, `rstest`, `test_case` or `quickcheck` (so `#[test]`,
`#[tokio::test]`, ...), found by a lexer that blanks comments and string/char
literals first, so the `#[test]` text inside a comment or a string fixture is
not a test. Raw `grep '#\\[test\\]'` counts are reported beside it so the
difference is visible.

Where a test lives. Workspace members are the root manifest's `members` globs
(TOML comments stripped first) matched against directories holding a
Cargo.toml. Each member's targets are discovered as cargo does (src/lib.rs;
src/main.rs, src/bin/*.rs and [[bin]]; tests/*.rs and [[test]]; examples/*.rs
and [[example]]; benches/*.rs) and each target's module tree is walked from its
root through `mod x;` declarations. `#[path]` is honoured: on a top-level `mod`
it is relative to the declaring file's directory; inside an inline `mod` block
it is relative to that directory plus the inline modules' names, with the
file's own stem added first when the declaring file is not a mod-rs file (a
target's root file, a mod.rs, or a file loaded through `#[path]`). A file reached
by no target is reported as an orphan; a file reached by two targets yields
one row per target, because cargo compiles it into both.

Kind. `inline-unit` = a test inside a lib/bin/example target's module tree
(cargo's "unittests" binaries); `integration` = a test in tests/*.rs;
`doc-test` = a rustdoc code block that `cargo test` runs (see below).

Compiled on the host. Every `#[cfg(...)]` on the test, its enclosing inline
modules, its `mod` declarations and any `#![cfg]` is evaluated for the host test
build: test=true, doctest=false, debug_assertions=true, unix=true,
target_arch="wasm32" false, target_family="wasm" false, every `feature`
false (no member declares default features). A predicate outside that list
evaluates to "unknown" and is flagged, never guessed.

Run by `cargo test`. lib, bin and integration targets are run unless their
manifest entry says `test = false` (for the lib, `[lib] test`; `[lib] doctest
= false` turns its doc-tests off); an example or a bench only when its manifest
entry says `test = true` (cargo's defaults). A bin/test/example/bench
target with a non-empty `required-features` is not run, because `cargo test`
skips it when no features are enabled. `harness = false` is not read (no member
sets it at e0324546). A `#[test]` nested inside a function body is never
collected by the harness; the lexer recognises the body as a function's even
when the signature holds a `;` inside brackets (`-> [u8; 4]`).

Macro-generated tests. Every `macro_rules!` whose body contains a `#[test]`
attribute is listed and its invocations counted. Each invocation yields one
row flagged `macro` per `#[test]` attribute in the body, which undercounts a
`$(...)*` repetition; such rows say so.

Doc-test. A code block in a `///`/`//!` (or `/** */`, `/*! */`) doc comment of
a LIB target, on an item that is compiled when rustdoc builds the crate
(cfg(doctest) true, cfg(test) false), whose info string rustdoc reads as Rust:
empty, `rust`, or only rustdoc's own attributes (`ignore`, `no_run`,
`should_panic`, `compile_fail`, `editionNNNN`, ...). `text`, `sh`, `json` and
any other language are not tests. `ignore` blocks are tests reported as
ignored. Markdown indented code blocks are also Rust to rustdoc; they are
detected heuristically and flagged. bin, test and example targets have no
doc-tests.

Executed. A `cargo test` log is parsed per binary: the `Running <src> (<path>)`
or `Doc-tests <crate>` header, `running N tests`, every `test <name> ... <result>`
line, and the `test result:` line (passed, failed, ignored, measured, filtered
out, finished in). Binaries are mapped to package and target by source path and
the target name in the binary's file name. `cargo test`'s own total is the sum
of `passed` over all `test result:` lines -- the definition `task.sh test-total`
uses (scripts/task.sh, test_totals) and therefore what the session logs quote.
The log is committed (analysis/recount/raw/cargo-test-e0324546.log, the
default --cargo-log). Its provenance -- commit, checkout, command, rustc and
cargo versions, machine, run date, profile -- is read from the file beside it
with the same stem and a `.env` suffix (tab-separated key/value lines); the
toolchain is never read from PATH. If the log is missing, has no `exit=` line
(incomplete), or its `.env` names a different commit than --rev or a different
exit status than the log, the script exits non-zero before writing anything.
The tables never carry an absolute local path: the log and `.env` are named
relative to the working directory, or by bare file name when outside it.

Reconciliation. Static rows are matched to executed lines by full test name
(module path :: fn name) within the same binary; doc-tests by (file, line of
the opening fence), which is what rustdoc prints.

Session-quoted totals. Every SESSIONS.d log (file name = UTC timestamp) is
searched with any whitespace, line breaks included, allowed between words.
A cargo test total is a number N >= 500 written as 'N [tests] pass|passes|
passed[, M ignored]', 'N total, M ignored' or 'N green (M ignored)', unless
the 24 characters before it end in 'check', 'checks', 'selftest' or
'selftest.sh' (spaces and punctuation may follow that word). Every
match is one report: one log can hold two session entries that quote the same
figure. Not counted: bare 'N tests', 'N tests green', 'N host/lib/Rust tests
...'. The phrasings do not tell a workspace total from a kernel-only count
('1826 passed (kernel)' is counted). The per-day series gives the last quote
of each day (stamp order) in UTC and, separately, in Europe/Stockholm. For the
final study day (UTC or CEST) each quote is set beside the commit that ADDED
that log (its landed finishing commit) and the green test-total the static
suite predicts there: (test fns + doc-tests run) - (ignored). Where the two
differ, the session quoted a gate run on its own tree before its final rebase.

Validator checks ("16 geometry checks"). crate/src/kernel/topo/validate.rs is
read at the end of every study day (last first-parent commit by committer
date, UTC and CEST; the author-date choice, UTC and CEST, is shown where it
picks a different commit) and at every commit that changed it: the rows of its
"# What is checked" table and the variants of `pub enum Defect`. An author-date
pick is not a clean day boundary: rebased commits keep their author date, so
the last commit authored by day d can sit after commits authored on d+1. Every
"sixteen invariants" sentence in PLAN.md, PLAN.d/ and SESSIONS.md at --rev is
traced with git blame to the commit that wrote it, and the two counts are read
at that commit.

Gate legs. The `done` gate is read from run_verification() in scripts/task.sh
(legs in order of their V_LEG key; trigger from each leg's `if`; SKIPPED and
green-cache paths flagged), the AGENTS.md leg table and timing sentences beside
it, the package.json scripts, and every job/step of .github/workflows/ci.yml
(continue-on-error = advisory; install/toolchain steps = setup).

Frontend tests. App frontend source = *.ts/*.svelte/*.js/*.tsx/*.jsx/*.mjs/
*.cjs files under src/, which is what the app builds (index.html loads
/src/main.ts; tsconfig.app.json includes src/**/*.ts and src/**/*.svelte).
Other such files -- agent tooling under .opencode/, build configs at the root
(vite.config.ts, svelte.config.js) -- are listed but not counted as app
source; node_modules/ and pkg/ are skipped. Test files (named *.test.*,
*.spec.*, or under __tests__/, tests/ or test/ at any depth) and lines starting
describe(/it(/test( are searched in every such file, app or not, and
package.json is searched for a JS test runner.

Self-test checks. task_selftest.sh defines a check as one call of its `pass` or
`fail` helper (each increments CHECKS); `skip` increments SKIPPED instead; the
summary line prints CHECKS. Every `expect_*` helper ends in exactly one `pass`
or `fail`. The static count of a GREEN run is therefore: `expect_*` call sites
+ direct `pass` call sites (a direct `fail` is the red branch of a pair), each
call of a wrapper function expanded by the checks in its body, and a call
inside `for x in <literal words>` multiplied by the word count. Loops over
computed lists, and environment-dependent branches (the `skip` groups), cannot
be resolved statically and are counted once and flagged. The script is never
executed (it manipulates git state). The static figure is calibrated against
the totals sessions reported in SESSIONS.d, each compared with the static count
of the selftest at the commit that added that session's log. A reported
self-test total is a number N >= 500 written as 'selftest[.sh][ itself][:] N'
(not followed by s, ms, % or an arrow: timings and transitions) or as
'N [selftest ]checks' (which covers 'N checks pass', 'N selftest checks
passed' and 'Suite: N checks'), any whitespace between words and markdown `**`
next to N allowed, except 'K of N
checks' (part of a run, e.g. '85 of 1494 checks red'). A log that states the
same figure more than once gives one report, cited at its first 'selftest N'
line, else at its first 'N checks' line. One log can quote two different
figures (e.g. a before and an after); each is a report. The calibration offset
is the median of (reported - static) over all reports (the upper middle value
when the count is even).

Dates. Commit dates are COMMITTER dates (when the change landed on the linear
mainline); the author date is shown beside it where it would change the
answer. Days are bucketed both in UTC and in Europe/Stockholm, which is a fixed
UTC+02:00 (CEST) for the whole of August 2026. Study window: 2026-08-05 to
2026-08-19 inclusive. SESSIONS.d file names carry a UTC timestamp.

Usage
-----
    python3 scripts/recount/tests.py [--repo code/northern-lights] [--rev e0324546]
        [--out analysis/recount]
        [--cargo-log analysis/recount/raw/cargo-test-e0324546.log]

Runs in about 20-40 s (it re-derives the static suite at the six commits that
added the final day's session logs, and the selftest at every commit that
added a log quoting a self-test total). A different --rev needs a cargo log of
that commit. The commit check needs the `.env`: a log without one is accepted
as given, and its provenance is reported as not recorded.

The committed log was produced by, at a clean extract of e0324546:
    cargo test --workspace --locked --no-fail-fast
with `rustc -vV`, `cargo -V` and the machine recorded in the `.env` file.
"""

import argparse
import collections
import csv
import datetime
import fnmatch
import json
import pathlib
import re
import subprocess
import sys

WINDOW = ("2026-08-05", "2026-08-19")
CEST = datetime.timezone(datetime.timedelta(hours=2))
UTC = datetime.timezone.utc
DEFAULT_LOG = "analysis/recount/raw/cargo-test-e0324546.log"

# Session-log quotes (see the module docstring for the rules).
CARGO_QUOTE = re.compile(
    r"(?<![\d,.])(\d{1,2},\d{3}|\d{3,5})\s+"
    r"(?:(?:tests?\s+)?pass(?:es|ed)?\b(?:,\s*(\d+)\s+ignored)?"
    r"|total\s*,\s*(\d+)\s+ignored"
    r"|green\s*\(\s*(\d+)\s+ignored\s*\))"
)
CARGO_NOT_AFTER = re.compile(r"(?:checks?|[Ss]elftest(?:\.sh)?)\W*$")
SELFTEST_QUOTES = (
    re.compile(r"[Ss]elftest(?:\.sh`?)?(?:\s+itself)?:?\s+\**(\d,\d{3}|\d{3,4})(?:/\d+)?\b"
               r"(?!\s*(?:s\b|ms\b|%|→))"),
    re.compile(r"(?<![\d,.])(\d,\d{3}|\d{3,4})\**\s+(?:selftest\s+)?checks\b"),
)
SELFTEST_NOT_AFTER = re.compile(r"\bof\s*$")


# --------------------------------------------------------------------------- git


def git(repo, *args):
    return subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, check=True
    ).stdout


def blobs(repo, specs):
    """{spec: text} for 'rev:path' specs, one `git cat-file --batch` call."""
    specs = list(dict.fromkeys(specs))
    if not specs:
        return {}
    proc = subprocess.run(
        ["git", "-C", str(repo), "cat-file", "--batch"],
        input=("\n".join(specs) + "\n").encode(),
        capture_output=True,
        check=True,
    )
    out, data, pos = {}, proc.stdout, 0
    for spec in specs:
        nl = data.index(b"\n", pos)
        header = data[pos:nl].decode()
        pos = nl + 1
        if header.endswith("missing"):
            out[spec] = None
            continue
        size = int(header.split()[2])
        out[spec] = data[pos:pos + size].decode("utf-8", errors="replace")
        pos += size + 1
    return out


def tree(repo, rev):
    return [p for p in git(repo, "ls-tree", "-r", "--name-only", rev).splitlines() if p]


def days():
    d = datetime.date.fromisoformat(WINDOW[0])
    while d.isoformat() <= WINDOW[1]:
        yield d.isoformat()
        d += datetime.timedelta(days=1)


def in_tz(iso, tz):
    return datetime.datetime.fromisoformat(iso).astimezone(tz)


# ------------------------------------------------------------------ rust lexing

RAW_STR = re.compile(r'(?:b|c)?r(#*)"')
CHAR_LIT = re.compile(r"b?'(?:\\(?:x[0-9a-fA-F]{2}|u\{[0-9a-fA-F_]{1,6}\}|.)|[^\\'\n])'")


def strip_rust(src):
    """Blank comments and literal contents (newlines kept, so offsets and line
    numbers survive). Returns (stripped, docs, block_doc_count) where docs is a
    list of (line, 'outer'|'inner', text) for every doc-comment line."""
    out = list(src)
    docs = []
    n = len(src)
    i = 0
    line = 1
    block_docs = 0

    def blank(a, b):
        for k in range(a, b):
            if out[k] != "\n":
                out[k] = " "

    def ident_before(k):
        return k > 0 and (src[k - 1].isalnum() or src[k - 1] == "_")

    while i < n:
        c = src[i]
        if c == "\n":
            line += 1
            i += 1
            continue
        if c == "/" and src.startswith("//", i):
            j = src.find("\n", i)
            j = n if j < 0 else j
            text = src[i:j]
            if text.startswith("///") and not text.startswith("////"):
                docs.append((line, "outer", text[3:]))
            elif text.startswith("//!"):
                docs.append((line, "inner", text[3:]))
            blank(i, j)
            i = j
            continue
        if c == "/" and src.startswith("/*", i):
            depth, j = 1, i + 2
            while j < n and depth:
                if src.startswith("/*", j):
                    depth, j = depth + 1, j + 2
                elif src.startswith("*/", j):
                    depth, j = depth - 1, j + 2
                else:
                    j += 1
            text = src[i:j]
            kind = None
            if text.startswith("/**") and not text.startswith("/***") and text != "/**/":
                kind = "outer"
            elif text.startswith("/*!"):
                kind = "inner"
            if kind:
                block_docs += 1
                body = text[3:-2]
                for k, part in enumerate(body.split("\n")):
                    docs.append((line + k, kind, re.sub(r"^\s*\*(?!\*)", "", part)))
            line += text.count("\n")
            blank(i, j)
            i = j
            continue
        if c in "bcr" and not ident_before(i):
            m = RAW_STR.match(src, i)
            if m:
                close = '"' + m.group(1)
                end = src.find(close, m.end())
                end = n if end < 0 else end
                line += src.count("\n", i, end)
                blank(m.end(), end)
                i = end + len(close)
                continue
        if c == '"' or (c in "bc" and src.startswith('"', i + 1) and not ident_before(i)):
            start = i + 1 if c == '"' else i + 2
            j = start
            while j < n:
                if src[j] == "\\":
                    j += 2
                    continue
                if src[j] == '"':
                    break
                j += 1
            line += src.count("\n", i, j)
            blank(start, j)
            i = j + 1
            continue
        if c == "'" or (c == "b" and src.startswith("'", i + 1) and not ident_before(i)):
            m = CHAR_LIT.match(src, i)
            if m:
                blank(i + 1 + (c == "b"), m.end() - 1)
                i = m.end()
                continue
        i += 1
    return "".join(out), docs, block_docs


def line_of(text, offset, _cache={}):
    key = id(text)
    starts = _cache.get(key)
    if starts is None or starts[0] is not text:
        idx = [0] + [m.end() for m in re.finditer("\n", text)]
        starts = (text, idx)
        _cache.clear()
        _cache[key] = starts
    import bisect

    return bisect.bisect_right(starts[1], offset)


def match_close(text, i):
    """Offset just past the bracket matching the opener at text[i]."""
    pairs = {"(": ")", "[": "]", "{": "}"}
    stack = [pairs[text[i]]]
    j = i + 1
    while j < len(text) and stack:
        ch = text[j]
        if ch in pairs:
            stack.append(pairs[ch])
        elif ch in ")]}":
            if ch == stack[-1]:
                stack.pop()
        j += 1
    return j


ATTR_PATH = re.compile(r"#!?\[\s*((?:r#)?[A-Za-z_]\w*(?:\s*::\s*[A-Za-z_]\w*)*)")
TEST_ATTRS = {"test", "wasm_bindgen_test", "rstest", "test_case", "quickcheck"}
TOKEN = re.compile(
    r"(?P<attr>#!?\[)"
    r"|(?P<macro>\bmacro_rules!\s*(?P<mname>\w+)\s*(?P<mopen>[\{\(\[]))"
    r"|(?P<mod>\bmod\s+(?:r#)?(?P<modname>\w+)\s*(?P<modend>[;{]))"
    r"|(?P<fn>\bfn\s+(?:r#)?(?P<fnname>[A-Za-z_]\w*))"
    r"|(?P<open>\{)|(?P<close>\})|(?P<semi>;)"
)


def attr_path(raw):
    m = ATTR_PATH.match(raw)
    return re.sub(r"\s+", "", m.group(1)) if m else ""


def attr_arg(raw):
    """The text inside the outermost parentheses of an attribute, or ''."""
    i = raw.find("(")
    if i < 0:
        return ""
    return raw[i + 1:match_close(raw, i) - 1]


def is_test_attr(path):
    return path.split("::")[-1] in TEST_ATTRS


def parse_rust(src):
    """One pass over a source file. Returns a dict of what the walker found."""
    stripped, docs, block_docs = strip_rust(src)
    res = {
        "tests": [], "mods": [], "macros": [], "scopes": [], "inner_cfgs": [],
        "docs": docs, "block_docs": block_docs, "stripped": stripped,
        "cfg_attr": [], "unbalanced": 0, "test_attr_tokens": 0,
    }
    # scope: [kind, name, cfgs, start, attrs]
    stack = [["file", None, [], 0, []]]
    pending, item = [], None
    pos, n = 0, len(stripped)
    while True:
        m = TOKEN.search(stripped, pos)
        if not m:
            break
        pos = m.end()
        if m.group("attr"):
            start = m.start()
            end = match_close(stripped, m.end() - 1)
            raw = src[start:end]
            path = attr_path(raw)
            inner = raw.startswith("#!")
            if is_test_attr(path):
                res["test_attr_tokens"] += 1
            if path == "cfg_attr":
                res["cfg_attr"].append((line_of(src, start), raw))
            entry = {"raw": raw, "path": path, "line": line_of(src, start)}
            if inner:
                if path == "cfg":
                    stack[-1][2] = stack[-1][2] + [attr_arg(raw)]
                    if len(stack) == 1:
                        res["inner_cfgs"].append(attr_arg(raw))
            else:
                pending.append(entry)
            pos = end
        elif m.group("macro"):
            open_at = m.start("mopen")
            end = match_close(stripped, open_at)
            body = stripped[open_at:end]
            res["macros"].append({
                "name": m.group("mname"),
                "line": line_of(src, m.start()),
                "tests_in_body": len(re.findall(r"#\s*\[\s*test\s*\]", body)),
                "repetition": bool(re.search(r"\$\(", body)),
            })
            pending, item = [], None
            pos = end
        elif m.group("mod"):
            name = m.group("modname")
            cfgs = [attr_arg(a["raw"]) for a in pending if a["path"] == "cfg"]
            pathattr = [a["raw"] for a in pending if a["path"] == "path"]
            inline = [s[1] for s in stack if s[0] == "mod"]
            if m.group("modend") == ";":
                res["mods"].append({
                    "name": name, "line": line_of(src, m.start()),
                    "cfgs": [c for s in stack for c in s[2]] + cfgs,
                    "inline": inline,
                    "path": re.search(r'=\s*"([^"]*)"', pathattr[0]).group(1) if pathattr else None,
                    "in_fn": any(s[0] == "fn" for s in stack),
                })
            else:
                stack.append(["mod", name, cfgs, m.end() - 1, pending])
            pending, item = [], None
        elif m.group("fn"):
            item = ("fn", m.group("fnname"), pending, m.start())
            if any(is_test_attr(a["path"]) for a in pending):
                attrs = pending
                res["tests"].append({
                    "name": m.group("fnname"),
                    "line": line_of(src, m.start("fnname")),
                    "inline": [s[1] for s in stack if s[0] == "mod"],
                    "cfgs": [c for s in stack for c in s[2]]
                    + [attr_arg(a["raw"]) for a in attrs if a["path"] == "cfg"],
                    "attrs": attrs,
                    "nested_in_fn": any(s[0] == "fn" for s in stack),
                })
            pending = []
        elif m.group("open"):
            if item and item[0] == "fn":
                cfgs = [attr_arg(a["raw"]) for a in item[2] if a["path"] == "cfg"]
                stack.append(["fn", item[1], cfgs, m.start(), item[2]])
            else:
                cfgs = [attr_arg(a["raw"]) for a in pending if a["path"] == "cfg"]
                stack.append(["block", None, cfgs, m.start(), pending])
            pending, item = [], None
        elif m.group("close"):
            if len(stack) > 1:
                s = stack.pop()
                res["scopes"].append((s[3], m.end(), s[2], s[0], s[1]))
            else:
                res["unbalanced"] += 1
            pending, item = [], None
        elif m.group("semi"):
            if item and item[0] == "fn":
                sig = stripped[item[3]:m.start()]
                if sig.count("(") + sig.count("[") > sig.count(")") + sig.count("]"):
                    continue  # a ';' inside the signature's brackets: `-> [u8; 4]`
            pending, item = [], None
    if len(stack) > 1:
        res["unbalanced"] += len(stack) - 1
        for s in stack[1:]:
            res["scopes"].append((s[3], n, s[2], s[0], s[1]))
    return res


# ---------------------------------------------------------------- cfg evaluation

CFG_TOKEN = re.compile(r'\s*(?:(?P<ident>[A-Za-z_]\w*)|(?P<str>"[^"]*")|(?P<p>[(),=]))')


def parse_cfg(text):
    toks = []
    pos = 0
    while pos < len(text):
        m = CFG_TOKEN.match(text, pos)
        if not m or m.end() == pos:
            if text[pos:].strip() == "":
                break
            raise ValueError(text)
        pos = m.end()
        toks.append(m.group("ident") or m.group("str") or m.group("p"))

    def expr(i):
        name = toks[i]
        if i + 1 < len(toks) and toks[i + 1] == "(":
            args, i = [], i + 2
            while toks[i] != ")":
                node, i = expr(i)
                args.append(node)
                if toks[i] == ",":
                    i += 1
            return (name, args), i + 1
        if i + 1 < len(toks) and toks[i + 1] == "=":
            return ("kv", name, toks[i + 2].strip('"')), i + 3
        return ("id", name), i + 1

    node, _ = expr(0)
    return node


HOST_FLAGS = {"test": True, "doctest": False, "debug_assertions": True,
              "unix": True, "windows": False, "miri": False}
HOST_KV_FALSE = {("target_arch", "wasm32"), ("target_family", "wasm"),
                 ("target_os", "unknown")}


def eval_cfg(text, doc=False):
    """True / False / None (unknown) for one cfg predicate on the host build;
    doc=True evaluates it for rustdoc's doc-test build instead."""
    flags = dict(HOST_FLAGS)
    if doc:
        flags["test"], flags["doctest"] = False, True

    def ev(node):
        if node[0] == "id":
            return flags.get(node[1])
        if node[0] == "kv":
            if node[1] == "feature":
                return False
            if (node[1], node[2]) in HOST_KV_FALSE:
                return False
            return None
        name, args = node
        vals = [ev(a) for a in args]
        if name == "all":
            return False if False in vals else (None if None in vals else True)
        if name == "any":
            return True if True in vals else (None if None in vals else False)
        if name == "not" and len(vals) == 1:
            return None if vals[0] is None else not vals[0]
        return None

    try:
        return ev(parse_cfg(text))
    except (ValueError, IndexError):
        return None


def eval_chain(cfgs, doc=False):
    vals = [eval_cfg(c, doc) for c in cfgs]
    return False if False in vals else (None if None in vals else True)


# ------------------------------------------------------------- cargo targets


def strip_toml_comment(line):
    """The line without its `#` comment; a `#` inside a quoted string is kept."""
    quote, i = None, 0
    while i < len(line):
        ch = line[i]
        if quote == '"' and ch == "\\":
            i += 2  # an escape inside a basic string
            continue
        if quote:
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
        elif ch == "#":
            return line[:i]
        i += 1
    return line


def toml_min(text):
    """Enough TOML for package/lib/bin/example/test/bench tables."""
    data, cur = {}, None
    for raw in text.splitlines():
        s = strip_toml_comment(raw).strip()
        if not s:
            continue
        m = re.match(r"^\[\[([^\]]+)\]\]$", s)
        if m:
            cur = {}
            data.setdefault(m.group(1).strip(), []).append(cur)
            continue
        m = re.match(r"^\[([^\]]+)\]$", s)
        if m:
            cur = data.setdefault(m.group(1).strip(), {})
            continue
        m = re.match(r'^([A-Za-z0-9_\-]+)\s*=\s*(.*)$', s)
        if m and cur is not None:
            v = m.group(2).strip()
            if v in ("true", "false"):
                v = v == "true"
            elif v.startswith('"'):
                v = v[1:v.index('"', 1)]
            cur[m.group(1)] = v
    return data


def discover_targets(pkg_dir, manifest, files):
    """[(kind, name, root_path, harness_runs, doctest)] as cargo would build them.
    harness_runs is True, or a string saying why `cargo test` does not run the
    target's #[test] fns."""
    t = toml_min(manifest)
    pkg = t.get("package", {}).get("name", pkg_dir)
    under = [f[len(pkg_dir) + 1:] for f in files if f.startswith(pkg_dir + "/")]
    targets = []
    lib = t.get("lib", {})
    lib_path = lib.get("path", "src/lib.rs")
    if lib_path in under:
        targets.append(("lib", lib.get("name", pkg.replace("-", "_")), lib_path,
                        True if lib.get("test", True) is not False else "lib target has test = false",
                        lib.get("doctest", True) is not False))

    def runs(kind, d, default_test):
        if not d.get("test", default_test):
            return f"{kind} target has test = false"
        feats = d.get("required-features")
        if feats not in (None, "", "[]"):
            return f"{kind} target has required-features = {feats} (cargo test enables no features)"
        return True

    def table(kind, auto, default_test):
        declared = {d.get("name"): d for d in t.get(kind, [])}
        seen = set()
        for name, d in sorted(declared.items()):
            path = d.get("path") or auto.get(name)
            seen.add(path)
            targets.append((kind, name, path, runs(kind, d, default_test), False))
        for name, path in sorted(auto.items()):
            if path not in seen and name not in declared:
                targets.append((kind, name, path, runs(kind, {}, default_test), False))

    def auto_of(prefix):
        found = {}
        for f in under:
            m = re.match(r"^%s/([^/]+)\.rs$" % re.escape(prefix), f)
            if m:
                found[m.group(1)] = f
            m = re.match(r"^%s/([^/]+)/main\.rs$" % re.escape(prefix), f)
            if m:
                found[m.group(1)] = f
        return found

    bins = auto_of("src/bin")
    if "src/main.rs" in under:
        bins[pkg] = "src/main.rs"
    table("bin", bins, True)
    table("test", auto_of("tests"), True)
    table("example", auto_of("examples"), False)
    table("bench", auto_of("benches"), False)
    return pkg, targets


def walk_target(pkg_dir, root, sources):
    """Module tree of one target: [(file, modpath, inherited_cfgs, parsed)]."""
    out, missing = [], []

    def visit(path, modpath, cfgs, mod_rs):
        src = sources.get(f"{pkg_dir}/{path}")
        if src is None:
            missing.append(path)
            return
        parsed = parse_rust(src)
        out.append((path, modpath, cfgs + parsed["inner_cfgs"], parsed))
        base = str(pathlib.PurePosixPath(path).parent)
        stem = pathlib.PurePosixPath(path).stem
        for d in parsed["mods"]:
            if d["in_fn"]:
                continue
            here = base if mod_rs else f"{base}/{stem}"
            inline = "/".join(d["inline"])
            if d["path"]:
                # inside an inline mod block a non-mod-rs file adds its own stem first
                rel = f"{here}/{inline}/{d['path']}" if inline else f"{base}/{d['path']}"
                child, child_mod_rs = str(pathlib.PurePosixPath(rel)), True
            else:
                d0 = f"{here}/{inline}" if inline else here
                a, b = f"{d0}/{d['name']}.rs", f"{d0}/{d['name']}/mod.rs"
                a, b = (str(pathlib.PurePosixPath(p)) for p in (a, b))
                if f"{pkg_dir}/{a}" in sources:
                    child, child_mod_rs = a, False
                else:
                    child, child_mod_rs = b, True
            visit(child, modpath + d["inline"] + [d["name"]], cfgs + d["cfgs"], child_mod_rs)

    visit(root, [], [], True)
    return out, missing


# ------------------------------------------------------------------- doc tests

RUSTDOC_ATTRS = {"ignore", "should_panic", "no_run", "compile_fail", "test_harness",
                 "standalone_crate", "standalone-crate", "allow_fail"}


def lang_string(info):
    """rustdoc's LangString::parse, reduced to what decides test / ignored."""
    seen_rust = seen_other = False
    ignore = False
    flags = []
    for tok in [t for t in re.split(r"[,\s]+", info.strip()) if t]:
        if tok == "rust":
            seen_rust = True
        elif tok == "ignore" or tok.startswith("ignore-"):
            ignore = ignore or tok == "ignore"
            seen_rust = not seen_other
            flags.append(tok)
        elif tok in RUSTDOC_ATTRS or re.match(r"^edition\d{4}$", tok) or re.match(r"^E\d{4}$", tok):
            seen_rust = not seen_other
            flags.append(tok)
        else:
            seen_other = True
    return ((not seen_other) or seen_rust), ignore, flags


def doc_blocks(docs):
    """Group doc lines into comments, unindent as rustdoc does, find code blocks.
    Yields dicts: line (opening fence / first indented line), kind, info, indented."""
    groups, cur = [], []
    for ln, kind, text in docs:
        if cur and (ln != cur[-1][0] + 1 or kind != cur[-1][1]):
            groups.append(cur)
            cur = []
        cur.append((ln, kind, text))
    if cur:
        groups.append(cur)
    for g in groups:
        texts = [t for _, _, t in g]
        ind = [len(t) - len(t.lstrip(" ")) for t in texts if t.strip()]
        cut = min(ind) if ind else 0
        lines = [(ln, t[cut:] if t.strip() else "") for ln, _, t in g]
        i, prev_blank, in_list = 0, True, False
        while i < len(lines):
            ln, s = lines[i]
            m = re.match(r"^( {0,3})(`{3,}|~{3,})(.*)$", s)
            if m and not (m.group(2)[0] == "`" and "`" in m.group(3)):
                fence = m.group(2)
                j = i + 1
                while j < len(lines):
                    c = re.match(r"^ {0,3}(`{3,}|~{3,})\s*$", lines[j][1])
                    if c and c.group(1)[0] == fence[0] and len(c.group(1)) >= len(fence):
                        break
                    j += 1
                yield {"line": ln, "kind": g[0][1], "info": m.group(3).strip(),
                       "indented": False, "end": lines[min(j, len(lines) - 1)][0],
                       "first": g[0][0], "last": g[-1][0]}
                i, prev_blank = j + 1, False
                continue
            if not s.strip():
                prev_blank = True
                i += 1
                continue
            indent = len(s) - len(s.lstrip(" "))
            if indent >= 4 and prev_blank and not in_list:
                j = i
                while j < len(lines) and (not lines[j][1].strip() or
                                          len(lines[j][1]) - len(lines[j][1].lstrip(" ")) >= 4):
                    j += 1
                yield {"line": ln, "kind": g[0][1], "info": "", "indented": True,
                       "end": lines[j - 1][0], "first": g[0][0], "last": g[-1][0]}
                i, prev_blank = j, False
                continue
            if re.match(r"^\s*(?:[-*+]|\d+[.)])\s", s):
                in_list = True
            elif indent == 0:
                in_list = False
            prev_blank = False
            i += 1


def enclosing_cfgs(parsed, offset):
    """cfgs of every scope (inline mod, fn, cfg'd block) containing offset."""
    return [c for (a, b, cfgs, _, _) in parsed["scopes"] if a < offset < b for c in cfgs]


def item_cfgs_after(parsed, src, last_line):
    """cfg attributes on the item a `///` block documents: attributes directly
    before the block and directly after it."""
    text = parsed["stripped"]
    starts = [0] + [m.end() for m in re.finditer("\n", text)]
    off = starts[last_line] if last_line < len(starts) else len(text)
    cfgs = []
    while True:
        m = re.compile(r"\s*#\[").match(text, off)
        if not m:
            break
        end = match_close(text, m.end() - 1)
        raw = src[m.end() - 2:end]
        if attr_path(raw) == "cfg":
            cfgs.append(attr_arg(raw))
        off = end
    return cfgs


def item_cfgs_before(parsed, src, first_line):
    text = parsed["stripped"]
    starts = [0] + [m.end() for m in re.finditer("\n", text)]
    off = starts[first_line - 1]
    cfgs = []
    while True:
        k = off - 1
        while k >= 0 and text[k].isspace():
            k -= 1
        if k < 0 or text[k] != "]":
            break
        depth, j = 0, k
        while j >= 0:
            if text[j] == "]":
                depth += 1
            elif text[j] == "[":
                depth -= 1
                if depth == 0:
                    break
            j -= 1
        if j < 1 or text[j - 1] != "#":
            break
        raw = src[j - 1:k + 1]
        if attr_path(raw) == "cfg":
            cfgs.append(attr_arg(raw))
        off = j - 1
    return cfgs


# ------------------------------------------------------------------ cargo log

RUNNING = re.compile(r"^\s*Running (?:unittests )?(\S+) \(([^)]+)\)\s*$")
DOCTESTS = re.compile(r"^\s*Doc-tests (\S+)\s*$")
RESULT = re.compile(
    r"^test result: (\w+)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; "
    r"(\d+) filtered out(?:; finished in ([\d.]+)s)?"
)
TESTLINE = re.compile(r"^test (.+?) \.\.\. (ok|FAILED|ignored(?:, .*)?|bench:.*)$")


def parse_log(text):
    meta = {"complete": False, "exit": None, "command": "", "wall_total_s": "",
            "user_s": "", "sys_s": "", "build_s": "", "rustc": "", "cargo": "",
            "profile": ""}
    bins, cur = [], None
    for raw in text.splitlines():
        line = raw.rstrip("\r")
        m = re.match(r"^exit=(\d+)", line)
        if m:
            meta["complete"], meta["exit"] = True, int(m.group(1))
            continue
        m = re.match(r"^(cargo .+?)\s{2,}([\d.]+)s user ([\d.]+)s system .*?([\d.:]+) total$", line)
        if m:
            meta.update(command=m.group(1), user_s=m.group(2), sys_s=m.group(3),
                        wall_total_s=m.group(4))
            continue
        m = re.match(r"^\s*\$ (cargo .+)$", line) or re.match(r"^\s*\+ (cargo .+)$", line)
        if m and not meta["command"]:
            meta["command"] = m.group(1)
        m = re.match(r"^(rustc \d+\.\d+\.\d+.*)$", line)
        if m and not meta["rustc"]:
            meta["rustc"] = m.group(1)
        m = re.match(r"^(cargo \d+\.\d+\.\d+.*)$", line)
        if m and not meta["cargo"]:
            meta["cargo"] = m.group(1)
        m = re.match(r"^\s*Finished `(\w+)` profile \[([^\]]*)\] target\(s\) in ([\d.]+)s", line)
        if m:
            meta["build_s"], meta["profile"] = m.group(3), f"{m.group(1)} [{m.group(2)}]"
            continue
        m = RUNNING.match(line)
        if m:
            cur = {"src": m.group(1), "binary": m.group(2), "doc": None, "running": None,
                   "tests": [], "result": None}
            bins.append(cur)
            continue
        m = DOCTESTS.match(line)
        if m:
            cur = {"src": None, "binary": None, "doc": m.group(1), "running": None,
                   "tests": [], "result": None}
            bins.append(cur)
            continue
        if cur is None:
            continue
        m = re.match(r"^running (\d+) tests?$", line)
        if m:
            cur["running"] = int(m.group(1))
            continue
        m = TESTLINE.match(line)
        if m:
            cur["tests"].append((m.group(1), m.group(2)))
            continue
        m = RESULT.match(line)
        if m:
            cur["result"] = {
                "status": m.group(1), "passed": int(m.group(2)), "failed": int(m.group(3)),
                "ignored": int(m.group(4)), "measured": int(m.group(5)),
                "filtered": int(m.group(6)), "finished_s": m.group(7) or "",
            }
    return meta, bins


def read_env(path):
    """The provenance file beside a cargo log: `key<TAB>value` lines, '#' comments."""
    env = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#") and "\t" in line:
            k, v = line.split("\t", 1)
            env[k.strip()] = v.strip()
    return env


def shown(path):
    """A path as written into the tables: relative to the working directory, or
    the bare file name when it lies outside it (no absolute local paths)."""
    try:
        return str(path.resolve().relative_to(pathlib.Path.cwd().resolve()))
    except ValueError:
        return f"{path.name} (outside the working directory)"


def exec_name(name):
    """Strip the harness's ' - should panic' / ' - compile fail' suffixes."""
    return re.sub(r" - (?:should panic|compile fail|should panic with .*)$", "", name)


# ------------------------------------------------------------- shell analysis


def shell_code(src):
    """Per-line code view of a bash file: comments and heredoc bodies removed,
    quoted literal text blanked (command substitutions inside quotes kept)."""
    lines = src.split("\n")
    code, heredoc_line = [], set()
    stack = ["code"]
    pending = []
    li = 0
    while li < len(lines):
        s = lines[li]
        out = list(s)
        i = 0
        while i < len(s):
            top = stack[-1]
            c = s[i]
            if top in ("code", "cmd", "bt", "arith", "param"):
                if c == "\\":
                    i += 2
                    continue
                if c == "#" and top in ("code", "cmd", "bt") and (i == 0 or s[i - 1] in " \t;&|()"):
                    for k in range(i, len(s)):
                        out[k] = " "
                    break
                if c == "'" and top != "arith":
                    j = s.find("'", i + 1)
                    if s[i - 1:i] == "$":
                        j = i + 1
                        while j < len(s) and s[j] != "'":
                            j += 2 if s[j] == "\\" else 1
                        j = j if j < len(s) else -1
                    if j < 0:
                        for k in range(i + 1, len(s)):
                            out[k] = " "
                        stack.append("sq")
                        break
                    for k in range(i + 1, j):
                        out[k] = " "
                    i = j + 1
                    continue
                if c == '"' and top != "arith":
                    stack.append("dq")
                    i += 1
                    continue
                if s.startswith("$((", i):
                    stack.append("arith")
                    i += 3
                    continue
                if s.startswith("$(", i):
                    stack.append("cmd")
                    i += 2
                    continue
                if s.startswith("${", i):
                    stack.append("param")
                    i += 2
                    continue
                if c == "`":
                    if top == "bt":
                        stack.pop()
                    else:
                        stack.append("bt")
                    i += 1
                    continue
                if top == "arith" and s.startswith("))", i):
                    stack.pop()
                    i += 2
                    continue
                if top == "cmd" and c == ")":
                    stack.pop()
                    i += 1
                    continue
                if top == "param" and c == "}":
                    stack.pop()
                    i += 1
                    continue
                if s.startswith("<<<", i):
                    i += 3  # a here-string, not a heredoc
                    continue
                if top in ("code", "cmd") and s.startswith("<<", i):
                    m = re.match(r"<<(-?)\s*(?:'([^']+)'|\"([^\"]+)\"|\\?([A-Za-z_]\w*))", s[i:])
                    if m:
                        pending.append((m.group(2) or m.group(3) or m.group(4), m.group(1) == "-"))
                        i += m.end()
                        continue
                i += 1
            elif top == "dq":
                if c == "\\":
                    out[i] = " "
                    if i + 1 < len(s):
                        out[i + 1] = " "
                    i += 2
                    continue
                if c == '"':
                    stack.pop()
                    i += 1
                    continue
                if s.startswith("$(", i) and not s.startswith("$((", i):
                    stack.append("cmd")
                    i += 2
                    continue
                if s.startswith("${", i):
                    stack.append("param")
                    i += 2
                    continue
                out[i] = " "
                i += 1
            elif top == "sq":
                j = s.find("'", i)
                end = len(s) if j < 0 else j
                for k in range(i, end):
                    out[k] = " "
                if j < 0:
                    break
                stack.pop()
                i = j + 1
        code.append("".join(out))
        li += 1
        while pending and stack[-1] in ("code", "cmd"):
            delim, dash = pending.pop(0)
            while li < len(lines):
                body = lines[li]
                code.append("")
                heredoc_line.add(li + 1)
                li += 1
                if (body.lstrip("\t") if dash else body) == delim:
                    break
    return code, heredoc_line


CALL = re.compile(
    r"(?:^|[;&|({!]|\bthen\b|\belse\b|\bdo\b|\btime\b)\s*(expect_\w+|pass|fail|skip)\b(?!\s*\(\))"
)
FUNC_DEF = re.compile(r"^\s*(?:function\s+)?([A-Za-z_][\w]*)\s*\(\)\s*(\{)?")


def shell_structure(src):
    """Functions (name -> (start, end) line span) and every helper call site."""
    code, heredoc = shell_code(src)
    funcs = {}
    i = 0
    while i < len(code):
        m = FUNC_DEF.match(code[i])
        if m:
            depth, j, started = 0, i, False
            while j < len(code):
                for tok in re.finditer(r"(?:^|(?<=[\s;]))([{}])(?=[\s;]|$)", code[j]):
                    depth += 1 if tok.group(1) == "{" else -1
                    started = True
                if started and depth <= 0:
                    break
                j += 1
            funcs.setdefault(m.group(1), []).append((i + 1, j + 1))
            i += 1
            continue
        i += 1
    # loop nesting by do/done words at command position
    loops, depth_at = [], []
    stack = []
    for idx, line in enumerate(code):
        depth_at.append([dict(x) for x in stack])
        for tok in re.finditer(r"(?:^|[;&|]|\s)(do|done)(?=[\s;)]|$)", line):
            if tok.group(1) == "do":
                raw = src.split("\n")[idx]
                hdr = re.search(r"\bfor\s+\w+\s+in\s+(.*?);\s*do\b", raw)
                words = None
                if hdr and not re.search(r"[$`*?\[]", hdr.group(1)):
                    words = len(hdr.group(1).split())
                stack.append({"line": idx + 1, "words": words})
            elif stack:
                stack.pop()
        loops.append(len(stack))
    calls = []
    for idx, line in enumerate(code):
        for m in CALL.finditer(line):
            calls.append({"line": idx + 1, "helper": m.group(1),
                          "loops": depth_at[idx] if idx < len(depth_at) else []})
    return funcs, calls, heredoc, len(stack)


def selftest_static(src):
    funcs, calls, heredoc, open_loops = shell_structure(src)
    lines = src.split("\n")

    def owner(line):
        best = None
        for name, spans in funcs.items():
            for a, b in spans:
                if a < line <= b and (best is None or a > best[1]):
                    best = (name, a, b)
        return best

    for c in calls:
        o = owner(c["line"])
        c["func"] = o[0] if o else None
    helpers = {n for n in funcs if n.startswith("expect_")} | {"pass", "fail", "skip"}
    body_calls = collections.defaultdict(list)
    for c in calls:
        if c["func"]:
            body_calls[c["func"]].append(c)
    wrappers = sorted(f for f in body_calls if f not in helpers)

    memo = {}

    def per_call(name, seen=()):
        if name in ("pass",) or name.startswith("expect_"):
            return 1
        if name in ("fail", "skip"):
            return 0
        if name in memo:
            return memo[name]
        if name in seen:
            return 0
        total = 0
        for c in body_calls.get(name, []):
            total += per_call(c["helper"], seen + (name,))
        memo[name] = total
        return total

    # call sites of wrapper functions outside any function body
    wrapper_calls = []
    for idx, raw in enumerate(lines):
        if idx + 1 in heredoc:
            continue
        for w in wrappers:
            if re.search(r"(?:^|[;&|({!]|\bthen\b|\belse\b|\bdo\b)\s*%s\b(?!\s*\(\))" % re.escape(w), raw):
                o = owner(idx + 1)
                if not o:
                    wrapper_calls.append((idx + 1, w))

    top = [c for c in calls if c["func"] is None]
    in_helpers = [c for c in calls if c["func"] in helpers]
    counts = collections.Counter(c["helper"] for c in top)
    green = sum(1 for c in top if c["helper"] == "pass" or c["helper"].startswith("expect_"))
    expanded = 0.0
    loop_unknown = 0
    loop_known_extra = 0
    for c in top:
        k = per_call(c["helper"])
        if not k:
            continue
        mult = 1
        for lp in c["loops"]:
            if lp["words"] is None:
                loop_unknown += 1
            else:
                mult *= lp["words"]
        loop_known_extra += k * (mult - 1)
        expanded += k * mult
    for line, w in wrapper_calls:
        expanded += per_call(w)
    # sanity: each expect_* helper ends in pass or fail
    expect_ok = {}
    for n in sorted(funcs):
        if n.startswith("expect_"):
            hs = {c["helper"] for c in body_calls.get(n, [])}
            expect_ok[n] = ("pass" in hs and "fail" in hs) or any(h.startswith("expect_") for h in hs)
    return {
        "funcs": funcs, "calls": calls, "top": top, "counts": counts,
        "green_sites": green, "expanded": int(expanded), "wrappers": wrappers,
        "wrapper_calls": wrapper_calls, "per_call": {w: per_call(w) for w in wrappers},
        "loop_sites_unknown": loop_unknown, "loop_known_extra": loop_known_extra,
        "in_helpers": in_helpers, "heredoc_lines": len(heredoc), "open_loops": open_loops,
        "expect_ok": expect_ok,
        "skips": [c for c in top if c["helper"] == "skip"],
        "fail_sites": sum(1 for c in top if c["helper"] == "fail"),
    }


def find_line(text, pattern, start=0):
    """1-based line of the first regex match at or after line `start`, or 0."""
    for i, line in enumerate(text.split("\n")):
        if i + 1 >= start and re.search(pattern, line):
            return i + 1
    return 0


# ------------------------------------------------------------------------ main


def write_tsv(path, header, rows, comments=()):
    with path.open("w", newline="", encoding="utf-8") as fh:
        for c in comments:
            fh.write(f"# {c}\n")
        w = csv.writer(fh, delimiter="\t", lineterminator="\n")
        w.writerow(header)
        for r in rows:
            w.writerow(["" if v is None else v for v in r])


def tri(v):
    return "yes" if v is True else ("no" if v is False else "unknown")


def static_suite(repo, rev):
    """Every test fn and doc-test block at rev, with the facts that decide whether
    cargo test runs it. Returns a dict of the lists main() reports."""
    files = tree(repo, rev)
    root_manifest = blobs(repo, [f"{rev}:Cargo.toml"])[f"{rev}:Cargo.toml"] if "Cargo.toml" in files else None
    manifests = sorted(str(pathlib.PurePosixPath(f).parent) for f in files
                       if f.endswith("/Cargo.toml") and f.count("/") == 1)
    root_nocomment = "\n".join(strip_toml_comment(ln) for ln in (root_manifest or "").split("\n"))
    ws = re.search(r"members\s*=\s*\[([^\]]*)\]", root_nocomment)
    if ws:  # a workspace: its members, globs expanded against directories holding a manifest
        members = sorted({d for pat in re.findall(r'"([^"]+)"', ws.group(1))
                          for d in manifests if fnmatch.fnmatch(d, pat)})
    else:  # before the workspace split: every top-level directory holding a package manifest
        members = manifests
    rs_files = [f for f in files if f.endswith(".rs")]
    texts = blobs(repo, [f"{rev}:{f}" for f in rs_files + [f"{m}/Cargo.toml" for m in members]])
    sources = {f: texts[f"{rev}:{f}"] for f in rs_files}

    # ---------------------------------------------------------- static: rust
    static_rows, doc_rows, reached = [], [], set()
    targets_by_pkg, missing_mods, macro_defs, cfg_attr_seen, unknown_cfg = {}, [], [], [], []
    for member in sorted(members):
        pkg, targets = discover_targets(member, texts[f"{rev}:{member}/Cargo.toml"], files)
        targets_by_pkg[member] = (pkg, targets)
        for kind, name, root, runs, doctest in targets:
            tree_, missing = walk_target(member, root, sources)
            missing_mods += [(member, root, m) for m in missing]
            tlabel = f"{kind}:{name}"
            tkind = "integration" if kind == "test" else ("bench" if kind == "bench" else "inline-unit")
            for path, modpath, inherited, parsed in tree_:
                full = f"{member}/{path}"
                reached.add(full)
                for line, raw in parsed["cfg_attr"]:
                    cfg_attr_seen.append((full, line, raw))
                for mac in parsed["macros"]:
                    macro_defs.append((member, full, mac))
                for t in parsed["tests"]:
                    chain = inherited + t["cfgs"]
                    compiled = eval_chain(chain)
                    if compiled is None:
                        unknown_cfg.append((full, t["line"], chain))
                    paths = [a["path"] for a in t["attrs"]]
                    ign = [a["raw"] for a in t["attrs"] if a["path"] == "ignore"]
                    sp = [a["raw"] for a in t["attrs"] if a["path"] == "should_panic"]
                    reason = ""
                    if ign:
                        m = re.search(r'=\s*"((?:[^"\\]|\\.)*)"', ign[0])
                        reason = m.group(1) if m else ""
                    if runs is not True:
                        why = runs
                    elif t["nested_in_fn"]:
                        why = "nested in a fn body (harness never collects it)"
                    elif compiled is False:
                        why = "cfg excludes it from the host test build"
                    elif compiled is None:
                        why = "cfg undecidable"
                    else:
                        why = ""
                    static_rows.append({
                        "package": pkg, "crate_dir": member, "target": tlabel, "kind": tkind,
                        "file": full, "line": t["line"],
                        "module_path": "::".join(modpath + t["inline"]),
                        "name": t["name"],
                        "test_attr": ",".join(p for p in paths if is_test_attr(p)),
                        "ignore": "yes" if ign else "no", "ignore_reason": reason,
                        "should_panic": "yes" if sp else "no",
                        "cfg": " & ".join(chain), "compiled_on_host": tri(compiled),
                        "runs_under_cargo_test": "yes" if not why else "no",
                        "not_run_because": why, "macro": "no",
                        "executed": "",
                    })
                if doctest:
                    for blk in doc_blocks(parsed["docs"]):
                        is_rust, ignored, flags = lang_string(blk["info"])
                        starts = [0] + [m.end() for m in re.finditer("\n", parsed["stripped"])]
                        off = starts[blk["line"] - 1] if blk["line"] - 1 < len(starts) else 0
                        chain = inherited + enclosing_cfgs(parsed, off)
                        if blk["kind"] == "outer":
                            chain += item_cfgs_before(parsed, sources[full], blk["first"])
                            chain += item_cfgs_after(parsed, sources[full], blk["last"])
                        compiled = eval_chain(chain, doc=True)
                        if not is_rust:
                            why = f"info string '{blk['info']}' is not Rust to rustdoc"
                        elif compiled is False:
                            why = "cfg excludes the item from the doc build"
                        elif compiled is None:
                            why = "cfg undecidable"
                        else:
                            why = ""
                        doc_rows.append({
                            "package": pkg, "crate_dir": member, "target": f"doc:{name}",
                            "kind": "doc-test", "file": full, "line": blk["line"],
                            "module_path": "::".join(modpath),
                            "name": f"{'indented' if blk['indented'] else 'fenced'} block"
                                    f" ({blk['kind']} doc, info '{blk['info']}')",
                            "test_attr": ",".join(flags),
                            "ignore": "yes" if (ignored and is_rust) else "no",
                            "ignore_reason": "rustdoc 'ignore'" if (ignored and is_rust) else "",
                            "should_panic": "yes" if "should_panic" in flags else "no",
                            "cfg": " & ".join(chain), "compiled_on_host": tri(compiled),
                            "runs_under_cargo_test": "yes" if not why else "no",
                            "not_run_because": why, "macro": "no", "executed": "",
                            "indented": blk["indented"],
                        })
    # macro-generated tests
    test_macros = [(member, f, m) for member, f, m in macro_defs if m["tests_in_body"]]
    for member, fdef, mac in test_macros:
        pat = re.compile(r"\b%s!\s*[\(\[\{]" % re.escape(mac["name"]))
        for f in sorted(x for x in reached if x.startswith(member + "/")):
            stripped = strip_rust(sources[f])[0]
            for mm in pat.finditer(stripped):
                for k in range(mac["tests_in_body"]):
                    static_rows.append({
                        "package": targets_by_pkg[member][0], "crate_dir": member,
                        "target": "", "kind": "macro-generated", "file": f,
                        "line": line_of(sources[f], mm.start()), "module_path": "",
                        "name": f"<{mac['name']}! invocation, test {k + 1}>",
                        "test_attr": "test", "ignore": "", "ignore_reason": "",
                        "should_panic": "", "cfg": "", "compiled_on_host": "unknown",
                        "runs_under_cargo_test": "unknown", "not_run_because": "",
                        "macro": "yes" + (" (body repeats with $(...)*: count is a floor)"
                                          if mac["repetition"] else ""),
                        "executed": "",
                    })
    orphans = sorted(f for f in sources if any(f.startswith(m + "/") for m in members)
                     and f not in reached)
    orphan_tests = []
    for f in orphans:
        p = parse_rust(sources[f])
        for t in p["tests"]:
            orphan_tests.append((f, t["line"], t["name"]))
            static_rows.append({
                "package": "", "crate_dir": f.split("/")[0], "target": "(none)",
                "kind": "orphan", "file": f, "line": t["line"],
                "module_path": "", "name": t["name"], "test_attr": "test", "ignore": "",
                "ignore_reason": "", "should_panic": "", "cfg": "",
                "compiled_on_host": "no", "runs_under_cargo_test": "no",
                "not_run_because": "file is reached by no target's module tree",
                "macro": "no", "executed": "",
            })
    return {"files": files, "members": members, "rs_files": rs_files, "sources": sources, "static_rows": static_rows, "doc_rows": doc_rows, "targets_by_pkg": targets_by_pkg, "missing_mods": missing_mods, "cfg_attr_seen": cfg_attr_seen, "unknown_cfg": unknown_cfg, "test_macros": test_macros, "orphans": orphans, "orphan_tests": orphan_tests}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--repo", default="code/northern-lights")
    ap.add_argument("--rev", default="e0324546", help="commit at the end of the study window")
    ap.add_argument("--out", default="analysis/recount")
    ap.add_argument("--cargo-log", default=DEFAULT_LOG,
                    help="cargo test log of --rev; provenance is read from the same stem + .env")
    args = ap.parse_args()

    repo, out = pathlib.Path(args.repo), pathlib.Path(args.out)
    if not (repo / ".git").exists():
        sys.exit(f"{repo} is not checked out -- run: git submodule update --init")
    rev = git(repo, "rev-parse", args.rev).strip()
    rev_dates = git(repo, "log", "-1", "--format=%aI %cI", rev).split()

    # the cargo log and its provenance are checked before anything is written
    log_path = pathlib.Path(args.cargo_log)
    env_path = log_path.with_suffix(".env")
    if not log_path.is_file():
        sys.exit(f"cargo log not found: {log_path} -- nothing written")
    meta, bins = parse_log(log_path.read_text(encoding="utf-8", errors="replace"))
    if not meta["complete"]:
        sys.exit(f"cargo log {log_path} has no 'exit=' line (incomplete run) -- nothing written")
    env = read_env(env_path) if env_path.is_file() else {}
    env_commit = env.get("commit", "").split()[:1]
    if env_commit and not rev.startswith(env_commit[0]):
        sys.exit(f"{env_path} says the log is of commit {env_commit[0]}, not --rev {rev[:8]} -- nothing written")
    env_exit = env.get("exit", "").split()[:1]
    if env_exit and env_exit[0] != str(meta["exit"]):
        sys.exit(f"{env_path} says exit {env_exit[0]}, the log says exit={meta['exit']} -- nothing written")
    out.mkdir(parents=True, exist_ok=True)
    st0 = static_suite(repo, rev)
    (files, members, rs_files, sources, static_rows, doc_rows, targets_by_pkg, missing_mods, cfg_attr_seen, unknown_cfg, test_macros, orphans, orphan_tests) = (
        st0["files"], st0["members"], st0["rs_files"], st0["sources"], st0["static_rows"], st0["doc_rows"], st0["targets_by_pkg"], st0["missing_mods"], st0["cfg_attr_seen"], st0["unknown_cfg"], st0["test_macros"], st0["orphans"], st0["orphan_tests"])

    # raw grep figures, over every *.rs file in the tree (the second count's method)
    grep_occ = sum(sources[f].count("#[test]") for f in rs_files)
    grep_lines = sum(1 for f in rs_files for ln in sources[f].split("\n") if "#[test]" in ln)
    grep_linestart = sum(1 for f in rs_files for ln in sources[f].split("\n")
                         if re.match(r"\s*#\[test\]", ln))
    lexed_attrs = sum(len(re.findall(r"#\[\s*test\s*\]", strip_rust(sources[f])[0])) for f in rs_files)
    grep_by_file = collections.Counter()
    for f in rs_files:
        k = sources[f].count("#[test]")
        if k:
            grep_by_file[f] = k

    # ------------------------------------------------------- executed: log
    # toolchain and machine come from the provenance file, never from PATH
    toolchain_source = "the log itself" if meta["rustc"] and meta["cargo"] else "not recorded"
    if env.get("rustc") or env.get("cargo"):
        meta["rustc"] = env.get("rustc") or meta["rustc"]
        meta["cargo"] = env.get("cargo") or meta["cargo"]
        toolchain_source = shown(env_path)
    tindex = {}
    for member, (pkg, targets) in targets_by_pkg.items():
        for kind, name, root, runs, doctest in targets:
            tindex[(root, name.replace("-", "_"))] = (pkg, member, f"{kind}:{name}", kind)
            if kind == "lib":
                tindex[("doc", name)] = (pkg, member, f"doc:{name}", "doc")
    exec_rows = []
    executed = {}
    incomplete = set()
    for b in bins:
        if b["doc"]:
            key = ("doc", b["doc"])
        else:
            stem = pathlib.PurePosixPath(b["binary"]).name
            tname = re.sub(r"-[0-9a-f]{16}$", "", stem)
            key = (b["src"], tname)
        pkg, member, tlabel, kind = tindex.get(key, ("?", "?", f"?:{key[1]}", "?"))
        bkind = {"lib": "unit (lib)", "bin": "unit (bin)", "example": "unit (example)",
                 "test": "integration", "doc": "doc-test"}.get(kind, "?")
        r = b["result"] or {}
        listed = collections.Counter(
            "ok" if res == "ok" else ("ignored" if res.startswith("ignored") else
                                      ("failed" if res == "FAILED" else "other"))
            for _, res in b["tests"])
        executed[tlabel] = {exec_name(nm): res for nm, res in b["tests"]}
        if not b["result"]:
            incomplete.add(tlabel)
        exec_rows.append([
            bkind, pkg, member, tlabel, b["src"] or "(rustdoc)", b["binary"] or f"Doc-tests {b['doc']}",
            b["running"] if b["running"] is not None else "",
            r.get("passed", ""), r.get("failed", ""), r.get("ignored", ""),
            r.get("measured", ""), r.get("filtered", ""), r.get("finished_s", ""),
            listed["ok"], listed["ignored"], listed["failed"],
            "complete" if b["result"] else "no 'test result:' line (log incomplete or binary crashed)",
        ])

    def total(rows, label):
        sums = [0] * 4
        run = 0
        secs = 0.0
        for r in rows:
            run += r[6] or 0
            for k in range(4):
                sums[k] += r[7 + k] or 0
            secs += float(r[12] or 0)
        return [label, "", "", "", "", "", run, *sums, sum(int(r[11] or 0) for r in rows),
                f"{secs:.2f}", sum(r[13] for r in rows), sum(r[14] for r in rows),
                sum(r[15] for r in rows), f"{len(rows)} binaries"]

    exec_rows_sorted = exec_rows  # log order is cargo's own run order; kept
    nondoc = [r for r in exec_rows if r[0] != "doc-test"]
    docr = [r for r in exec_rows if r[0] == "doc-test"]
    totals = [total(nondoc, "TOTAL non-doc (lib+bin+example+integration)"),
              total(docr, "TOTAL doc-tests"),
              total(exec_rows, "TOTAL all binaries")]
    nr = "(not recorded)"
    comments = [
        f"log: {shown(log_path)}; provenance: {shown(env_path) if env else 'none (no .env beside the log)'}",
        f"log complete: yes, exit={meta['exit']}",
        f"command: {meta['command'] or env.get('command') or nr}",
        f"commit: {env.get('commit', nr)}; checkout: {env.get('checkout', nr)}",
        f"rustc: {meta['rustc'] or nr} | cargo: {meta['cargo'] or nr} | toolchain source: {toolchain_source}",
        f"machine: {env.get('machine', nr)}; run date: {env.get('run_date', nr)}; profile: {env.get('profile', nr)}",
        f"note: {env.get('note', nr)}",
        f"build profile: {meta['profile']}; compile step finished in {meta['build_s']} s;"
        f" whole command wall {meta['wall_total_s']} s (user {meta['user_s']} s, sys {meta['sys_s']} s)",
        "finished_s is the harness's own 'finished in' per binary (test execution only, no build);"
        " task.sh test-total = sum of passed over all binaries",
    ]
    write_tsv(out / "tests-executed.tsv",
              ["binary_kind", "package", "crate_dir", "target", "src", "binary", "running",
               "passed", "failed", "ignored", "measured", "filtered_out", "finished_s",
               "listed_ok", "listed_ignored", "listed_failed", "status"],
              exec_rows_sorted + totals, comments)

    # ------------------------------------------------------- reconciliation
    for r in static_rows:
        if r["runs_under_cargo_test"] != "yes":
            r["executed"] = "not run"
            continue
        ran = executed.get(r["target"])
        if ran is None:
            r["executed"] = "binary not in log"
            continue
        full = "::".join([p for p in [r["module_path"], r["name"]] if p])
        res = ran.pop(full, None)
        if res is None:
            res = "binary incomplete in log" if r["target"] in incomplete else "MISSING from log"
        r["executed"] = res
    doc_exec = {}
    for tlabel, ran in executed.items():
        if tlabel.startswith("doc:"):
            for nm, res in ran.items():
                m = re.match(r"^(\S+) - .*\(line (\d+)\)", nm)
                if m:
                    f = m.group(1)
                    member = next((mb for mb, (pk, tg) in targets_by_pkg.items()
                                   if f"doc:{tg[0][1]}" == tlabel and tg and tg[0][0] == "lib"), "")
                    if member and not f.startswith(member + "/"):
                        f = f"{member}/{f}"  # rustdoc ran from the package, not the workspace root
                    doc_exec[(tlabel, f, int(m.group(2)))] = (nm, res)
    for r in doc_rows:
        hit = doc_exec.pop((r["target"], r["file"], r["line"]), None)
        if r["runs_under_cargo_test"] != "yes":
            r["executed"] = "not run" if hit is None else f"RAN ({hit[1]}) although static says not"
        elif r["target"] not in executed:
            r["executed"] = "binary not in log"
        else:
            r["executed"] = "MISSING from log" if hit is None else hit[1]
    executed_only = []
    for tlabel, ran in sorted(executed.items()):
        if tlabel.startswith("doc:"):
            continue
        for nm, res in sorted(ran.items()):
            executed_only.append((tlabel, nm, res))
    for (tlabel, f, ln), (nm, res) in sorted(doc_exec.items()):
        executed_only.append((tlabel, nm, res))

    cols = ["package", "crate_dir", "target", "kind", "file", "line", "module_path", "name",
            "test_attr", "ignore", "ignore_reason", "should_panic", "cfg", "compiled_on_host",
            "runs_under_cargo_test", "not_run_because", "macro", "executed"]
    all_rows = sorted(static_rows + doc_rows, key=lambda r: (r["crate_dir"], r["kind"], r["target"],
                                                             r["file"], int(r["line"]), r["name"]))
    write_tsv(out / "tests-static.tsv", cols, [[r[c] for c in cols] for r in all_rows])

    # ------------------------------------------------------------- summary
    S = []  # section, package, kind, metric, value, definition

    def add(section, pkg, kind, metric, value, definition):
        S.append([section, pkg, kind, metric, value, definition])

    groups = collections.defaultdict(list)
    for r in all_rows:
        groups[(r["package"] or r["crate_dir"], r["kind"])].append(r)
    exec_by = collections.defaultdict(lambda: collections.Counter())
    for row in exec_rows:
        k = {"unit (lib)": "inline-unit", "unit (bin)": "inline-unit",
             "unit (example)": "inline-unit", "integration": "integration",
             "doc-test": "doc-test"}.get(row[0], "?")
        c = exec_by[(row[1], k)]
        c["run"] += row[6] or 0
        c["passed"] += row[7] or 0
        c["failed"] += row[8] or 0
        c["ignored"] += row[9] or 0
    keys = sorted(set(groups) | set(exec_by))
    for pkg, kind in keys:
        rows = groups.get((pkg, kind), [])
        e = exec_by.get((pkg, kind), collections.Counter())
        sec = "by-package-kind"
        add(sec, pkg, kind, "static_items", len(rows),
            "test fns (kind inline-unit/integration) or Rust doc code blocks (doc-test) found statically")
        add(sec, pkg, kind, "static_run_by_cargo_test",
            sum(1 for r in rows if r["runs_under_cargo_test"] == "yes"),
            "of those, compiled in the host test build of a target cargo test runs")
        add(sec, pkg, kind, "static_ignored",
            sum(1 for r in rows if r["ignore"] == "yes" and r["runs_under_cargo_test"] == "yes"),
            "#[ignore] (or rustdoc 'ignore') among those run")
        add(sec, pkg, kind, "static_should_panic", sum(1 for r in rows if r["should_panic"] == "yes"),
            "#[should_panic]")
        add(sec, pkg, kind, "static_not_run",
            sum(1 for r in rows if r["runs_under_cargo_test"] != "yes"),
            "found but never run by cargo test (cfg-excluded, test=false target, non-Rust info string, orphan)")
        add(sec, pkg, kind, "executed_listed", e["run"], "'running N tests' summed over the binaries")
        add(sec, pkg, kind, "executed_passed", e["passed"], "'test result:' passed")
        add(sec, pkg, kind, "executed_ignored", e["ignored"], "'test result:' ignored")
        add(sec, pkg, kind, "executed_failed", e["failed"], "'test result:' failed")
        add(sec, pkg, kind, "matched", sum(1 for r in rows if r["executed"] in ("ok", "ignored")
                                         or r["executed"].startswith("ignored")),
            "static rows found by name (doc-tests: file+line) in the log")
        add(sec, pkg, kind, "static_missing_from_log",
            sum(1 for r in rows if r["executed"] == "MISSING from log"),
            "static says it runs, the log does not list it")

    nondoc_static = [r for r in static_rows if r["runs_under_cargo_test"] == "yes"]
    doc_static = [r for r in doc_rows if r["runs_under_cargo_test"] == "yes"]
    sec = "reconciliation"
    add(sec, "ALL", "inline-unit+integration", "static_test_fns_all",
        sum(1 for r in static_rows if r["kind"] in ("inline-unit", "integration")),
        "every test-attributed fn in a target's module tree")
    add(sec, "ALL", "inline-unit+integration", "static_test_fns_run", len(nondoc_static),
        "of those, run by cargo test on the host")
    add(sec, "ALL", "inline-unit+integration", "static_not_run_cfg",
        sum(1 for r in static_rows if r["not_run_because"].startswith("cfg excludes")),
        "excluded by cfg (e.g. target_arch = wasm32) from the host test build")
    add(sec, "ALL", "inline-unit+integration", "static_not_run_test_false",
        sum(1 for r in static_rows if "test = false" in r["not_run_because"]),
        "in a target whose manifest says or defaults to test = false (examples and benches by default)")
    add(sec, "ALL", "inline-unit+integration", "static_not_run_required_features",
        sum(1 for r in static_rows if "required-features" in r["not_run_because"]),
        "in a target with required-features (cargo test enables no features, so skips it)")
    add(sec, "ALL", "inline-unit+integration", "static_nested_in_fn",
        sum(1 for r in static_rows if r["not_run_because"].startswith("nested")), "never collected")
    add(sec, "ALL", "macro-generated", "test_emitting_macros", len(test_macros),
        "macro_rules! whose body contains #[test]")
    add(sec, "ALL", "macro-generated", "macro_test_instances",
        sum(1 for r in static_rows if r["kind"] == "macro-generated"),
        "invocations x #[test] in the body")
    add(sec, "ALL", "orphan", "orphan_files", len(orphans), "member .rs files no target reaches")
    add(sec, "ALL", "orphan", "orphan_tests", len(orphan_tests), "#[test] fns in orphan files")
    add(sec, "ALL", "doc-test", "doc_code_blocks_in_lib_docs", len(doc_rows),
        "fenced or indented code blocks in lib-target doc comments")
    add(sec, "ALL", "doc-test", "doc_blocks_not_rust",
        sum(1 for r in doc_rows if r["not_run_because"].startswith("info string")),
        "info string makes rustdoc treat it as another language (text, sh, ...)")
    add(sec, "ALL", "doc-test", "doc_blocks_cfg_excluded",
        sum(1 for r in doc_rows if r["not_run_because"].startswith("cfg")),
        "inside cfg(test) or wasm32-gated code")
    add(sec, "ALL", "doc-test", "doc_tests_static", len(doc_static), "Rust doc blocks rustdoc will run")
    add(sec, "ALL", "doc-test", "doc_tests_static_ignored", sum(1 for r in doc_static if r["ignore"] == "yes"),
        "of which 'ignore'")
    add(sec, "ALL", "doc-test", "doc_tests_indented_flagged",
        sum(1 for r in doc_rows if r.get("indented")), "heuristic markdown indented code blocks")
    add(sec, "ALL", "doc-test", "doc_blocks_outside_lib",
        sum(1 for f in rs_files for blk in doc_blocks(strip_rust(sources[f])[1])) - len(doc_rows),
        "code blocks in doc comments of bin/test/example files (rustdoc never runs them) or orphans")
    add(sec, "ALL", "ALL", "static_missing_from_log",
        sum(1 for r in static_rows + doc_rows if r["executed"] == "MISSING from log"),
        "static says it runs, log does not list it")
    add(sec, "ALL", "ALL", "executed_not_in_static", len(executed_only),
        "log lists it, no static row matches (" + "; ".join(f"{t} {n}" for t, n, _ in executed_only[:5]) + ")")
    add(sec, "ALL", "ALL", "cfg_attr_attributes", len(cfg_attr_seen),
        "#[cfg_attr(...)] seen in reached files (could add test/ignore conditionally): "
        + "; ".join(f"{f}:{ln}" for f, ln, _ in cfg_attr_seen[:5]))
    add(sec, "ALL", "ALL", "unknown_cfg_tests", len(unknown_cfg), "tests whose cfg could not be decided")
    add(sec, "ALL", "ALL", "unresolved_mod_files", len(missing_mods),
        "mod declarations whose file was not found: " + "; ".join(f"{a}/{c}" for a, b, c in missing_mods[:5]))

    sec = "headline"
    nd = totals[0]
    dt = totals[1]
    al = totals[2]
    add(sec, "ALL", "grep", "grep_occurrences_#[test]_in_rs", grep_occ,
        "literal '#[test]' occurrences in every *.rs file at rev, comments and strings included "
        "(the second count's 2,385); files: " + ", ".join(f"{f}={k}" for f, k in grep_by_file.most_common(3)))
    add(sec, "ALL", "grep", "grep_lines_with_#[test]_in_rs", grep_lines,
        "lines containing '#[test]' (git grep -c / grep -c semantics)")
    add(sec, "ALL", "grep", "grep_lines_starting_#[test]_in_rs", grep_linestart,
        "lines whose first non-blank text is '#[test]'")
    add(sec, "ALL", "lexed", "test_attributes_outside_comments_strings", lexed_attrs,
        "'#[test]' tokens left after blanking comments and literals")
    purity = "crate/tests/purity.rs"
    if purity in sources:
        add(sec, "aurora-kernel", "grep", "purity_rs_occurrences_minus_real",
            sources[purity].count("#[test]") - len(parse_rust(sources[purity])["tests"]),
            "occurrences in crate/tests/purity.rs that are its own docs/fixtures, not tests")
    add(sec, "ALL", "static", "test_fns_run_by_cargo_test", len(nondoc_static),
        "test fns cargo test runs on the host (all kinds except doc-test)")
    add(sec, "ALL", "static", "doc_tests_run_by_cargo_test", len(doc_static), "rustdoc blocks")
    add(sec, "ALL", "executed", "nondoc_listed", nd[6], "non-doc tests the binaries listed (passed+ignored+failed)")
    add(sec, "ALL", "executed", "nondoc_passed", nd[7], "non-doc passed")
    add(sec, "ALL", "executed", "nondoc_ignored", nd[9], "non-doc ignored")
    add(sec, "ALL", "executed", "doc_listed", dt[6], "doc-tests listed")
    add(sec, "ALL", "executed", "doc_passed", dt[7], "doc-tests passed")
    add(sec, "ALL", "executed", "doc_ignored", dt[9], "doc-tests ignored")
    add(sec, "ALL", "executed", "test_total_passed", al[7],
        "sum of passed over every 'test result:' line = what `task.sh test-total` prints")
    add(sec, "ALL", "executed", "test_total_ignored", al[9], "sum of ignored, same definition")
    add(sec, "ALL", "executed", "failed", al[8], "sum of failed")
    add(sec, "ALL", "executed", "lib_unit_finished_s",
        next((r[12] for r in exec_rows if r[0] == "unit (lib)" and r[1] == "aurora-kernel"), ""),
        "aurora-kernel lib unit-test binary 'finished in' (execution only)")
    add(sec, "ALL", "executed", "all_binaries_finished_s", al[12], "sum of 'finished in' over every binary")
    add(sec, "ALL", "executed", "build_s", meta["build_s"], "cargo 'Finished `test` profile' compile time")
    add(sec, "ALL", "executed", "command_wall_s", meta["wall_total_s"], "zsh time 'total' for the whole command")

    # session-reported totals (SESSIONS.d, UTC file-name stamps)
    sess = sorted(f for f in files if re.match(r"^SESSIONS\.d/\d{8}-\d{6}Z-.*\.md$", f))
    stexts = blobs(repo, [f"{rev}:{f}" for f in sess])
    cargo_reports, selftest_reports = [], []
    for f in sess:
        t = stexts[f"{rev}:{f}"] or ""
        stamp = re.match(r"^SESSIONS\.d/(\d{8})-(\d{6})Z", f)
        when = datetime.datetime.strptime(stamp.group(1) + stamp.group(2), "%Y%m%d%H%M%S").replace(tzinfo=UTC)
        for m in CARGO_QUOTE.finditer(t):
            n = int(m.group(1).replace(",", ""))
            if n >= 500 and not CARGO_NOT_AFTER.search(t[max(0, m.start() - 24):m.start()]):
                ign = m.group(2) or m.group(3) or m.group(4) or ""
                cargo_reports.append((when, f, n, ign, t.count("\n", 0, m.start()) + 1))
        quoted = {}  # one report per (log, figure), cited at its first 'selftest N' line,
        for rx in SELFTEST_QUOTES:  # else at its first 'N checks' line
            for m in rx.finditer(t):
                n = int(m.group(1).replace(",", ""))
                if n < 500 or n in quoted or SELFTEST_NOT_AFTER.search(t[max(0, m.start(1) - 6):m.start(1)]):
                    continue
                quoted[n] = t.count("\n", 0, m.start()) + 1
        selftest_reports += [(when, f, n, ln) for n, ln in quoted.items()]
    sec = "session-reported-cargo-total"
    for tzlabel, tz, tzname, suffix in (("day-utc", UTC, "UTC", "Z"),
                                        ("day-cest", CEST, "Europe/Stockholm (CEST)", " CEST")):
        per_day = collections.defaultdict(list)
        for when, f, n, ign, ln in cargo_reports:
            per_day[when.astimezone(tz).date().isoformat()].append((when, n, ign, f, ln))
        for d in sorted(per_day):
            if not (WINDOW[0] <= d <= WINDOW[1]):
                continue
            v = sorted(per_day[d])
            add(sec, "ALL", tzlabel, d, v[-1][1],
                f"last cargo test total quoted in a SESSIONS.d log stamped this {tzname} day "
                f"({v[-1][0].astimezone(tz).strftime('%H:%M')}{suffix}, {v[-1][3]}:{v[-1][4]}); "
                f"{len(v)} reports, range {min(x[1] for x in v)}-{max(x[1] for x in v)}")
    # the commit that added each session log (its finishing commit, landed)
    added = {}
    cur = None
    for ln in git(repo, "log", "--diff-filter=A", "--name-only", "--format=@@%H %cI", rev, "--", "SESSIONS.d").split("\n"):
        if ln.startswith("@@"):
            cur = ln[2:].split()
        elif ln.strip() and cur:
            added[ln.strip()] = cur
    last_day = WINDOW[1]
    expect_cache = {}
    for when, f, n, ign, ln in sorted(cargo_reports):
        if when.astimezone(CEST).date().isoformat() == last_day or when.date().isoformat() == last_day:
            sha = added.get(f, ("", ""))[0]
            if sha and sha not in expect_cache:
                x = static_suite(repo, sha)
                run_ = [r for r in x["static_rows"] + x["doc_rows"] if r["runs_under_cargo_test"] == "yes"]
                expect_cache[sha] = (sum(1 for r in run_ if r["ignore"] != "yes"),
                                     sum(1 for r in run_ if r["ignore"] == "yes"))
            e = expect_cache.get(sha)
            add(sec, "ALL", "report", f"{when.strftime('%Y-%m-%dT%H:%M')}Z / {when.astimezone(CEST).strftime('%H:%M')} CEST",
                n, f"{f}:{ln} ({ign or '?'} ignored); log added by {sha[:8]}, where the static suite"
                   f" predicts a green test-total of {e[0]} pass, {e[1]} ignored" if e else f"{f}:{ln}")

    # validator: the "What is checked" table and the Defect enum, per day
    vfile = "crate/src/kernel/topo/validate.rs"
    log_lines = git(repo, "log", "--first-parent", "--format=%H %aI %cI", rev).split("\n")
    hist = [ln.split() for ln in log_lines if ln.strip()]
    hist.reverse()  # oldest first
    picks = {}
    for d in days():
        for tzname, tz in (("UTC", UTC), ("CEST", CEST)):
            for which, idx in (("committer", 2), ("author", 1)):
                last = None
                for h in hist:
                    if in_tz(h[idx], tz).date().isoformat() <= d:
                        last = h[0]
                picks[(d, tzname, which)] = last
    vtexts = blobs(repo, [f"{s}:{vfile}" for s in set(picks.values()) if s])

    def vcount(sha):
        t = vtexts.get(f"{sha}:{vfile}") if sha else None
        if not t:
            return ("", "")
        table = re.search(r"//! # What is checked\s*\n((?://!.*\n)+)", t)
        rows = 0
        if table:
            rows = sum(1 for ln in table.group(1).split("\n")
                       if re.match(r"^//! \|", ln) and "---" not in ln and not re.match(r"^//! \| Check \|", ln))
        m = re.search(r"pub enum Defect\s*\{", t)
        variants = ""
        if m:
            st = strip_rust(t)[0]
            body = st[m.end() - 1:match_close(st, m.end() - 1)]
            depth, count = 0, 0
            for tok in re.finditer(r"[{}()\[\]]|\b[A-Z]\w*\b", body):
                x = tok.group(0)
                if x in "{([":
                    depth += 1
                elif x in "})]":
                    depth -= 1
                elif depth == 1:
                    prev = body[:tok.start()].rstrip()
                    if prev.endswith(("{", ",")) or prev.endswith("]"):
                        count += 1
            variants = count
        return (rows, variants)

    sec = "validator-checks"
    vtexts.update(blobs(repo, [f"{rev}:{vfile}"]))
    vr, vv = vcount(rev)
    add(sec, "aurora-kernel", "at-rev", "what_is_checked_table_rows", vr,
        f"rows of the '# What is checked' table in {vfile} at {rev[:8]}")
    add(sec, "aurora-kernel", "at-rev", "defect_enum_variants", vv, f"variants of pub enum Defect in {vfile}")
    for d in days():
        cu, cc = picks[(d, "UTC", "committer")], picks[(d, "CEST", "committer")]
        ru, vu = vcount(cu)
        rc, vc = vcount(cc)
        note = f"last commit by committer date: UTC {cu[:8] if cu else '-'}, CEST {cc[:8] if cc else '-'}"
        differs = False
        for tzname, by_committer in (("UTC", cu), ("CEST", cc)):
            pick = picks[(d, tzname, "author")]
            if pick != by_committer:
                ra, va = vcount(pick)
                note += f"; by author date ({tzname}) {pick[:8] if pick else '-'} -> rows {ra}, variants {va}"
                differs = True
        if differs:
            note += " (an author-date pick is not a clean day boundary: rebased commits keep their author date)"
        add(sec, "aurora-kernel", "day-end", d, f"rows {ru} / variants {vu} (UTC); rows {rc} / variants {vc} (CEST)", note)
    # every commit that changed the table's row count or the enum's variant count
    vhist = [ln.split() for ln in git(repo, "log", "--format=%H %aI %cI", rev, "--", vfile).split("\n") if ln.strip()]
    vhist.reverse()
    vtexts.update(blobs(repo, [f"{h[0]}:{vfile}" for h in vhist]))
    prev = None
    for h in vhist:
        cur_ = vcount(h[0])
        if cur_ != prev:
            add(sec, "aurora-kernel", "transition", f"{in_tz(h[2], UTC).strftime('%Y-%m-%dT%H:%M')}Z",
                f"rows {cur_[0]} / variants {cur_[1]}",
                f"commit {h[0][:8]} (committer {h[2]}, author {h[1]}) changed the count; was "
                + (f"rows {prev[0]} / variants {prev[1]}" if prev else "absent"))
            prev = cur_
    sixteen = []
    for f in files:
        if f.endswith(".md") and (f.startswith("PLAN.d/") or f in ("PLAN.md", "SESSIONS.md")):
            sixteen.append(f)
    st16 = blobs(repo, [f"{rev}:{f}" for f in sixteen])
    hits = []
    for f in sixteen:
        t = st16[f"{rev}:{f}"] or ""
        for m in re.finditer(r"(?:sixteen|16)\s+(?:topological\s+)?invariants", t):
            hits.append((f, t.count(chr(10), 0, m.start()) + 1))
    add(sec, "aurora-kernel", "at-rev", "texts_saying_sixteen_invariants", len(hits),
        "; ".join(f"{f}:{ln}" for f, ln in hits))
    for f, ln in hits:
        por = git(repo, "blame", "--porcelain", "-L", f"{ln},{ln}", rev, "--", f)
        sha = por.split()[0]
        ctime = re.search(r"^committer-time (\d+)", por, re.M)
        when = datetime.datetime.fromtimestamp(int(ctime.group(1)), UTC) if ctime else None
        rows_then = vcount(sha) if f"{sha}:{vfile}" in vtexts else None
        if rows_then is None:
            vtexts.update(blobs(repo, [f"{sha}:{vfile}"]))
            rows_then = vcount(sha)
        add(sec, "aurora-kernel", "sixteen-statement", f"{f}:{ln}",
            f"rows {rows_then[0]} / variants {rows_then[1]}",
            f"line last written by {sha[:8]} at {when.strftime('%Y-%m-%dT%H:%MZ') if when else '?'}"
            f" (git blame); counts are validate.rs at that commit")

    write_tsv(out / "tests-summary.tsv", ["section", "package", "kind", "metric", "value", "definition"], S)

    # ------------------------------------------------------------ selftest
    st_path = "scripts/task_selftest.sh"
    st_src = blobs(repo, [f"{rev}:{st_path}"])[f"{rev}:{st_path}"]
    st = selftest_static(st_src)
    sl = st_src.split("\n")
    T = []

    def tadd(section, metric, value, evidence):
        T.append([section, metric, value, evidence])

    pass_def = find_line(st_src, r"^pass\(\)\s*\{")
    fail_def = find_line(st_src, r"^fail\(\)\s*\{")
    skip_def = find_line(st_src, r"^skip\(\)\s*\{")
    summ = find_line(st_src, r"checks passed, %d skipped")
    summ_f = find_line(st_src, r"checks FAILED")
    chunk_add = find_line(st_src, r"CHECKS=\$\(\( CHECKS \+ _c \)\)")
    died = find_line(st_src, r"printf .*ended without writing its result")
    sec = "definition"
    tadd(sec, "check", "one call of pass() or fail()",
         f"{st_path}:{pass_def} pass() and :{fail_def} fail() each do CHECKS=$((CHECKS + 1))")
    tadd(sec, "skip", "skip() increments SKIPPED, not CHECKS", f"{st_path}:{skip_def}")
    tadd(sec, "summary_line", "'task.sh selftest: %d checks passed, %d skipped' prints CHECKS",
         f"{st_path}:{summ} (green), :{summ_f} (red)")
    tadd(sec, "parallel_total", "dispatcher sums each chunk's CHECKS; a chunk that dies adds 1 check + 1 failure",
         f"{st_path}:{chunk_add}, :{died}")
    tadd(sec, "expect_helpers_end_in_pass_or_fail",
         f"{sum(st['expect_ok'].values())} of {len(st['expect_ok'])}",
         ", ".join(f"{k}{'' if v else ' (NO)'}" for k, v in sorted(st["expect_ok"].items())))
    sec = "static"
    tadd(sec, "file_lines", len(sl) - (1 if sl and sl[-1] == "" else 0), f"{st_path} at {rev[:8]}")
    tadd(sec, "heredoc_body_lines_excluded", st["heredoc_lines"], "fixture scripts written by the suite")
    for h, k in sorted(st["counts"].items()):
        tadd(sec, f"call_sites_{h}", k, "outside every function body (top-level suite code)")
    tadd(sec, "call_sites_in_wrappers", sum(1 for c in st["calls"] if c["func"] in st["wrappers"]),
         "inside non-helper functions: " + (", ".join(f"{w} x{st['per_call'][w]}" for w in st["wrappers"]) or "none"))
    tadd(sec, "wrapper_call_sites", len(st["wrapper_calls"]),
         "top-level calls of those functions: " + (", ".join(
             f"{w}@{ln}" for ln, w in st["wrapper_calls"][:12]) or "none"))
    tadd(sec, "green_run_call_sites", st["green_sites"],
         "expect_* + direct pass call sites at top level (a GREEN run executes each once; a direct fail is a red branch)")
    tadd(sec, "green_run_static_estimate", st["expanded"],
         "green_run_call_sites + wrapper calls expanded + literal for-loops multiplied")
    tadd(sec, "checks_in_loops_unknown_iterations", st["loop_sites_unknown"],
         "call sites inside loops over computed lists, counted once")
    tadd(sec, "extra_from_literal_loops", st["loop_known_extra"], "added by for-loops over literal words")
    tadd(sec, "skip_call_sites", len(st["skips"]),
         "environment-dependent groups (" + ", ".join(str(c["line"]) for c in st["skips"]) + ")")
    tadd(sec, "direct_fail_call_sites", st["fail_sites"], "red branches, not counted in a green run")
    tadd(sec, "unclosed_loops_at_eof", st["open_loops"], "parser sanity: should be 0")

    # reported totals, and calibration at the commit that added each session log
    cal_specs = [f"{added[f][0]}:{st_path}" for _, f, _, _ in selftest_reports if f in added]
    cal_src = blobs(repo, cal_specs)
    cal_cache = {}
    sec = "reported-vs-static"
    diffs, diff_src = [], []
    for when, f, n, ln in sorted(selftest_reports):
        sha, cdate = added.get(f, ("", ""))
        est = ""
        if sha:
            if sha not in cal_cache:
                src = cal_src.get(f"{sha}:{st_path}")
                cal_cache[sha] = selftest_static(src)["expanded"] if src else ""
            est = cal_cache[sha]
        if est != "":
            diffs.append(n - est)
            diff_src.append((n - est, f"{f}:{ln}"))
        tadd(sec, f"{when.strftime('%Y-%m-%dT%H:%M')}Z ({when.astimezone(CEST).strftime('%d %b %H:%M')} CEST)",
             n, f"reported in {f}:{ln}; static estimate at the commit that added it "
                f"({sha[:8]}, committed {cdate}) = {est}"
                + (f"; reported - static = {n - est}" if est != "" else ""))
    if diffs:
        sd = sorted(diffs)
        med = sd[len(sd) // 2]
        tadd("calibration", "reported_minus_static_median", med,
             f"over {len(sd)} reports; min {sd[0]} ({min(diff_src)[1]}), max {sd[-1]} ({max(diff_src)[1]}); "
             f"{sum(1 for d in sd if d == med)} of {len(sd)} exactly at the median"
             + ("" if len(sd) % 2 else " (even count: the upper of the two middle values)"))
        tadd("calibration", "calibrated_estimate_at_rev", st["expanded"] + med,
             f"green_run_static_estimate at {rev[:8]} ({st['expanded']}) + median offset ({med}); "
             "an estimate of what a green run at rev would print, not a measured run")
        last = sorted(selftest_reports)[-1]
        tadd("calibration", "last_reported_total_before_rev", last[2],
             f"{last[1]}:{last[3]} ({last[0].strftime('%Y-%m-%dT%H:%MZ')})")
    for fig in (831, 865):
        where = []
        for f in ("MIGRATION.md", "PLAN.md"):
            t = blobs(repo, [f"{rev}:{f}"])[f"{rev}:{f}"] or ""
            for m in re.finditer(r"(?:[Ss]elftest|checks)\D{0,3}%d\b|\b%d checks" % (fig, fig), t):
                where.append(f"{f}:{t.count(chr(10), 0, m.start()) + 1}")
        sess_hits = [f"{f} ({when.strftime('%Y-%m-%dT%H:%MZ')})" for when, f, n, _ in selftest_reports if n == fig]
        tadd("draft-figures", f"selftest_{fig}", fig,
             "stated at " + ", ".join(where + sess_hits))
    write_tsv(out / "selftest-summary.tsv", ["section", "metric", "value", "evidence"], T)

    # ------------------------------------------------------------ gate legs
    G = []
    gsrc = blobs(repo, [f"{rev}:{p}" for p in ("scripts/task.sh", "AGENTS.md", "package.json",
                                                ".github/workflows/ci.yml")])
    task = gsrc[f"{rev}:scripts/task.sh"] or ""
    agents = gsrc[f"{rev}:AGENTS.md"] or ""
    pkgjson = gsrc[f"{rev}:package.json"] or ""
    ci = gsrc[f"{rev}:.github/workflows/ci.yml"] or ""
    tl = task.split("\n")
    rv_start = find_line(task, r"^run_verification\(\)")
    rv_end = next((i + 1 for i in range(rv_start, len(tl)) if tl[i] == "}"), len(tl))
    legs, order = {}, []
    for i in range(rv_start, rv_end):
        m = re.search(r"\bV_LEG=([a-z]+)", tl[i])
        if m and m.group(1) not in legs:
            j = i
            while j > rv_start and not re.match(r"^  if \[\[ -z \"\$V_FAILED\"", tl[j - 1]):
                j -= 1
            opener = j
            legs[m.group(1)] = {"opener": opener, "first": i + 1}
            order.append(m.group(1))
    # the tests leg has no V_LEG before its command line; place it by its failure line
    blocks = sorted((v["opener"], k) for k, v in legs.items())
    for idx, (opener, leg) in enumerate(blocks):
        end = blocks[idx + 1][0] - 1 if idx + 1 < len(blocks) else rv_end
        legs[leg]["end"] = end
    agent_rows = {}
    tab = find_line(agents, r"^\| Leg \| When it runs \|")
    if tab:
        al_ = agents.split("\n")
        k = tab + 1
        while k < len(al_) and al_[k].startswith("|"):
            m = re.match(r"^\| `([^`]+)`(?: \(`?([^`)]*)`?\))? \| (.*) \|$", al_[k])
            if m:
                agent_rows[m.group(1)] = (k + 1, m.group(3))
                if m.group(2):
                    agent_rows[m.group(2)] = (k + 1, m.group(3))
            k += 1
    # the command(s) each leg executes: (regex, text to keep) in the leg's block
    cmd_pat = {
        "citations": [r"elif \"\$citations\" >"],
        "tests": [r"^\s+cargo test --manifest-path \"\$manifest\" --workspace >"],
        "clippy": [r"cargo clippy --manifest-path \"\$manifest\" --workspace --all-targets"],
        "fmt": [r"cargo fmt --manifest-path"],
        "wasm": [r"cargo clippy --manifest-path \"\$manifest\" --workspace \\$"],
        "shellcheck": [r"elif shellcheck \"\$\{sc_list"],
        "selftest": [r"elif \"\$selftest\" >"],
        "web": [r"pnpm build:wasm:dev \) >", r"pnpm typecheck \) >"],
    }

    def command_at(line_no):
        text, k = tl[line_no - 1].strip(), line_no
        while text.endswith("\\") and k < len(tl):
            text = text[:-1].rstrip() + " " + tl[k].strip()
            k += 1
        prev_ = None
        while prev_ != text:  # peel `if !`, `( cd "$ROOT" &&`, `>"$log" 2>&1; then` in turn
            prev_ = text
            text = re.sub(r"^(?:el)?if !? *|^\( cd \"\$ROOT\" && |\s*\)?\s*>\"?\$log\"?.*$|; then$", "", text).strip()
        return text

    for n_, leg in enumerate(order, 1):
        b = legs[leg]
        opener_line = tl[b["opener"] - 1] if b["opener"] else ""
        cond = "always (stops at the first red leg)"
        if "shell_scripts" in opener_line:
            cond = ("only when the row's declared files: include a .sh (owned_shell_scripts)"
                    + ("; scripts/task_selftest.sh is then always added to the list" if leg == "shellcheck"
                       else "; same trigger as shellcheck"))
        elif "row_owns_web_input" in opener_line:
            cond = "only when the row's declared files: include .svelte/.ts/tsconfig (row_owns_web_input)"
        span = range(b["opener"] - 1, b["end"])
        search_from = b["opener"]
        if leg == "tests":
            search_from = find_line(task, r"^run_cargo_test_with_progress\(\)")
        cmd_lines = [find_line(task, p, search_from) for p in cmd_pat.get(leg, [])]
        cmd_lines = [c for c in cmd_lines if c]
        cmd = " && ".join(command_at(c) for c in cmd_lines)
        cmd_line = cmd_lines[0] if cmd_lines else 0
        skips = [i + 1 for i in span if "SKIPPED" in tl[i] and "echo" in tl[i]]
        cache = [i + 1 for i in span if "gate_cache_read" in tl[i]]
        notes = []
        if skips:
            notes.append("prints SKIPPED and continues (does not refuse) at task.sh:" + ",".join(map(str, skips)))
        if cache:
            notes.append("may pass from the green cache without running, task.sh:" + ",".join(map(str, cache)))
        a = agent_rows.get(leg) or agent_rows.get({"web": "typecheck"}.get(leg, leg))
        G.append(["done-gate", n_, leg, cmd, cond, "blocking", "; ".join(notes) or "-",
                  "yes" if re.search(r"perf|bench", cmd) else "no",
                  f"scripts/task.sh:{b['opener']}-{b['end']} (cmd :{cmd_line})"
                  + (f"; AGENTS.md:{a[0]} says '{a[1][:160]}'" if a else "")])
    uncond = [r[2] for r in G if r[0] == "done-gate" and r[4].startswith("always")]
    skippable = [r[2] for r in G if r[0] == "done-gate" and "SKIPPED" in r[6]]
    G.append(["done-gate", "-", "(count)", "",
              f"{len(order)} legs; {len(uncond)} unconditional ({', '.join(uncond)}), "
              f"{len(order) - len(uncond)} triggered by the row's declared files",
              "", f"can SKIP without refusing: {', '.join(skippable) or 'none'}",
              "no benchmark leg" if not any(r[7] == "yes" for r in G if r[0] == "done-gate") else "has a benchmark leg",
              f"scripts/task.sh:{rv_start}-{rv_end} run_verification()"])
    # claims in AGENTS.md about the gate's size and speed
    for pat, leg, what in ((r"`done` runs eight legs", "(count)", "AGENTS.md: eight legs"),
                           (r"in ~1s", "tests", "host cargo test ~1 s"),
                           (r"~20 s measured", "tests", "first gate cold build ~20 s, ~2 s after"),
                           (r"take[s]? minutes", "(count)", "rows that own shell/web files take minutes")):
        ln = find_line(agents, pat)
        if ln:
            G.append(["agents-md-claim", "-", leg, "", what, "", "", "no",
                      f"AGENTS.md:{ln}: {agents.split(chr(10))[ln - 1].strip()[:140]}"])
    # package.json scripts
    pj = json.loads(pkgjson) if pkgjson else {"scripts": {}}
    for name, cmd in sorted(pj.get("scripts", {}).items()):
        if not re.match(r"^(test|check|lint|typecheck|perf|verify)", name):
            continue
        ln = find_line(pkgjson, r'^\s*"%s":' % re.escape(name))
        used_ci = bool(re.search(r"pnpm %s\b(?![:\w])" % re.escape(name), ci))
        G.append(["pnpm-script", "-", name, cmd[:160], "manual / CI" if used_ci else "manual",
                  "-", "", "yes" if name.startswith("perf") else "no",
                  f"package.json:{ln}" + ("; run by CI" if used_ci else "")])
    # CI jobs and steps
    cl = ci.split("\n")
    job, job_line, job_adv, needs = None, 0, False, ""
    trig = []
    for i, line in enumerate(cl):
        if re.match(r"^on:", line):
            k = i + 1
            while k < len(cl) and (cl[k].startswith(" ") or not cl[k].strip()):
                if cl[k].strip() and not cl[k].strip().startswith("#"):
                    trig.append(cl[k].strip())
                k += 1
    if trig:
        G.append(["ci", "-", "(trigger)", " ".join(trig), "on these events (GitHub Actions)", "", "", "no",
                  f".github/workflows/ci.yml:{find_line(ci, r'^on:')}"])
    step = 0
    for i, line in enumerate(cl):
        m = re.match(r"^  ([a-z][\w-]*):\s*$", line)
        if m and find_line(ci, r"^jobs:") and i + 1 > find_line(ci, r"^jobs:"):
            job, job_line, step = m.group(1), i + 1, 0
            k = i + 1
            job_adv, needs = False, ""
            while k < len(cl) and not re.match(r"^  [a-z][\w-]*:\s*$", cl[k]):
                if re.match(r"^    continue-on-error:\s*true", cl[k]):
                    job_adv = True
                mm = re.match(r"^    needs:\s*(.*)$", cl[k])
                if mm:
                    needs = mm.group(1)
                k += 1
            continue
        if job is None:
            continue
        m = re.match(r"^      - (?:name: (.*)|run: (.*)|uses: (.*))$", line)
        if m and (m.group(1) or m.group(2)):
            name = m.group(1) or ""
            run = m.group(2) or ""
            adv = job_adv
            k = i + 1
            while k < len(cl) and not re.match(r"^      - ", cl[k]) and not re.match(r"^  \S", cl[k]):
                mm = re.match(r"^        run:\s*(\|)?\s*(.*)$", cl[k])
                if mm:
                    if mm.group(1):
                        body = []
                        q = k + 1
                        while q < len(cl) and (cl[q].startswith("          ") or not cl[q].strip()):
                            if cl[q].strip():
                                body.append(cl[q].strip())
                            q += 1
                        run = ""
                        for part in body:
                            sep = " " if re.search(r"(?:\bthen|\bdo|\belse|\{)$", run) else " ; "
                            run = part if not run else run + sep + part
                    else:
                        run = mm.group(2)
                if re.match(r"^        continue-on-error:\s*true", cl[k]):
                    adv = True
                k += 1
            if not run:
                continue
            step += 1
            setup = bool(re.match(r"^(corepack enable|rustup |pnpm install|command -v wasm-pack)", run))
            G.append(["ci", f"{job}.{step}", ("(setup) " if setup else "") + (name or run[:40]), run[:220],
                      "every CI run" + (f" (after job {needs})" if needs else ""),
                      "setup" if setup else ("advisory (continue-on-error)" if adv else "blocking for CI"),
                      "-", "yes" if re.search(r"perf", run) else "no",
                      f".github/workflows/ci.yml:{i + 1} (job '{job}' at :{job_line})"])
    ci_rows = [r for r in G if r[0] == "ci" and r[5] != "setup" and r[2] != "(trigger)"]
    G.append(["ci", "-", "(count)", "",
              f"{len(ci_rows)} checking steps in {len({r[1].split('.')[0] for r in ci_rows})} jobs; "
              f"{sum(1 for r in ci_rows if r[5].startswith('advisory'))} advisory "
              f"({', '.join(r[2] for r in ci_rows if r[5].startswith('advisory'))})",
              "", f"golden/parity steps: {len(re.findall(r'golden|parity', ci))}",
              f"benchmark steps: {sum(1 for r in ci_rows if r[7] == 'yes')}, all advisory"
              if all(r[5].startswith("advisory") for r in ci_rows if r[7] == "yes") else "a benchmark step blocks",
              ".github/workflows/ci.yml (whether GitHub Actions actually ran during the study is not recorded in the repository)"])
    write_tsv(out / "gate-legs.tsv",
              ["context", "order", "leg", "command", "runs_when", "blocking", "skip_or_cache_path",
               "benchmark", "evidence"], G)

    # ------------------------------------------------------- frontend tests
    fe = [f for f in files if re.search(r"\.(ts|js|svelte|tsx|jsx|mjs|cjs)$", f)
          and not f.startswith(("node_modules/", "pkg/"))]
    fe_app = [f for f in fe if f.startswith("src/")]
    fe_other = collections.Counter(f.rsplit("/", 1)[0] + "/" if "/" in f else f for f in fe if f not in fe_app)
    fe_tests = [f for f in fe if re.search(r"(\.test\.|\.spec\.|(?:^|/)__tests__/|(?:^|/)tests?/)", f)]
    fe_texts = blobs(repo, [f"{rev}:{f}" for f in fe])
    fe_calls = sum(len(re.findall(r"^\s*(?:describe|it|test)\s*\(", fe_texts[f"{rev}:{f}"] or "", re.M)) for f in fe)
    runners = [d for d in ("vitest", "jest", "playwright", "@playwright/test", "mocha", "uvu", "ava")
               if re.search(r'"%s"' % re.escape(d), pkgjson)]
    with (out / "tests-summary.tsv").open("a", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, delimiter="\t", lineterminator="\n")
        w.writerow(["frontend", "aurora (package.json)", "ts/svelte", "source_files", len(fe_app),
                    f"app frontend files at {rev[:8]}: *.ts/*.svelte/*.js/*.tsx/*.jsx/*.mjs/*.cjs under src/,"
                    " what the app builds (index.html loads /src/main.ts; tsconfig.app.json includes"
                    " src/**/*.ts and src/**/*.svelte)"])
        w.writerow(["frontend", "aurora (package.json)", "ts/svelte", "non_app_script_files", len(fe) - len(fe_app),
                    "the same extensions outside src/, node_modules/ and pkg/ (agent tooling, build configs), "
                    "not counted as app source: " + (", ".join(f"{k} {v}" for k, v in sorted(fe_other.items())) or "none")])
        w.writerow(["frontend", "aurora (package.json)", "ts/svelte", "test_files", len(fe_tests),
                    f"files named *.test.* / *.spec.* or under __tests__/, tests/ or test/, among all {len(fe)}"
                    " files with those extensions (app and non-app)"])
        w.writerow(["frontend", "aurora (package.json)", "ts/svelte", "describe_it_test_calls", fe_calls,
                    f"lines starting describe( / it( / test( in the same {len(fe)} files"])
        w.writerow(["frontend", "aurora (package.json)", "ts/svelte", "test_runner_dependencies",
                    len(runners), ", ".join(runners) or "none of vitest/jest/playwright/mocha/uvu/ava in package.json"])

    # -------------------------------------------------------------- report
    print(f"rev {rev[:8]} (author {rev_dates[0]}, committer {rev_dates[1]}); members: {', '.join(members)}")
    print(f"static: {len(nondoc_static)} test fns run by cargo test "
          f"({sum(1 for r in nondoc_static if r['ignore'] == 'yes')} #[ignore]), "
          f"{len(doc_static)} doc-tests ({sum(1 for r in doc_static if r['ignore'] == 'yes')} ignore); "
          f"{sum(1 for r in static_rows if r['runs_under_cargo_test'] != 'yes')} test fns not run; "
          f"{len(test_macros)} test-emitting macros; {len(orphan_tests)} orphan tests")
    print(f"grep '#[test]' in *.rs: {grep_occ} occurrences, {grep_lines} lines, {grep_linestart} line-start; "
          f"lexed attributes {lexed_attrs}")
    print(f"log {'complete' if meta['complete'] else 'INCOMPLETE'}: {len(bins)} binaries; non-doc listed {nd[6]} "
          f"(passed {nd[7]}, ignored {nd[9]}, failed {nd[8]}); doc listed {dt[6]} (passed {dt[7]}, ignored {dt[9]}); "
          f"test-total {al[7]} pass, {al[9]} ignored")
    print(f"reconcile: {sum(1 for r in static_rows + doc_rows if r['executed'] == 'MISSING from log')} static rows missing "
          f"from log, {len(executed_only)} executed tests with no static row")
    print(f"selftest at {rev[:8]}: green-run static estimate {st['expanded']} "
          f"({st['green_sites']} call sites); {len(selftest_reports)} reported totals in SESSIONS.d"
          + (f", reported - static median {sorted(diffs)[len(diffs)//2]}" if diffs else ""))
    print(f"gate: {len(order)} done-gate legs ({', '.join(order)}); validator table rows {vr}, Defect variants {vv}")
    print(f"frontend: {len(fe_app)} app files under src/ ({len(fe) - len(fe_app)} other ts/js), "
          f"{len(fe_tests)} test files, runners: {runners or 'none'}")
    print(f"wrote {', '.join(str(out / n) for n in ('tests-static.tsv', 'tests-summary.tsv', 'tests-executed.tsv', 'selftest-summary.tsv', 'gate-legs.tsv'))}")


if __name__ == "__main__":
    main()
