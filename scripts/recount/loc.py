#!/usr/bin/env python3
"""Line-of-code census of the study repository at one commit.

Every regular file of the commit (mode 100644 or 100755; symlinks and submodule
gitlinks are skipped) is read straight from git -- ``git ls-tree -r -l -z`` for
the listing and a single ``git cat-file --batch`` process for the contents -- so
nothing is checked out and the census works at any revision. Each file is
classified by language, component and role, its lines are counted, and three
tables are written:

    analysis/recount/loc-by-file.tsv       one row per file and role
    analysis/recount/loc-by-component.tsv  component x role x language, with rollups
    analysis/recount/loc-headlines.tsv     candidate headline totals, each with its rule

The module is importable: growth.py calls ``census()`` at the end of every study
day and shares the per-blob cache, so unchanged files are analysed once.

Line counts
-----------
lines    Physical lines: the number of newline characters, plus one if the file is
         non-empty and its last line has no terminating newline. This equals
         ``wc -l`` except for an unterminated last line, which ``wc -l`` omits.
blank    Lines containing only whitespace. A whitespace-only line inside a block
         comment or a multi-line string is blank too (the cloc convention).
comment  Non-blank lines on which every non-whitespace character is part of a
         comment.
code     All other lines, so lines = blank + comment + code. A line holding code
         and a trailing comment is code; a line inside a multi-line string literal
         is code (so the TypeScript doc text embedded in Rust raw strings in
         crate-wasm/src/wasm_api/ is code).
newlines The ``wc -l`` figure (newline characters only); kept in memory for the
         reconciliation printout, not written to the tables.

A blob with a NUL byte in its first 8,000 bytes (git's own binary heuristic) is
language ``binary`` and counts 0 lines of every kind.

Comment rules by language (language comes from the file name, table LANG_BY_EXT)
------------------------------------------------------------------------------
Rust        ``//`` to end of line (so ``///`` and ``//!`` doc comments) and nested
            ``/* */`` (so ``/** */``). A real lexer skips string literals ("..."
            with escapes, byte strings b"...", C strings c"...", raw strings
            r"...", r#"..."#, br##"..."##), character literals including '{',
            '"', '\\'' and b'x', and lifetimes/labels ('a, 'static, 'outer).
TypeScript, JavaScript
            ``//`` and non-nested ``/* */``; strings '...' and "..." (an unescaped
            newline ends them), template literals `...` with ``${...}``
            substitutions (nesting tracked), and regular-expression literals
            /.../flags recognised by the usual previous-token heuristic: a ``/``
            starts a regex at the start of the text, after a single-character
            operator (``= + - * % < > ! & | ^ ~ ?``), after ``( [ { } , ; :`` or after
            a keyword such as ``return`` or ``typeof``; it divides after any
            other identifier, a number, a string, template or regex literal,
            ``)``, ``]`` or ``++``/``--``.
Svelte      In markup, ``<!-- -->``; every ``{...}`` expression and every block
            tag (``{#if ..}``, ``{:else ..}``, ``{@html ..}``; the sigil is skipped)
            is lexed with the TypeScript/JavaScript rules up to its closing ``}``,
            so a ``//`` or ``/* */`` comment inside an expression is a comment.
            A closing tag such as ``{/if}`` is code. The body of each <script>
            element is lexed as TypeScript/JavaScript and the body of each
            <style> element as CSS.
HTML        As Svelte, except that ``{`` in markup is plain text.
CSS         ``/* */``; strings '...' and "...". (CSS has no ``//`` comment.)
WGSL        ``//`` and nested ``/* */``; WGSL has no string literals.
JSON        ``//`` and ``/* */`` (JSONC, as tsconfig allows); strings "...".
Shell, AWK, Python, TOML, YAML, INI (.npmrc), .gitignore, .gitattributes
            A line is a comment if its first non-whitespace character is ``#``
            (the cloc rule; a ``#!`` shebang is therefore a comment). Lines inside
            shell here-documents are not special-cased: in scripts/ those bodies
            are mostly embedded AWK programs, whose ``#`` lines are AWK comments,
            but heredocs that hold markdown (for example the fixtures of the
            self-test inside scripts/check_citations.sh) have their ``##``
            heading lines counted as comments as well.
Markdown, TSV, CSV, Text, ASCII-grid, IFC/STEP, Aurora-document (a non-binary
.aurora file) and any unrecognised extension (language Text)
            Lines only: comment = 0 and code = the non-blank lines ("content").

Components (first matching rule; paths are relative to the study repository)
---------------------------------------------------------------------------
kernel               crate/**            (Cargo package aurora-kernel, lib "aurora")
wasm                 crate-wasm/**       (aurora-wasm: renderer, scene, wasm_api, WGSL)
service              crate-service/**    (aurora-service, TOOL-115)
render               crate-render/**     (only exists after the study window)
frontend             src/**, public/**, tests/** (root), index.html, perf.html,
                     components.json, root tsconfig*.json, root *.config.*
orchestration-code   scripts/**, .github/**, opencode.json, .opencode/** except *.md
orchestration-state  .aurora/**          (task rows, done markers, ideas, telemetry)
plans-and-docs       PLAN.md, PLAN.d/**, SESSIONS.md, SESSIONS.d/**, root *.md,
                     .opencode/**/*.md   (agent, command and skill prompts)
build-config         root Cargo.toml, Cargo.lock, package.json, pnpm-lock.yaml,
                     pnpm-workspace.yaml, .npmrc, rust-toolchain(.toml)
other                everything else (.gitignore, .gitattributes, ...)

Roles (first matching rule, then the Rust split below)
-------------------------------------------------------
generated/lockfile   Cargo.lock, pnpm-lock.yaml, package-lock.json, yarn.lock
docs                 Markdown
fixture              any path under a ``fixtures/``, ``goldens/`` or ``corpus/``
                     directory (test inputs and reference outputs, e.g.
                     crate/src/persist/fixtures/v6.aurora, later crate/tests/corpus/
                     ifc/*.ifc), and every *.aurora file, binary or not (decided
                     by the file name)
data                 TSV, CSV, Text, ASCII-grid, IFC/STEP, other binary blobs, and
                     every non-Markdown file of orchestration-state
config               TOML, JSON, YAML, INI, .gitignore/.gitattributes, root
                     *.config.* files, and .github/** (the CI workflow)
test                 Rust files under <top-level dir>/tests/ (integration-test
                     targets such as crate/tests/*.rs); shell files whose name
                     contains "selftest", ends in "_test.sh" or starts with "test_";
                     TypeScript, JavaScript and Svelte files named *.test.* /
                     *.spec.* or under a tests/ directory
example/bench        files under <crate>/examples/ or <crate>/benches/
production           everything else

Rust split: inside a Rust file whose path role is production or example/bench,
the lines of every test-only region are moved to role ``test``. So a src/ file
with an inline ``#[cfg(test)] mod tests { ... }`` contributes two rows to
loc-by-file.tsv, one per role. If every line outside the test regions is blank
(or there is none, as under an inner ``#![cfg(test)]``) the file is test in
full and gets a single test row, so it is not counted as a production file. A
Rust file with any other path role (say a .rs file under fixtures/) keeps one
row with that role. A test-only region is:

  * an item carrying an outer attribute ``#[cfg(P)]`` whose predicate P implies
    ``test`` -- ``test`` itself, ``all(..., test, ...)``, or ``any(a, b, ...)`` with
    every arm implying test; ``not(...)``, ``feature = "test"`` and ``cfg_attr``
    do not count -- or carrying ``#[test]``, which is test-only by definition;
  * the region runs from the first attribute of the item's attribute run to the
    end of the item: the brace that closes its body (for an ``if`` statement,
    the brace that closes its last ``else`` branch), or its terminating ``;``
    (``use``/``const``/``static``/``type``/``let`` items always end at ``;``;
    struct fields, enum variants, match arms and statements also end at a
    top-level ``,``), or else just before the bracket that closes the enclosing
    block (a last field without a trailing comma);
  * an inner ``#![cfg(test)]`` makes the enclosing block, or the whole file, test;
  * comment-only lines directly above a region (no blank line between) join it,
    whatever their comment style; the rule is meant to catch the item's doc
    comment. At e0324546 every line attached this way is a ``///`` doc comment
    (379 lines); 37 of them sit in production files and so move from production
    to test because of this rule;
  * a file brought in by a test-only module declaration (``#[cfg(test)] mod
    tests;`` or a ``mod x;`` that sits inside a test region) is test in full, and
    so is every module file it declares in turn. Module paths follow rustc's
    default rule: a crate root or a mod.rs file declares its children beside
    itself, any other file x.rs declares them under x/, and each enclosing inline
    ``mod a { ... }`` adds a/; the child is ``<dir>/name.rs`` or
    ``<dir>/name/mod.rs``. Crate roots are lib.rs and main.rs files, Cargo's
    auto-discovered targets of each package (src/bin/*.rs, src/bin/*/main.rs,
    tests|examples|benches/*.rs and */main.rs, build.rs) and every ``path =``
    of a [lib], [[bin]], [[example]], [[test]] or [[bench]] section (and
    ``build =`` of [package]) in the package's Cargo.toml. ``#[path]``
    attributes are not followed; none sits on a test-only declaration at
    e0324546.

Bracket matching runs over the lexer's token stream, so braces inside strings,
raw strings, character literals and comments are never counted. ``<...>``
generics are not brackets for this purpose. Known limitation: a gated field or
statement whose generic arguments are split over lines with commas between them
(``calls: HashMap<`` / ``String,`` / ``usize,`` / ``>,``) ends at the first such
comma, so its later lines count as production. No test region at any day end of
the study window, nor at the submodule pin facd99fd, ends at a comma with a
``<`` still open (checked on the regions this scanner produces).

Rust test count
---------------
rust_tests counts ``#[test]`` outer attributes found by the lexer -- outside
comments and string literals -- in any .rs file. Attribute-macro tests
(``#[tokio::test]``, ``#[wasm_bindgen_test]``, ...) and macro-generated tests are
not counted; no such attribute text occurs in any .rs file at the day ends or
at facd99fd. A plain ``grep -c '#\\[test\\]'`` also counts occurrences inside
string literals and doc comments (the gate tests in crate/tests/ carry scanner
fixtures that contain the text ``#[test]``).

Candidate headline totals (loc-headlines.tsv)
---------------------------------------------
One row per candidate figure, so the paper can pick one and cite its rule:
columns id, rev, committed, measure (lines; nonblank = lines - blank; or code),
value, files and rule (the definition in words). Rows at --rev: Rust physical,
non-blank and code lines; Rust production and test (lines and code); Rust
without crate/tests/ and crate/examples/; all programming languages (lines and
code; PROGRAMMING_LANGS); application code, i.e. the programming-language files
of the kernel, wasm, service, render and frontend components (lines and code);
and orchestration shell (lines, code, production lines). Rows at DRAFT_REV
(d7b103f0, the mainline at the end of 18 Aug, Stockholm; main() checks that it
is the last first-parent commit of e0324546 before 2026-08-19 00:00 +02:00):
crate/src .rs, crate-wasm .rs and every file under src/, and their sum -- the
reading that reproduces the draft's 143k / 17k / 10k.

Validation (repeat with the commands under Usage)
-------------------------------------------------
* --selftest runs the lexer and scanner on fixtures holding raw strings with
  braces, '{' and '"' char literals, byte strings, lifetimes and labels, nested
  block comments, #[cfg(test)] inside a string, cfg(not(test)), cfg(any(test, x)),
  cfg(all(test, x)), a gated field, a gated ``use``, a gated if/else statement,
  an inner #![cfg(test)], a gated ``mod x;`` at top level and inside an inline
  module, module resolution and crate-root detection on a small file list, the
  fixture role of a binary .aurora file, TS template literals with nested
  substitutions, regex literals and a ``/`` after ``++``, Svelte
  script/style/markup comments including ``//`` and ``/* */`` inside markup
  expressions, and ``{`` as plain text in HTML. Every run of the CLI runs it.
* --verify-against DIR compares every file's ``lines`` with ``wc -l`` on a
  checkout of the same commit; the only permitted differences are an
  unterminated last line (+1) and newline bytes inside binary blobs.
* At e0324546 the printed ``#[test]`` count per cargo target can be compared
  with the "test result" lines of ``cargo test --workspace --locked``
  (passed + ignored, doc-tests excluded).

Usage
-----
    python3 scripts/recount/loc.py [--repo code/northern-lights] [--rev e0324546]
                                   [--out analysis/recount]
                                   [--verify-against DIR]   # compare lines with wc -l
                                   [--selftest]             # lexer/scanner unit checks
"""

