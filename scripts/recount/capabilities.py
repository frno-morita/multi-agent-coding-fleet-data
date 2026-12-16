#!/usr/bin/env python3
"""Inventory what the application could actually do at one commit, read from code.

Reads the study repository (a submodule of this one) at --rev through git only --
never the working tree -- so the same script answers for any commit. Writes one
table and prints the summary figures the capability write-up cites:

    analysis/recount/capabilities.tsv   area, capability, evidence, has_test, notes

Every row's evidence is `path:line` at --rev (paths relative to the submodule root).

What is extracted, and the rule for each
----------------------------------------
command            The browser's command registry: `fn command_registry` in
                   crate-wasm/src/wasm_api/commands.rs. Every `runner.register::<T>`
                   is a *tool*; its name, aliases and options are read from the
                   `CommandSpec::new("...")` inside `impl Tool for T` under
                   crate/src/command/tools/. Every `CommandSpec::new(IDENT)` in the
                   same function is a *performed* command; IDENT is resolved through
                   its `const IDENT: &str = "..."`. Exact aliases from
                   `Registry::alias_plan()` (crate/src/command/registry.rs) are
                   attached; `Prefix` rows are pinned prefixes, not aliases.
command-reserved   `RESERVED_TOKENS` in crate/src/command/registry.rs.
frontend-api       Every `pub fn` / `pub async fn` at the top level of a `#[wasm_bindgen]
                   impl` block (and every `#[wasm_bindgen] pub fn` / `pub async fn` at file
                   top level) under crate-wasm/src: the whole surface the Svelte layer
                   can call. JS name = the fn's `js_name = ...` if given, else the Rust
                   name. For commands, the notes also record the chrome's doors: a
                   `command: "X"` entry in Toolbar.svelte, a literal `commandInput("X")`
                   anywhere in src/, a same-named JS export. Both door patterns are
                   matched after `//`, `/* */` and `<!-- -->` comments are blanked (a
                   '...' or "..." string ends at its quote or the end of the line, a
                   `...` template at its backtick; comment markers inside strings are
                   kept). has_test is "no" for every row (D40); the notes add the count
                   of `*.test.*`/`*.spec.*` files in the tree and the JS test runners
                   package.json depends on.
format            Writers and readers re-exported from crate/src/persist (`export_*`,
                   `import_*`, and the container's `encode`/`decode` in persist/file.rs),
                   plus formats that are *named* in docs or the paper but have no
                   function (rows say "absent"). Direction = which of writer/reader
                   exists. "n tests call it" counts #[test] fns with a direct call that
                   the name resolver below resolves to that very fn (so a call of
                   doc::encode, topo::encode, Head::decode or a test-local helper of the
                   same name is not counted). Round-trip rule:
                     yes      a #[test] fn calls the writer and either calls the reader
                              or lives in the reader's own file (whose helpers parse
                              with the reader);
                     partial  the writer's tests read the output back only through a
                              parser defined inside the test module (agent-written,
                              accepts exactly what the writer emits);
                     no       neither.
                   has_test for a format row: yes = a round-trip test as above;
                   partial = tests call the writer or the reader, but no round trip;
                   no = no test calls either (or the format is absent).
schema             SchemaVersion::CURRENT / OLDEST_SUPPORTED (persist/head.rs) and every
                   frozen fixture crate/src/persist/fixtures/vN.aurora, dated by the
                   commit that first added it (author date; UTC and Europe/Stockholm,
                   which is a fixed +02:00 in August 2026).
kernel-op          Top-level `pub fn` in crate/src/kernel/ops/*.rs and kernel/tess.rs,
                   plus the measurement methods `signed_volume` / `solid_volume`. For an
                   op, the notes count the tests in its own file and elsewhere whose
                   direct call resolves to it (name resolver below); has_test = yes if
                   any test does. For the two methods, tests calling `.name(` count.
kernel-carrier     Variants of `enum Curve`, `enum PCurve`, `enum Surface`
                   (kernel/topo/carrier.rs).
kernel-absent      Operations searched for and NOT found as a definition in non-test
                   code under crate/src/kernel/ (crate/src/command/ for the
                   Scale/Mirror/Array CommandSpec pattern); pattern in the notes.
                   Definitions elsewhere in crate/src are not searched.
validation-solid   Variants of `enum Defect` (kernel/topo/validate.rs) -- one variant is
                   one way `validate_solid` can reject a solid. Also printed: the rows
                   of the module's own "What is checked" table, and the variant count
                   at every commit that touched the file (to place the paper's "16").
validation-model   Variants of `enum ModelIssue` (model/document.rs): `Document::validate`.
validation-service The service's own validation step (crate-service/src/validate.rs,
                   input.rs) -- recorded to show it delegates and adds no check.
model-class        Variants of `enum ElementClass` (model/element.rs). Notes list the
                   minting paths: the generic Class= option, classify() in mint.rs, and
                   every non-test `add_element(ElementClass::X)` with its enclosing fn.
render-shader      Every crate-wasm/src/shaders/*.wgsl: entry points, top-level `fn`s,
                   and the renderer.rs line that includes it.
render-pass        Every `begin_render_pass` in crate-wasm/src/renderer.rs, by label.
cli                aurora-service verbs (`enum Operation` in its bin) and every cargo
                   example (crate/Cargo.toml `[[example]]` plus crate/examples/*.rs). An
                   example's tests run under `cargo test` only if its `[[example]]`
                   block says `test = true` (cargo's default for examples is false);
                   that line is read from crate/Cargo.toml. has_test = yes if the
                   example has tests and test = true, partial if it has tests that
                   cargo test does not run, no if it has none.
claimed-not-in-code  A hand-written table of claims (README.md / ROADMAP.md / PLAN.md
                   at --rev) each paired
                   with a mechanical code check (the CI part of the goldens claim
                   searches .github/workflows/* at --rev for "golden"); only claims the
                   check does NOT fully back become rows, with has_test = no (not
                   backed) or partial (partly backed). All verdicts, backed ones
                   included, are printed.
oracle-candidate   Checks we could write ourselves, independent of agent-written tests,
                   with expected values computed here from stated dimensions. The
                   "agent analogue" counts tests under a path prefix whose body matches
                   a regex, or, for the IFC, DXF and .aurora-determinism rows, tests
                   that call the resolved writer (twice, for determinism).

has_test rule
-------------
Test code is: any file under a `tests/` directory; any file declared by
`#[cfg(test)] mod x;`; any item (usually `mod tests { ... }`) that follows a
`#[cfg(test)]` attribute, delimited by brace matching with comments and string
contents masked; and every `#[test]` fn. A "test" is a fn carrying a `#[test]`
attribute anywhere outside comments and string literals (rustc --test runs one even
outside `#[cfg(test)]`); other test attributes (`#[tokio::test]`, ...) are not
counted. Then:
    yes      at least one #[test] fn exercises the capability (the per-area rules
             above say how: own-file tests, a test naming it, or a resolved call);
    partial  only indirect evidence: a source-scanning test (performed commands,
             whose handlers live in wasm32-only code that has no compiled tests by
             D40), or static validation only (shaders: naga parse/validate, no pixel
             check), or a read-back through a test-local parser (formats), or tests
             that cargo test does not run (an example without test = true);
    no       none.
Every test in the repository was written by agents (see "authorship" on stdout), so
`yes` means "an agent-written test exists", never "independently verified".

Name resolution ("tests that call fn X")
----------------------------------------
Where a count says a test *calls* a fn (format writers/readers, kernel ops, three
oracle analogues), each `q::name(` or `name(` in a #[test] body is resolved the way
rustc would, approximately, and counted only if it lands on that fn's definition:
  - files map to (crate, module path) by cargo's layout (<pkg>/src/lib.rs is the
    library root, src/a/b.rs and src/a/b/mod.rs are module a::b; tests/x.rs,
    examples/x.rs, src/bin/x.rs are crate roots); `mod x { ... }` blocks nest;
    `#[path]` attributes are not followed. Library crate names (`aurora`, ...) come
    from each package's Cargo.toml.
  - an unqualified name is looked up in the enclosing blocks, innermost first, then in
    the enclosing module: an item declared there (a local helper `fn offset` shadows
    the kernel's), an explicit `use` (with `as` renames and `{...}` groups), then glob
    `use x::*` imports. A module's own `use`/`pub use` re-exports are followed the same
    way (persist::encode -> persist/file.rs).
  - a qualified path starts at `crate`, `self`, `super`, an extern crate, or a name in
    scope, and walks modules; a segment that names a type (`Head::decode`,
    `Self::f`) makes it a method or associated fn, never the free fn.
Only calls spelled with the fn's own name are scanned, so a call through a `use ... as
other` alias, a fn pointer, method syntax or turbofish (`f::<T>(`) is not seen (at
e0324546 no test imports a counted fn under another name). A name that cannot be
resolved, or resolves to anything but the fn, is not counted.

Authorship
----------
Commits up to --rev are tallied per git author NAME (`%an`). Email addresses are read
only to count how many distinct addresses each name has; the number of names with
more than one is printed (if 0, a tally per name is a tally per identity), and no
address is written to any output. A subject starting with an operator label, `[WIP]` or `[user...]`
(`[user]`, `[user-added]`), counts under that label; every other subject is
"unlabelled" -- most lead with a task or session id (the agents' commit ritual,
D45/D75), but some do not (ideas, stats, board, docs, ...). "App lines added" =
numstat additions under crate/, crate-wasm/, crate-service/ and src/ from
`git -c diff.algorithm=myers log -M -l0 --numstat`: rename detection is pinned on,
with no rename limit, so a moved file counts only its edited lines whatever the
caller's diff.renames / diff.renameLimit config, and the diff algorithm is pinned
to git's default (myers) because diff.algorithm=histogram changes the counts. The same tally under --no-renames (every moved line counted
as added) is printed as a sensitivity line. Completion markers (.aurora/done/<ID>,
"owner: <session>") added by each name's commits show which identities agent
sessions committed under; for each name, the marker added in an unlabelled commit
whose id sorts first (as a string) is printed as an example.

Usage
-----
    python3 scripts/recount/capabilities.py [--repo code/northern-lights]
        [--rev e0324546] [--out analysis/recount]
        [--test-log PATH]   # optional: a `cargo test` log at --rev; cross-checks the
                            # static #[test] counts against tests that actually ran
--repo and --out are relative to the cwd (run from the repository root).
"""

import argparse
import bisect
import collections
import datetime as dt
import json
import pathlib
import re
import subprocess
import sys

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]  # scripts/recount/ -> the paper repo
STOCKHOLM = dt.timezone(dt.timedelta(hours=2))  # CEST; the whole study is in August
RUST_ROOTS = ("crate/", "crate-wasm/", "crate-service/")
AREAS = [
    "command", "command-reserved", "frontend-api", "format", "schema", "kernel-op",
    "kernel-carrier", "kernel-absent", "validation-solid", "validation-model",
    "validation-service", "model-class", "render-shader", "render-pass", "cli",
    "claimed-not-in-code", "oracle-candidate",
]


# -- git -----------------------------------------------------------------------

def git(repo, *args, check=True):
    return subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, check=check
    ).stdout


def read_blobs(repo, rev, paths):
    """{path: text} for every path at rev, through one `git cat-file --batch`."""
    spec = "".join(f"{rev}:{p}\n" for p in paths).encode()
    raw = subprocess.run(
        ["git", "-C", str(repo), "cat-file", "--batch"], input=spec,
        capture_output=True, check=True,
    ).stdout
    out, pos = {}, 0
    for p in paths:
        nl = raw.index(b"\n", pos)
        header = raw[pos:nl].split()
        if header[-1] == b"missing":
            pos = nl + 1
            continue
        size = int(header[2])
        out[p] = raw[nl + 1: nl + 1 + size].decode("utf-8", errors="replace")
        pos = nl + 1 + size + 1
    return out


