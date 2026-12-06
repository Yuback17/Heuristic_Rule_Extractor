#!/usr/bin/env python3
"""
Splits the rules into batches of similar rules and writes ONE complete prompt file per batch.

Usage:
    python make_prompts.py                                   # all rules, automatic batches -> prompts/B001.txt, ...
    python make_prompts.py --exclude pilot_rules.txt         # leave out rules already done
    python make_prompts.py --batches-file pilot_batches.json --clean   # use hand-made batches ({id, uids}) instead
    python make_prompts.py --uids M-017,M-029 --clean        # one batch with exactly these rules
    python make_prompts.py --uids M-021 --batch-id R001 --append   # retry one rule as an extra prompt R001
    python make_prompts.py --batches-file pilot_batches_b063.json --append   # add prompts (ids B063...) to an existing folder
    python make_prompts.py --target 5 --min 3 --max 7 --max-steps 30
    python make_prompts.py --exclude pilot_rules.txt --target 3 --max 3 --min 2 --clean   # at most 3 rules per prompt

Output: the folder prompts/ (flat, one <batch id>.txt per prompt, each one complete: instructions, format example,
interface, rules) and the manifest batches.json (batch id, label, rule uids, size) next to it.
Every .txt file found in prompts/ is later sent by run_extraction.py, so use --clean to delete the .txt files of an
earlier run first (without it the script only warns about them). With --append the existing prompts are left alone
(no warning), and the entries of the new batches are merged into the manifest (an old entry with the same id is replaced).
--append and --clean cannot be combined.

Batching: rules are clustered by group letter (O, M, E) and type; the subtypes of 'other (...)' stay apart only if they
have --min rules; smaller clusters are pooled per letter. Inside a cluster the rules are ordered so that neighbors call
similar interface members, then cut into batches of --target rules. A leftover tail smaller than --min is merged into
the previous batch (up to --max rules), so a cluster of 3 stays a batch of 3 and a cluster of 7 becomes one batch of 7;
if that would exceed --max, the tail takes rules from the previous batch instead (with --target 3 --max 3 --min 2 a cluster of 4 becomes 2 + 2).
A batch never exceeds --max-steps in total steps (a cap on the size of the answer).

The format example is left out of the prompt of a batch that contains the example's own rule.
"""
import argparse, collections, json, os, pathlib, re, sys

HERE = pathlib.Path(__file__).resolve().parent
COMMON = {"GetSquares", "PieceAt", "KingSquare", "PieceCount", "PieceIndexAt", "Occupancy", "AllOccupancy"}


def read(path):
    with open(path, encoding="utf-8-sig") as f:
        return f.read()


def uid_list(path):
    return [l.split()[0] for l in read(path).splitlines() if l.strip() and not l.lstrip().startswith("#")]


# ---------------------------------------------------------------- batching
def sim(a, b):
    x, y = set(a["interface_calls"]) - COMMON, set(b["interface_calls"]) - COMMON
    return len(x & y) / len(x | y) if (x | y) else 0.0


def chain(rules):
    """Orders rules so that each one is followed by its most similar unused neighbor."""
    rest = sorted(rules, key=lambda r: r["uid"])
    out = [rest.pop(0)]
    while rest:
        best = max(rest, key=lambda r: (sim(out[-1], r), -rest.index(r)))
        rest.remove(best)
        out.append(best)
    return out


def cut(ordered, target, mn, mx, max_steps):
    batches, cur, steps = [], [], 0
    for r in ordered:
        s = len(r["steps"])
        if cur and (len(cur) >= target or steps + s > max_steps):
            batches.append(cur)
            cur, steps = [], 0
        cur.append(r)
        steps += s
    if cur:
        batches.append(cur)
    if len(batches) > 1 and len(batches[-1]) < mn:           # a small tail joins the previous batch ...
        merged = batches[-2] + batches[-1]
        if len(merged) <= mx and sum(len(r["steps"]) for r in merged) <= max_steps * 1.25:
            batches[-2:] = [merged]
        else:                                                # ... or takes rules from it, so that no batch is smaller than --min
            prev, tail = batches[-2], batches[-1]
            while len(tail) < mn and len(prev) > mn:
                tail.insert(0, prev.pop())
    return batches