import argparse
import collections
import csv
import datetime as dt
import pathlib
import posixpath
import re
import subprocess
import sys

STUDY_END = "e0324546"
# The mainline at the end of 18 Aug 2026 (Stockholm, +02:00): the commit at which the draft's
# 143k / 17k / 10k split reproduces. main() checks it against DRAFT_DAY_END.
DRAFT_REV = "d7b103f0"
DRAFT_DAY_END = "2026-08-19T00:00:00+02:00"

COMPONENTS = [
    "kernel", "wasm", "service", "render", "frontend", "orchestration-code",
    "orchestration-state", "plans-and-docs", "build-config", "other",
]
ROLES = [
    "production", "test", "example/bench", "fixture", "generated/lockfile",
    "data", "config", "docs",
]

# ---------------------------------------------------------------------------
# git access
# ---------------------------------------------------------------------------


def git(repo, *args):
    return subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, check=True
    ).stdout


def ls_tree(repo, rev):
    """Every regular file at rev as (path, blob_sha, size). Symlinks and gitlinks are skipped."""
    raw = subprocess.run(
        ["git", "-C", str(repo), "ls-tree", "-r", "-l", "-z", rev],
        capture_output=True, check=True,
    ).stdout.decode("utf-8", "surrogateescape")
    out = []
    for rec in raw.split("\0"):
        if not rec:
            continue
        meta, path = rec.split("\t", 1)
        mode, typ, sha, size = meta.split()
        if typ != "blob" or mode not in ("100644", "100755"):
            continue
        out.append((path, sha, int(size)))
    out.sort()
    return out


