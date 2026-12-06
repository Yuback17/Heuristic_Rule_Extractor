#!/usr/bin/env python3
"""Generate per-rule LLM review prompts from review_prompt_template.txt and W_map.txt."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any


UID_RE = re.compile(r"^([OME])(\d{3})_")


def parse_w_map(w_map_path: Path) -> list[dict[str, Any]]:
    """Parse lines formatted as 'index; RuleName; weight'."""
    entries: list[dict[str, Any]] = []
    for line_no, raw_line in enumerate(w_map_path.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.split(";")]
        if len(parts) != 3:
            raise ValueError(f"Invalid W_map.txt line {line_no}: {raw_line!r}")
        idx = int(parts[0])
        rule_name = parts[1]
        weight = int(parts[2])
        m = UID_RE.match(rule_name)
        uid = f"{m.group(1)}-{m.group(2)}" if m else rule_name
        entries.append({"index": idx, "uid": uid, "rule_name": rule_name, "weight": weight})
    return entries


def replace_data_sources(template: str, replacements: dict[str, str]) -> str:
    """Replace <data_source: ...> markers matching keys in replacements."""
    pattern = re.compile(r"<data_source:\s*([^>]+?)\s*>")

    def _sub(match: re.Match[str]) -> str:
        label = match.group(1).strip().lower()
        for key, value in replacements.items():
            if key in label:
                return value
        return match.group(0)

    return pattern.sub(_sub, template)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build per-rule review prompts using W_map.txt.")
    parser.add_argument("--w-map", type=Path, default=Path("W_map.txt"), help="Path to W_map.txt")
    parser.add_argument("--template", type=Path, default=Path("review_prompt_template.txt"))
    parser.add_argument("--rules-json", type=Path, default=Path("rules_unified.json"))
    parser.add_argument("--texel-json", type=Path, default=Path("texelResults_500000_k220.json"), help="Optional texel results JSON for MSE/notes/k")
    parser.add_argument("--rules-dir",  type=Path, default = Path("./saved_outputs/Functions"), help="Folder containing <UID>.cs files")
    parser.add_argument("--interface-file", type=Path, default=Path("IBoardQuery.cs"), help="Path to IBoardQuery.cs")
    parser.add_argument("--out-dir", type=Path, default=Path("review_prompts"))
    parser.add_argument("--min-weight", type=int, default=375, help="Flag rules with weight >= min-weight")
    parser.add_argument("--uids", type=str, default="", help="Comma-separated UIDs, e.g. E-047,M-016")
    parser.add_argument("--indices", type=str, default="", help="Comma-separated indices, e.g. 46,71")
    parser.add_argument("--k", type=float, default=220.0, help="Override K value if not in texel JSON")
    args = parser.parse_args()

    entries = parse_w_map(args.w_map)
    template = args.template.read_text(encoding="utf-8")
    rules_doc = json.loads(args.rules_json.read_text(encoding="utf-8"))
    texel_doc = json.loads(args.texel_json.read_text(encoding="utf-8")) if args.texel_json else {}

    conventions = rules_doc.get("conventions", {})
    rules_by_uid: dict[str, dict[str, Any]] = {
        r["uid"]: r for r in rules_doc.get("rules", []) if "uid" in r
    }

    explicit_uids = {u.strip() for u in args.uids.split(",") if u.strip()}
    explicit_indices = {int(x.strip()) for x in args.indices.split(",") if x.strip()}

    selected = [
        e
        for e in entries
        if (
            (e["uid"] in explicit_uids or e["index"] in explicit_indices)
            if (explicit_uids or explicit_indices)
            else e["weight"] >= args.min_weight
        )
    ]

    interface_text = (
        args.interface_file.read_text(encoding="utf-8")
        if args.interface_file and args.interface_file.exists()
        else "[Provide IBoardQuery.cs via --interface-file]"
    )

    k_val = args.k if args.k is not None else texel_doc.get("k", "unspecified")
    baseline_mse = texel_doc.get("baselineMSE", "n/a")
    final_mse = texel_doc.get("finalMSE", "n/a")
    notes = texel_doc.get("notes", "")

    args.out_dir.mkdir(parents=True, exist_ok=True)

    for entry in selected:
        uid = entry["uid"]
        w = entry["weight"]
        idx = entry["index"]

        rule_spec = rules_by_uid.get(uid, {"uid": uid, "error": "Not found in rules_unified.json"})
        cs_path = args.rules_dir / f"{uid}.cs"
        cs_code = (
            cs_path.read_text(encoding="utf-8")
            if cs_path.exists()
            else f"[Missing rule file: {cs_path}]"
        )

        metadata_block = json.dumps(
            {
                "uid": uid,
                "ruleName": entry["rule_name"],
                "wMapIndex": idx,
                "tunedWeight": w,
                "k": k_val,
                "baselineMSE": baseline_mse,
                "finalMSE": final_mse,
                "texelNotes": notes,
            },
            indent=2,
        )

        spec_block = json.dumps(
            {
                "rule": rule_spec,
                "conventions": {
                    "perspective": conventions.get("perspective", ""),
                    "queries": conventions.get("queries", ""),
                    "bitboards": conventions.get("bitboards", ""),
                    "slider_attacks": conventions.get("slider_attacks", ""),
                    "draw_scale": conventions.get("draw_scale", ""),
                },
            },
            indent=2,
        )

        prompt_text = replace_data_sources(
            template,
            {
                "tuning": f"```json\n{metadata_block}\n```",
                "json spec": f"```json\n{spec_block}\n```",
                "c# implementation": f"```csharp\n{cs_code}\n```",
                "interface": f"```csharp\n{interface_text}\n```",
            },
        )

        out_file = args.out_dir / f"review_{uid}.txt"
        out_file.write_text(prompt_text, encoding="utf-8")
        print(f"Wrote {out_file} (W={w}, index={idx})")


if __name__ == "__main__":
    main()