#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
# usage: prune_analysis.py SCRATCH_RATTLE_DIR NAME [--plan [--every [--scope REGEX]] [--widen PLAN LATER_TREE]]
# Lists, for every `mod _ ... (x86 : NAME ...) ... where` block of the patched upstream tree,
# the declarations in it and whether each needs `x86`: one that writes the token `x86`, or
# names another declaration of the same block that needs it (to a fixed point). This is the
# reading part of the pruning pass of thread_executes.py; it changes nothing. With --plan it
# prints the plan that thread_executes.py --plan takes.
import os, re, sys

MODS = r'(?:(?:pub|abbrev|unfoldable|opaque|instance|private)\s+)*'
HEAD = re.compile(r'^(\s*)' + MODS + r'(?:(?:record|data)\s+)?([^\s:(){}=.,]+)')

def files(root):
    for top in ("bootstrap/proof/src", "compiler/backend/runtime/theory",
                "compiler/backend/x86/assembler"):
        for d, _, names in os.walk(os.path.join(root, top)):
            if "/build" in d: continue
            for n in names:
                if n.endswith(".antt"): yield os.path.join(d, n)

def blocks(lines, name):
    """(header_start, body_start, end, indent) of each block whose header has the parameter."""
    out, i = [], 0
    while i < len(lines):
        m = re.match(r'^(\s*)mod _\b', lines[i])
        if not m: i += 1; continue
        ind = len(m.group(1)); j = i
        while not lines[j].rstrip().endswith("where"): j += 1
        head = " ".join(lines[i:j + 1]); k = j + 1
        while k < len(lines) and (not lines[k].strip() or len(lines[k]) - len(lines[k].lstrip()) > ind):
            k += 1
        while k > j + 1 and not lines[k - 1].strip(): k -= 1
        if re.search(r'\(x86 : (\w+\.)?' + name + r'\b', head): out.append((i, j + 1, k, ind))
        i = j + 1
    return out

def groups(lines, a, b, ind):
    """declarations of a block body: (name, start, end) by line; comments go with what follows."""
    out, cur, pend = [], None, None
    for n in range(a, b):
        line = lines[n]
        if not line.strip():
            continue
        this = len(line) - len(line.lstrip())
        if this != ind + 2: continue
        s = line.strip()
        if s.startswith("--"):
            if pend is None: pend = n
            continue
        if s.startswith("unfolding") or s.startswith("where"):
            pend = None; continue
        m = HEAD.match(line); nm = m.group(2) if m else None
        if nm == "mod":                           # a block inside the block: named by what it declares first
            inner = [re.match(r"^\s{%d}" % (ind + 4) + MODS + r"(?:(?:record|data)\s+)?([^\s:(){}=.,]+)", l)
                     for l in lines[n + 1:b]]
            inner = [x.group(1) for x in inner if x and x.group(1) not in ("unfolding", "where", "--")]
            nm = "mod:" + (inner[0] if inner else str(n))
        if nm is None: pend = None; continue      # a closing bracket: still the same declaration
        if cur and nm == cur[0]:
            pend = None; continue
        if cur: out.append((cur[0], cur[1], (pend if pend is not None else n)))
        cur = (nm, pend if pend is not None else n); pend = None
    if cur: out.append((cur[0], cur[1], b))
    return out

def provides(lines, g):
    """the names a declaration brings: its own, and for a `mutual` block those inside it"""
    out = {g[0]}
    if g[0] == "mutual" or g[0].startswith("mod:"):
        deep = len(lines[g[1]]) - len(lines[g[1]].lstrip()) + 2
        for n in range(g[1], g[2]):
            m = re.match(r"^\s{%d}" % deep + MODS + r"(?:(?:record|data)\s+)?([^\s:(){}=.,]+)[^=]* :", lines[n])
            if m and m.group(1) not in ("unfolding", "where", "--", "mod"): out.add(m.group(1))
    return out

