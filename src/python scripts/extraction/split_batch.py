#!/usr/bin/env python3
"""
Splits the answer of a batch prompt into one file per rule.

Usage:
    python split_batch.py answer.txt -d generated/ [--expect M-017,M-029,M-042]

Each section of the answer starts with '=== RULE <uid> ==='. For every section the script writes
    generated/<uid>.cs        the C# code block (input of assemble_rules.py)
    generated/<uid>.notes.md  everything else of the section
and checks: the expected uids are all present and nothing else is, there is exactly one C# block, the registry
entry line exists, and the function and rule name start with the uid without the dash (M-049 -> M049_).
Problems are printed and the exit code is 1; the files that passed are still written.

split_answer() is also used by run_extraction.py, which sends the code of rules with problems to a rejected/ folder.
"""
import argparse, os, re, sys

HEADER = re.compile(r'^\s*=+\s*RULE\s+([A-Z]-\d{3})\s*=+\s*$', re.M)
FENCE = re.compile(r'```(?:csharp|cs|c#)?\s*\n(.*?)```', re.S)
ENTRY = re.compile(r'^\s*//\s*AllRules entry:\s*new HeuristicRule\("([^"]+)"', re.M)
FUNC = re.compile(r'public\s+static\s+int\s+Eval_(\w+)\s*\(')


def split_answer(text, code_dir, notes_dir=None, reject_dir=None, expect=None):
    """Writes the sections of one answer. Returns {'found': [uids], 'ok': [uids], 'problems': {uid or '_': [messages]}}.
    Code of a rule with problems goes to reject_dir (default: code_dir)."""
    notes_dir = notes_dir or code_dir
    reject_dir = reject_dir or code_dir
    for d in {code_dir, notes_dir, reject_dir}:
        os.makedirs(d, exist_ok=True)

    marks = list(HEADER.finditer(text))
    found, ok, problems = [], [], {}

    def bad(uid, msg):
        problems.setdefault(uid, []).append(msg)

    for i, m in enumerate(marks):
        uid = m.group(1)
        found.append(uid)
        body = text[m.end(): marks[i + 1].start() if i + 1 < len(marks) else len(text)]
        blocks = FENCE.findall(body)
        if len(blocks) != 1:
            bad(uid, "expected exactly one C# code block, found %d" % len(blocks))
            continue
        code = blocks[0].strip("\n")
        prefix = uid.replace("-", "") + "_"
        entries, funcs = ENTRY.findall(code), FUNC.findall(code)
        n_before = len(problems.get(uid, []))
        if len(entries) != 1:
            bad(uid, "expected exactly one 'AllRules entry' line, found %d" % len(entries))
        elif not entries[0].startswith(prefix):
            bad(uid, "rule name %s does not start with %s" % (entries[0], prefix))
        if len(funcs) != 1:
            bad(uid, "expected exactly one Eval_ function, found %d" % len(funcs))
        elif not funcs[0].startswith(prefix):
            bad(uid, "function Eval_%s does not start with %s" % (funcs[0], prefix))
        good = len(problems.get(uid, [])) == n_before
        with open(os.path.join(code_dir if good else reject_dir, uid + ".cs"), "w", encoding="utf-8") as f:
            f.write(code + "\n")
        with open(os.path.join(notes_dir, uid + ".notes.md"), "w", encoding="utf-8") as f:
            f.write(FENCE.sub("", body, count=1).strip() + "\n")
        if good:
            ok.append(uid)

    for u in sorted({u for u in found if found.count(u) > 1}):
        bad(u, "section appears more than once")
        if u in ok:
            ok.remove(u)
    if expect is not None:
        missing = [u for u in expect if u not in found]
        extra = [u for u in found if u not in expect]
        for u in missing:
            bad(u, "missing from the answer")
        if extra:
            bad("_", "unexpected rules: " + ", ".join(extra))
    if not marks:
        bad("_", "no '=== RULE <uid> ===' header found")
    return {"found": found, "ok": ok, "problems": problems}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("answer", help="path to a .txt answer file or a directory of .txt answer files")
    ap.add_argument("-d", "--dir", default="generated")
    ap.add_argument("--expect", help="comma-separated uids the answer must contain")
    a = ap.parse_args()

    expect = [u.strip() for u in a.expect.split(",") if u.strip()] if a.expect else None

    if os.path.isdir(a.answer):
        files = sorted(
            os.path.join(a.answer, name)
            for name in os.listdir(a.answer)
            if name.lower().endswith(".txt") and os.path.isfile(os.path.join(a.answer, name))
        )
    elif os.path.isfile(a.answer):
        files = [a.answer]
    else:
        print("ERROR: path not found: %s" % a.answer, file=sys.stderr)
        sys.exit(1)

    total_found, total_ok = 0, 0
    all_problems = {}

    for path in files:
        with open(path, encoding="utf-8-sig") as f:
            res = split_answer(f.read(), a.dir, expect=expect)
        total_found += len(res["found"])
        total_ok += len(res["ok"])
        for uid, msgs in res["problems"].items():
            key = uid if len(files) == 1 else f"{os.path.basename(path)}:{uid}"
            all_problems.setdefault(key, []).extend(msgs)

    print("%d files processed; %d sections found, %d ok; files written to %s" % (len(files), total_found, total_ok, a.dir))
    for key, msgs in all_problems.items():
        for msg in msgs:
            print("PROBLEM %s: %s" % (key, msg))
    sys.exit(1 if all_problems else 0)


if __name__ == "__main__":
    main()
