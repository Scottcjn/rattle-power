#!/usr/bin/env python3
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""Replay a trace corpus through the reference interpreter and report
every disagreement.

usage: check.py CORPUS [--max-show N] [--summary FILE] [--strict]
CORPUS may be plain JSON Lines, .gz or .zst (needs the zstd program).

The reference interpreter is chosen by the "arch" member of the header
record: ppc64le -> ppc64_ref.py, aarch64 -> aarch64_ref.py.

For every "test" record with outcome "ok":
  - decode and execute the instruction word from the recorded initial state;
  - compare every general register and every special register (ppc64le:
    CR, XER, LR, CTR; aarch64: NZCV; SP is general slot 31 there) with the
    recorded final state, leaving out fields the ISA leaves undefined
    (taken from the interpreter's own knowledge, and compared with the
    trace's tags);
  - registers the trace marks as PC-relative ("pcrel") are compared with
    the interpreter run at PC = 0, and the marking itself is compared with
    the interpreter's own view;
  - check that the interpreter's mnemonic equals the trace's.
Records with any other outcome are listed, never skipped silently.
Differences that match an investigated hardware behaviour (see
known_deviation below) are counted as "noted", not hidden; --strict
reports them as disagreements.  Exit status 0 only if no problem remains.
"""
import gzip, json, os, subprocess, sys
from collections import Counter, defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import importlib

M64 = (1 << 64) - 1


class Arch:
    """What the checker needs to know about one architecture."""

    def __init__(self, name):
        self.name = name
        if name == "ppc64le":
            self.mod = importlib.import_module("ppc64_ref")
            self.specials = ("cr", "xer", "lr", "ctr")
            self.gpr_name = lambda i: "r%d" % i
            self.gpr_fmt = "  r%-2d in %#018x  hardware %#018x  interpreter %#018x"
        elif name == "aarch64":
            self.mod = importlib.import_module("aarch64_ref")
            self.specials = self.mod.SPECIALS
            self.gpr_name = self.mod.gpr_name
            self.gpr_fmt = None
        else:
            sys.exit("unsupported trace architecture: %s" % name)
        self.step = self.mod.step
        self.Undecodable = self.mod.Undecodable

    def to_state(self, d):
        return self.mod.State([h(v) for v in d["gpr"]], *[h(d[s]) for s in self.specials])

    def header_line(self, header):
        ci = header["cpuinfo"]
        if self.name == "ppc64le":
            ident = "cpu=%r revision=%r" % (ci.get("cpu"), ci.get("revision"))
        else:
            ident = "arch=aarch64 implementer=%r part=%r variant=%r revision=%r midr_el1=%s machine=%r" % (
                ci.get("CPU implementer"), ci.get("CPU part"), ci.get("CPU variant"), ci.get("CPU revision"),
                sorted(set(header.get("midr_el1", []))), " ".join(header.get("dmi", {}).values()))
        return "header: %s kernel=%s seed=%s date=%s harness=%r note=%r" % (
            ident, header["kernel"]["release"], header["seed"], header["date_utc"], header["harness"], header.get("note"))


def open_corpus(path):
    if path.endswith(".zst"):
        p = subprocess.Popen(["zstd", "-dc", path], stdout=subprocess.PIPE, text=True)
        return p.stdout
    if path.endswith(".gz"):
        return gzip.open(path, "rt")
    return open(path)


def h(x):
    return int(x, 16)


# A hardware behaviour that differs from the interpreter's reading of the ISA
# and has been investigated (README, "Disagreements").  Such records are
# counted in their own column and listed in the summary; --strict turns
# them back into plain disagreements.
XER_POWER9_EXTRA = 0x00030080      # XER bits 46, 47 and 56 (ISA numbering)


def known_deviation(arch, rec, exp, st_out, diffs_fields):
    """Name of the investigated deviation this record shows, or None."""
    if arch.name == "ppc64le" and rec["mnem"] == "mtxer" and diffs_fields == ["xer"] and \
            (exp.xer ^ st_out.xer) & ~XER_POWER9_EXTRA == 0:
        return "xer-reserved-bits-kept"
    return None


def run(path, max_show=40, strict=False, step_fn=None, quiet=False):
    header = footer = None
    arch = None
    per = defaultdict(Counter)
    problems = Counter()
    noted = Counter()
    shown = 0
    total = 0

    def report(kind, rec, text):
        nonlocal shown
        problems[kind] += 1
        per[rec.get("mnem", "?")]["disagree" if kind == "state" else kind] += 1
        if shown < max_show and not quiet:
            shown += 1
            print("%s: id %s  %s  (%s)  class %s\n%s" % (kind.upper(), rec.get("id"), rec.get("asm"),
                                                         rec.get("insn"), rec.get("class"), text))

    for line in open_corpus(path):
        rec = json.loads(line)
        t = rec.get("type")
        if t == "header":
            header = rec
            if rec.get("format") != "hx-trace-1":
                sys.exit("unsupported trace: %s %s" % (rec.get("format"), rec.get("arch")))
            arch = Arch(rec.get("arch"))
            step_fn = step_fn or arch.step
            continue
        if t == "footer":
            footer = rec
            continue
        if t != "test":
            continue
        if arch is None:
            sys.exit("no header record before the first test record")
        total += 1
        m = rec["mnem"]
        per[m]["records"] += 1
        if rec["outcome"] != "ok":
            report("outcome", rec, "  outcome %s %s" % (rec["outcome"], json.dumps(rec.get("fault", rec.get("killed_by", rec.get("detail"))))[:300]))
            continue
        st_in, st_out = arch.to_state(rec["in"]), arch.to_state(rec["out"])
        if header and rec["base"] >= 0 and st_in.gpr[rec["base"]] != h(header["block_addr"]):
            report("base", rec, "  base register does not hold the block address")
        try:
            name, exp, undef = step_fn(h(rec["insn"]), st_in)
        except arch.Undecodable as e:
            report("undecodable", rec, "  reference interpreter cannot decode: %s" % e)
            continue
        if name != m:
            report("mnemonic", rec, "  trace says %r, interpreter decodes %r" % (m, name))
        tag = rec.get("undef")
        tag_gpr = set(tag["gpr"]) if tag else set()
        tag_sp = {sp: h(tag.get(sp + "_mask", "0")) if tag else 0 for sp in arch.specials}
        und_sp = {sp: undef.get(sp, 0) for sp in arch.specials}
        if tag_gpr != undef["gpr"] or tag_sp != und_sp:
            report("undef-tag", rec, "  trace tags gpr=%s %s; interpreter says gpr=%s %s"
                   % (sorted(tag_gpr), " ".join("%s=%#x" % kv for kv in tag_sp.items()),
                      sorted(undef["gpr"]), " ".join("%s=%#x" % kv for kv in und_sp.items())))
        tag_rel = set(rec.get("pcrel", {}).get("gpr", []))
        if tag_rel != undef.get("pcrel", set()):
            report("pcrel-tag", rec, "  trace marks %s as PC-relative; interpreter says %s"
                   % (sorted(tag_rel), sorted(undef.get("pcrel", set()))))
        skip_gpr = tag_gpr | undef["gpr"]
        diffs, fields = [], []
        for r in range(len(exp.gpr)):
            if r not in skip_gpr and exp.gpr[r] != st_out.gpr[r]:
                fields.append(arch.gpr_name(r))
                if arch.gpr_fmt:
                    diffs.append(arch.gpr_fmt % (r, st_in.gpr[r], st_out.gpr[r], exp.gpr[r]))
                else:
                    diffs.append("  %-4s in %#018x  hardware %#018x  interpreter %#018x" % (arch.gpr_name(r), st_in.gpr[r], st_out.gpr[r], exp.gpr[r]))
        for fld in arch.specials:
            care = ~(tag_sp[fld] | und_sp[fld]) & M64
            a, b = getattr(exp, fld), getattr(st_out, fld)
            if (a ^ b) & care:
                fields.append(fld)
                diffs.append("  %-3s in %#018x  hardware %#018x  interpreter %#018x" % (fld, getattr(st_in, fld), b, a))
        if skip_gpr or any(tag_sp.values()) or any(und_sp.values()):
            per[m]["undef-tagged"] += 1
        if diffs:
            dev = None if strict else known_deviation(arch, rec, exp, st_out, fields)
            if dev:
                per[m]["noted"] += 1
                noted[dev] += 1
            else:
                report("state", rec, "\n".join(diffs))
        else:
            per[m]["agree"] += 1

    lines = []
    lines.append("corpus: %s" % path)
    if header:
        lines.append(arch.header_line(header))
    else:
        lines.append("NO HEADER RECORD"); problems["no-header"] += 1
    if not footer:
        lines.append("NO FOOTER RECORD (truncated corpus?)"); problems["no-footer"] += 1
    elif footer["records"] != total:
        lines.append("FOOTER COUNT %d != %d records read" % (footer["records"], total)); problems["footer-count"] += 1
    lines.append("%-10s %8s %8s %9s %6s %13s %6s" % ("mnemonic", "records", "agree", "disagree", "noted", "undef-tagged", "other"))
    cols = ("records", "agree", "disagree", "noted", "undef-tagged")
    tot = Counter()
    for m in sorted(per):
        c = per[m]
        other = sum(v for k, v in c.items() if k not in cols)
        lines.append("%-10s %8d %8d %9d %6d %13d %6d" % (m, c["records"], c["agree"], c["disagree"], c["noted"], c["undef-tagged"], other))
        for k in cols:
            tot[k] += c[k]
        tot["other"] += other
    lines.append("%-10s %8d %8d %9d %6d %13d %6d" % ("TOTAL", tot["records"], tot["agree"], tot["disagree"], tot["noted"], tot["undef-tagged"], tot["other"]))
    lines.append("agree     = final state equals the interpreter's, outside ISA-undefined fields")
    lines.append("noted     = differs only by an investigated hardware behaviour: %s" % (dict(noted) if noted else "none"))
    lines.append("undef-tagged = records with ISA-undefined fields (those fields are not compared)")
    lines.append("problems by kind: %s" % (dict(problems) if problems else "none"))
    return lines, problems, noted


def main():
    args = sys.argv[1:]
    if not args:
        sys.exit(__doc__)
    path, max_show, summary, strict = args[0], 40, None, False
    i = 1
    while i < len(args):
        if args[i] == "--max-show":
            max_show = int(args[i + 1]); i += 2
        elif args[i] == "--summary":
            summary = args[i + 1]; i += 2
        elif args[i] == "--strict":
            strict = True; i += 1
        else:
            sys.exit(__doc__)
    lines, problems, _ = run(path, max_show, strict)
    text = "\n".join(lines)
    print(text)
    if summary:
        open(summary, "w").write(text + "\n")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