def implicits(header):
    """the names of a header's implicit parameters"""
    out = set()
    for grp in re.findall(r"\{([^{}:]+) : ", header):
        out |= set(grp.split())
    return out

def hides(lines, g, names):
    """does this declaration use one of these names (implicit parameters of its block) without
    its own type naming it? Outside the block, nothing would say which one is meant."""
    if not names or g[0].startswith("mod:") or g[0] == "mutual":
        return False
    sig, rest, body = [], [], False
    for n in range(g[1], g[2]):
        l = lines[n]
        if l.strip().startswith("--") or l.strip().startswith("unfolding"):
            continue
        if not body and sig and re.match(r"^\s*" + re.escape(g[0]) + r"(?![\w'-])[^:]*=", l):
            body = True
        (rest if body else sig).append(l)
    if re.search(r"\b(record|data)\b", sig[0] if sig else ""):
        return False
    in_sig = set(re.findall(TOK, "\n".join(sig))); in_rest = set(re.findall(TOK, "\n".join(rest)))
    return bool((in_rest & names) - in_sig)

def needing(lines, gs, also=()):
    text = {g: "\n".join(lines[g[1]:g[2]]) for g in gs}
    need = {g for g in gs if re.search(r'(?<![\w.])x86(?![\w])', text[g])} | set(also)
    changed = True
    while changed:
        changed = False
        names = set().union(*[provides(lines, g) for g in need]) if need else set()
        for g in gs:
            if g in need: continue
            toks = set(re.findall(r'[^\s(){}\[\],.;:λ]+', text[g]))
            if toks & names: need.add(g); changed = True
    return need

TOK = r"(?<![\w.])[^\s(){}\[\],.;:λ]+"

def is_pub(lines, g, ind):
    return any(re.match(r"^\s*((abbrev|unfoldable|opaque) )*pub ", lines[n]) for n in range(g[1], g[2])
               if re.match(r"^\s{%d}\S" % (ind + 2), lines[n]) and not lines[n].strip().startswith("--"))

EVERY = "--every" in sys.argv     # the private ones too, not only the public ones and what they rest on
# --scope REGEX: with --every, the private ones only in the files whose path matches
SCOPE = sys.argv[sys.argv.index("--scope") + 1] if "--scope" in sys.argv else ""

def plan(root, name):
    """{file: {ordinal of the block among the file's `mod _` at the margin: names}}: in each
    block, the public declarations that do not need x86 and the ones of the block they name"""
    out = {}
    for f in sorted(files(root)):
        if "/bootstrap/proof/src/" not in f: continue
        lines = open(f).read().split("\n")
        every = EVERY and bool(re.search(SCOPE, os.path.relpath(f, root)))
        for (h, a, b, ind) in blocks(lines, name):
            if ind: continue
            gs = groups(lines, a, b, ind)
            outer_implicit = implicits(" ".join(lines[h:a])) if every else set()
            # with --every: a private declaration that would leave nothing to say which implicit
            # parameter of its block it means stays where it is
            need = needing(lines, gs, [g for g in gs if every and not is_pub(lines, g, ind)
                                       and hides(lines, g, outer_implicit)])
            free = [g for g in gs if g not in need]
            # The blocks inside it, whether they need x86 or not: a declaration of such a block
            # can leave if it neither needs x86 nor names one that does. (The word `mod` of a
            # block's header is not a name: `provides` leaves it out.)
            outer = set().union(*[provides(lines, x) for x in need]) if need else set()
            cands = []                             # the declarations of inner blocks that could leave
            inside = []
            for g in gs:
                if not g[0].startswith("mod:"): continue
                j = g[1]
                while not lines[j].rstrip().endswith("where"): j += 1
                igs = groups(lines, j + 1, g[2], ind + 2)
                inner_implicit = outer_implicit | implicits(" ".join(lines[g[1]:j + 1])) if every else set()
                ineed = needing(lines, igs, [x for x in igs if every and not is_pub(lines, x, ind + 2)
                                             and hides(lines, x, inner_implicit)])
                rest = outer - provides(lines, g)
                bad = set(ineed)
                changed = True
                while changed:                     # also what names a needing one outside this block
                    changed = False
                    names = set().union(*[provides(lines, x) for x in bad]) if bad else set()
                    for x in igs:
                        if x in bad: continue
                        toks = set(re.findall(TOK, "\n".join(lines[x[1]:x[2]])))
                        if toks & (rest | names): bad.add(x); changed = True
                good = [x for x in igs if x not in bad and not x[0].startswith("mod:")]
                cands += good
                inside += good if every else [x for x in good if is_pub(lines, x, ind + 2)]
            free = [g for g in free if not g[0].startswith("mod:")]
            keep = set(free) if every else {g for g in free if is_pub(lines, g, ind)}
            changed = True
            while changed:                         # and what those rest on, in the block or inside it
                changed = False
                for g in list(keep) + list(inside):
                    toks = set(re.findall(TOK, "\n".join(lines[g[1]:g[2]])))
                    for d in free:
                        if d not in keep and provides(lines, d) & toks: keep.add(d); changed = True
                    for d in cands:
                        if d not in inside and provides(lines, d) & toks: inside.append(d); changed = True
            inside = [x[0] for x in inside]
            if keep or inside:
                ordinal = sum(1 for l in lines[:h] if l.startswith("mod _"))
                out.setdefault(os.path.relpath(f, root), {})[str(ordinal)] = sorted([g[0] for g in keep] + inside)
    return out