class BlobReader:
    """One long-lived ``git cat-file --batch`` process."""

    def __init__(self, repo):
        self.proc = subprocess.Popen(
            ["git", "-C", str(repo), "cat-file", "--batch"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        )

    def read(self, sha):
        self.proc.stdin.write(sha.encode() + b"\n")
        self.proc.stdin.flush()
        header = self.proc.stdout.readline().split()
        if len(header) < 3 or header[1] == b"missing":
            raise KeyError(sha)
        size = int(header[2])
        data = self.proc.stdout.read(size)
        self.proc.stdout.read(1)  # the newline after the contents
        return data

    def close(self):
        if self.proc.poll() is None:
            self.proc.stdin.close()
            self.proc.wait()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


# ---------------------------------------------------------------------------
# classification
# ---------------------------------------------------------------------------

LANG_BY_EXT = {
    ".rs": "Rust", ".ts": "TypeScript", ".tsx": "TypeScript", ".mts": "TypeScript",
    ".js": "JavaScript", ".mjs": "JavaScript", ".cjs": "JavaScript",
    ".svelte": "Svelte", ".html": "HTML", ".css": "CSS", ".wgsl": "WGSL",
    ".sh": "Shell", ".bash": "Shell", ".awk": "AWK", ".py": "Python",
    ".toml": "TOML", ".yaml": "YAML", ".yml": "YAML", ".json": "JSON",
    ".md": "Markdown", ".tsv": "TSV", ".csv": "CSV", ".txt": "Text",
    ".asc": "ASCII-grid", ".ifc": "IFC/STEP", ".stamp": "Text",
    ".aurora": "Aurora-document",
}
LANG_BY_NAME = {
    "Cargo.lock": "TOML", ".gitignore": "gitignore", ".gitattributes": "gitattributes",
    ".npmrc": "INI", "rust-toolchain": "TOML",
}
PROGRAMMING_LANGS = ["Rust", "WGSL", "TypeScript", "JavaScript", "Svelte", "HTML", "CSS",
                     "Shell", "AWK", "Python"]
HASH_LANGS = {"Shell", "AWK", "Python", "TOML", "YAML", "INI", "gitignore", "gitattributes"}
LINES_ONLY_LANGS = {"Markdown", "TSV", "CSV", "Text", "ASCII-grid", "IFC/STEP", "Aurora-document"}
LOCKFILES = {"Cargo.lock", "pnpm-lock.yaml", "package-lock.json", "yarn.lock"}
FIXTURE_DIRS = {"fixtures", "goldens", "corpus"}
DATA_LANGS = {"TSV", "CSV", "Text", "ASCII-grid", "IFC/STEP", "binary"}
CONFIG_LANGS = {"TOML", "JSON", "YAML", "INI", "gitignore", "gitattributes"}
CRATE_DIRS = {"crate": "kernel", "crate-wasm": "wasm", "crate-service": "service",
              "crate-render": "render"}
BUILD_CONFIG = {"Cargo.toml", "Cargo.lock", "package.json", "pnpm-lock.yaml",
                "pnpm-workspace.yaml", ".npmrc", "rust-toolchain", "rust-toolchain.toml"}


def language_of(path):
    base = posixpath.basename(path)
    if base in LANG_BY_NAME:
        return LANG_BY_NAME[base]
    if base.endswith(".svelte.ts") or base.endswith(".svelte.js"):
        return "TypeScript" if base.endswith(".ts") else "JavaScript"
    return LANG_BY_EXT.get(posixpath.splitext(base)[1].lower(), "Text")


def component_of(path):
    top = path.split("/", 1)[0]
    base = posixpath.basename(path)
    rooted = "/" not in path
    if top in CRATE_DIRS:
        return CRATE_DIRS[top]
    if (top in ("src", "public", "tests") and not rooted) or path in (
        "index.html", "perf.html", "components.json"
    ) or (rooted and (re.match(r"tsconfig.*\.json$", base) or ".config." in base)):
        return "frontend"
    if top == ".opencode":
        return "plans-and-docs" if base.endswith(".md") else "orchestration-code"
    if top in ("scripts", ".github") or path == "opencode.json":
        return "orchestration-code"
    if top == ".aurora":
        return "orchestration-state"
    if top in ("PLAN.d", "SESSIONS.d") or (rooted and base.endswith(".md")):
        return "plans-and-docs"
    if path in BUILD_CONFIG:
        return "build-config"
    return "other"


def base_role(path, lang, comp):
    """Role from the path and language alone; Rust files are split further."""
    base = posixpath.basename(path)
    parts = path.split("/")
    if base in LOCKFILES:
        return "generated/lockfile"
    if lang == "Markdown":
        return "docs"
    if FIXTURE_DIRS & set(parts[:-1]) or language_of(path) == "Aurora-document":
        return "fixture"  # by name, so a binary .aurora blob (language "binary") is one too
    if lang in DATA_LANGS or comp == "orchestration-state":
        return "data"
    if lang in CONFIG_LANGS or parts[0] == ".github" or ("/" not in path and ".config." in base):
        return "config"
    if lang == "Rust" and len(parts) > 2 and parts[1] == "tests":
        return "test"
    if lang == "Shell" and ("selftest" in base or base.endswith("_test.sh") or base.startswith("test_")):
        return "test"
    if lang in ("TypeScript", "JavaScript", "Svelte") and (
        re.search(r"\.(test|spec)\.", base) or "tests" in parts[:-1]
    ):
        return "test"
    if parts[0] in CRATE_DIRS and len(parts) > 2 and parts[1] in ("examples", "benches"):
        return "example/bench"
    return "production"


# ---------------------------------------------------------------------------
# line classification helpers
# ---------------------------------------------------------------------------


def _mark(arr, a, b):
    """Set arr[a..b] (inclusive) to 1."""
    if b == a:
        arr[a] = 1
    else:
        arr[a:b + 1] = b"\x01" * (b - a + 1)


_BLOCK = re.compile(r"/\*|\*/")


def _skip_block(text, pos, end, nested):
    """Position just after the */ closing a block comment opened before pos."""
    depth = 1
    while depth:
        m = _BLOCK.search(text, pos, end)
        if not m:
            return end
        if m.group() == "/*":
            if nested:
                depth += 1
        else:
            depth -= 1
        pos = m.end()
    return pos


# ---------------------------------------------------------------------------
# Rust lexer and cfg(test) scanner
# ---------------------------------------------------------------------------

_RS = re.compile(
    r"""
     (?P<ws>\s+)
    |(?P<lc>//[^\n]*)
    |(?P<bc>/\*)
    |(?P<raw>(?:br|cr|r)(?P<h>\#*)")
    |(?P<str>[bc]?")
    |(?P<chr>b?'(?:[^'\\\n]|\\(?:x[0-9A-Fa-f]{2}|u\{[0-9A-Fa-f_]{1,8}\}|.))')
    |(?P<life>'(?:r\#)?[A-Za-z_][A-Za-z0-9_]*)
    |(?P<id>(?:r\#)?[A-Za-z_][A-Za-z0-9_]*)
    |(?P<num>[0-9][0-9A-Za-z_]*)
    |(?P<p>.)
    """,
    re.X | re.S,
)
_RS_STR_END = re.compile(r'[^"\\]*(?:\\.[^"\\]*)*"', re.S)
_RS_STRUCT = set("#[](){};,!=")
_OPEN = {"(": ")", "[": "]", "{": "}"}
_CLOSE = {")", "]", "}"}
_SEMI_KW = {"use", "static", "type", "let"}
_ITEM_KW = {"fn", "mod", "impl", "trait", "struct", "enum", "union", "macro_rules",
            "extern", "crate", "const"}
_STR_TOKEN = '"S"'


def _rust_lex(text):
    """Lex Rust. Returns (code_mark, comment_mark, structural tokens [(value, line)])."""
    n_lines = text.count("\n") + 1
    code = bytearray(n_lines)
    comment = bytearray(n_lines)
    sig = []
    pos, line, end = 0, 0, len(text)
    match = _RS.match
    count = text.count
    while pos < end:
        m = match(text, pos)
        kind = m.lastgroup
        s, e = m.start(), m.end()
        if kind == "ws":
            line += count("\n", s, e)
            pos = e
        elif kind == "id":
            code[line] = 1
            sig.append((m.group(), line))
            pos = e
        elif kind == "p":
            code[line] = 1
            ch = m.group()
            if ch in _RS_STRUCT:
                sig.append((ch, line))
            pos = e
        elif kind == "lc":
            comment[line] = 1
            pos = e
        elif kind in ("num", "chr", "life"):
            code[line] = 1
            pos = e
        elif kind == "bc":
            stop = _skip_block(text, e, end, nested=True)
            nl = count("\n", s, stop)
            _mark(comment, line, line + nl)
            line += nl
            pos = stop
        else:  # raw or str
            if kind == "raw":
                close = '"' + m.group("h")
                stop = text.find(close, e)
                stop = end if stop < 0 else stop + len(close)
            else:
                m2 = _RS_STR_END.match(text, e)
                stop = m2.end() if m2 else end
            nl = count("\n", s, stop)
            _mark(code, line, line + nl)
            sig.append((_STR_TOKEN, line))
            line += nl
            pos = stop
    return code, comment, sig


def _parse_pred(t, k):
    """Parse one cfg predicate from token list t at k -> (node, next_k)."""
    if k >= len(t) or t[k] in ("(", ")", ","):
        return None, k + 1
    name = t[k]
    k += 1
    if k < len(t) and t[k] == "=":
        return (name, None, True), k + 2
    if k < len(t) and t[k] == "(":
        k += 1
        kids = []
        while k < len(t) and t[k] != ")":
            before = k
            node, k = _parse_pred(t, k)
            if node is not None:
                kids.append(node)
            if k < len(t) and t[k] == ",":
                k += 1
            if k <= before:
                break
        return (name, kids, False), k + 1
    return (name, None, False), k


def _implies_test(node):
    name, kids, has_value = node
    if kids is None:
        return name == "test" and not has_value
    if name == "all":
        return any(_implies_test(c) for c in kids)
    if name == "any":
        return bool(kids) and all(_implies_test(c) for c in kids)
    return False  # not(...) and anything unknown


def cfg_implies_test(attr):
    """attr is the token list inside #[ ... ]."""
    if len(attr) < 4 or attr[0] != "cfg" or attr[1] != "(" or attr[-1] != ")":
        return False
    node, _ = _parse_pred(attr[2:-1], 0)
    return node is not None and _implies_test(node)


def _item_end(sig, match, j):
    """Index of the last token of the item that starts at token j."""
    n = len(sig)
    k = j
    if k < n and sig[k][0] == "pub":
        k += 1
        if k < n and sig[k][0] == "(" and match[k] > 0:
            k = match[k] + 1
    while k < n and sig[k][0] in ("unsafe", "async", "default", "extern", _STR_TOKEN):
        k += 1
    kw = sig[k][0] if k < n else ""
    nxt = sig[k + 1][0] if k + 1 < n else ""
    if kw == "const" and nxt not in ("fn", "unsafe", "async", "extern"):
        rule = "semi"
    elif kw in _SEMI_KW:
        rule = "semi"
    elif kw in _ITEM_KW or nxt == "!":
        rule = "item"
    else:
        rule = "member"
    i = j
    while i < n:
        v = sig[i][0]
        if v in _OPEN:
            close = match[i]
            if close < 0:
                return n - 1
            if v == "{" and rule != "semi":
                if close + 1 < n and sig[close + 1][0] == "else":
                    i = close + 1  # an if/else statement runs on through its else branch
                    continue
                return close
            i = close + 1
            continue
        if v in _CLOSE:
            return i - 1
        if v == ";":
            return i
        if v == "," and rule == "member":
            return i
        i += 1
    return n - 1


def _rust_regions(sig, n_lines):
    """Test-only regions as (first_line, last_line), #[test] lines, and `mod x;` decls."""
    n = len(sig)
    match = [-1] * n
    parent = [-1] * n
    stack = []
    for i, (v, _) in enumerate(sig):
        parent[i] = stack[-1] if stack else -1
        if v in _OPEN:
            stack.append(i)
        elif v in _CLOSE:
            if stack and _OPEN[sig[stack[-1]][0]] == v:
                j = stack.pop()
                match[j], match[i] = i, j
                parent[i] = stack[-1] if stack else -1
    regions, test_attrs, mods = [], [], []
    i = 0
    while i < n:
        v = sig[i][0]
        if v == "#" and i + 1 < n:
            if sig[i + 1][0] == "!" and i + 2 < n and sig[i + 2][0] == "[" and match[i + 2] > 0:
                close = match[i + 2]
                if cfg_implies_test([t[0] for t in sig[i + 3:close]]):
                    p = parent[i]
                    if p < 0 or match[p] < 0:
                        regions.append((0, n_lines - 1))
                    else:
                        regions.append((sig[p][1], sig[match[p]][1]))
                i = close + 1
                continue
            if sig[i + 1][0] == "[" and match[i + 1] > 0:
                j = i
                gated = False
                while j + 1 < n and sig[j][0] == "#" and sig[j + 1][0] == "[" and match[j + 1] > 0:
                    close = match[j + 1]
                    attr = [t[0] for t in sig[j + 2:close]]
                    if attr == ["test"]:
                        test_attrs.append(sig[j][1])
                        gated = True
                    elif cfg_implies_test(attr):
                        gated = True
                    j = close + 1
                if gated:
                    last = _item_end(sig, match, j) if j < n else n - 1
                    last = max(last, j - 1)
                    regions.append((sig[i][1], sig[last][1]))
                i = j
                continue
        if v == "mod" and i + 2 < n and sig[i + 2][0] == ";" and _IDENT.match(sig[i + 1][0]):
            mods.append((sig[i + 1][0], sig[i][1], _inline_path(sig, match, parent, i)))
        i += 1
    return regions, test_attrs, mods


_IDENT = re.compile(r"(?:r#)?[A-Za-z_]\w*$")


def _inline_path(sig, match, parent, i):
    """Names of the inline ``mod a { ... }`` blocks enclosing token i, outermost first."""
    names = []
    p = parent[i]
    while p >= 0:
        if (sig[p][0] == "{" and match[p] >= 0 and p >= 2 and sig[p - 2][0] == "mod"
                and _IDENT.match(sig[p - 1][0])):
            name = sig[p - 1][0]
            names.append(name[2:] if name.startswith("r#") else name)
        p = parent[p]
    return tuple(reversed(names))


# ---------------------------------------------------------------------------
# C-family, markup and hash-comment lexers
# ---------------------------------------------------------------------------

_JS_RX_PREV = set("(,=:[!&|?{};+-*%<>~^") | {
    None, "return", "typeof", "case", "do", "else", "in", "of", "new", "delete",
    "void", "throw", "yield", "await", "instanceof",
}
_JS_REGEX = re.compile(r"(?:[^/\\\[\n]|\\.|\[(?:[^\]\\\n]|\\.)*\])+/[A-Za-z]*")
_TPL_BODY = re.compile(r"(?:[^`\\$]|\\.|\$(?!\{))*", re.S)


def _clike_pattern(line_comment, quotes, template):
    alts = [r"(?P<ws>\s+)"]
    if line_comment:
        alts.append(r"(?P<lc>//[^\n]*)")
    alts.append(r"(?P<bc>/\*)")
    if quotes:
        alts.append("(?P<q>[" + quotes + "])")
    if template:
        alts.append(r"(?P<bt>`)")
    alts.append(r"(?P<id>[A-Za-z_$][A-Za-z0-9_$]*)")
    alts.append(r"(?P<num>[0-9][0-9A-Za-z_.]*)")
    alts.append(r"(?P<p>.)")
    return re.compile("|".join(alts), re.S)


_CLIKE = {
    "js": dict(pat=_clike_pattern(True, "'\"", True), nested=False, regex=True),
    "css": dict(pat=_clike_pattern(False, "'\"", False), nested=False, regex=False),
    "wgsl": dict(pat=_clike_pattern(True, "", False), nested=True, regex=False),
    "json": dict(pat=_clike_pattern(True, '"', False), nested=False, regex=False),
}
_QSTR = {
    "'": re.compile(r"(?:[^'\\\n]|\\.)*(?:'|(?=\n)|\Z)", re.S),
    '"': re.compile(r'(?:[^"\\\n]|\\.)*(?:"|(?=\n)|\Z)', re.S),
}


def _clike(text, start, end, line, code, comment, flavour, until_close=False):
    """Lex text[start:end] (C-family) starting at line number `line`; mark lines.

    Returns (line, pos) where lexing stopped. With until_close the lexer stops
    just after the first ``}`` that closes no ``{`` opened inside the range (the
    end of a Svelte markup expression); otherwise it runs to `end`.
    """
    cfg = _CLIKE[flavour]
    match = cfg["pat"].match
    count = text.count
    pos = start
    prev = None  # previous significant token, for the regex-literal heuristic
    stack = []  # template state: "T" = inside `...`, int = brace depth inside ${...}
    depth = 0  # brace depth outside template literals
    while pos < end:
        if stack and stack[-1] == "T":
            m = _TPL_BODY.match(text, pos, end)
            stop = m.end()
            nl = count("\n", pos, stop)
            _mark(code, line, line + nl)
            line += nl
            if stop >= end:
                pos = end
                break
            if text[stop] == "`":
                stack.pop()
                pos = stop + 1
                prev = "`"
            else:  # ${
                stack.append(0)
                pos = stop + 2
                prev = "{"
            continue
        m = match(text, pos, end)
        kind = m.lastgroup
        s, e = m.start(), m.end()
        if kind == "ws":
            line += count("\n", s, e)
            pos = e
            continue
        if kind == "lc":
            comment[line] = 1
            pos = e
            continue
        if kind == "bc":
            stop = _skip_block(text, e, end, cfg["nested"])
            nl = count("\n", s, stop)
            _mark(comment, line, line + nl)
            line += nl
            pos = stop
            continue
        code[line] = 1
        if kind == "q":
            m2 = _QSTR[m.group()].match(text, e, end)
            stop = m2.end()
            line += count("\n", s, stop)
            pos = stop
            prev = "S"
            continue
        if kind == "bt":
            stack.append("T")
            pos = e
            continue
        tok = m.group()
        if kind == "p":
            if tok == "/" and cfg["regex"] and prev in _JS_RX_PREV:
                m2 = _JS_REGEX.match(text, e, end)
                if m2:
                    pos = m2.end()
                    prev = "R"
                    continue
            if tok in "+-" and e < end and text[e] == tok:
                prev = tok + tok  # ++ / --: ends an operand, so a following / divides
                pos = e + 1
                continue
            if stack and tok == "{":
                stack[-1] += 1
            elif stack and tok == "}":
                if stack[-1] == 0:
                    stack.pop()  # back into the template body
                    pos = e
                    continue
                stack[-1] -= 1
            elif tok == "{":
                depth += 1
            elif tok == "}":
                if depth == 0 and until_close:
                    return line, e
                depth = max(depth - 1, 0)
        prev = tok
        pos = e
    return line, pos


_MARKUP_BLOCK = re.compile(
    r"(<script\b[^>]*>)(.*?)</script\s*>|(<style\b[^>]*>)(.*?)</style\s*>", re.S | re.I
)
_HTML_TOKEN = re.compile(r"(?P<ws>\s+)|(?P<cm><!--.*?(?:-->|\Z))|(?P<x>[^\s<]+|<)", re.S)
_SVELTE_TOKEN = re.compile(
    r"(?P<ws>\s+)|(?P<cm><!--.*?(?:-->|\Z))|(?P<ex>\{)|(?P<x>[^\s<{]+|<)", re.S
)


def _html(text, start, end, line, code, comment, svelte):
    """Lex markup text[start:end]. In Svelte every ``{`` opens an expression or
    block tag, lexed with the JS rules up to its closing ``}``; in HTML it is text."""
    pos = start
    token = (_SVELTE_TOKEN if svelte else _HTML_TOKEN).match
    while pos < end:
        m = token(text, pos, end)
        kind = m.lastgroup
        if kind == "ex":
            code[line] = 1
            p = m.end()
            if text.startswith("/", p, end) and not text.startswith(("//", "/*"), p, end):
                # closing block tag {/if}, {/each}, ...
                stop = text.find("}", p, end)
                stop = end if stop < 0 else stop + 1
                nl = text.count("\n", p, stop)
                _mark(code, line, line + nl)
                line += nl
                pos = stop
                continue
            if p < end and text[p] in "#:@":  # {#if ..}, {:else ..}, {@html ..}
                p += 1
            line, pos = _clike(text, p, end, line, code, comment, "js", until_close=True)
            continue
        nl = text.count("\n", m.start(), m.end())
        if kind == "cm":
            _mark(comment, line, line + nl)
        elif kind == "x":
            code[line] = 1
        line += nl
        pos = m.end()
    return line


def _markup(text, code, comment, svelte):
    pos, line = 0, 0
    for m in _MARKUP_BLOCK.finditer(text):
        if m.group(1) is not None:
            body_start, body_end, flavour = m.start(2), m.end(2), "js"
        else:
            body_start, body_end, flavour = m.start(4), m.end(4), "css"
        line = _html(text, pos, body_start, line, code, comment, svelte)
        line, _ = _clike(text, body_start, body_end, line, code, comment, flavour)
        line = _html(text, body_end, m.end(), line, code, comment, svelte)
        pos = m.end()
    _html(text, pos, len(text), line, code, comment, svelte)


# ---------------------------------------------------------------------------
# per-blob analysis
# ---------------------------------------------------------------------------


class BlobStats:
    """Counts for one blob. For Rust, `test` holds the test-region slice and `rest`
    the remainder; for every other language everything is in `rest`."""

    __slots__ = ("lang", "newlines", "rest", "test", "tests_rest", "tests_test", "mods", "gated_mods")

    def __init__(self, lang):
        self.lang = lang
        self.newlines = 0
        self.rest = [0, 0, 0, 0]  # lines, blank, comment, code
        self.test = [0, 0, 0, 0]
        self.tests_rest = 0
        self.tests_test = 0
        self.mods = []  # (name, enclosing inline module path) per `mod x;`
        self.gated_mods = []  # ... of which inside a test region

    def total(self):
        return [a + b for a, b in zip(self.rest, self.test)]


def _line_kinds(text, code, comment):
    """Yield 'b' / 'c' / 'x' per physical line."""
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    kinds = []
    for i, ln in enumerate(lines):
        if not ln.strip():
            kinds.append("b")
        elif code[i]:
            kinds.append("x")
        elif comment[i]:
            kinds.append("c")
        else:  # cannot happen for lexed languages; content for lines-only ones
            kinds.append("x")
    return kinds


def _tally(kinds, mask=None):
    rest, test = [0, 0, 0, 0], [0, 0, 0, 0]
    col = {"b": 1, "c": 2, "x": 3}
    for i, k in enumerate(kinds):
        t = test if (mask is not None and mask[i]) else rest
        t[0] += 1
        t[col[k]] += 1
    return rest, test


def analyse_rust(text):
    """Line kinds, test mask, #[test] lines and module declarations for Rust source."""
    code, comment, sig = _rust_lex(text)
    kinds = _line_kinds(text, code, comment)
    n = len(kinds)
    mask = bytearray(n + 1)
    regions, test_attrs, mods = _rust_regions(sig, n)
    for a, b in regions:
        b = min(b, n - 1) if n else b
        if n:
            _mark(mask, a, b)
    for a, _ in regions:  # attached doc comments
        k = a - 1
        while k >= 0 and kinds[k] == "c" and not mask[k]:
            mask[k] = 1
            k -= 1
    return kinds, mask, test_attrs, mods


def analyse(data, lang):
    """BlobStats for a blob's bytes, given the language implied by its file name."""
    if b"\0" in data[:8000]:
        st = BlobStats("binary")
        st.newlines = data.count(b"\n")
        return st
    st = BlobStats(lang)
    st.newlines = data.count(b"\n")
    text = data.decode("utf-8", "replace")
    if lang == "Rust":
        kinds, mask, test_attrs, mods = analyse_rust(text)
        st.rest, st.test = _tally(kinds, mask)
        for ln in test_attrs:
            if mask[ln]:
                st.tests_test += 1
            else:
                st.tests_rest += 1
        st.mods = [(name, inline) for name, _, inline in mods]
        st.gated_mods = [(name, inline) for name, ln, inline in mods if mask[ln]]
        return st
    n_lines = text.count("\n") + 1
    code, comment = bytearray(n_lines), bytearray(n_lines)
    if lang in ("TypeScript", "JavaScript"):
        _clike(text, 0, len(text), 0, code, comment, "js")
    elif lang in ("Svelte", "HTML"):
        _markup(text, code, comment, svelte=lang == "Svelte")
    elif lang == "CSS":
        _clike(text, 0, len(text), 0, code, comment, "css")
    elif lang == "WGSL":
        _clike(text, 0, len(text), 0, code, comment, "wgsl")
    elif lang == "JSON":
        _clike(text, 0, len(text), 0, code, comment, "json")
    elif lang in HASH_LANGS:
        for i, ln in enumerate(text.split("\n")):
            s = ln.lstrip()
            if s.startswith("#"):
                comment[i] = 1
            elif s:
                code[i] = 1
    # LINES_ONLY_LANGS and unknown: every non-blank line is content (code)
    st.rest, _ = _tally(_line_kinds(text, code, comment))
    return st


# ---------------------------------------------------------------------------
# census
# ---------------------------------------------------------------------------

FIELDS = ["path", "language", "component", "role", "lines", "blank", "comment", "code", "rust_tests"]


_AUTO_ROOT = re.compile(
    r"(?:src/(?:lib|main)\.rs|build\.rs|src/bin/[^/]+\.rs|src/bin/[^/]+/main\.rs"
    r"|(?:tests|examples|benches)/[^/]+\.rs|(?:tests|examples|benches)/[^/]+/main\.rs)$"
)
_TOML_SECTION = re.compile(r"\s*\[\[?\s*([^\]\s]+)\s*\]\]?\s*(?:#.*)?$")
_TOML_PATH = re.compile(r'\s*(path|build)\s*=\s*"([^"]+)"')


def _target_roots(entries, reader):
    """Rust files that are Cargo target roots (crate roots), per Cargo package.

    A package is a directory whose Cargo.toml has a [package] section. Its roots
    are the files of Cargo's auto-discovery layout (src/lib.rs, src/main.rs,
    src/bin/*.rs, src/bin/*/main.rs, tests|examples|benches/*.rs and */main.rs,
    build.rs) plus every ``path = "..."`` of a [lib], [[bin]], [[example]],
    [[test]] or [[bench]] section and ``build = "..."`` of [package].
    """
    rust = {p for p, _, _ in entries if p.endswith(".rs")}
    roots = set()
    for path, sha, _ in entries:
        if posixpath.basename(path) != "Cargo.toml":
            continue
        text = reader.read(sha).decode("utf-8", "replace")
        if not re.search(r"^\s*\[package\]", text, re.M):
            continue
        pkg = posixpath.dirname(path)
        prefix = pkg + "/" if pkg else ""
        roots |= {p for p in rust if p.startswith(prefix) and _AUTO_ROOT.match(p[len(prefix):])}
        section = ""
        for line in text.split("\n"):
            m = _TOML_SECTION.match(line)
            if m:
                section = m.group(1)
                continue
            m = _TOML_PATH.match(line)
            if m and ((m.group(1) == "path" and section in ("lib", "bin", "example", "test", "bench"))
                      or (m.group(1) == "build" and section == "package")):
                roots.add(posixpath.normpath(posixpath.join(pkg, m.group(2))))
    return roots


def _resolve_mod(path, name, inline, present, roots):
    """The file a ``mod name;`` declaration in `path` refers to, or None.

    rustc's default rule: a crate root or mod.rs file declares its children beside
    itself, any other file x.rs declares them under x/; each enclosing inline
    ``mod a { ... }`` adds a/. The child is <dir>/name.rs or <dir>/name/mod.rs.
    """
    d, base = posixpath.split(path)
    if not (base in ("lib.rs", "main.rs", "mod.rs") or path in roots):
        d = posixpath.join(d, base[:-3])
    if inline:
        d = posixpath.join(d, *inline)
    name = name[2:] if name.startswith("r#") else name
    for c in (posixpath.join(d, name + ".rs"), posixpath.join(d, name, "mod.rs")):
        if c in present:
            return c
    return None


def census(repo, rev, reader, cache=None, extra=None):
    """Rows (dicts with FIELDS) for every file at rev, sorted by path then role.

    cache maps (blob sha, language) -> BlobStats and may be shared across revs.
    If `extra` is a dict it receives {"newlines": {path: n}, "test_modules": [...]}.
    """
    cache = {} if cache is None else cache
    entries = ls_tree(repo, rev)
    stats = {}
    for path, sha, _ in entries:
        lang = language_of(path)
        key = (sha, lang)
        if key not in cache:
            cache[key] = analyse(reader.read(sha), lang)
        stats[path] = cache[key]

    # Rust module files that are test-only in full.
    rust = {p for p, s in stats.items() if s.lang == "Rust"}
    roots = _target_roots(entries, reader) if rust else set()
    test_files = {}
    queue = []
    for p in sorted(rust):
        for name, inline in stats[p].gated_mods:
            child = _resolve_mod(p, name, inline, rust, roots)
            if child:
                queue.append((child, f"{p}: #[cfg(test)] mod {'::'.join(inline + (name,))};"))
    while queue:
        child, why = queue.pop(0)
        if child in test_files:
            continue
        test_files[child] = why
        for name, inline in stats[child].mods:
            grandchild = _resolve_mod(child, name, inline, rust, roots)
            if grandchild:
                queue.append((grandchild, f"declared by test module {child}"))

    rows = []
    for path, _, _ in entries:
        st = stats[path]
        comp = component_of(path)
        role = base_role(path, st.lang, comp)
        slices = []
        if st.lang == "Rust" and (path in test_files or role == "test"):
            slices.append(("test", st.total(), st.tests_rest + st.tests_test))
        elif st.lang == "Rust" and role in ("production", "example/bench") and st.test[0]:
            if st.rest[0] == st.rest[1]:  # nothing but blank lines outside the test regions
                slices.append(("test", st.total(), st.tests_rest + st.tests_test))
            else:
                slices.append((role, st.rest, st.tests_rest))
                slices.append(("test", st.test, st.tests_test))
        else:
            slices.append((role, st.total(), st.tests_rest + st.tests_test))
        for r, c, t in slices:
            rows.append(dict(zip(FIELDS, [path, st.lang, comp, r, c[0], c[1], c[2], c[3], t])))
    rows.sort(key=lambda r: (r["path"], ROLES.index(r["role"])))
    if extra is not None:
        extra["newlines"] = {p: s.newlines for p, s in stats.items()}
        extra["test_modules"] = sorted(test_files.items())
    return rows


def _order(dim, value):
    if value == "ALL":
        return (2, "")
    if dim == "component":
        return (0, f"{COMPONENTS.index(value):02d}")
    if dim == "role":
        return (0, f"{ROLES.index(value):02d}")
    return (0, value)


def rollup(rows, dims=("component", "role", "language")):
    """Totals for every combination of dims, each dim also rolled up to "ALL".

    `files` counts distinct paths, so a Rust file with production and test rows
    counts once wherever the role is rolled up.
    """
    agg = collections.defaultdict(lambda: [set(), 0, 0, 0, 0, 0])
    nd = len(dims)
    for r in rows:
        for mask in range(1 << nd):
            key = tuple("ALL" if mask >> k & 1 else r[d] for k, d in enumerate(dims))
            a = agg[key]
            a[0].add(r["path"])
            a[1] += r["lines"]
            a[2] += r["blank"]
            a[3] += r["comment"]
            a[4] += r["code"]
            a[5] += r["rust_tests"]
    out = []
    for key in sorted(agg, key=lambda k: tuple(_order(d, v) for d, v in zip(dims, k))):
        a = agg[key]
        out.append(dict(zip(dims, key), files=len(a[0]), lines=a[1], blank=a[2],
                        comment=a[3], code=a[4], rust_tests=a[5]))
    return out


HEADLINE_FIELDS = ["id", "rev", "committed", "measure", "value", "files", "rule"]
APP_COMPONENTS = ("kernel", "wasm", "service", "render", "frontend")


def headlines(rows, rev, when, draft_rows, draft_rev, draft_when):
    """Candidate headline totals for loc-headlines.tsv, each with the rule that defines it.

    `rows` is the census at rev; `draft_rows` the census at draft_rev (the mainline
    at the end of 18 Aug), used only for the draft-* rows.
    """
    prog = set(PROGRAMMING_LANGS)

    def measure(sel, kind):
        if kind == "lines":
            v = sum(r["lines"] for r in sel)
        elif kind == "nonblank":
            v = sum(r["lines"] - r["blank"] for r in sel)
        else:
            v = sum(r["code"] for r in sel)
        return v, len({r["path"] for r in sel})

    rust = [r for r in rows if r["language"] == "Rust"]
    rust_prod = [r for r in rust if r["role"] == "production"]
    rust_test = [r for r in rust if r["role"] == "test"]
    rust_no_kt = [r for r in rust if not r["path"].startswith(("crate/tests/", "crate/examples/"))]
    langs = [r for r in rows if r["language"] in prog]
    app = [r for r in langs if r["component"] in APP_COMPONENTS]
    shell = [r for r in rows if r["language"] == "Shell" and r["component"] == "orchestration-code"]
    shell_prod = [r for r in shell if r["role"] == "production"]

    lines_def = "physical lines (newline characters, plus 1 for an unterminated last line)"
    rust_all = "every .rs file (all crates and roles)"
    specs = [
        ("rust-lines", rust, "lines", f"{rust_all}: {lines_def}"),
        ("rust-nonblank", rust, "nonblank",
         f"{rust_all}: non-blank lines (physical lines minus whitespace-only lines; comment lines count)"),
        ("rust-code", rust, "code",
         f"{rust_all}: code lines (non-blank lines with a token outside comments; "
         "comment-only and blank lines excluded)"),
        ("rust-production-lines", rust_prod, "lines",
         "Rust role production: .rs files outside <crate>/tests/, <crate>/examples/ and <crate>/benches/, "
         "minus every "
         f"test-only region (#[cfg(test)] / #[test] items with the comment lines directly above them, "
         f"whole-file test modules): "
         f"{lines_def}"),
        ("rust-production-code", rust_prod, "code", "Rust role production (as rust-production-lines): code lines"),
        ("rust-test-lines", rust_test, "lines",
         "Rust role test: <crate>/tests/**/*.rs, whole-file test modules and every inline test-only region "
         f"(including those in examples/): {lines_def}"),
        ("rust-test-code", rust_test, "code", "Rust role test (as rust-test-lines): code lines"),
        ("rust-lines-excl-kernel-tests-examples", rust_no_kt, "lines",
         "every .rs file except those under crate/tests/ and crate/examples/ (crate/src, crate-wasm and "
         f"crate-service in full, inline #[cfg(test)] modules included): {lines_def}"),
        ("programming-languages-lines", langs, "lines",
         f"files in {', '.join(PROGRAMMING_LANGS)} (by file name), all components and roles: {lines_def}"),
        ("programming-languages-code", langs, "code",
         "as programming-languages-lines: code lines (comment and blank lines excluded)"),
        ("app-code-lines", app, "lines",
         f"programming-language files of components {', '.join(APP_COMPONENTS)}, all roles "
         "(application code and its tests; excludes orchestration-code: scripts/, .github/, opencode.json, "
         f".opencode/): {lines_def}"),
        ("app-code-code", app, "code", "as app-code-lines: code lines"),
        ("orchestration-shell-lines", shell, "lines",
         f"Shell files of component orchestration-code (scripts/), roles production and test (self-test): "
         f"{lines_def}"),
        ("orchestration-shell-code", shell, "code",
         "as orchestration-shell-lines: code lines (a line whose first non-blank character is # is a comment)"),
        ("orchestration-shell-production-lines", shell_prod, "lines",
         f"Shell files of orchestration-code with role production (self-test scripts excluded): {lines_def}"),
    ]
    out = []
    for hid, sel, kind, rule in specs:
        v, files = measure(sel, kind)
        out.append(dict(id=hid, rev=rev[:8], committed=when, measure=kind, value=v, files=files, rule=rule))

    if draft_rows is None:  # --repo without DRAFT_REV: the draft-* rows are skipped
        return out
    d_src = [r for r in draft_rows if r["path"].startswith("crate/src/") and r["language"] == "Rust"]
    d_wasm = [r for r in draft_rows if r["path"].startswith("crate-wasm/") and r["language"] == "Rust"]
    d_front = [r for r in draft_rows if r["path"].startswith("src/")]
    d_front_prog, _ = measure([r for r in d_front if r["language"] in prog], "lines")
    draft = [
        ("draft-crate-src-lines", d_src, f".rs files under crate/src/ ('kernel ~143,000'): {lines_def}"),
        ("draft-crate-wasm-lines", d_wasm,
         f".rs files under crate-wasm/ ('crate-wasm ~17,000'; WGSL shaders excluded): {lines_def}"),
        ("draft-src-lines", d_front,
         f"every file under src/ ('src ~10,000'; {d_front_prog:,} of these lines are TypeScript, Svelte "
         f"and CSS): {lines_def}"),
        ("draft-reading-total", d_src + d_wasm + d_front,
         "draft-crate-src-lines + draft-crate-wasm-lines + draft-src-lines: the reading that reproduces the "
         "draft's ~170,000 = ~143,000 + ~17,000 + ~10,000, at the mainline as of the end of 18 Aug "
         "(Stockholm). It leaves out crate-service, crate/tests/, crate/examples/, the WGSL shaders and all "
         "shell; it is an inference, not a documented method"),
    ]
    for hid, sel, rule in draft:
        v, files = measure(sel, "lines")
        out.append(dict(id=hid, rev=draft_rev[:8], committed=draft_when, measure="lines", value=v,
                        files=files, rule=rule))
    return out


def last_commit_before(repo, tip, iso_limit):
    """Last commit, in first-parent history order of tip, committed before iso_limit."""
    limit = int(dt.datetime.fromisoformat(iso_limit).timestamp())
    best = None
    for line in git(repo, "log", "--first-parent", "--reverse", "--format=%H %ct", tip).splitlines():
        sha, ct = line.split()
        if int(ct) < limit:
            best = sha
    return best


def write_tsv(path, rows, fields):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


# ---------------------------------------------------------------------------
# self-test of the lexer and the cfg(test) scanner
# ---------------------------------------------------------------------------

_SELFTEST_RUST = r'''//! crate doc
use std::fmt; // trailing comment

/* block /* nested */ still comment
   } } } */
pub fn real<'a>(s: &'a str) -> char {
    let brace = '{';
    let quote = '"';
    let tick = '\'';
    let raw = r#"}"# ;
    let raw2 = br##"a "# } "##;
    let bs = b"}\"}";
    let esc = "\\";
    let s2 = "#[cfg(test)] mod fake { ";
    'outer: loop { break 'outer; }
    if s.is_empty() { brace } else { quote }
}

#[cfg(not(test))]
fn not_test() {}

#[cfg(any(test, feature = "x"))]
fn any_test() {}

/// helper for tests
#[cfg(all(test, target_arch = "x86_64"))]
#[allow(dead_code)]
pub(crate) const fn helper() -> [u8; 2] { [b'{', b'}'] }

#[cfg(test)]
use std::collections::BTreeMap;

struct S {
    a: u8,
    #[cfg(test)]
    calls: std::cell::Cell<usize>,
}

#[cfg(test)]
mod tests {
    use super::*;
    const OPEN: char = '{';
    #[test]
    fn t() {
        let s = r"\"; assert_eq!(s.len(), 1);
        let x = "}}}";
    }
    #[test]
    #[ignore]
    fn u() { /* } */ }
}

fn after() {}

#[cfg(test)]
mod more;

fn gated_stmt(a: bool) {
    #[cfg(test)]
    if a {
        x();
    } else {
        y();
    }
    z();
}

mod inl {
    #[cfg(test)]
    mod inner_tests;
}
'''

_SELFTEST_TEST_LINES = (  # 1-based line numbers in _SELFTEST_RUST
    list(range(25, 29))    # doc comment + all(test, ..) const fn (attribute run of two)
    + [30, 31]             # cfg(test) use ... ;
    + [35, 36]             # cfg(test) struct field, ends at its comma
    + list(range(39, 52))  # cfg(test) mod tests { ... } with braces in chars/strings/comments
    + [55, 56]             # cfg(test) mod more;  (file module)
    + list(range(59, 65))  # cfg(test) if/else statement, through its else branch
    + [69, 70]             # cfg(test) mod inner_tests; inside inline mod inl { }
)


def selftest():
    kinds, mask, test_attrs, mods = analyse_rust(_SELFTEST_RUST)
    got = [i + 1 for i in range(len(kinds)) if mask[i]]
    assert got == _SELFTEST_TEST_LINES, f"test lines {got}"
    assert [k for k in kinds[:6]] == ["c", "x", "b", "c", "c", "x"], kinds[:6]
    assert len(test_attrs) == 2, test_attrs
    assert [(m, p) for m, _, p in mods] == [("more", ()), ("inner_tests", ("inl",))], mods
    st = analyse(_SELFTEST_RUST.encode(), "Rust")
    assert st.gated_mods == [("more", ()), ("inner_tests", ("inl",))], st.gated_mods
    assert st.tests_test == 2 and st.tests_rest == 0
    # inner attribute
    _, mask2, _, _ = analyse_rust("#![cfg(test)]\nfn a() {}\nfn b() {}\n")
    assert all(mask2[:3]), mask2
    # module resolution: inline module path, crate roots (auto and Cargo path =), no sibling fallback
    cargo = (b'[package]\nname = "c"\n[[example]]\nname = "x"\npath = "examples/perf/x.rs"\n'
             b'[dependencies.foo]\npath = "../foo"\n')
    files = ["c/src/lib.rs", "c/src/inl/inner_tests.rs", "c/src/a.rs", "c/src/a/b.rs", "c/src/b.rs",
             "c/tests/t.rs", "c/tests/common.rs", "c/examples/perf/x.rs", "c/examples/perf/bench.rs"]
    entries = [("c/Cargo.toml", "m", 0)] + [(f, "-", 0) for f in files]

    class _Blobs:
        def read(self, sha):
            return cargo

    roots = _target_roots(entries, _Blobs())
    assert roots == {"c/src/lib.rs", "c/tests/t.rs", "c/tests/common.rs", "c/examples/perf/x.rs"}, roots
    present = set(files)
    assert _resolve_mod("c/src/lib.rs", "inner_tests", ("inl",), present, roots) == "c/src/inl/inner_tests.rs"
    assert _resolve_mod("c/src/a.rs", "b", (), present, roots) == "c/src/a/b.rs"
    assert _resolve_mod("c/src/b.rs", "a", (), present, roots) is None
    assert _resolve_mod("c/examples/perf/x.rs", "bench", (), present, roots) == "c/examples/perf/bench.rs"
    assert base_role("crate/docs/a.aurora", "binary", "kernel") == "fixture"
    # TypeScript: strings, template literals with substitutions, regex literals
    ts = (
        "const a = 'x // y'; // c\n"
        "/* block\n   more */\n"
        "const t = `line ${ `in ${b}` } // not comment\n"
        "// still template`;\n"
        "const r = /\\/\\/'\"/g; // c\n"
        "// pure comment\n"
        "const d = 6 / 2 / 1; // c\n"
    )
    code, comment = bytearray(9), bytearray(9)
    _clike(ts, 0, len(ts), 0, code, comment, "js")
    k = _line_kinds(ts, code, comment)
    assert k == ["x", "c", "c", "x", "x", "x", "c", "x"], k
    ts = "let y = i++ / 2; /* starts a\nblock comment\n*/\n"  # / after ++ divides
    code, comment = bytearray(4), bytearray(4)
    _clike(ts, 0, len(ts), 0, code, comment, "js")
    assert _line_kinds(ts, code, comment) == ["x", "c", "c"]
    sv = '<script lang="ts">\n// c\nlet x = 1;\n</script>\n<!-- m\n-->\n<div>{x}</div>\n<style>\n/* s */\np { color: red; }\n</style>\n'
    code, comment = bytearray(13), bytearray(13)
    _markup(sv, code, comment, svelte=True)
    k = _line_kinds(sv, code, comment)
    assert k == ["x", "c", "x", "x", "c", "c", "x", "x", "c", "x", "x"], k
    # Svelte markup expressions and block tags are lexed as JS; plain HTML text is not
    sv = ('<script>\nlet a = 1;\n</script>\n<div class={cn(\n  "x",\n  // a comment in an expression\n'
          '  /* block\n     comment */\n  "y"\n)} title="it\'s {a > 1 ? \'}\' : \'b\'}">\n{#if a}\n'
          '  <!-- c -->\n  {@html a}\n{:else}\n  text // not a comment\n{/if}\n{/* expr comment */}\n</div>\n')
    code, comment = bytearray(20), bytearray(20)
    _markup(sv, code, comment, svelte=True)
    k = _line_kinds(sv, code, comment)
    assert k == list("xxxxxcccxxxcxxxxxx"), k
    html = "<p>{\n// text, not a comment\n}</p>\n"
    code, comment = bytearray(4), bytearray(4)
    _markup(html, code, comment, svelte=False)
    assert _line_kinds(html, code, comment) == ["x", "x", "x"]
    sh = "#!/bin/sh\n# c\n\necho '# no' # trailing\n  # indented\n"
    st = analyse(sh.encode(), "Shell")
    assert st.rest == [5, 1, 3, 1], st.rest
    md = "# Title\n\ntext\n"
    st = analyse(md.encode(), "Markdown")
    assert st.rest == [3, 1, 0, 2], st.rest
    st = analyse(b"no newline", "Text")
    assert st.rest[0] == 1 and st.newlines == 0
    print("selftest: ok")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _sum(rows, pred, field="lines"):
    return sum(r[field] for r in rows if pred(r))


def verify_against(rows, newlines, directory):
    """Compare our `lines` per path with wc -l on a checked-out copy of the same rev."""
    per_path = collections.Counter()
    for r in rows:
        per_path[r["path"]] += r["lines"]
    ours = wc = 0
    unterminated = binary = mismatch = 0
    for path, n in sorted(per_path.items()):
        f = pathlib.Path(directory) / path
        data = f.read_bytes()
        w = data.count(b"\n")
        if w != newlines[path]:
            mismatch += 1
            print(f"  blob/working-copy differ: {path} git={newlines[path]} dir={w}")
        ours += n
        wc += w
        if n == w + 1:
            unterminated += 1
        elif n == 0 and w > 0:
            binary += 1
        elif n != w:
            print(f"  unexplained: {path} ours={n} wc={w}")
    print(f"verify: {len(per_path)} files; sum(lines)={ours:,} sum(wc -l)={wc:,}; "
          f"+{unterminated} unterminated last lines, -{wc - (ours - unterminated)} newline "
          f"bytes in {binary} binary files; content mismatches: {mismatch}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--repo", default="code/northern-lights")
    ap.add_argument("--rev", default=STUDY_END, help="commit to census (default: end of the study window)")
    ap.add_argument("--out", default="analysis/recount")
    ap.add_argument("--verify-against", metavar="DIR",
                    help="a checked-out copy of --rev; compare per-file lines with wc -l")
    ap.add_argument("--selftest", action="store_true", help="run the lexer/scanner checks and exit")
    args = ap.parse_args()

    if args.selftest:
        selftest()
        return
    repo, out = pathlib.Path(args.repo), pathlib.Path(args.out)
    if not (repo / ".git").exists():
        sys.exit(f"{repo} is not checked out -- run: git submodule update --init")
    selftest()
    rev = git(repo, "rev-parse", "--verify", args.rev + "^{commit}").strip()
    when = git(repo, "show", "-s", "--format=%cI", rev).strip()

    has_draft = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "--quiet", "--verify", DRAFT_REV + "^{commit}"],
        capture_output=True, text=True).returncode == 0
    draft = git(repo, "rev-parse", "--verify", DRAFT_REV + "^{commit}").strip() if has_draft else ""
    draft_when = git(repo, "show", "-s", "--format=%cI", draft).strip() if has_draft else ""
    if not has_draft:
        print(f"note: {DRAFT_REV} is not in {repo}; the draft-* headline rows are skipped", file=sys.stderr)

    extra = {}
    cache = {}
    with BlobReader(repo) as reader:
        rows = census(repo, rev, reader, cache, extra=extra)
        draft_rows = census(repo, draft, reader, cache) if has_draft else None
    write_tsv(out / "loc-by-file.tsv", rows, FIELDS)
    roll = rollup(rows)
    write_tsv(out / "loc-by-component.tsv", roll,
              ["component", "role", "language", "files", "lines", "blank", "comment", "code", "rust_tests"])
    heads = headlines(rows, rev, when, draft_rows, draft, draft_when)
    write_tsv(out / "loc-headlines.tsv", heads, HEADLINE_FIELDS)

    print(f"census of {rev[:8]} (committed {when}): {len({r['path'] for r in rows}):,} files, "
          f"{sum(r['lines'] for r in rows):,} lines")
    for path, why in extra["test_modules"]:
        print(f"  whole-file test module: {path}  ({why})")
    paths = {r["path"] for r in rows}
    manifest = git(repo, "show", f"{rev}:Cargo.toml") if "Cargo.toml" in paths else ""
    members = re.search(r"^members\s*=\s*\[([^\]]*)\]", manifest, re.M)
    if members:
        names = re.findall(r'"([^"]+)"', members.group(1))
        print(f"  Cargo workspace members ({len(names)}): {', '.join(names)}")
    else:
        crates = sorted(p.rsplit("/", 1)[0] for p in paths if p.endswith("/Cargo.toml"))
        print(f"  no root [workspace]; crate manifests: {', '.join(crates) or 'none'}")

    def g(c, r, lang):
        for x in roll:
            if (x["component"], x["role"], x["language"]) == (c, r, lang):
                return x
        return dict(files=0, lines=0, blank=0, comment=0, code=0, rust_tests=0)

    print("\nRust, all crates (lines / code / comment / blank / files / #[test]):")
    for role in ROLES + ["ALL"]:
        x = g("ALL", role, "Rust")
        if x["lines"]:
            print(f"  {role:14s} {x['lines']:8,} {x['code']:8,} {x['comment']:7,} {x['blank']:7,}"
                  f" {x['files']:5} {x['rust_tests']:6,}")
    print("\nBy component, all languages (lines / code):")
    for comp in COMPONENTS + ["ALL"]:
        x = g(comp, "ALL", "ALL")
        if x["files"]:
            print(f"  {comp:20s} {x['lines']:9,} {x['code']:9,}  files {x['files']:5}")

    print("\nProgramming-language files, all components and roles (lines / code / files):")
    tot = [0, 0, 0]
    for lang in PROGRAMMING_LANGS:
        x = g("ALL", "ALL", lang)
        if x["files"]:
            print(f"  {lang:12s} {x['lines']:9,} {x['code']:9,} {x['files']:5}")
            tot = [tot[0] + x["lines"], tot[1] + x["code"], tot[2] + x["files"]]
    print(f"  {'total':12s} {tot[0]:9,} {tot[1]:9,} {tot[2]:5}")
    ui = [r for r in rows if r["path"].startswith("src/lib/components/ui/")]
    print(f"  of which shadcn-svelte generated UI primitives (src/lib/components/ui/): "
          f"{sum(r['lines'] for r in ui):,} lines, {len(ui)} files")

    # The second count's figures: len(text.split("\n")) per file, i.e. wc -l + 1 per newline-terminated file.
    nl = extra["newlines"]
    paths = sorted(nl)

    def split_len(pred):
        sel = [p for p in paths if pred(p)]
        return sum(nl[p] + 1 for p in sel), sum(nl[p] for p in sel), len(sel)

    print("\nSecond method reproduced (per file: newline count + 1, i.e. len(text.split('\\n'))):")
    for label, pred in [
        ("crate/**/*.rs", lambda p: p.startswith("crate/") and p.endswith(".rs")),
        ("crate-wasm/**/*.rs", lambda p: p.startswith("crate-wasm/") and p.endswith(".rs")),
        ("crate-service/**/*.rs", lambda p: p.startswith("crate-service/") and p.endswith(".rs")),
        ("src/**/*.{ts,svelte,css}", lambda p: p.startswith("src/") and p.endswith((".ts", ".svelte", ".css"))),
        ("scripts/*.sh", lambda p: p.startswith("scripts/") and p.endswith(".sh")),
        ("scripts/task.sh", lambda p: p == "scripts/task.sh"),
    ]:
        s, w, n = split_len(pred)
        print(f"  {label:26s} split-len {s:8,}  wc -l {w:8,}  files {n}")
    nb = _sum(rows, lambda r: r["path"].startswith("crate/") and r["language"] == "Rust",
              "lines") - _sum(rows, lambda r: r["path"].startswith("crate/") and r["language"] == "Rust", "blank")
    print(f"  crate/**/*.rs non-blank lines: {nb:,}")

    # #[test] attributes per cargo test target, for comparison with a cargo test summary
    per_target = collections.Counter()
    for r in rows:
        if r["language"] != "Rust" or not r["rust_tests"]:
            continue
        parts = r["path"].split("/")
        if parts[1] == "src":
            tgt = f"{parts[0]} unit (src/{'bin/' + parts[3] if parts[2] == 'bin' else ''})"
        elif parts[1] == "tests":
            tgt = f"{parts[0]} tests/{parts[2]}"
        else:
            tgt = f"{parts[0]} {parts[1]}/{'/'.join(parts[2:])}"
        per_target[tgt] += r["rust_tests"]
    print(f"\n#[test] attributes (lexer, outside comments/strings): {sum(per_target.values()):,}")
    for tgt in sorted(per_target):
        print(f"  {tgt:50s} {per_target[tgt]:5,}")

    print("\nCandidate headline totals (loc-headlines.tsv; each row's rule is in the table):")
    for h in heads:
        print(f"  {h['id']:40s} {h['rev']} {h['measure']:8s} {h['value']:9,} files {h['files']:5}")
    day_end = last_commit_before(repo, STUDY_END, DRAFT_DAY_END)
    if day_end == draft:
        print(f"  draft-* rows: {draft[:8]} is the last mainline commit before {DRAFT_DAY_END} "
              f"(end of 18 Aug, Stockholm)")
    else:
        print(f"  NOTE: the last mainline commit before {DRAFT_DAY_END} is "
              f"{day_end[:8] if day_end else 'none'}, not {draft[:8]}")

    if args.verify_against:
        verify_against(rows, nl, args.verify_against)
    print(f"\nwrote {out / 'loc-by-file.tsv'}, {out / 'loc-by-component.tsv'} and {out / 'loc-headlines.tsv'}")


if __name__ == "__main__":
    main()
