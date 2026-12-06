#!/usr/bin/env python3
"""
Runs split_batch on every answer listed in the manifest (batches.json) and writes one report.

Usage:
    python split_all.py
    python split_all.py --output-dir output --manifest batches.json --code-dir generated

For each batch id of the manifest the file output/<id>.txt is split at '=== RULE <uid> ===' and validated against the
uids the manifest expects for that batch (see split_batch.py for the checks). Files in the output folder that are not
in the manifest (for example the answers P1, P2, P3 of the first pilot) are ignored.
Written:
    generated/<uid>.cs      valid code of a rule (input of assemble_rules.py)
    rejected/<uid>.cs       code of a rule that failed a check, kept for reading
    notes/<uid>.notes.md    the Notes of every rule
    split_report.csv        one line per expected rule: batch, ok or problem, the problems
A rule that failed in one answer and is valid in a later one (a retry added to the manifest) counts as valid; the
earlier failure is ignored. A rule that is valid in two answers is reported as a problem and left out of generated/.
A warning column lists valid rules whose code or notes contain chatter of the model (words like "wait", "oops").
Exit code 1 if any rule has a problem or any answer is missing.
"""
import argparse, csv, json, os, pathlib, re, shutil, sys

import split_batch


CHATTER = re.compile(r"\b(wait|oops|hmm|let me|fixed below|my mistake|i notice)\b", re.I)


def chatter(a, uid):
    """Words that show the model thinking aloud inside the code or the notes of a valid rule."""
    found = []
    for path, what in ((pathlib.Path(a.code_dir) / (uid + ".cs"), "code"), (pathlib.Path(a.notes_dir) / (uid + ".notes.md"), "notes")):
        if path.exists():
            hits = sorted({m.group(1).lower() for m in CHATTER.finditer(path.read_text(encoding="utf-8"))})
            if hits:
                found.append("%s: %s" % (what, ", ".join(hits)))
    return found


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--output-dir", default="output")
    ap.add_argument("--manifest", default="batches.json")
    ap.add_argument("--code-dir", default="generated")
    ap.add_argument("--reject-dir", default="rejected")
    ap.add_argument("--notes-dir", default="notes")
    ap.add_argument("--report", default="split_report.csv")
    a = ap.parse_args()

    batches = json.load(open(a.manifest, encoding="utf-8"))
    out_dir = pathlib.Path(a.output_dir)
    status = {}                       # uid -> {"batch": id, "problems": [...], "warnings": [...]}
    valid_in = {}                     # uid -> batch id that produced valid code
    n_missing = 0

    for b in batches:
        f = out_dir / (b["id"] + ".txt")
        if not f.exists():
            n_missing += 1
            hint = " (only %s.partial.txt exists)" % b["id"] if (out_dir / (b["id"] + ".partial.txt")).exists() else ""
            print("%s: no output file%s" % (b["id"], hint))
            for u in b["uids"]:
                if u not in valid_in:
                    status[u] = {"batch": b["id"], "problems": ["no output file for the batch" + hint], "warnings": []}
            continue
        res = split_batch.split_answer(f.read_text(encoding="utf-8-sig"), a.code_dir, notes_dir=a.notes_dir,
                                       reject_dir=a.reject_dir, expect=b["uids"])
        for u in b["uids"]:
            if u in res["ok"]:
                if u in valid_in:
                    status[u]["problems"].append("also produced by batch %s" % b["id"])
                else:
                    valid_in[u] = b["id"]
                    status[u] = {"batch": b["id"], "problems": [], "warnings": chatter(a, u)}
            elif u not in valid_in:                      # a failure after a valid answer is ignored
                status[u] = {"batch": b["id"], "problems": list(res["problems"].get(u, [])), "warnings": []}
        for msg in res["problems"].get("_", []):
            print("%s: %s" % (b["id"], msg))

    # a rule that is valid now no longer needs its rejected copy
    for u, s_ in status.items():
        if not s_["problems"]:
            (pathlib.Path(a.reject_dir) / (u + ".cs")).unlink(missing_ok=True)

    # a rule produced twice must not stay in generated/
    for u, s in status.items():
        if any(p.startswith("also produced") for p in s["problems"]):
            p = pathlib.Path(a.code_dir) / (u + ".cs")
            if p.exists():
                os.makedirs(a.reject_dir, exist_ok=True)
                shutil.move(str(p), str(pathlib.Path(a.reject_dir) / (u + ".cs")))

    with open(a.report, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["uid", "batch", "status", "problems", "warnings"])
        for u, s in sorted(status.items()):
            w.writerow([u, s["batch"], "problem" if s["problems"] else "ok", " | ".join(s["problems"]), " | ".join(s.get("warnings", []))])

    bad = {u: s for u, s in status.items() if s["problems"]}
    print("%d rules expected, %d valid, %d with problems, %d answers missing; report: %s"
          % (len(status), len(status) - len(bad), len(bad), n_missing, a.report))
    for u, s in sorted(bad.items()):
        print("  %s (%s): %s" % (u, s["batch"], "; ".join(s["problems"])))
    warn = {u: s for u, s in status.items() if s.get("warnings") and not s["problems"]}
    if warn:
        print("%d valid rules contain chatter, read them:" % len(warn))
        for u, s in sorted(warn.items()):
            print("  %s (%s): %s" % (u, s["batch"], "; ".join(s["warnings"])))
    sys.exit(1 if bad or n_missing else 0)


if __name__ == "__main__":
    main()