def make_batches(rules, target, mn, mx, max_steps):
    def main_type(r):
        return r["type"].split(" (")[0] if r["type"].startswith("other") else r["type"]
    sub = collections.Counter((r["uid"][0], r["type"]) for r in rules)
    clusters = collections.defaultdict(list)
    for r in rules:
        key = (r["uid"][0], r["type"] if r["type"].startswith("other") and sub[(r["uid"][0], r["type"])] >= mn else main_type(r))
        clusters[key].append(r)
    pools, final = collections.defaultdict(list), {}
    for key, rs in clusters.items():
        if len(rs) < mn:
            pools[key[0]] += rs
        else:
            final[key] = rs
    for letter, rs in pools.items():
        final[(letter, "mixed")] = final.get((letter, "mixed"), []) + rs
    result = []
    for key in sorted(final):
        for b in cut(chain(final[key]), target, mn, mx, max_steps):
            result.append({"label": "%s / %s" % key, "uids": [r["uid"] for r in b]})
    for i, b in enumerate(result, 1):
        b["id"] = "B%03d" % i
    return result


# ---------------------------------------------------------------- prompts
def example_uid(example_text):
    m = re.search(r'new HeuristicRule\("([A-Z])(\d+)_', example_text)
    return "%s-%s" % (m.group(1), m.group(2)) if m else None


def example_section(example_text):
    """The example file as a prompt section: header line, the code block, then its Notes as text."""
    code, _, notes = example_text.partition("/* Notes")
    notes = notes.split("*/")[0].strip("\n")
    lines = code.strip("\n").split("\n")
    while lines and (lines[0].startswith("//") or not lines[0].strip()):
        lines.pop(0)
    return ("# Format example\n"
            "This is a finished answer for one rule, written for a different request. It shows the format only: "
            "do not copy its logic, constants or values.\n\n"
            "=== RULE %s ===\n```csharp\n" % example_uid(example_text) + "\n".join(lines).rstrip()
            + "\n```\n\nNotes\n" + notes.strip() + "\n")


def unresolved_calls(rule, iface):
    """Names in interface_calls that do not occur in the interface source (BitBoards.X is looked up as X)."""
    return [c for c in rule.get("interface_calls", []) if not re.search(r"\b%s\b" % re.escape(c.split(".")[-1]), iface)]