def widen(first, root, later, name):
    """the plan `first` (made on `root`), with what a tree made by that plan shows besides: a
    declaration may stop needing x86 once one that it names, in another file, is kept"""
    more = plan(later, name)
    added = 0
    for rel, by_block in more.items():
        lines = open(os.path.join(root, rel)).read().split("\n")
        homes = {}                                 # a name -> the ordinal of its block in `root`
        for (h, a, b, ind) in blocks(lines, name):
            if ind: continue
            ordinal = str(sum(1 for l in lines[:h] if l.startswith("mod _")))
            for g in groups(lines, a, b, ind):
                for n in provides(lines, g): homes[n] = ordinal
        for names in by_block.values():
            for n in names:
                if n in homes:
                    have = first.setdefault(rel, {}).setdefault(homes[n], [])
                    if n not in have: have.append(n); have.sort(); added += 1
    return first, added

if __name__ == "__main__":
    if "--plan" in sys.argv:
        import json
        made = plan(sys.argv[1], sys.argv[2])
        if "--widen" in sys.argv:                  # --widen PLAN LATER_TREE: PLAN and what LATER_TREE adds
            at = sys.argv.index("--widen")
            made, added = widen(json.load(open(sys.argv[at + 1])), sys.argv[1], sys.argv[at + 2], sys.argv[2])
            sys.stderr.write("added to the plan: %d\n" % added)
        json.dump(made, sys.stdout, indent=1, ensure_ascii=False); print()
        sys.exit(0)

    root, name = sys.argv[1], sys.argv[2]
    total = free = 0
    for f in sorted(files(root)):
        lines = open(f).read().split("\n")
        for (h, a, b, ind) in blocks(lines, name):
            gs = groups(lines, a, b, ind); need = needing(lines, gs)
            loose = [g for g in gs if g not in need]
            total += len(gs); free += len(loose)
            uses = [g[0] for g in gs if g[0] in ("use", "from")]
            if loose:
                print(f"{os.path.relpath(f, root)}:{h + 1}: {len(gs)} declarations, {len(loose)} without x86"
                      + (f" [has {len(uses)} use lines]" if uses else ""))
                print("    " + " ".join(str(g[0]) + "@" + str(g[1] + 1) for g in loose))
    print(f"total: {total} declarations in such blocks, {free} do not need x86")