def show(repo, rev, path):
    r = subprocess.run(["git", "-C", str(repo), "show", f"{rev}:{path}"],
                       capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


def utc_and_local(iso):
    t = dt.datetime.fromisoformat(iso)
    return (t.astimezone(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
            t.astimezone(STOCKHOLM).strftime("%Y-%m-%d %H:%M +02:00"))


# -- a Rust lexer just good enough to find code, tests and blocks ------------------

TOKEN = re.compile(r"//|/\*|b?r#*\"|\"|'")
RAW = re.compile(r"b?r(#*)\"")


def lex(text):
    """(nocomment, structural): comments blanked in both; string and char literal
    contents blanked in `structural` only. Same length as text, newlines kept."""
    nc, st = list(text), list(text)

    def blank(buf, a, b):
        for k in range(a, b):
            if buf[k] != "\n":
                buf[k] = " "

    i, n = 0, len(text)
    while True:
        m = TOKEN.search(text, i)
        if not m:
            break
        i, tok = m.start(), m.group(0)
        if tok == "//":
            j = text.find("\n", i)
            j = n if j < 0 else j
            blank(nc, i, j), blank(st, i, j)
            i = j
        elif tok == "/*":
            depth, j = 1, i + 2
            while j < n and depth:
                if text.startswith("/*", j):
                    depth, j = depth + 1, j + 2
                elif text.startswith("*/", j):
                    depth, j = depth - 1, j + 2
                else:
                    j += 1
            blank(nc, i, j), blank(st, i, j)
            i = j
        elif tok[0] in "br":
            if i > 0 and (text[i - 1].isalnum() or text[i - 1] == "_"):
                i += 1  # an identifier ending in r/br, not a raw string
                continue
            if tok[0] == "b" and tok[1] == '"':
                i += 1  # b"..." -- let the '"' branch take it
                continue
            rm = RAW.match(text, i)
            term = '"' + rm.group(1)
            j = text.find(term, rm.end())
            j = n if j < 0 else j
            blank(st, rm.end(), j)
            i = j + len(term)
        elif tok == '"':
            j = i + 1
            while j < n and text[j] != '"':
                j += 2 if text[j] == "\\" else 1
            blank(st, i + 1, j)
            i = j + 1
        else:  # "'": char literal or lifetime
            if i + 1 < n and text[i + 1] == "\\":
                j = text.find("'", i + 3)
                j = n if j < 0 else j
                blank(st, i + 1, j)
                i = j + 1
            elif i + 2 < n and text[i + 2] == "'":
                blank(st, i + 1, i + 2)
                i += 3
            else:
                i += 1
    return "".join(nc), "".join(st)


BRACE = re.compile(r"[{}]")


def block_end(st, open_idx):
    depth = 0
    for m in BRACE.finditer(st, open_idx):
        depth += 1 if m.group(0) == "{" else -1
        if depth == 0:
            return m.start()
    return len(st) - 1


CFG_TEST = re.compile(r"#\[cfg\(test\)\]")
TEST_MOD_DECL = re.compile(
    r"#\[cfg\(test\)\]\s*(?:#\[[^\]]*\]\s*)*(?:pub(?:\([^)]*\))?\s+)?mod\s+(\w+)\s*;")
TEST_ATTR = re.compile(r"#\[test\]")
FN_NAME = re.compile(r"\bfn\s+(\w+)")


class Src:
    def __init__(self, path, text):
        self.path, self.text = path, text
        self.nc, self.st = lex(text)
        self.nl = [m.start() for m in re.finditer("\n", text)]
        self.regions = []  # [(a, b)] test code
        self.tests = []    # [(name, a, b)] #[test] fns

    def line(self, idx):
        return bisect.bisect_left(self.nl, idx) + 1

    def at(self, idx):
        return f"{self.path}:{self.line(idx)}"

    def in_test(self, idx):
        return any(a <= idx <= b for a, b in self.regions)

    def find_code(self, pattern, start=0, end=None, flags=0):
        """First match of pattern in comment-free, non-test code."""
        for m in re.compile(pattern, flags).finditer(self.nc, start, end or len(self.nc)):
            if not self.in_test(m.start()):
                return m
        return None

    def finditer_code(self, pattern, start=0, end=None, flags=0):
        for m in re.compile(pattern, flags).finditer(self.nc, start, end or len(self.nc)):
            if not self.in_test(m.start()):
                yield m


def load_sources(repo, rev, files):
    rs = [p for p in files if p.endswith(".rs") and p.startswith(RUST_ROOTS)]
    texts = read_blobs(repo, rev, rs)
    srcs = {p: Src(p, t) for p, t in texts.items()}
    whole = {p for p in srcs if "/tests/" in p}
    for s in srcs.values():  # files declared `#[cfg(test)] mod x;`
        base = s.path.rsplit("/", 1)
        d = base[0] if base[1] in ("mod.rs", "lib.rs", "main.rs") else s.path[:-3]
        for m in TEST_MOD_DECL.finditer(s.nc):
            for cand in (f"{d}/{m.group(1)}.rs", f"{d}/{m.group(1)}/mod.rs"):
                if cand in srcs:
                    whole.add(cand)
    for s in srcs.values():
        if s.path in whole:
            s.regions = [(0, len(s.text))]
        else:
            for m in CFG_TEST.finditer(s.st):
                nxt = re.compile(r"[{;]").search(s.st, m.end())
                if nxt and nxt.group(0) == "{":
                    s.regions.append((m.start(), block_end(s.st, nxt.start())))
        for m in TEST_ATTR.finditer(s.st):  # every #[test] fn, inside a test region or not
            f = FN_NAME.search(s.st, m.end())
            if not f:
                continue
            ob = s.st.find("{", f.end())
            s.tests.append((f.group(1), m.start(), block_end(s.st, ob)))
            if not s.in_test(m.start()):  # a #[test] fn outside cfg(test) is test code too
                s.regions.append((m.start(), s.tests[-1][2]))
    return srcs


def test_refs(srcs, pattern, only=None):
    """#[test] fns whose comment-free body matches pattern: [(path, name)]."""
    rx = re.compile(pattern)
    hits = []
    for p in sorted(srcs):
        if only and not only(p):
            continue
        s = srcs[p]
        for name, a, b in s.tests:
            if rx.search(s.nc, a, b + 1):
                hits.append((p, name))
    return hits


# -- which fn does a call in a test reach? A small Rust name resolver -----------------

FN_ITEM = re.compile(r"\bfn\s+(\w+)")
MOD_ITEM = re.compile(r"\bmod\s+(\w+)\s*([{;])")
TYPE_ITEM = re.compile(r"\b(?:struct|enum|trait|type)\s+(\w+)")
USE_ITEM = re.compile(r"(?<![\w.])use\s+([^;{}]*(?:\{[^;]*\})?[^;{}]*);")
CALL_QUAL = r"((?:\w+\s*::\s*)*)(?<![.\w])"


def file_module(path):
    """(crate id, module path) of a .rs file by cargo's layout, or None outside it."""
    pkg, _, rest = path.partition("/")
    parts = rest.split("/")
    if len(parts) < 2:
        return None
    if parts[0] == "src" and parts[1] == "bin" and len(parts) >= 3:
        crate = f"{pkg}:bin:{parts[2][:-3] if len(parts) == 3 else parts[2]}"
        sub = parts[3:]
    elif parts[0] == "src":
        crate, sub = (f"{pkg}:main", []) if parts[1:] == ["main.rs"] else (f"{pkg}:lib", parts[1:])
    elif parts[0] in ("tests", "examples", "benches"):
        crate = f"{pkg}:{parts[0]}:{parts[1][:-3] if len(parts) == 2 else parts[1]}"
        sub = parts[2:]
    else:
        return None
    mods = [x[:-3] if x.endswith(".rs") else x for x in sub]
    if mods and (mods[-1] == "mod" or (len(mods) == 1 and mods[0] in ("lib", "main"))):
        mods = mods[:-1]
    return crate, tuple(mods)


def parse_use(tree):
    """`a::{b, c::d as e, f::*, self}` -> [(('a','b'),'b'), (('a','c','d'),'e'),
    (('a','f'),'*'), (('a',),'a')]: (path, the name it binds, or '*' for a glob)."""
    toks = re.findall(r"::|[{},*]|\w+", tree)
    out = []

    def walk(i, prefix):
        path = list(prefix)
        while i < len(toks):
            t = toks[i]
            if t == "::":
                i += 1
            elif t == "*":
                out.append((tuple(path), "*"))
                return i + 1
            elif t == "{":
                i += 1
                while i < len(toks) and toks[i] != "}":
                    i = i + 1 if toks[i] == "," else walk(i, path)
                return i + 1
            elif t in (",", "}"):
                return i
            else:
                path.append(t)
                i += 1
                if i < len(toks) and toks[i] == "as" and i + 1 < len(toks):
                    out.append((tuple(path), toks[i + 1]))
                    return i + 2
                if i >= len(toks) or toks[i] in (",", "}"):
                    if path[-1] == "self":
                        path = path[:-1]
                    if path:
                        out.append((tuple(path), path[-1]))
                    return i
        return i

    walk(0, [])
    return out


class Scopes:
    """The lexical structure of one Rust file: its blocks, which blocks are inline
    `mod x { }` bodies, and the items (fn, mod, type, use) each scope declares directly.
    A scope is a block index, or None for the file's top level."""

    def __init__(self, src, key):
        st = src.st
        self.path, self.key = src.path, key
        self.blocks, stack = [], []  # [open, close, parent]
        for m in BRACE.finditer(st):
            if m.group(0) == "{":
                self.blocks.append([m.start(), len(st), stack[-1] if stack else None])
                stack.append(len(self.blocks) - 1)
            elif stack:
                self.blocks[stack.pop()][1] = m.start()
        self.opens = [b[0] for b in self.blocks]
        self.modblock = {}
        for m in MOD_ITEM.finditer(st):
            if m.group(2) == "{":
                self.modblock[bisect.bisect_left(self.opens, m.start(2))] = m.group(1)
        self.items = {}
        for kind, rx in (("fn", FN_ITEM), ("mod", MOD_ITEM), ("type", TYPE_ITEM)):
            for m in rx.finditer(st):
                it = self.scope(self.owner(m.start()))
                if kind == "fn":
                    it["fn"].setdefault(m.group(1), m.start())
                else:
                    it[kind].add(m.group(1))
        for m in USE_ITEM.finditer(st):
            self.scope(self.owner(m.start()))["use"] += parse_use(m.group(1))

    def scope(self, blk):
        return self.items.setdefault(blk, {"fn": {}, "mod": set(), "type": set(), "use": []})

    def owner(self, pos):
        """The innermost block containing pos, or None at file top level."""
        k = bisect.bisect_left(self.opens, pos) - 1
        while k is not None and k >= 0:
            o, c, parent = self.blocks[k]
            if o < pos <= c:
                return k
            k = parent
        return None

    def chain(self, pos):
        """Scopes searched for a name at pos, innermost first, ending with the enclosing
        module's own scope (an inline mod block, or None for the file)."""
        out, k = [], self.owner(pos)
        while k is not None:
            out.append(k)
            if k in self.modblock:
                return out
            k = self.blocks[k][2]
        return out + [None]

    def module(self, blk):
        names, k = [], blk
        while k is not None:
            if k in self.modblock:
                names.append(self.modblock[k])
            k = self.blocks[k][2]
        return self.key[0], self.key[1] + tuple(reversed(names))


class Resolver:
    """Resolves a call in a test to the fn definition it reaches (see the docstring)."""

    def __init__(self, srcs, externs):
        self.srcs, self.externs = srcs, externs
        self.files, self.mods, self.memo = {}, {}, {}
        for p in sorted(srcs):
            key = file_module(p)
            if key is None:
                continue
            sc = Scopes(srcs[p], key)
            self.files[p] = sc
            self.mods.setdefault(key, (sc, None))
            for blk in sorted(sc.modblock):
                self.mods.setdefault(sc.module(blk), (sc, blk))

    def target(self, src, pos):
        """The resolver's identity of the fn whose `fn` keyword is at or after pos."""
        return "fn", src.path, FN_ITEM.search(src.st, pos).start()

    def in_scope(self, sc, blk, mod, name, ns, depth):
        it = sc.items.get(blk)
        if not it or depth > 16:
            return None
        if ns == "value" and name in it["fn"]:
            return "fn", sc.path, it["fn"][name]
        if ns == "type" and name in it["mod"] and (mod[0], mod[1] + (name,)) in self.mods:
            return "mod", (mod[0], mod[1] + (name,))
        if ns == "type" and name in it["type"]:
            return "type", sc.path, name
        for segs, alias in it["use"]:
            if alias == name:
                r = self.resolve_use(segs, mod, ns, depth + 1)
                if r:
                    return r
        for segs, alias in it["use"]:
            if alias == "*":
                m = self.module_path(segs, mod, depth + 1)
                r = self.lookup(m, name, ns, depth + 1) if m else None
                if r:
                    return r
        return None

    def lookup(self, mod, name, ns, depth=0):
        """`name` in module `mod` ((crate, path)), namespace 'value' or 'type'."""
        key = (mod, name, ns)
        if key in self.memo:
            return self.memo[key]
        if mod not in self.mods:
            return None
        self.memo[key] = None  # a cycle of glob imports resolves to nothing
        sc, blk = self.mods[mod]
        self.memo[key] = self.in_scope(sc, blk, mod, name, ns, depth)
        return self.memo[key]

    def module_path(self, segs, mod, depth=0, start=None):
        """The module a path names, written in module `mod`; None if unknown or a type."""
        cur = start
        for seg in segs:
            if cur is None:  # the path's first segment
                if seg == "crate":
                    cur = (mod[0], ())
                elif seg == "self":
                    cur = mod
                elif seg == "super":
                    cur = (mod[0], mod[1][:-1])
                else:
                    r = self.lookup(mod, seg, "type", depth + 1)
                    if r is None and seg in self.externs:
                        r = "mod", (self.externs[seg], ())
                    if not r or r[0] != "mod":
                        return None
                    cur = r[1]
            elif seg == "super":
                cur = (cur[0], cur[1][:-1])
            elif seg != "self":
                r = self.lookup(cur, seg, "type", depth + 1)
                if not r or r[0] != "mod":
                    return None
                cur = r[1]
        return cur

    def resolve_use(self, segs, mod, ns, depth=0):
        if len(segs) == 1:
            return ("mod", (self.externs[segs[0]], ())) if ns == "type" and \
                segs[0] in self.externs else None
        m = self.module_path(segs[:-1], mod, depth)
        return self.lookup(m, segs[-1], ns, depth + 1) if m else None

    def lexical(self, sc, chain, mod, name, ns):
        for blk in chain[:-1]:
            r = self.in_scope(sc, blk, mod, name, ns, 0)
            if r:
                return r
        r = self.lookup(mod, name, ns)
        if r is None and ns == "type" and name in self.externs:
            r = "mod", (self.externs[name], ())
        return r

    def call(self, path, pos, qual, name):
        """What `qual::name(` at pos in file path calls: ('fn', file, pos), or another
        kind of item, or None if unresolved."""
        sc = self.files.get(path)
        if sc is None:
            return None
        chain = sc.chain(pos)
        mod = sc.module(chain[-1])
        if not qual:
            return self.lexical(sc, chain, mod, name, "value")
        if qual[0] in ("crate", "self", "super"):
            m = self.module_path(qual, mod)
        else:
            r = self.lexical(sc, chain, mod, qual[0], "type")
            m = self.module_path(qual[1:], mod, start=r[1]) if r and r[0] == "mod" else None
        return self.lookup(m, name, "value") if m else None

    def test_calls(self, target, only=None):
        """{(path, test fn): number of its direct calls that resolve to target}."""
        _, tpath, tpos = target
        name = FN_ITEM.match(self.srcs[tpath].st, tpos).group(1)
        rx = re.compile(CALL_QUAL + re.escape(name) + r"\s*\(")
        out = {}
        for p in sorted(self.srcs):
            if only and not only(p):
                continue
            s = self.srcs[p]
            for tname, a, b in s.tests:
                n = 0
                for m in rx.finditer(s.nc, a, b + 1):
                    qual = [q for q in re.split(r"\s*::\s*", m.group(1)) if q]
                    n += self.call(p, m.start(), qual, name) == target
                if n:
                    out[(p, tname)] = n
        return out


def extern_crates(files_text):
    """{name code uses for a workspace library crate: crate id}: the `[lib] name` in
    <pkg>/Cargo.toml, else the package name with - as _."""
    out = {}
    for pkg in (r.rstrip("/") for r in RUST_ROOTS):
        toml = files_text.get(f"{pkg}/Cargo.toml", "")
        name = None
        for sec in ("lib", "package"):
            blk = re.search(r"^\[" + sec + r"\]\s*\n((?:[^\[\n][^\n]*\n|\n)*)", toml, re.M)
            nm = re.search(r"^\s*name\s*=\s*\"([^\"]+)\"", blk.group(1), re.M) if blk else None
            if nm:
                name = nm.group(1).replace("-", "_")
                break
        if name:
            out[name] = f"{pkg}:lib"
    return out


def strip_js_comments(text):
    """Svelte/TS/JS text with `//`, `/* */` and `<!-- -->` comments blanked (same length,
    newlines kept). A '...' or "..." string ends at its quote or at the end of the line,
    a `...` template at its backtick; comment markers inside strings are kept."""
    out, i, n = list(text), 0, len(text)
    tok = re.compile(r"//|/\*|<!--|[\"'`]")
    while True:
        m = tok.search(text, i)
        if not m:
            break
        i, t = m.start(), m.group(0)
        if t in ("\"", "'", "`"):
            j = i + 1
            while j < n and text[j] != t and (t == "`" or text[j] != "\n"):
                j += 2 if text[j] == "\\" else 1
            i = j + 1
            continue
        close = {"//": "\n", "/*": "*/", "<!--": "-->"}[t]
        j = text.find(close, i + len(t))
        j = n if j < 0 else (j if t == "//" else j + len(close))
        for k in range(i, j):
            if out[k] != "\n":
                out[k] = " "
        i = j
    return "".join(out)


def enum_variants(src, name):
    """[(variant, idx)] of `enum name { ... }` at depth 1."""
    m = re.compile(r"\benum\s+" + name + r"\b[^{;]*\{").search(src.st)
    if not m:
        return []
    a, b = m.end(), block_end(src.st, m.end() - 1)
    out, depth, seg = [], 0, a
    for k in range(a, b + 1):
        ch = src.st[k]
        if ch in "({[":
            depth += 1
        elif ch in ")}]":
            depth -= 1
        if (ch == "," and depth == 0) or k == b:
            piece = src.st[seg:k]
            idm = re.compile(r"(?:#\s*\[\s*\]|\s)*([A-Z][A-Za-z0-9_]*)").match(
                re.sub(r"#\[[^\]]*\]", lambda x: " " * len(x.group(0)), piece))
            if idm:
                out.append((idm.group(1), seg + idm.start(1)))
            seg = k + 1
    return out


# -- extraction ---------------------------------------------------------------------

def row(area, capability, evidence, has_test, notes=""):
    return {"area": area, "capability": capability, "evidence": evidence,
            "has_test": has_test, "notes": notes}


def commands(srcs, files_text, facts):
    rows = []
    cmds = srcs["crate-wasm/src/wasm_api/commands.rs"]
    reg = srcs["crate/src/command/registry.rs"]
    sess = srcs["crate/src/command/session.rs"]
    m = cmds.find_code(r"fn\s+command_registry\s*\(")
    body_a = cmds.nc.find("{", m.end())
    body_b = block_end(cmds.st, body_a)
    consts = {c.group(1): c.group(2) for c in cmds.finditer_code(
        r"const\s+([A-Z_]+)\s*:\s*&str\s*=\s*\"([^\"]*)\"")}

    plan = {}
    pm = reg.find_code(r"fn\s+alias_plan\s*\(")
    pa = reg.nc.find("{", pm.end())
    for t in re.finditer(r"\(\"([^\"]+)\",\s*\"([^\"]+)\",\s*(Exact|Prefix)\)",
                         reg.nc[pa:block_end(reg.st, pa)]):
        plan.setdefault(t.group(2), []).append((t.group(1), t.group(3)))

    runnable = set()
    sm = sess.find_code(r"const\s+SCRIPT_RUNNABLE\s*:[^=]*=\s*\[")
    if sm:
        runnable = set(re.findall(r"\"(\w+)\"", sess.nc[sm.end():sess.nc.find("]", sm.end())]))

    # Doors are matched in comment-free text: a comment that says "not a
    # commandInput("Commands")" is not a door.
    toolbar = {}
    tb = strip_js_comments(files_text.get("src/lib/components/Toolbar.svelte", ""))
    for t in re.finditer(r"command:\s*\"(\w+)\"", tb):
        toolbar.setdefault(t.group(1), tb.count("\n", 0, t.start()) + 1)
    chrome = {}  # other chrome doors: a literal commandInput("Name") in src/
    for p in sorted(f for f in files_text if f.startswith("src/")):
        code = strip_js_comments(files_text[p])
        for t in re.finditer(r"commandInput\(\s*\"(\w+)\"\s*\)", code):
            chrome.setdefault(t.group(1), f"{p}:{code.count(chr(10), 0, t.start()) + 1}")

    jsnames = {n.lower(): (n, s.at(i)) for n, _, s, i in wasm_exports(srcs)}

    def doors(name):
        out = [f"toolbar button Toolbar.svelte:{toolbar[name]}"] if name in toolbar else []
        if name in chrome:
            out.append(f"chrome calls commandInput(\"{name}\") at {chrome[name]}")
        if name.lower() in jsnames:
            out.append(f"also a direct JS export {jsnames[name.lower()][0]} "
                       f"({jsnames[name.lower()][1]})")
        return "; ".join(out) or ("command line only (no toolbar command entry, no literal "
                                  "commandInput, no same-named JS export)")

    impls = {}
    for p in sorted(srcs):
        if not p.startswith("crate/src/command/tools/"):
            continue
        s = srcs[p]
        for im in s.finditer_code(r"impl\s+Tool\s+for\s+(\w+)\s*\{"):
            impls[im.group(1)] = (s, im.end() - 1)

    def options_in(s, a, b):
        opts = []
        if "ElementOptions::declare" in s.nc[a:b]:
            opts += ["Class", "Level", "Name"]
        if "spec_options(" in s.nc[a:b]:
            fm = s.find_code(r"fn\s+spec_options\s*\(")
            if fm:
                fa = s.nc.find("{", fm.end())
                opts += options_in(s, fa, block_end(s.st, fa))
        for o in re.finditer(r"\.option\(\s*(?:Self::)?(\w+|\"[^\"]*\")\s*\)", s.nc[a:b]):
            tok = o.group(1)
            if tok.startswith('"'):
                opts.append(tok.strip('"'))
                continue
            c = None
            for cand in (s, srcs["crate/src/command/tools/mint.rs"]):
                cm = re.search(r"const\s+" + tok + r"\s*:\s*&(?:'static\s+)?str\s*=\s*\"([^\"]*)\"",
                               cand.nc)
                if cm:
                    c = cm.group(1)
                    break
            opts.append(c or tok)
        return opts

    n = 0
    for rm in re.finditer(r"runner\.register::<(\w+)>", cmds.nc[body_a:body_b]):
        n += 1
        ty = rm.group(1)
        s, ia = impls[ty]
        ib = block_end(s.st, ia)
        spec = re.search(r"CommandSpec::new\(\"([^\"]+)\"\)", s.nc[ia:ib])
        name = spec.group(1)
        fa = s.nc.find("{", s.nc.find("fn spec", ia))
        fb = block_end(s.st, fa)
        aliases = re.findall(r"\.alias\(\"([^\"]+)\"\)", s.nc[fa:fb])
        aliases += [tok for tok, kind in plan.get(name, []) if kind == "Exact"]
        pins = [tok for tok, kind in plan.get(name, []) if kind == "Prefix"]
        own = len(s.tests)
        ext = [h for h in test_refs(srcs, r"\b" + ty + r"\b") if h[0] != s.path]
        notes = [f"tool {ty}; registered #{n} at {cmds.at(body_a + rm.start())}"]
        if aliases:
            notes.append("aliases " + ",".join(aliases))
        if pins:
            notes.append("pinned prefix " + ",".join(pins))
        opts = options_in(s, fa, fb)
        if opts:
            notes.append("options " + ",".join(dict.fromkeys(opts)))
        notes.append(doors(name))
        notes.append("aurora-service run: yes" if name in runnable
                     else "aurora-service run: not in SCRIPT_RUNNABLE")
        notes.append(f"tests: {own} in own file, {len(ext)} elsewhere reference {ty}")
        facts["tools"].append(name)
        rows.append(row("command", name, s.at(ia + spec.start()),
                        "yes" if own or ext else "no", "; ".join(notes)))

    perf_at = cmds.find_code(r"fn\s+perform\s*\(")
    for cm in re.finditer(r"CommandSpec::new\(([A-Z_]+)\)((?:\s*\.\w+\([^)]*\))*)",
                          cmds.nc[body_a:body_b]):
        ident = cm.group(1)
        name = consts[ident]
        aliases = re.findall(r"\.alias\(\"([^\"]+)\"\)", cm.group(2))
        aliases += [tok for tok, kind in plan.get(name, []) if kind == "Exact"]
        pins = [tok for tok, kind in plan.get(name, []) if kind == "Prefix"]
        opts = [consts.get(o, o) for o in re.findall(r"\.option\((\w+)\)", cm.group(2))]
        arm = cmds.find_code(r"Some\(" + ident + r"\)", perf_at.start()) if perf_at else None
        ev = cmds.at(arm.start()) if arm else cmds.at(body_a + cm.start())
        scan = test_refs(srcs, r"\"" + name + r"\"|\b" + ident + r"\b",
                         only=lambda p: p == "crate/tests/registry_reachability.rs")
        notes = [f"performed by App::perform (wasm32-only, D40: no compiled tests); "
                 f"registered at {cmds.at(body_a + cm.start())}"]
        if aliases:
            notes.append("aliases " + ",".join(aliases))
        if pins:
            notes.append("pinned prefix " + ",".join(pins))
        if opts:
            notes.append("options " + ",".join(opts))
        notes.append(doors(name))
        notes.append("aurora-service run: refused (performed, needs App)")
        notes.append("registry_reachability.rs scans the registration and match arm by "
                     "source text" + (f" ({len(scan)} test fns name it)" if scan else ""))
        facts["performed"].append(name)
        rows.append(row("command", name, ev, "partial", "; ".join(notes)))

    rt = reg.find_code(r"RESERVED_TOKENS\s*:[^=]*=\s*&\[")
    end = reg.nc.find("];", rt.end())
    for t in re.finditer(r"\(\s*\"([^\"]+)\",\s*\"([^\"]+)\"", reg.nc[rt.end():end]):
        hits = test_refs(srcs, r"\"" + re.escape(t.group(1)) + r"\"",
                         only=lambda p: p.startswith("crate/src/command/")
                         or p == "crate/tests/registry_reachability.rs")
        rows.append(row("command-reserved", t.group(1), reg.at(rt.end() + t.start()),
                        "yes" if hits else "no",
                        f"reason: {t.group(2)}; {len(hits)} test fns in the command layer or "
                        f"registry_reachability.rs name the token"))
        facts["reserved"].append(t.group(1))
    facts["registry_doc_says"] = re.search(r"the\s+(\w+)\s+tool calls", cmds.text[:body_a])
    return rows


def wasm_exports(srcs):
    """[(js_name, rust_fn, src, idx)]: every `pub fn` / `pub async fn` at depth 1 of a
    `#[wasm_bindgen]` impl block, plus `#[wasm_bindgen]` free fns (async or not). The JS
    name is the `js_name = ...` on the fn's own attribute if present, else the Rust name
    (wasm-bindgen's default)."""
    out = []
    for p in sorted(srcs):
        if not p.startswith("crate-wasm/src/"):
            continue
        s = srcs[p]
        for m in s.finditer_code(r"#\[wasm_bindgen(?:\([^)]*\))?\]\s*(?:#\[[^\]]*\]\s*)*"
                                 r"(impl\s+\w+\s*\{|pub\s+(?:async\s+)?fn\s+(\w+))"):
            if m.group(2):  # a free fn only at file top level; methods come from their impl
                if s.st.count("{", 0, m.start()) - s.st.count("}", 0, m.start()) == 0:
                    js = re.search(r"js_name\s*=\s*\"?(\w+)", m.group(0))
                    out.append((js.group(1) if js else m.group(2), m.group(2), s, m.start(2)))
                continue
            a = m.end() - 1
            b = block_end(s.st, a)
            prev = a + 1
            for f in re.finditer(r"pub\s+(?:async\s+)?fn\s+(\w+)", s.nc[a + 1:b]):
                at = a + 1 + f.start()
                depth = s.st.count("{", a + 1, at) - s.st.count("}", a + 1, at)
                if depth != 0:
                    continue
                attrs = s.nc[max(prev, s.nc.rfind("}", a, at), s.nc.rfind(";", a, at)):at]
                js = re.search(r"js_name\s*=\s*\"?(\w+)", attrs)
                out.append((js.group(1) if js else f.group(1), f.group(1), s, at))
                prev = at
    return out


JS_RUNNERS = ("vitest", "jest", "playwright", "@playwright/test", "mocha", "cypress")


def js_test_facts(files, package_json):
    """JS/TS test files in the tree and the test runners package.json depends on."""
    tests = sorted(f for f in files
                   if re.search(r"\.(?:test|spec)\.[cm]?[jt]sx?$", f) and "node_modules/" not in f)
    pkg = json.loads(package_json) if package_json else {}
    deps = set(pkg.get("devDependencies", {})) | set(pkg.get("dependencies", {}))
    runners = sorted(d for d in deps if d in JS_RUNNERS)
    return tests, runners, "svelte-check" in deps


def frontend(srcs, facts):
    rows = []
    tests, runners, typecheck = facts["js_tests"]
    js_note = (f"{len(tests)} JS/TS test files, package.json test runners: "
               f"{','.join(runners) or 'none'}"
               + ("; svelte-check type-checks the Svelte layer" if typecheck else ""))
    for js, rust, s, idx in wasm_exports(srcs):
        facts["js_exports"].append(js.lower())
        rows.append(row("frontend-api", js, s.at(idx), "no",
                        f"Rust fn {rust}; crate-wasm compiles no tests on the host (D40); "
                        + js_note))
    return rows


FORMATS = [
    # key, label, writer, reader, where the name is claimed if absent
    ("aurora", "native .aurora container", "encode", "decode"),
    ("glb", "glTF 2.0 binary (.glb)", "export_glb", None),
    ("obj", "Wavefront OBJ", "export_obj", None),
    ("stl", "binary STL", "export_stl", None),
    ("dxf", "DXF, ASCII", "export_dxf", "import_dxf"),
    ("ifc", "IFC4, STEP Part 21 (.ifc)", "export_ifc", "import_ifc"),
    ("dem", "ESRI ASCII grid DEM (.asc)", None, "import_dem"),
    ("prj", "WKT .prj CRS sidecar (with a DEM)", None, "import_dem_with_prj"),
    ("step", "STEP AP242 (.stp)", "export_step", "import_step"),
    ("json", "JSON model export", "export_json", None),
    ("geotiff", "GeoTIFF DEM", None, "import_geotiff"),
]


def formats(srcs, facts, res):
    rows = []

    def define(fn, module="crate/src/persist/mod.rs"):
        """Follow `pub use x::{..fn..}` from persist/mod.rs to the defining file."""
        s = srcs.get(module)
        if not s:
            return None, None
        m = s.find_code(r"^pub fn " + fn + r"\b", flags=re.M)
        if m:
            return s, m
        d = module.rsplit("/", 1)[0]
        for u in s.finditer_code(r"pub use (\w+)::(?:\{([^}]*)\}|(\w+));"):
            names = re.findall(r"\w+", u.group(2) or u.group(3))
            if fn in names:
                for cand in (f"{d}/{u.group(1)}.rs", f"{d}/{u.group(1)}/mod.rs"):
                    if cand in srcs:
                        return define(fn, cand)
        return None, None

    def tables(path):
        s = srcs.get(path)
        return {} if not s else {m.group(1): s.at(m.start())
                                 for m in s.finditer_code(r"\(\"([a-z]+)\",\s*Self::\w+\)")}
    fmt = srcs["crate-service/src/format.rs"]
    svc_in = {k: v for k, v in tables("crate-service/src/format.rs").items()
              if int(v.rsplit(":", 1)[1]) < fmt.line(fmt.nc.find("enum OutputFormat"))}
    js = {name.lower(): s.at(idx) for name, _, s, idx in wasm_exports(srcs)}
    svc_readable = srcs["crate-service/src/format.rs"].find_code(r"fn\s+is_readable")
    for key, label, wfn, rfn in FORMATS:
        ws, wm = define(wfn) if wfn else (None, None)
        rs, rm = define(rfn) if rfn else (None, None)
        if not ws and not rs:
            rows.append(row("format", label, "-", "no",
                            f"absent: no `pub fn {wfn or rfn}` (nor its pair) in crate/src/persist"))
            facts["absent_formats"].append(key)
            continue
        direction = "both" if ws and rs else ("export" if ws else "import")
        # Tests that call the writer / reader itself, resolved by path: persist/file.rs's
        # encode, not doc::encode, topo::encode or a test-local fn of the same name.
        wt = res.target(ws, wm.start()) if ws else None
        rd = res.target(rs, rm.start()) if rs else None
        wcalls = res.test_calls(wt) if ws else {}
        rcalls = res.test_calls(rd) if rs else {}
        facts["targets"][key] = (wt, rd)
        rt = "no"
        why = ""
        if ws and rs:
            both = [t for t in sorted(wcalls) if t in rcalls or t[0] == rs.path]
            if both:
                rt, why = "yes", (f"round-trip tests by the rule: {len(both)}, e.g. "
                                  f"{both[0][0]}::{both[0][1]}")
        if rt == "no" and ws:
            parser = any(re.search(r"\bfn\s+parse\b", ws.nc[a:b]) for a, b in ws.regions)
            if parser:
                rt, why = "partial", "read back only by a parser inside the writer's test module"
        n_w, n_r = len(wcalls), len(rcalls)
        expose = []
        for k, v in sorted(js.items()):
            if key in k and (k.startswith("export") or k.startswith("import")):
                expose.append(f"js {k} ({v})")
        if key in ("dem", "prj"):
            expose += [f"js {k} ({v})" for k, v in sorted(js.items()) if "terrain" in k or k == "importdem"]
        if key == "aurora":
            expose += [f"js {k} ({v})" for k, v in sorted(js.items()) if k in ("savedocument", "loaddocument")]
        if key in facts["svc_out"]:
            expose.append(f"service --to {key} ({facts['svc_out'][key]})")
        if key in svc_in:
            expose.append(f"service --format {key} ({svc_in[key]})")
        if key in facts["check_export"]:
            expose.append(f"check --export {key}")
        notes = [f"direction {direction}"]
        if ws:
            notes.append(f"writer {wfn} {ws.at(wm.start())}, {n_w} tests call it")
        if rs:
            notes.append(f"reader {rfn} {rs.at(rm.start())}, {n_r} tests call it")
        elif rfn:
            notes.append(f"no reader `{rfn}`")
        notes.append(f"round-trip {rt}" + (f" ({why})" if why else ""))
        if key in svc_in and wfn and not rs:
            notes.append(f"service lists '{key}' as input but is_readable() refuses it "
                         f"({srcs['crate-service/src/format.rs'].at(svc_readable.start())})")
        if expose:
            notes.append("exposed: " + "; ".join(dict.fromkeys(expose)))
        facts["formats"][key] = {"direction": direction, "round_trip": rt}
        ev = (ws or rs).at((wm or rm).start())
        tested = "yes" if rt == "yes" else ("partial" if n_w or n_r else "no")
        rows.append(row("format", label, ev, tested, "; ".join(notes)))
    return rows


def schema(repo, rev, srcs, files):
    rows, out = [], []
    head = srcs["crate/src/persist/head.rs"]
    for c in ("CURRENT", "OLDEST_SUPPORTED"):
        m = re.compile(r"pub const " + c + r": Self = Self\((\d+)\)").search(head.nc)
        rows.append(row("schema", f"SchemaVersion::{c} = {m.group(1)}", head.at(m.start()),
                        "yes" if test_refs(srcs, r"SchemaVersion::" + c) else "no",
                        f"{len(test_refs(srcs, r'SchemaVersion::' + c))} tests name it"))
    fx = sorted((p for p in files if re.match(r"crate/src/persist/fixtures/v\d+\.aurora$", p)),
                key=lambda p: int(re.search(r"v(\d+)", p).group(1)))
    for p in fx:
        v = int(re.search(r"v(\d+)", p).group(1))
        log = git(repo, "log", "--format=%h%x09%aI%x09%cI%x09%an%x09%s", rev, "--", p)
        commits = [l.split("\t") for l in log.splitlines() if l.strip()]
        first = commits[-1]
        added_utc, added_local = utc_and_local(first[1])
        task = re.match(r"([A-Z]+-\d+|[A-Z]?\d+(?:\.\d+)?[a-z]?|F\d+[a-z]?)", first[4])
        hits = test_refs(srcs, r"FIXTURE_V" + str(v) + r"\b|fixtures/v" + str(v) + r"\.aurora")
        rows.append(row("schema", f"v{v} frozen fixture", p + ":1", "yes" if hits else "no",
                        f"first added {first[0]} {added_utc} / {added_local} by {first[3]} "
                        f"({task.group(1) if task else first[4][:40]}); "
                        f"{len(commits) - 1} later commits touched it; "
                        f"{len(hits)} tests load it"))
        out.append((v, first[0], added_utc, added_local, task.group(1) if task else "?",
                    len(commits) - 1, len(hits)))
    return rows, out


def kernel(srcs, files_text, facts, res):
    rows = []
    oracles = {"volume": r"(?:solid_volume|signed_volume)\s*\(",
               "euler": r"(?:euler_counts\s*\(|\.genus\s*\(|characteristic\s*\()",
               "validator": r"validate_(?:solid|shell)\w*\s*\("}
    targets = [p for p in sorted(srcs) if re.match(r"crate/src/kernel/ops/\w+\.rs$", p)]
    targets.append("crate/src/kernel/tess.rs")
    for p in targets:
        s = srcs[p]
        for m in s.finditer_code(r"^pub fn (\w+)", flags=re.M):
            fn = m.group(1)
            used = [k for k, rx in oracles.items()
                    if any(re.search(rx, s.nc[a:b]) for _, a, b in s.tests)]
            calls = res.test_calls(res.target(s, m.start()))  # resolved: not a local helper
            own = sum(1 for q, _ in calls if q == p)
            rows.append(row("kernel-op", fn, s.at(m.start()),
                            "yes" if calls else "no",
                            f"{own} of the {len(s.tests)} tests in {p.rsplit('/', 1)[1]} call it, "
                            f"{len(calls) - own} tests elsewhere call it; oracles in own tests: "
                            f"{','.join(used) or 'none'}"))
            facts["ops"].append(fn)
    topo = srcs["crate/src/kernel/topo/topology.rs"]
    for fn in ("signed_volume", "solid_volume"):
        m = topo.find_code(r"pub fn " + fn + r"\b")
        hits = test_refs(srcs, r"\." + fn + r"\s*\(")
        rows.append(row("kernel-op", fn + " (measurement)", topo.at(m.start()),
                        "yes" if hits else "no", f"{len(hits)} tests call it"))
    car = srcs["crate/src/kernel/topo/carrier.rs"]
    for enum in ("Curve", "PCurve", "Surface"):
        vs = enum_variants(car, enum)
        for v, idx in vs:
            hits = test_refs(srcs, r"\b" + enum + r"::" + v + r"\b")
            rows.append(row("kernel-carrier", f"{enum}::{v}", car.at(idx),
                            "yes" if hits else "no", f"{len(hits)} tests construct/match it"))
        facts["carriers"][enum] = [v for v, _ in vs]

    docs = {k: files_text.get(k, "") for k in ("README.md", "ROADMAP.md")}
    # An operation counts as present only if a kernel fn of that name takes the
    # topology, a solid or a profile -- `fn union` over two bounding boxes in snap.rs,
    # or an arc's `fn sweep(&self) -> f64`, is not a modelling operation.
    op = r"\s*(?:<[^>]*>)?\s*\([^)]*(?:Topology|SolidId|Profile)"
    absent = [
        ("boolean union", r"\bfn\s+(?:boolean_)?(?:union|unite|fuse)" + op, r"face-split boolean"),
        ("boolean intersection of solids",
         r"\bfn\s+(?:intersect|intersection|common|boolean_intersect\w*)" + op, r"face-split boolean"),
        ("fillet / blend", r"\bfn\s+\w*(?:fillet|blend)\w*" + op, r"[Ff]illet"),
        ("chamfer", r"\bfn\s+\w*chamfer\w*" + op, r"[Cc]hamfer"),
        ("revolve", r"\bfn\s+\w*revol\w*" + op, r"[Rr]evol"),
        ("loft", r"\bfn\s+\w*loft\w*" + op, r"[Ll]oft"),
        ("sweep along a path", r"\bfn\s+(?:sweep|pipe)\w*" + op, r"[Ss]wept"),
        ("NURBS / B-spline carrier", r"\b(?:struct|enum)\s+\w*(?:Nurbs|BSpline|Spline)\w*", r"NURBS"),
        ("cylinder / sphere / cone / torus carriers",
         r"\b(?:struct|enum)\s+(?:Cylinder|Sphere|Cone|Torus)\w*\b", r"[Cc]ylinder"),
        ("scale / mirror / array transforms (as commands)",
         r"CommandSpec::new\(\"(?:Scale|Mirror|Array)\"\)", r"Scale`/`Mirror"),
    ]
    for label, code_rx, doc_rx in absent:
        found = None
        scope = "crate/src/command/" if "CommandSpec" in code_rx else "crate/src/kernel/"
        for p in sorted(srcs):
            if p.startswith(scope):
                m = srcs[p].find_code(code_rx)
                if m:
                    found = srcs[p].at(m.start())
                    break
        if found:
            facts["present_absent_check"].append((label, found))
            continue
        ev = "-"
        for doc, text in docs.items():
            dm = re.search(doc_rx, text)
            if dm:
                ev = f"{doc}:{text.count(chr(10), 0, dm.start()) + 1}"
                break
        rows.append(row("kernel-absent", label, ev, "no",
                        f"no match for /{code_rx}/ in {scope} non-test code; evidence is "
                        f"where README/ROADMAP at this commit name it"))
        facts["absent_ops"].append(label)
    return rows


def validation(repo, rev, srcs, facts):
    rows = []
    val = srcs["crate/src/kernel/topo/validate.rs"]
    defects = enum_variants(val, "Defect")
    for v, idx in defects:
        hits = test_refs(srcs, r"Defect::" + v + r"\b")
        rows.append(row("validation-solid", v, val.at(idx), "yes" if hits else "no",
                        f"{len(hits)} tests name Defect::{v}"))
    facts["defects"] = [v for v, _ in defects]
    facts["check_table"] = check_table(val.text)
    doc = srcs["crate/src/model/document.rs"]
    issues = enum_variants(doc, "ModelIssue")
    for v, idx in issues:
        hits = test_refs(srcs, r"ModelIssue::" + v + r"\b")
        rows.append(row("validation-model", v, doc.at(idx), "yes" if hits else "no",
                        f"{len(hits)} tests name ModelIssue::{v}"))
    facts["model_issues"] = [v for v, _ in issues]
    inp = srcs["crate-service/src/input.rs"]
    for pat, what in ((r"\.validate\(\)", "Document::validate"),
                      (r"validate_solid\(", "validate_solid")):
        m = inp.find_code(pat)
        rows.append(row("validation-service", f"delegates to {what}", inp.at(m.start()),
                        "yes" if srcs["crate-service/src/validate.rs"].tests else "no",
                        f"no check of its own; {len(srcs['crate-service/src/validate.rs'].tests)} "
                        f"tests in crate-service/src/validate.rs"))
    prod = []
    for p in sorted(srcs):
        if p.startswith(("crate/src/", "crate-wasm/src/", "crate-service/src/")) \
                and p != "crate/src/kernel/topo/validate.rs":
            prod += [srcs[p].at(m.start()) for m in srcs[p].finditer_code(r"validate_solid\s*\(")
                     if not re.match(r"\s*(pub\s+)?fn", srcs[p].nc[m.start() - 10:m.start()])]
    facts["validate_call_sites"] = prod

    hist = []
    log = git(repo, "log", "--follow", "--name-only", "--format=%x00%h%x09%aI%x09%s", rev,
              "--", "crate/src/kernel/topo/validate.rs")
    for block in log.split("\x00")[1:]:
        lines = [l for l in block.splitlines() if l.strip()]
        h, when, subj = lines[0].split("\t", 2)
        path = lines[1] if len(lines) > 1 else "crate/src/kernel/topo/validate.rs"
        text = show(repo, h, path)
        if text is None:
            continue
        n = len(enum_variants(Src(path, text), "Defect"))
        hist.append((when, h, n, len(check_table(text)), subj[:70]))
    hist.sort()
    facts["defect_history"] = hist

    # Where "sixteen invariants" comes from: the first PLAN.md commit carrying it.
    first = git(repo, "log", "--reverse", "--format=%h%x09%aI%x09%s", "-S", "sixteen invariants",
                rev, "--", "PLAN.md").splitlines()
    if first:
        h, when, subj = first[0].split("\t", 2)
        plan = show(repo, h, "PLAN.md") or ""
        m = re.search(r"[^\n]*\n[^\n]*sixteen invariants[^\n]*\n[^\n]*\n[^\n]*", plan)
        v = show(repo, h, "crate/src/kernel/topo/validate.rs") or ""
        facts["sixteen"] = (h, when, subj[:60], len(enum_variants(Src("v.rs", v), "Defect")),
                            len(check_table(v)), re.sub(r"\s+", " ", m.group(0)).strip() if m else "")
    return rows


def check_table(text):
    """Rows of validate.rs's own '# What is checked' table: [(line, check)]."""
    table, on = [], False
    for i, line in enumerate(text.splitlines(), 1):
        if line.startswith("//! # What is checked"):
            on = True
            continue
        if on and line.startswith("//! #"):
            break
        if on and line.startswith("//! | ") and not line.startswith("//! | ---") \
                and not line.startswith("//! | Check"):
            table.append((i, line[6:].split(" | ")[0]))
    return table


def model_classes(srcs):
    s = srcs["crate/src/model/element.rs"]
    mint = srcs["crate/src/command/tools/mint.rs"]
    cm = mint.find_code(r"pub fn classify\s*\(")
    cb = block_end(mint.st, mint.nc.find("{", cm.end()))
    classified = set(re.findall(r"ElementClass::(\w+)", mint.nc[cm.start():cb]))
    # Non-test code that mints an element of a fixed class directly
    # (`add_element(ElementClass::X)`), outside the generic Class= path.
    direct = collections.defaultdict(list)
    for p in sorted(srcs):
        if not (p.startswith("crate/src/") or p.startswith("crate-wasm/src/")):
            continue
        for m in srcs[p].finditer_code(r"add_element\(\s*(?:\w+::)*ElementClass::(\w+)\s*\)"):
            if not srcs[p].in_test(m.start()):
                fns = re.findall(r"\bfn\s+(\w+)", srcs[p].nc[:m.start()])
                direct[m.group(1)].append(
                    f"{srcs[p].at(m.start())} (in fn {fns[-1] if fns else '?'})")
    rows = []
    for v, idx in enum_variants(s, "ElementClass"):
        hits = test_refs(srcs, r"ElementClass::" + v + r"\b")
        how = ["Class= option on Box/ExtrudeCrv/Wall"]
        if v in classified:
            how.append(f"classify() heuristic ({mint.at(cm.start())})")
        if v == "Wall":
            how.append("Wall command")
        if v in ("Opening", "Door", "Window"):
            how.append("Door/Window commands")
        if direct[v]:
            how.append(f"direct add_element at {', '.join(direct[v])}")
        geom = ("an extrusion when minted through Class=; on the direct add_element "
                "paths it is whatever solid that fn built" if direct[v]
                else "an extrusion whatever the class")
        rows.append(row("model-class", v, s.at(idx), "yes" if hits else "no",
                        f"minted by: {'; '.join(how)}; geometry is {geom}; "
                        f"{len(hits)} tests name it"))
    return rows


def rendering(srcs, files, files_text):
    rows = []
    ren = srcs["crate-wasm/src/renderer.rs"]
    gate = srcs.get("crate-wasm/tests/shaders.rs")
    for p in sorted(f for f in files if re.match(r"crate-wasm/src/shaders/\w+\.wgsl$", f)):
        text = files_text[p]
        code = re.sub(r"//[^\n]*", "", text)
        base = p.rsplit("/", 1)[1]
        entries = [f"{m.group(1)}:{code.count(chr(10), 0, m.start()) + 1}"
                   for m in re.finditer(r"@(vertex|fragment|compute)", code)]
        fns = re.findall(r"^fn\s+(\w+)", code, re.M)
        inc = ren.find_code(r"shaders/" + re.escape(base))
        if not inc:
            for q in sorted(srcs):
                if q.startswith("crate-wasm/src/") and q.endswith(".rs"):
                    inc = srcs[q].find_code(r"shaders/" + re.escape(base))
                    if inc:
                        inc_at = srcs[q].at(inc.start())
                        break
            else:
                inc_at = "not included by any crate-wasm source"
        else:
            inc_at = ren.at(inc.start())
        rows.append(row("render-shader", base, p + ":1",
                        "partial" if gate and gate.tests else "no",
                        f"entry points {','.join(entries)}; fns {','.join(fns)}; "
                        f"included at {inc_at}; tested only statically by "
                        f"crate-wasm/tests/shaders.rs ({len(gate.tests) if gate else 0} tests: "
                        f"naga parse/validate, layout and uniformity checks), no pixel check"))
    for m in ren.finditer_code(r"begin_render_pass"):
        lab = re.search(r"label:\s*Some\(\"([^\"]+)\"\)", ren.text[m.start():m.start() + 300])
        rows.append(row("render-pass", lab.group(1) if lab else "?", ren.at(m.start()), "no",
                        "renderer.rs is wasm32-only (D40): no compiled test; no golden image"))
    return rows


def clis(srcs, files, files_text, facts):
    rows = []
    b = srcs["crate-service/src/bin/aurora-service.rs"]
    for v, idx in enum_variants(b, "Operation"):
        lib = {"Validate": "crate-service/src/validate.rs", "Convert": "crate-service/src/convert.rs",
               "Run": "crate-service/src/run.rs"}.get(v)
        nt = len(srcs[lib].tests) if lib in srcs else 0
        rows.append(row("cli", f"aurora-service {v.lower()}", b.at(idx),
                        "yes" if nt else "no",
                        f"{nt} tests in {lib}; {len(b.tests)} in the bin; "
                        f"usage at {b.at(b.nc.find('const USAGE'))}"))
    facts["service_bin"] = b.at(b.find_code(r"fn\s+main\s*\(").start())
    cargo = files_text.get("crate/Cargo.toml", "")
    named, test_on = {}, set()
    for blk in re.finditer(r"\[\[example\]\]\s*\n((?:[^\[\n][^\n]*\n|\n)*)", cargo):
        nm = re.search(r"name\s*=\s*\"([^\"]+)\"", blk.group(1)).group(1)
        pm = re.search(r"path\s*=\s*\"([^\"]+)\"", blk.group(1))
        p = "crate/" + (pm.group(1) if pm else f"examples/{nm}.rs")
        named[p] = nm
        if re.search(r"^\s*test\s*=\s*true\b", blk.group(1), re.M):
            test_on.add(p)
    for p in sorted(f for f in files if re.match(r"crate/examples/\w+\.rs$", f)):
        named.setdefault(p, p.rsplit("/", 1)[1][:-3])
    for p, nm in sorted(named.items()):
        s = srcs.get(p)
        nt = len(s.tests) if s else 0
        note = f"{nt} tests in the example"
        if nt:
            note += (" (test = true in Cargo.toml)" if p in test_on else
                     " (no test = true in Cargo.toml: cargo test does not build or run them)")
        rows.append(row("cli", f"cargo run --example {nm}", p + ":1",
                        ("yes" if p in test_on else "partial") if nt else "no", note))
    return rows


OPERATOR_LABEL = re.compile(r"^\[(WIP|user[\w-]*)\]")  # [WIP], [user], [user-added]


def app_lines(repo, rev, renames):
    """{commit: lines added under the three crates and the Svelte layer}. Rename
    handling is pinned, never left to the caller's git config: renames=True passes
    `-M -l0` (detect renames, no limit), False passes --no-renames."""
    flags = ["-M", "-l0"] if renames else ["--no-renames"]
    num = git(repo, "-c", "diff.algorithm=myers", "log", *flags, "--numstat", "--format=%x1e%H", rev, "--",
              "crate", "crate-wasm", "crate-service", "src")
    app = collections.Counter()
    for rec in num.split("\x1e"):
        ls = [l for l in rec.splitlines() if l.strip()]
        if ls:
            app[ls[0]] = sum(int(l.split("\t")[0]) for l in ls[1:] if l.split("\t")[0].isdigit())
    return app


def authorship(repo, rev):
    """Per git author NAME: commit and label tallies, markers, app lines; plus a
    --no-renames sensitivity tally, done-marker owner stems, an example marker per name,
    and the operator labels exactly as written. Email addresses are read only to count
    names that have more than one."""
    log = git(repo, "log", "--format=%x1e%H%x09%an%x09%ae%x09%aI%x09%s%x09%B", rev)
    commits = [rec.split("\t", 5) for rec in log.split("\x1e") if rec.strip()]
    emails = collections.defaultdict(set)
    for c in commits:  # keep only machine-attribution trailers from the body
        c[5] = "\n".join(re.findall(r"(?im)^(?:co-authored-by|signed-off-by|generated with)[^\n]*",
                                    c[5] if len(c) > 5 else ""))
        emails[c[1]].add(c[2].lower())
        c[2] = None  # the address goes no further than this count
    multi = sum(1 for v in emails.values() if len(v) > 1)
    adds = git(repo, "log", "--diff-filter=A", "--name-only", "--format=%x00%H", rev,
               "--", ".aurora/done")
    is_marker = lambda p: p.startswith(".aurora/done/") and not p.rsplit("/", 1)[1].startswith(".")
    added = {}
    for blk in adds.split("\x00")[1:]:
        ls = [l for l in blk.splitlines() if l.strip()]
        added[ls[0]] = [l for l in ls[1:] if is_marker(l)]
    markers = read_blobs(repo, rev, sorted({m for ms in added.values() for m in ms}))
    app, app_nr = app_lines(repo, rev, True), app_lines(repo, rev, False)
    labels = ["unlabelled", "[WIP]", "[user]"]
    keys = (["commits"] + [f"{l} subject" for l in labels] +
            ["with co-author/sign-off/generated trailer", "commits adding done markers",
             "markers added", "markers owned by a human-looking name"] +
            [f"app lines added: {l}" for l in labels])
    per, sens, example, seen = {}, {}, {}, collections.Counter()
    for c in commits:
        who = c[1]
        d = per.setdefault(who, collections.OrderedDict((k, 0) for k in keys))
        nr = sens.setdefault(who, collections.OrderedDict((l, 0) for l in labels))
        d["commits"] += 1
        lab = OPERATOR_LABEL.match(c[4])
        if lab:
            seen[lab.group(0)] += 1
        label = "unlabelled" if not lab else ("[WIP]" if lab.group(1) == "WIP" else "[user]")
        d[f"{label} subject"] += 1
        d[f"app lines added: {label}"] += app.get(c[0], 0)
        nr[label] += app_nr.get(c[0], 0)
        if c[5].strip():
            d["with co-author/sign-off/generated trailer"] += 1
        ms = added.get(c[0], [])
        if ms:
            d["commits adding done markers"] += 1
            for m in ms:
                owner = re.search(r"^owner:\s*(\S+)", markers.get(m, ""), re.M)
                o = owner.group(1) if owner else "?"
                d["markers added"] += 1
                if re.match(r"(?i)(user|fredrik|frno|operator|human)", o):
                    d["markers owned by a human-looking name"] += 1
                mid = m.rsplit("/", 1)[1]
                if label == "unlabelled" and (who not in example or mid < example[who][0]):
                    example[who] = (mid, o, c[0][:8], c[4][:60])
    owners = collections.Counter()
    done_files = [p for p in git(repo, "ls-tree", "-r", "--name-only", rev, "--", ".aurora/done").split()
                  if is_marker(p)]
    for p, t in read_blobs(repo, rev, done_files).items():
        o = re.search(r"^owner:\s*(\S+)", t, re.M)
        owners[o.group(1).split(".", 1)[0] if o else "?"] += 1
    return (dict(sorted(per.items())), owners, len(done_files), dict(sorted(sens.items())),
            example, multi, dict(sorted(seen.items())))


def claims(srcs, files_text, facts):
    """Hand-written claim table; each claim is located by regex and checked in code."""
    rows, printed = [], []
    docs = dict(files_text)

    def locate(doc, rx):
        t = docs.get(doc) or ""
        m = re.search(rx, t)
        return f"{doc}:{t.count(chr(10), 0, m.start()) + 1}" if m else None

    def done(task):
        return task in facts["done"]

    dxf = srcs["crate/src/persist/export/dxf.rs"]
    dxf_ents = sorted({m.group(1) for m in dxf.finditer_code(r"entity_head\([^,]+,\s*\"(\w+)\"")})
    dxf3d = [e for e in dxf_ents if e in ("3DFACE", "POLYFACE", "MESH", "3DSOLID", "POLYLINE")]
    json_out = "json" in facts["svc_out"] or any("json" in k for k in facts["js_exports"])
    goldens = sorted(p for p in srcs if "/tests/" in p and re.search(r"golden|png|screenshot",
                                                                     srcs[p].nc, re.I)
                     and p.startswith("crate-wasm"))
    ci = {p: t for p, t in files_text.items() if p.startswith(".github/workflows/")}
    ci_golden = [f"{p}:{t.count(chr(10), 0, m.start()) + 1}" for p, t in sorted(ci.items())
                 for m in re.finditer(r"(?i)golden", t)]
    golden_note = ("no golden-image test in crate-wasm tests" if not goldens else
                   "crate-wasm tests mentioning golden/png/screenshot: " + ",".join(goldens))
    golden_note += (f"; no golden step in CI ('golden' in none of the {len(ci)} workflow files)"
                    if not ci_golden else "; CI workflows mention 'golden' at " + ",".join(ci_golden))
    golden_note += ("; TOOL-477 (bit-stable goldens) has " +
                    ("a done marker" if done("TOOL-477") else "no done marker"))
    nd = len(facts["defects"])
    s16 = facts.get("sixteen")
    origin = (f"'sixteen invariants' was first written into PLAN.md at {s16[0]} ({s16[1][:10]}, "
              f"{s16[2]}), when enum Defect had {s16[3]} variants and the checked table "
              f"{s16[4]} rows" if s16 else "origin not found")
    v16 = [h[1] for h in facts["defect_history"] if h[2] == 16]
    t16 = [h[1] for h in facts["defect_history"] if h[3] == 16]
    seen = (f"enum Defect had 16 variants in {len(v16)} of the {len(facts['defect_history'])} "
            f"commits touching validate.rs; its checked table had 16 rows in {len(t16)}"
            + (f" ({','.join(t16)})" if t16 else ""))
    ifc = facts["formats"].get("ifc", {})
    NO, PART, OK = "NOT BACKED", "partly", "backed"

    table = [
        ("README.md", r"DXF \(3D model", "DXF export of the 3D model",
         NO if not dxf3d else OK,
         f"DXF writer emits only {','.join(dxf_ents)} (a 2D plan, z written as 0); no 3D entity type"),
        ("README.md", r"IFC4 \(STEP Part 21, stable GlobalIds\) and JSON", "JSON export",
         NO if not json_out else OK,
         "no JSON export in the File menu (js exports), aurora-service --to, or check --export; "
         "persist/export/json.rs is the glTF header writer only"),
        ("ROADMAP.md", r"/JSON export", "JSON export (ROADMAP Persistence F-track row)",
         NO if not json_out else OK, "as above"),
        ("README.md", r"the workspace: two members", "workspace has two members",
         NO if facts["members"] != 2 else OK, f"Cargo.toml lists {facts['members']} members"),
        ("ROADMAP.md", r"16-invariant validator", "16-invariant validator",
         NO if nd != 16 else OK,
         f"enum Defect has {nd} variants at this commit; {seen}; {origin}"),
        ("PLAN.md", r"sixteen\s+invariants", "validator checks sixteen invariants",
         NO if nd != 16 else OK, f"{nd} Defect variants at this commit; {origin}"),
        ("ROADMAP.md", r"full parametric save round-trip still on the board",
         "parametric elements survive save/load",
         NO if not (done("TOOL-437") and done("TOOL-438")) else OK,
         "TOOL-437/438 have no done marker: a decoded parametric element arrives without its "
         "solid (the ROADMAP itself says so)"),
    ]
    for doc, rx, claim, verdict, note in table:
        at = locate(doc, rx)
        printed.append((doc, claim, at or "not found", verdict, note))
        if at and verdict != OK:
            rows.append(row("claimed-not-in-code", claim, at,
                            "no" if verdict == NO else "partial", f"{verdict}: {note}"))
    has_releases = any(k.upper().startswith(("RELEASES", "CHANGELOG")) for k in files_text)
    printed.append(("RELEASES*", "release notes", "absent" if not has_releases else "present",
                    "-", "no RELEASES/CHANGELOG file at this commit"))
    return rows, printed


ORACLES = [
    # (check, how to run it, key of the expected value, agent analogue, file prefix the
    #  analogue is searched in). The analogue is a test-body regex, or ("calls", format
    #  key, k): tests that call that format's resolved writer at least k times. The
    #  analogue count says whether the agents already test the same quantity; theirs is
    #  never independent, so has_test is at most `partial` here.
    ("box 4 x 3 x 2.5 m: volume, V-E+F, face count",
     "aurora-service run crate/src/persist/fixtures/v6.aurora box.txt > out.aurora, where box.txt "
     "is the one line 'Box 0,0,0 4,3,0 2.5' (the form run.rs's own tests use); then "
     "cargo run --example dump -- out.aurora prints each solid's volume and face count",
     "box", r"(?:solid_volume|signed_volume)\s*\(", "crate/src/kernel/ops/extrude.rs"),
    ("v1 fixture wall solid volume", "cargo run --example dump -- crate/src/persist/fixtures/v1.aurora",
     "wall", r"volume 3\.24", "crate/src/persist/"),
    ("v1 fixture opening solid volume", "same dump (second solid)", "opening",
     r"0\.567", "crate/src/persist/"),
    ("wall minus a window through it (subtract): volume and genus",
     "out-of-tree Rust test against aurora-kernel's public API (extrude + subtract); Door/Window "
     "need a picked host wall, so no CLI reaches subtract", "cut",
     r"(?:solid_volume|euler_counts)\s*\(", "crate/src/kernel/ops/subtract.rs"),
    ("chorded cylinder (circle profile, n chords): volume vs closed form",
     "out-of-tree Rust test (extrude a circle profile); ExtrudeCrv needs a picked curve",
     "cyl", r"(?s)(?:Arc|[Cc]ircle).*(?:solid_volume|signed_volume)\s*\(", "crate/src/kernel/"),
    ("STL/OBJ/GLB export of the box: mesh volume, watertightness, chi=2, read by our own reader",
     "aurora-service convert --to stl|obj|glb < out.aurora > box.stl, then a reader we write",
     "mesh", r"\.volume\(\)|fn volume", "crate/src/persist/export/"),
    ("IFC export: schema-valid IFC4, IfcWall count, GlobalId uniqueness",
     "aurora-service convert --to ifc < doc.aurora; validate with IfcOpenShell (external)",
     "ifc", ("calls", "ifc", 1), "crate/src/persist/export/ifc.rs"),
    ("DXF plan export of the box: closed footprint area",
     "aurora-service convert --to dxf < out.aurora; read with ezdxf (external)",
     "plan", ("calls", "dxf", 1), "crate/src/persist/"),
    (".aurora determinism: convert --to aurora twice gives identical bytes",
     "aurora-service convert --to aurora < a > b; again < b > c; compare sha256 of b and c",
     "bytes", ("calls", "aurora", 2), "crate/src/persist/"),
    ("validator negative controls: flipped face, missing face, duplicated vertex",
     "out-of-tree Rust test building broken topologies via the public Topology API",
     "neg", r"Defect::(?:InvertedShell|NonManifoldEdge|CoincidentVertices)\b",
     "crate/src/kernel/topo/"),
    ("section of the box at mid-height: loop area and perimeter",
     "out-of-tree Rust test (kernel::ops::section::section_plane); Section is a performed "
     "command, unreachable from aurora-service run", "sec", r"\barea\b",
     "crate/src/kernel/ops/section.rs"),
]


def oracle_rows(srcs, facts, res):
    import math
    bw, bd, bh = 4.0, 3.0, 2.5                          # the box
    wall = (4.0, 0.3, 2.7)                              # the v1 fixture's wall prism
    opening = (0.9, 0.3, 2.1)                           # the v1 fixture's opening prism
    win = (0.9, 0.3, 1.2)                               # material a 0.9 x 1.2 window removes
    n, r, ch = 32, 0.5, 3.0                             # cylinder: chords, radius, height
    vol = lambda x: x[0] * x[1] * x[2]
    exp = {
        "box": f"V={bw * bd * bh:g} m3; V-E+F=8-12+6={8 - 12 + 6} (genus 0); 6 faces",
        "wall": f"V={vol(wall):.4g} m3 (4 x 0.3 x 2.7); V-E+F=2",
        "opening": f"V={vol(opening):.4g} m3 (0.9 x 0.3 x 2.1); V-E+F=2",
        "cut": (f"V={vol(wall) - vol(win):.4g} m3 ({vol(wall):.4g} - {vol(win):.4g}) for a "
                f"0.9 m x 1.2 m tool overshooting both wall faces, sill above the base; "
                f"V-E+F-R=16-24+10-2={16 - 24 + 10 - 2} (genus 1); one shell. A tool wholly "
                f"inside instead gives a second (void) shell of volume -(tool volume)"),
        "cyl": (f"r={r}, h={ch}, n={n}: V=(n/2) r^2 sin(2pi/n) h="
                f"{n / 2 * r * r * math.sin(2 * math.pi / n) * ch:.6f} m3 vs pi r^2 h="
                f"{math.pi * r * r * ch:.6f}; read n from ChordBudget; V-E+F=2n-3n+(n+2)=2"),
        "mesh": (f"V={bw * bd * bh:g} m3 by the divergence theorem over the triangles; every "
                 f"edge shared by exactly 2 triangles; V-E+F=2 after welding coincident vertices"),
        "ifc": "1 IfcWall per Wall element; every GlobalId 22 chars and unique; parses as IFC4",
        "plan": f"one closed LWPOLYLINE per footprint, shoelace area {bw * bd:g} m2",
        "bytes": "sha256(b) == sha256(c)",
        "neg": "InvertedShell, NonManifoldEdge, CoincidentVertices respectively; clean box: none",
        "sec": f"one loop, area {bw * bd:g} m2, perimeter {2 * (bw + bd):g} m",
    }
    rows = []
    for check, how, key, rx, scope in ORACLES:
        in_scope = lambda p, s=scope: p.startswith(s)
        if isinstance(rx, tuple):
            _, fmt, k = rx
            tgt = facts["targets"][fmt][0]
            calls = res.test_calls(tgt, only=in_scope)
            hits = [t for t, n in calls.items() if n >= k]
            fn = FN_ITEM.match(srcs[tgt[1]].st, tgt[2]).group(1)
            how_many = "" if k == 1 else (" twice or more" if k == 2 else f" {k}+ times")
            what = f"call {fn} ({srcs[tgt[1]].at(tgt[2])}){how_many}"
        else:
            hits = test_refs(srcs, rx, only=in_scope)
            what = f"match /{rx}/"
        cli = facts["service_bin"] if how.startswith("aurora-service") else (
            "crate/examples/dump.rs:1" if "dump" in how else "-")
        rows.append(row("oracle-candidate", check, cli, "partial" if hits else "no",
                        f"expected: {exp[key]}; run: {how}; agent-written analogue: "
                        f"{len(hits)} tests under {scope} {what}"))
    return rows


def cross_check(srcs, log_path):
    """Static #[test] count vs the `cargo test` log: (non-doc passed, failed, ignored),
    (doc-test passed, failed, ignored), static #[test] fns. A log section is a doc-test
    section if its header is `Doc-tests <crate>`."""
    text = pathlib.Path(log_path).read_text(encoding="utf-8", errors="replace")
    unit, doc = [0, 0, 0], [0, 0, 0]
    section = unit
    for line in text.splitlines():
        if line.strip().startswith("Doc-tests"):
            section = doc
        elif line.strip().startswith("Running"):
            section = unit
        m = re.match(r"test result: \w+\. (\d+) passed; (\d+) failed; (\d+) ignored", line)
        if m:
            for k in range(3):
                section[k] += int(m.group(k + 1))
    static = sum(len(s.tests) for s in srcs.values())
    return unit, doc, static


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default="code/northern-lights")
    ap.add_argument("--rev", default="e0324546", help="commit at the end of the study window")
    ap.add_argument("--out", default="analysis/recount")
    ap.add_argument("--test-log", default=None, help="optional cargo test log at --rev")
    args = ap.parse_args()

    repo, out = pathlib.Path(args.repo), pathlib.Path(args.out)
    if not (repo / ".git").exists():
        sys.exit(f"{repo} is not checked out -- run: git submodule update --init")
    rev = git(repo, "rev-parse", args.rev).strip()
    files = git(repo, "ls-tree", "-r", "--name-only", rev).split("\n")
    files = [f for f in files if f]
    srcs = load_sources(repo, rev, files)
    other = [f for f in files if f in ("README.md", "ROADMAP.md", "PLAN.md", "Cargo.toml",
                                       "package.json")
             or f in [r + "Cargo.toml" for r in RUST_ROOTS]
             or re.match(r"src/.*\.(svelte|ts)$", f)
             or re.match(r"crate-wasm/src/shaders/\w+\.wgsl$", f)
             or re.match(r"\.github/workflows/[^/]+$", f)
             or re.match(r"(?i)(RELEASES|CHANGELOG)", f)]
    files_text = read_blobs(repo, rev, other)
    res = Resolver(srcs, extern_crates(files_text))

    facts = collections.defaultdict(list)
    facts["formats"], facts["carriers"], facts["targets"] = {}, {}, {}
    facts["svc_out"] = {m.group(1): srcs["crate-service/src/format.rs"].at(m.start())
                        for m in srcs["crate-service/src/format.rs"].finditer_code(
                            r"\(\"([a-z]+)\",\s*Self::\w+\)")
                        if m.start() > srcs["crate-service/src/format.rs"].nc.find("enum OutputFormat")}
    facts["check_export"] = {m.group(1) for m in srcs["crate/examples/check.rs"].finditer_code(
        r"\(\"([a-z]+)\",\s*Self::\w+\)")}
    facts["js_exports"] = []  # filled by frontend()
    facts["js_tests"] = js_test_facts(files, files_text.get("package.json", ""))
    facts["done"] = {p.rsplit("/", 1)[1] for p in files if p.startswith(".aurora/done/")}
    facts["members"] = len(re.findall(r"\"([^\"]+)\"", re.search(
        r"members\s*=\s*\[([^\]]*)\]", files_text["Cargo.toml"]).group(1)))

    rows = []
    rows += commands(srcs, files_text, facts)
    rows += frontend(srcs, facts)
    rows += formats(srcs, facts, res)
    srows, fixtures = schema(repo, rev, srcs, files)
    rows += srows
    rows += kernel(srcs, files_text, facts, res)
    rows += validation(repo, rev, srcs, facts)
    rows += model_classes(srcs)
    rows += rendering(srcs, files, files_text)
    rows += clis(srcs, files, files_text, facts)
    crows, printed = claims(srcs, files_text, facts)
    rows += crows
    rows += oracle_rows(srcs, facts, res)

    rank = {a: i for i, a in enumerate(AREAS)}
    rows.sort(key=lambda r: (rank[r["area"]], r["capability"].lower(), r["evidence"]))
    for r in rows:
        for k in r:
            r[k] = re.sub(r"[\t\n]+", " ", str(r[k]))
    out.mkdir(parents=True, exist_ok=True)
    cols = ["area", "capability", "evidence", "has_test", "notes"]
    with (out / "capabilities.tsv").open("w", newline="", encoding="utf-8") as fh:
        fh.write("\t".join(cols) + "\n")  # plain TSV: fields hold no tab or newline, no quoting
        for r in rows:
            fh.write("\t".join(r[c] for c in cols) + "\n")

    # -- the figures the write-up cites ------------------------------------------
    meta = git(repo, "log", "-1", "--format=%h%x09%aI%x09%cI%x09%an%x09%s", rev).split("\t")
    au, al = utc_and_local(meta[1])
    print(f"rev {meta[0]}: authored {au} / {al}; committed {utc_and_local(meta[2])[0]}")
    after = git(repo, "log", "--reverse", "--format=%h%x09%aI%x09%cI", f"{rev}..HEAD", check=False)
    later = [l.split("\t") for l in after.splitlines() if l.strip()]
    same_utc = [c for c in later if utc_and_local(c[1])[0].startswith(au[:10])]
    print(f"commits after rev still on {au[:10]} (UTC, author date): {len(same_utc)}"
          + (f" -- first {same_utc[0][0]} {utc_and_local(same_utc[0][1])[0]}" if same_utc else ""))
    same_local = [c for c in later if utc_and_local(c[1])[1].startswith(al[:10])]
    print(f"commits after rev still on {al[:10]} (+02:00, author date): {len(same_local)}"
          + (f" -- first {same_local[0][0]} {utc_and_local(same_local[0][1])[1]}"
             if same_local else ""))
    if later:
        print(f"next commit after rev: {later[0][0]} authored {utc_and_local(later[0][1])[0]} / "
              f"{utc_and_local(later[0][1])[1]}")
    tally = collections.Counter(r["area"] for r in rows)
    ht = collections.defaultdict(collections.Counter)
    for r in rows:
        ht[r["area"]][r["has_test"]] += 1
    print("\nrows per area (has_test yes/partial/no):")
    for a in AREAS:
        if tally[a]:
            c = ht[a]
            print(f"  {a:20s} {tally[a]:3d}   {c['yes']:3d} / {c['partial']:3d} / {c['no']:3d}")
    print(f"\ncommands: {len(facts['tools'])} tools + {len(facts['performed'])} performed = "
          f"{len(facts['tools']) + len(facts['performed'])} registered names; reserved tokens "
          f"{','.join(facts['reserved'])}")
    rd = facts["registry_doc_says"]
    if rd:
        print(f"  (command_registry's own doc comment says '{rd.group(0)}'; the code has "
              f"{len(facts['tools'])})")
    cmd = [r for r in rows if r["area"] == "command"]
    print(f"  doors: toolbar button {sum('toolbar button' in r['notes'] for r in cmd)}; "
          f"command line only {sum('command line only' in r['notes'] for r in cmd)}; "
          f"aurora-service run accepts {sum('aurora-service run: yes' in r['notes'] for r in cmd)}"
          f" (performed commands and tools outside SCRIPT_RUNNABLE are refused)")
    print(f"frontend js exports: {tally['frontend-api']}")
    js_tests, js_runners, js_typecheck = facts["js_tests"]
    print(f"  JS/TS test files: {len(js_tests)}; package.json test runners: "
          f"{','.join(js_runners) or 'none'}; svelte-check: {'yes' if js_typecheck else 'no'}")
    print("formats: " + "; ".join(f"{k} {v['direction']} rt={v['round_trip']}"
                                  for k, v in facts["formats"].items())
          + f"; absent: {','.join(facts['absent_formats'])}")
    print("schema fixtures (version, commit, added UTC, added +02:00, task, later touches, tests):")
    for f in fixtures:
        print("  v%d %s %s | %s %s %d %d" % f)
    print(f"kernel ops: {', '.join(facts['ops'])}")
    print("carriers: " + "; ".join(f"{k}={','.join(v)}" for k, v in facts["carriers"].items()))
    print(f"absent: {'; '.join(facts['absent_ops'])}")
    if facts["present_absent_check"]:
        print(f"  (searched-for and FOUND: {facts['present_absent_check']})")
    nd = len(facts["defects"])
    print(f"\nvalidator: {nd} Defect variants; {len(facts['check_table'])} rows in the "
          f"'What is checked' table; {len(facts['model_issues'])} ModelIssue variants")
    yes_d = sum(1 for r in rows if r["area"] == "validation-solid" and r["has_test"] == "yes")
    print(f"  Defect variants named by at least one test: {yes_d}/{nd}; untested: "
          + ",".join(r["capability"] for r in rows
                     if r["area"] == "validation-solid" and r["has_test"] != "yes"))
    print(f"  validate_solid production call sites (non-test, outside validate.rs): "
          f"{len(facts['validate_call_sites'])}: {', '.join(facts['validate_call_sites'])}")
    hist = facts["defect_history"]
    print(f"  history over {len(hist)} commits touching validate.rs "
          f"(UTC author date, commit, Defect variants, checked-table rows, subject), at each change:")
    last = None
    for when, h, n, nt, subj in hist:
        if (n, nt) != last:
            print(f"    {utc_and_local(when)[0]}  {h}  {n:2d}  {nt:2d}  {subj}")
            last = (n, nt)
    if facts.get("sixteen"):
        s = facts["sixteen"]
        print(f"  'sixteen invariants' first in PLAN.md at {s[0]} {utc_and_local(s[1])[0]} "
              f"({s[2]}); Defect variants then {s[3]}, checked-table rows {s[4]}")
        print(f"    context: {s[5][:400]}")
    print("\nclaims checked:")
    for doc, claim, at, verdict, note in printed:
        print(f"  [{verdict}] {claim} ({at}) -- {note}")
    per, owners, ndone, sens, example, multi, seen = authorship(repo, rev)
    print(f"\nauthorship of commits up to rev, per git author name (app lines: git log -M -l0; "
          f"author names with more than one email address: {multi}):")
    print("  operator labels as written: " + ", ".join(f"{k} {v}" for k, v in seen.items()))
    for who, c in per.items():
        print(f"  {who}: " + ", ".join(f"{k} {v}" for k, v in c.items()))
        print(f"    sensitivity, app lines added with --no-renames: "
              + ", ".join(f"{k} {v}" for k, v in sens[who].items()))
        if who in example:
            mid, o, h, subj = example[who]
            print(f"    e.g. marker {mid} (first by id among unlabelled commits) added in {h} "
                  f"({subj}), owner {o}")
    print(f"completion markers at rev: {ndone}; owner name stems: "
          + ", ".join(f"{k} {v}" for k, v in sorted(owners.items(), key=lambda x: (-x[1], x[0]))[:12])
          + f", ... ({len(owners)} stems)")
    agents_md = show(repo, rev, "AGENTS.md") or ""
    ident = re.findall(r"(?im)^.*(?:user\.name|user\.email|GIT_AUTHOR|commit identity|"
                       r"author identity).*$", agents_md)
    print(f"AGENTS.md lines naming a git identity: {len(ident)}")
    if args.test_log:
        unit, doc, static = cross_check(srcs, args.test_log)
        print(f"\ntest log {args.test_log}:\n  #[test] fns run: passed {unit[0]}, failed {unit[1]}, "
              f"ignored {unit[2]} (total {sum(unit)}); doc-tests: passed {doc[0]}, failed {doc[1]}, "
              f"ignored {doc[2]}\n  static #[test] fns found by this script at rev: {static} "
              f"({'equal to' if static == sum(unit) else 'DIFFERS from'} the run's non-doc total)")
    print(f"\nwrote {out / 'capabilities.tsv'} ({len(rows)} rows)")


if __name__ == "__main__":
    main()