def build(group, template, iface, example):
    section = ""
    if example:
        if example_uid(example) in [r["uid"] for r in group]:
            print("  note: the example is for %s, which is in this batch, so it is left out" % example_uid(example))
        else:
            section = example_section(example)
    out = template.replace("{{EXAMPLE_SECTION}}", section)
    out = out.replace("{{INTERFACE_SOURCE}}", iface.strip("\n"))
    return out.replace("{{RULE_JSON}}", json.dumps(group, indent=2, ensure_ascii=False))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rules", default=str(HERE / "rules_unified.json"))
    ap.add_argument("--interface", default=str(HERE / "IBoardQuery.cs"))
    ap.add_argument("--template", default=str(HERE / "prompt_template.txt"))
    ap.add_argument("--example", default=str(HERE / "example_M-049.cs"))
    ap.add_argument("--no-example", action="store_true", help="leave the format example out of every prompt")
    ap.add_argument("--prompts-dir", default="prompts")
    ap.add_argument("--manifest", default="batches.json")
    ap.add_argument("--clean", action="store_true", help="delete the .txt files already in the prompts folder first")
    ap.add_argument("--append", action="store_true", help="keep the existing prompts and merge the new batches into the manifest")
    ap.add_argument("--batches-file", help="JSON list of hand-made batches {id, uids, label?}; skips the automatic batching")
    ap.add_argument("--uids", help="comma-separated uids: one batch with exactly these rules")
    ap.add_argument("--batch-id", default="B001", help="id of the batch made with --uids (file name of the prompt)")
    ap.add_argument("--exclude", help="text file with uids to leave out (first word of each line, # = comment)")
    ap.add_argument("--only", help="text file with uids to keep (same format)")
    ap.add_argument("--target", type=int, default=5)
    ap.add_argument("--min", type=int, default=3)
    ap.add_argument("--max", type=int, default=7)
    ap.add_argument("--max-steps", type=int, default=30)
    a = ap.parse_args()
    if a.append and a.clean:
        sys.exit("--append and --clean cannot be combined")

    rules = json.load(open(a.rules, encoding="utf-8"))["rules"]
    by_uid = {r["uid"]: r for r in rules}
    template, iface = read(a.template), read(a.interface)
    example = None if a.no_example else read(a.example)

    # ---- which batches
    if a.batches_file:
        batches = json.load(open(a.batches_file, encoding="utf-8"))
    elif a.uids:
        batches = [{"id": a.batch_id, "label": "chosen", "uids": [u.strip() for u in a.uids.split(",") if u.strip()]}]
    else:
        pool = rules
        if a.only:
            keep = set(uid_list(a.only))
            pool = [r for r in pool if r["uid"] in keep]
        if a.exclude:
            skip = set(uid_list(a.exclude))
            pool = [r for r in pool if r["uid"] not in skip]
        batches = make_batches(pool, a.target, a.min, a.max, a.max_steps)
    unknown = sorted({u for b in batches for u in b["uids"] if u not in by_uid})
    if unknown:
        sys.exit("unknown uids: " + ", ".join(unknown))

    # ---- write the prompts
    prompts_dir = pathlib.Path(a.prompts_dir)
    prompts_dir.mkdir(parents=True, exist_ok=True)
    old = sorted(prompts_dir.glob("*.txt"))
    if a.clean:
        for f in old:
            f.unlink()
    elif not a.append:
        stale = [f.name for f in old if f.stem not in {b["id"] for b in batches}]
        if stale:
            print("warning: %s already holds other prompt files (%s); run_extraction.py would send them too. Use --clean to delete them."
                  % (prompts_dir, ", ".join(stale[:6]) + (" ..." if len(stale) > 6 else "")), file=sys.stderr)

    manifest = []
    for b in batches:
        group = [by_uid[u] for u in b["uids"]]
        for r in group:
            miss = unresolved_calls(r, iface)
            if miss:
                print("  warning: %s calls members missing from the interface: %s" % (r["uid"], ", ".join(miss)), file=sys.stderr)
        text = build(group, template, iface, example)
        (prompts_dir / (b["id"] + ".txt")).write_text(text, encoding="utf-8")
        manifest.append({"id": b["id"], "label": b.get("label", ""), "uids": b["uids"],
                         "steps": sum(len(r["steps"]) for r in group), "chars": len(text), "file": "%s/%s.txt" % (prompts_dir.name, b["id"])})
    added = list(manifest)
    if a.append and os.path.exists(a.manifest):
        new_ids = {b["id"] for b in manifest}
        manifest = [b for b in json.load(open(a.manifest, encoding="utf-8")) if b["id"] not in new_ids] + manifest
        manifest.sort(key=lambda b: b["id"])
    json.dump(manifest, open(a.manifest, "w", encoding="utf-8"), indent=1)

    sizes = collections.Counter(len(b["uids"]) for b in added)
    print("%d rules in %d prompts (%s); written to %s/, manifest %s (%d entries)"
          % (sum(len(b["uids"]) for b in added), len(added),
             ", ".join("%d x %d rules" % (c, n) for n, c in sorted(sizes.items())), prompts_dir, a.manifest, len(manifest)))
    for b in added:
        print("  %-8s %-32s %d rules, %2d steps, %6d chars: %s" % (b["id"], b["label"], len(b["uids"]), b["steps"], b["chars"], " ".join(b["uids"])))


if __name__ == "__main__":
    main()
