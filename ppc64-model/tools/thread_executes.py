#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""usage: thread_executes.py SCRATCH_RATTLE_DIR ANTT [--hand-only] [--rounds N] [--log FILE]
                                [--name NAME] [--plan FILE]

For a scratch copy of upstream (never the checkout or the unmodified copy) to which the A64
sibling's patches/neutral-follows.patch has been applied. That patch moves `executes` out of
upstream's record `Follows` into a record `Executes`, and makes the x86 run lemmas of
assembler/specs/Lemmas/Running.antt take an `Executes runner.chip`. This script gives that
evidence to everything that used it, so that all of upstream's bootstrap proof checks again.
It never touches a file outside SCRATCH_RATTLE_DIR.

Two kinds of edit, in phases ("pre", then "post1", "post2", … as the table names them):

1. The table in executes_hand.py (beside this script): replacements of one exact string that
   occurs once, as in the sibling's tools/neutral_patch.py. They cover the assembler theory
   and the runtime theory, where the evidence is made and carried in records, and the places
   in the bootstrap proof that the second kind cannot do.

2. After each phase of the table, rounds driven by the checker's own messages. Each round
   runs `antt check` on bootstrap/proof and looks at the type errors in the bootstrap proof's
   own files:
   - where a message says the evidence is expected at file:line:column and something else
     stands there (the shapes are listed at `MSGS`), it writes `x86 ` there;
   - where a message says a use of the moved field, it writes `x86.executes`;
   - for any other type error, it looks on that line, at or before the column, for the last
     name that some `mod _ … (x86 : …) … where` block of the scratch copy declares and that
     does not have `x86` yet, and writes `x86` after it (after as many arguments as the
     block's header has explicit parameters before `x86`).
   In each case it makes sure that the `mod _ … where` block around the line has the parameter
   `(x86 : Executes ….chip)`, placed after the block's `this`, `host` or `runner`; for a
   declaration outside any block, that its own signature has it and each of its clauses has
   `x86`. What gets the parameter changes type, so the next round reports its callers. Rounds
   repeat until one makes no edit.

The checker decides whether an edit was right: a wrong one leaves an error. Every edit is
appended to the log, one JSON object a line.

--name NAME: the record is called NAME in the scratch copy, not `Executes` (the driver renames
it in the two files of the sibling's patch first).

--plan FILE (made by prune_analysis.py --plan from the tree a run without a plan left): for
the blocks it lists, the public declarations that do not use the evidence, and what they rest
on, are not to take it. When such a block first needs the parameter it is cut into blocks in
the order of the text: those declarations under the header as it was, the others under the
header with the parameter; and where one of the others names one of those declarations, the
header's explicit parameters are written after the name (they are no longer the same block's).
"""
import importlib.util, json, os, re, subprocess, sys

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.abspath(sys.argv[1]); antt = sys.argv[2]
rounds = int(sys.argv[sys.argv.index("--rounds") + 1]) if "--rounds" in sys.argv else 80
logf = sys.argv[sys.argv.index("--log") + 1] if "--log" in sys.argv else None
NAME = sys.argv[sys.argv.index("--name") + 1] if "--name" in sys.argv else "Executes"
PLAN = json.load(open(sys.argv[sys.argv.index("--plan") + 1])) if "--plan" in sys.argv else {}
proj = os.path.join(root, "bootstrap/proof")
own = os.path.join(proj, "src") + os.sep
E = r"`(?:Rattle\.assembler\.specs\.Follows\.)?" + NAME + " "
HEAD = r"^(\./\S+?):(\d+):(\d+): (?:TypeMismatch|ConstructorOfWrongType|TacticRefused): "
IN = r"(?:in `[^`]*`: )?"
MSGS = [("at", re.compile(HEAD + IN + "expected type " + E)),
        ("at", re.compile(HEAD + IN + ".* is checked against " + E)),
        ("at", re.compile(HEAD + IN + r"as printed, the two types first differ where one has `" + NAME + r"` \(expected\)")),
        ("field", re.compile(HEAD + IN + "record `[^`]*Follows` has no field `executes`")),
        ("name", re.compile(HEAD)),
        # after a block was cut in parts: a name of an earlier part, whose implicit parameter
        # was the block's own and is no longer found
        ("implicit", re.compile(r"^(\./\S+?):(\d+):(\d+): unsolved \?\d+ in `[^`]*`: (?:the `[^`]*` component of )*"
                                r"the implicit argument \{([\w'-]+)\} of `([\w'-]+)` was not determined")),
        ("implicits", re.compile(r"^(\./\S+?):\d+:\d+: RewriteUndetermined: in `[^`]*`: write the implicit argument "
                                 r"\{[\w'-]+\} of `([\w'-]+)` at (\d+):(\d+)"))]
BINDERS = [(re.compile(r"[({]this : Activation linked[)}]"), "this.host.chip"),
           (re.compile(r"[({]host : Host linked[)}]"), "host.chip"),
           (re.compile(r"[({]runner : Runner linked[)}]"), "runner.chip")]
IMPORT = "from Rattle.assembler.specs.Follows use "
DECL = re.compile(r"^ +(?:pub )?(?:abbrev |unfoldable |opaque )*(?:pub )?(?:record |data )?([A-Za-z_][\w'-]*)(?: :| .*\bwhere$)")
TOP = re.compile(r"^(?:pub )?(?:abbrev |unfoldable |opaque )*(?:pub )?([A-Za-z_][\w'-]*) :")
WORD = re.compile(r"[A-Za-z_][\w'-]*")


def log(entry):
    if logf:
        open(logf, "a").write(json.dumps(entry, ensure_ascii=False) + "\n")


def table():
    spec = importlib.util.spec_from_file_location("executes_hand", os.path.join(here, "executes_hand.py"))
    t = importlib.util.module_from_spec(spec); spec.loader.exec_module(t)
    return t.edits(NAME)


def hand(phase):
    bad = 0
    for (when, rel, old, new) in table():
        every = when.endswith("*")              # "pre*": every occurrence, not just one
        if when.rstrip("*") != phase:
            continue
        path = os.path.join(root, rel)
        assert os.path.realpath(path).startswith(root) and not os.path.islink(path), path
        text = open(path).read()
        if new in text:
            pass                                  # already there
        elif text.count(old) == 1 or (every and text.count(old) > 1):
            open(path, "w").write(text.replace(old, new))
            log({"file": rel, "hand": phase, "old": old, "new": new})
        else:
            print("  HAND EDIT DOES NOT APPLY (%d places): %s: %r" % (text.count(old), rel, old[:70]), flush=True)
            bad += 1
    return bad


def explicit_before(header):
    """how many explicit parameters a header (or signature) has before `(x86 : `"""
    n = 0
    for group in re.findall(r"\(([^():]*) : ", header[:header.index("(x86 : ")]):
        n += len(group.split())
    return n


def taking_names():
    """name -> how many explicit arguments come before the evidence, over the scratch copy's
    assembler specs and bootstrap proof"""
    names = {}
    dirs = [os.path.join(root, "compiler/backend/x86/assembler/specs"), os.path.join(proj, "src")]
    for d in dirs:
        for folder, _, files in os.walk(d):
            for f in files:
                if not f.endswith(".antt"):
                    continue
                lines = open(os.path.join(folder, f)).read().split("\n")
                k = None                          # inside a block with the parameter: its count
                i = 0
                while i < len(lines):
                    l = lines[i]
                    if l.startswith("mod _"):
                        j = i
                        while not lines[j].rstrip().endswith(" where"):
                            j += 1
                        head = " ".join(lines[i:j + 1])
                        k = explicit_before(head) if "(x86 : " in head else None
                        i = j
                    elif l[:1] not in (" ", "", "-"):
                        m = TOP.match(l)
                        if m:                     # a declaration at the margin: its own signature
                            j = i
                            while j + 1 < len(lines) and lines[j + 1].startswith("    "):
                                j += 1
                            sig = " ".join(lines[i:j + 1])
                            if "(x86 : " in sig:
                                names[m.group(1)] = explicit_before(sig)
                        k = None
                    elif k is not None and l.strip():
                        indent = len(l) - len(l.lstrip())
                        m = DECL.match(l)
                        if m and indent in (2, 4, 6) and m.group(1) not in ("mod", "this"):
                            # (`this` is declared in one such block, but nearly everywhere the
                            # word is a block's own parameter)
                            names.setdefault(m.group(1), k)
                        if l.strip() == "where" or re.search(r"\b(record|data) .* where$", l):
                            # what follows deeper is local to a declaration, or a record's fields
                            while i + 1 < len(lines) and (not lines[i + 1].strip() or
                                    len(lines[i + 1]) - len(lines[i + 1].lstrip()) > indent):
                                i += 1
                    i += 1
    return names


def header_of(lines, at):
    """the `mod _ … where` header at the left margin whose block holds line `at` (0-based),
    or that line `at` is part of"""
    i = at
    while i >= 0:
        if lines[i].startswith("mod _"):
            j = i
            while not lines[j].rstrip().endswith(" where"):
                j += 1
            return (i, j)
        if i < at and lines[i][:1] not in (" ", "", "-"):
            return None                           # a declaration at the margin: no block
        i -= 1
    return None


def put(line, pos):
    """the line with `x86` as an argument at `pos`"""
    if pos >= len(line):
        return line + " x86"
    if line[pos - 1] != " ":
        return line[:pos] + " x86" + line[pos:]
    return line[:pos] + "x86 " + line[pos:]


def ensure_own_param(rel, lines, at):
    """for a declaration at the left margin, outside any block: the parameter in its own
    signature, and `x86` in each of its clauses"""
    i = at
    while i >= 0 and lines[i][:1] in (" ", ""):
        i -= 1
    m = WORD.match(lines[i][4:] if lines[i].startswith("pub ") else lines[i]) if i >= 0 else None
    if not m:
        return "outside any block, and no declaration found"
    name = m.group(0)
    while i >= 0 and not (TOP.match(lines[i]) and TOP.match(lines[i]).group(1) == name):
        i -= 1
    if i < 0:
        return "outside any block, and no signature of `%s` found" % name
    j = i
    while j + 1 < len(lines) and lines[j + 1].startswith("    "):
        j += 1
    text = "\n".join(lines[i:j + 1])
    if "(x86 : " in text:
        return None
    for pattern, chip in BINDERS:
        b = pattern.search(text)
        if b:
            new = text[:b.end()] + " (x86 : %s %s)" % (NAME, chip) + text[b.end():]
            lines[i:j + 1] = new.split("\n")
            k = explicit_before(new)
            done = 0
            q = j + 1
            while q < len(lines) and (lines[q][:1] in (" ", "") or lines[q].startswith(name + " ")
                                      or lines[q].startswith("unfolding")):
                if lines[q].startswith(name + " "):
                    pos = skip_args(lines[q], len(name), k)
                    if pos is None:
                        return "a clause of `%s` at line %d is too short" % (name, q + 1)
                    lines[q] = put(lines[q], pos)
                    done += 1
                q += 1
            log({"file": rel, "signature_line": i + 1, "of": name,
                 "adds": "(x86 : %s %s)" % (NAME, chip), "clauses": done})
            return "added"
    return "the signature of `%s` has no activation, host or runner" % name


def analysis():
    spec = importlib.util.spec_from_file_location("prune_analysis", os.path.join(here, "prune_analysis.py"))
    t = importlib.util.module_from_spec(spec); spec.loader.exec_module(t)
    return t


ORDER = {}                                         # (file, name of a cut block) -> its header's parameters
SPLIT = {}                                         # (file, block as upstream numbered it) -> blocks now


WORDS = {"in", "then", "else", "where", "of", "with", "do", "use", "unfolding", "pub", "abbrev", "private",
         "opaque", "unfoldable", "instance", "record", "data", "mod", "from", "let", "only", "if", "at"}

def ends_in_term(s):
    """does this text end in a name, a number or a closing bracket, and not in a word of the language"""
    m = re.search(r"([\w'.]+|[)\]}])$", s.rstrip())
    return bool(m) and m.group(1) not in WORDS and not m.group(1).endswith(".")

def is_argument(body, q, col):
    """is the name at `col` of line `q` an argument of an application: a term stands before it
    on its line, or it begins a line that goes on, further in, from a line that ends in a term"""
    before = body[q][:col]
    if before.strip():
        return ends_in_term(before)
    k = q - 1
    while k >= 0 and body[k].strip().startswith("--"):
        k -= 1
    if k < 0 or not body[k].strip():
        return False
    return len(before) > len(body[k]) - len(body[k].lstrip()) and ends_in_term(body[k])

def split_block(rel, lines, h, keep, chip, binder_end, ordinal):
    """cuts the block under header `h` into blocks, in the order of the text: the declarations
    named in `keep` under the header as it is, the others under the header with the parameter"""
    pa = analysis()
    text = "\n".join(lines[h[0]:h[1] + 1])
    with_x86 = text[:binder_end] + " (x86 : %s %s)" % (NAME, chip) + text[binder_end:]

    def explicit_of(header):
        """the names of a header's explicit parameters, in order"""
        found, depth, start = [], 0, None
        for q, c in enumerate(header):
            if c in "({":
                if depth == 0:
                    start = q
                depth += 1
            elif c in ")}":
                depth -= 1
                if depth == 0 and header[start] == "(":
                    found += header[start + 1:q].split(" : ")[0].split()
        return found

    def params_of(header):
        """(is explicit, name) of each parameter of a header, in order"""
        found, depth, start = [], 0, None
        for q, c in enumerate(header):
            if c in "({":
                if depth == 0:
                    start = q
                depth += 1
            elif c in ")}":
                depth -= 1
                if depth == 0:
                    found += [(header[start] == "(", x) for x in header[start + 1:q].split(" : ")[0].split()]
        return found

    end = h[1] + 1
    while end < len(lines) and (not lines[end].strip() or lines[end][:1] == " "):
        end += 1
    while end > h[1] + 1 and not lines[end - 1].strip():
        end -= 1
    groups = pa.groups(lines, h[1] + 1, end, 0)
    if not groups:
        return None

    def merged(outer, inner):
        """the header of a block inside the block, as a block of its own"""
        inner = " ".join(x.strip() for x in inner)
        inner = re.sub(r"^mod _\s*", "", inner)
        inner = re.sub(r"\s*where$", "", inner)
        return re.sub(r"\s*where$", "", outer) + "\n    " + inner + " where"

    # pieces, in the order of the text: (is kept, lines, names, the inner header or None, which
    # inner block). A block inside the block that has declarations to keep is taken apart: each
    # run of its declarations becomes a block at the margin under both headers.
    pieces = []
    for gi, g in enumerate(groups):
        (name, a, b) = g
        a = a if gi else h[1] + 1
        inner_kept = []
        if name.startswith("mod:") and name not in keep:
            j = a
            while not lines[j].strip().startswith("mod _"):
                j += 1
            first = j
            while not lines[j].rstrip().endswith("where"):
                j += 1
            inner = pa.groups(lines, j + 1, b, 2)
            inner_kept = [x for x in inner if x[0] in keep]
        if inner_kept:
            if lines[a:first] and any(l.strip() for l in lines[a:first]):
                pieces.append((False, lines[a:first], [], None, None))     # comments before it
            head = lines[first:j + 1]
            for xi, x in enumerate(inner):
                body = [l[2:] if l.startswith("  ") else l for l in lines[(x[1] if xi else j + 1):x[2]]]
                brings = sorted(n for n in pa.provides(lines, x))
                pieces.append((x[0] in keep, body, brings, head, gi))
        else:
            pieces.append((name in keep, lines[a:b], sorted(pa.provides(lines, g)), None, None))
    segments = []
    for (kept, body, brings, head, nest) in pieces:
        if segments and segments[-1][0] == kept and segments[-1][4] == nest:
            segments[-1] = (kept, segments[-1][1] + body, segments[-1][2] + brings, head, nest)
        else:
            segments.append((kept, list(body), list(brings), head, nest))
    out = []
    added = 0
    earlier = {}                                   # a name of an earlier block -> (outer, inner arguments, nest)
    alone = set()                                  # those of them that take no argument of their own
    for n, (kept, body, declared, head, nest) in enumerate(segments):
        while body and not body[-1].strip():
            body.pop()
        outer = text if kept else with_x86
        header = merged(outer, head) if head else outer
        known = {}
        for k, (o, i, where) in earlier.items():
            if k in declared:
                continue
            gives = o + (i if where is not None and where == nest else [])
            if gives:
                known[k] = gives
        if known:
            names = re.compile(r"(?<![\w.'-])(" + "|".join(re.escape(k) for k in sorted(known, key=len, reverse=True))
                               + r")(?![\w'-])")
            bound, q0 = {}, 0                      # line -> the names that its declaration binds itself
            for q in range(len(body) + 1):
                if q == len(body) or not body[q].strip():
                    chunk = "\n".join(body[q0:q])
                    mine = set()
                    for grp in re.findall(r"[({]([\w' ]+) : ", chunk) + re.findall(r"λ\s*\(?([\w' ]+?)\s*[.:]", chunk):
                        mine |= set(grp.split())
                    for k in range(q0, q):
                        bound[k] = set(mine)
                    for k in range(q0, q):         # a `let` of that name hides it in the lines after it
                        for nm in re.findall(r"(?<![\w'])let ([\w']+) [:=]", body[k]):
                            for k2 in range(k + 1, q):
                                bound[k2].add(nm)
                    q0 = q + 1
            for q, l in enumerate(body):
                if l.strip().startswith("--"):
                    continue
                def more(m):
                    rest = l[m.end():].lstrip()
                    if rest[:1] in ("=", ":") and not rest.startswith("=="):
                        return m.group(0)          # a field or a binding of that name
                    if m.group(0) in bound.get(q, ()):
                        return m.group(0)          # a name of its own that hides the block's
                    applied = m.group(0) + " " + " ".join(known[m.group(0)])
                    k = m.group(0)
                    takes_more = k not in alone or (earlier[k][1] and not (earlier[k][2] == nest))
                    if not takes_more and not (l[:m.start()].strip() == "" or l[:m.start()].rstrip().endswith("(")
                                               and rest.startswith(")")):
                        return "(" + applied + ")"  # it takes nothing more: an argument of another
                    if takes_more and is_argument(body, q, m.start()):
                        return "(" + applied + ")"  # handed over as a value: what follows is not its own
                    return applied
                new = names.sub(more, l)
                added += new != l
                body[q] = new
        for name in declared:
            earlier[name] = (explicit_of(outer), explicit_of(merged("", head)) if head else [], nest)
            ORDER[(rel, name)] = params_of(header)
            sig, seen = [], False
            for l in body:                         # one whose own type has no arrow
                if l.strip().startswith("--") or l.strip().startswith("unfolding"):
                    continue
                starts = re.match(r"^  (?:(?:pub|abbrev|unfoldable|opaque|instance|private)\s+)*(?:(?:record|data)\s+)?"
                                  + re.escape(name) + r"(?![\w'-])", l)
                if starts and seen:
                    break
                if starts:
                    seen = True
                elif seen and re.match(r"^  \S", l):
                    break
                if seen:
                    sig.append(l)
            if sig and "→" not in " ".join(sig) and not re.search(r"\b(record|data)\b", sig[0]):
                alone.add(name)
        if n:
            out.append("")
        out += header.split("\n") + body
    explicit = explicit_of(text)
    lines[h[0]:end] = out
    SPLIT[(rel, ordinal)] = len(segments)
    log({"file": rel, "header_line": h[0] + 1, "split_into": len(segments), "without_x86": sorted(keep),
         "lines_given_arguments": added, "arguments": explicit})
    return "split"


def ensure_param(rel, lines, at):
    h = header_of(lines, at)
    if h is None:
        return ensure_own_param(rel, lines, at)
    text = "\n".join(lines[h[0]:h[1] + 1])
    if "(x86 : " in text:
        return None
    count = sum(1 for l in lines[:h[0]] if l.startswith("mod _"))
    ordinal, before = 0, 0                         # which block of the file as it was upstream
    while count >= before + SPLIT.get((rel, ordinal), 1):
        before += SPLIT.get((rel, ordinal), 1); ordinal += 1
    if (rel, ordinal) in SPLIT:
        return "line %d is in a part that the plan keeps without the evidence" % (at + 1)
    keep = PLAN.get(rel, {}).get(str(ordinal))
    if keep:
        for pattern, chip in BINDERS:
            m = pattern.search(text)
            if m:
                return split_block(rel, lines, h, set(keep), chip, m.end(), ordinal)
    for pattern, chip in BINDERS:
        m = pattern.search(text)
        if m:
            new = text[:m.end()] + " (x86 : %s %s)" % (NAME, chip) + text[m.end():]
            lines[h[0]:h[1] + 1] = new.split("\n")     # the same number of lines
            log({"file": rel, "header_line": h[0] + 1, "adds": "(x86 : %s %s)" % (NAME, chip)})
            return "added"
    return "the block at line %d has no activation, host or runner" % (h[0] + 1)


def ensure_import(rel, lines):
    """returns how many lines were added above the first declaration"""
    if any(l.startswith("use Rattle.assembler.specs.Follows as Chips") for l in lines):
        return 0
    for k, l in enumerate(lines):
        if l.startswith(IMPORT):
            j = k
            while lines[j].rstrip().endswith(",") or lines[j].rstrip().endswith(" use"):
                j += 1
            if re.search(r"\b" + NAME + r"\b", " ".join(lines[k:j + 1])):
                return 0
    for k, l in enumerate(lines):
        if l.startswith(IMPORT):
            if l.rstrip().endswith(" use"):
                lines[k + 1] = "    " + NAME + ", " + lines[k + 1].lstrip()
            else:
                lines[k] = IMPORT + NAME + ", " + l[len(IMPORT):]
            log({"file": rel, "import": NAME + " added to the list"})
            return 0
    for k, l in enumerate(lines):
        if l.startswith("from ") or l.startswith("use "):
            lines.insert(k, IMPORT + NAME)
            log({"file": rel, "import": "line added"})
            return 1
    raise SystemExit("no import in " + rel)


def skip_args(line, pos, k):
    """the position after `k` explicit arguments from `pos`, or None if the line ends first"""
    n = 0
    while True:
        while pos < len(line) and line[pos] == " ":
            pos += 1
        if n == k:
            return pos
        if pos >= len(line):
            return None
        if line[pos] in "({":
            depth = 0; q = pos
            while q < len(line):
                depth += line[q] in "({"; depth -= line[q] in ")}"
                q += 1
                if depth == 0:
                    break
            if depth:
                return None
            if line[pos] == "(":
                n += 1
            pos = q
        else:
            while pos < len(line) and line[pos] not in " )":
                pos += 1
            n += 1


def after_name(line, col, names):
    """where to write `x86 ` for the last taking name at or before column `col` that lacks it"""
    for m in reversed(list(WORD.finditer(line))):
        if m.start() > col or m.group(0) not in names:
            continue
        if m.start() > 0 and line[m.start() - 1] == ".":
            continue                              # a field
        pos = skip_args(line, m.end(), names[m.group(0)])
        if pos is None or re.match(r" ?x86\b", line[pos - 1:]):
            continue
        if line[m.end():].lstrip()[:1] in (":", "="):
            continue                              # the declaration itself
        return pos, m.group(0)
    return None


def check():
    p = subprocess.run([antt, "check", "-j", "4", "--process-memory", "12GiB", "."], cwd=proj,
                       capture_output=True, text=True)
    out = p.stdout + p.stderr
    total = [l for l in out.splitlines() if "module(s)" in l and "declaration(s)" in l]
    return p.returncode, out, (total[-1][total[-1].index("together:") + 10:][:140] if total else "?")


def one_round(n):
    status, out, total = check()
    open(os.path.join(os.path.dirname(logf) if logf else ".", "thread-round.out"), "w").write(out)
    found = {}
    for line in out.splitlines():
        for kind, pattern in MSGS:
            m = pattern.match(line)
            if m:
                path = os.path.realpath(os.path.join(proj, m.group(1)))
                if path.startswith(own):
                    at = (int(m.group(3)), int(m.group(4))) if kind == "implicits" \
                        else (int(m.group(2)), int(m.group(3)))
                    if kind == "implicits":       # all of that name's implicit arguments, there
                        found.setdefault(path, {})[at] = ("implicit", m.group(2), None)
                    elif kind == "implicit" and isinstance(found.setdefault(path, {}).get(at), tuple) \
                            and found[path][at][2] is None:
                        pass
                    elif kind == "implicit":
                        was = found.setdefault(path, {}).get(at)
                        found[path][at] = (was if isinstance(was, tuple) else ("implicit", m.group(5), [])
                                           )[:2] + ((was[2] if isinstance(was, tuple) else []) + [m.group(4)],)
                    elif not isinstance(found.setdefault(path, {}).get(at), tuple):
                        found[path][at] = kind
                break
    names = taking_names()
    edits = 0
    left = []
    for path, places in sorted(found.items()):
        rel = os.path.relpath(path, root)
        lines = open(path).read().split("\n")
        before = list(lines)
        kept_here = {k for ks in PLAN.get(rel, {}).values() for k in ks}
        names_here = {k: v for k, v in names.items() if k not in kept_here}
        todo = []
        for (ln, col), kind in sorted(places.items(), reverse=True):
            i = ln - 1
            c = col - 1
            if isinstance(kind, tuple):
                _, name, implicits = kind
                m = re.compile(r"(?<![\w.'-])" + re.escape(name) + r"(?![\w'-])").search(lines[i], max(0, c - 1))
                if not m:
                    left.append("%s:%d:%d: `%s` is not there" % (rel, ln, col, name))
                    continue
                order = ORDER.get((rel, name))     # the header's parameters, in order
                if not order:
                    left.append("%s:%d:%d: `%s` is not of a block that was cut" % (rel, ln, col, name))
                    continue
                plain = "".join(" " + x for (explicit, x) in order if explicit)
                if implicits is None:
                    implicits = [x for (explicit, x) in order if not explicit]
                stretch = re.match(r"(?: (?:[\w.']+|\{[^}]*\}))*", lines[i][m.end():]).group(0)
                if all("{%s = " % x in stretch for x in implicits):
                    left.append("%s:%d:%d: the implicit arguments of `%s` are there already" % (rel, ln, col, name))
                    continue
                if not lines[i][m.end():].startswith(plain):
                    left.append("%s:%d:%d: `%s` does not have its arguments as they were written" % (rel, ln, col, name))
                    continue
                gives = "".join((" %s" if explicit else " {%s = %s}" % (x, x)) % (() if not explicit else x)
                                if explicit or x in implicits else "" for (explicit, x) in order)
                lines[i] = lines[i][:m.end()] + gives + lines[i][m.end() + len(plain):]
                log({"file": rel, "line": ln, "after": name, "adds": " ".join("{%s}" % x for x in implicits)})
                continue
            if kind == "field":
                lines[i] = re.sub(r"[\w.]+\.follows\.executes\b", "x86.executes", lines[i])
                log({"file": rel, "line": ln, "field": "x86.executes"})
                todo.append(i)
                continue
            if kind == "at":
                if c > 0 and lines[i][c - 1] == "(":
                    c -= 1                        # the argument is the whole bracket
                if lines[i][:c].endswith("x86 ") or lines[i][c:c + 4] == "x86 ":
                    left.append("%s:%d:%d: `x86` is there already" % (rel, ln, col))
                    continue
                lines[i] = lines[i][:c] + "x86 " + lines[i][c:]
                log({"file": rel, "line": ln, "column": c + 1, "adds": "x86"})
                todo.append(i)
                continue
            where = after_name(lines[i], c, names_here)
            if where is None:
                left.append("%s:%d:%d: no name that takes the evidence" % (rel, ln, col))
                continue
            pos, name = where
            lines[i] = put(lines[i], pos)
            log({"file": rel, "line": ln, "after": name, "adds": "x86"})
            todo.append(i)
        for i in todo:
            why = ensure_param(rel, lines, i)
            if why == "split":
                break                             # line numbers moved: the rest next round
            if why not in (None, "added"):
                left.append("%s:%d: %s" % (rel, i + 1, why))
        if lines != before:
            shift = ensure_import(rel, lines)
            open(path, "w").write("\n".join(lines))
            edits += 1
    print("round %d: exit %d; %s; files edited: %d; left: %d" % (n, status, total, edits, len(left)), flush=True)
    return status, edits, left


phases = ["pre"] + sorted({w.rstrip("*") for (w, _, _, _) in table()} - {"pre"}, key=lambda s: int(s[4:]))
n = 0
for phase in phases:
    bad = hand(phase)
    print("table phase %s: %d entries did not apply" % (phase, bad), flush=True)
    if "--hand-only" in sys.argv:
        break
    while n < rounds:
        status, edits, left = one_round(n)
        n += 1
        if not edits:
            for l in left:
                print("  LEFT: " + l, flush=True)
            break
