#!/usr/bin/env python3
"""
Sends every prompt file of a folder to the Gemini API (Google AI Studio key) and saves the complete answers.

Usage:
    export GEMINI_API_KEY=...
    python run_extraction.py --model <model id>
    python run_extraction.py --model <model id> --prompts-dir prompts --output-dir output --dry-run

For each prompts/<name>.txt the whole file is sent as the user message and the answer is saved, unchanged, as
output/<name>.txt. The script knows nothing about what the prompts contain and does no parsing or splitting.

- Prompts whose output file already exists are skipped (--force asks again), so an interrupted run can be repeated.
- A transient API error (429, 5xx) is retried with waiting.
- If the model stops because of the output token limit (MAX_TOKENS), the script asks it to continue where it stopped
  and joins the pieces, up to --max-continuations times. The number of continuations is written to the log. If the
  answer is still cut after that, or comes back empty, it is saved as output/<name>.partial.txt (non-empty case only)
  and not counted as done, so the next run asks again.
- One JSON line per prompt is appended to the log file (status, finish reason, token counts, seconds, continuations).
  The output folder holds only the answers.
- --system-file FILE sets the same system instruction for every request (optional; by default there is none).
"""
import argparse, datetime, json, os, pathlib, sys, time, random

from google import genai
from google.genai import types, errors

RETRY_CODES = (429, 500, 502, 503, 504)
CONTINUE = ("Continue exactly where you stopped. Do not repeat anything you already wrote and do not add any "
            "introduction or comment: the next characters of your answer must follow the last ones above.")
USAGE_FIELDS = ("prompt_token_count", "cached_content_token_count", "candidates_token_count",
                "thoughts_token_count", "total_token_count")

def _is_503(err: BaseException) -> bool:
    return isinstance(err, errors.APIError) and getattr(err, "code", None) == 503


def ask(client, model, config, contents, retries=5):
    delay = 5.0
    for attempt in range(retries + 1):
        try:
            print(f"    Message sent (model={model}, attempt={attempt + 1}/{retries + 1})", flush=True)
            return client.models.generate_content(model=model, contents=contents, config=config), attempt
        except errors.APIError as e:
            code = getattr(e, "code", None)
            msg = str(e).lower()
            # If daily quota is exhausted, retrying in the same run won't help
            if code == 429 and ("per day" in msg or "daily" in msg):
                raise
            if code in RETRY_CODES and attempt < retries:
                sleep_for = delay + random.uniform(0.0, 3.0)
                print(f"    API error {code}, waiting {sleep_for:.1f}s", file=sys.stderr, flush=True)
                time.sleep(sleep_for)
                delay = min(delay * 2.0, 120.0)
                continue
            raise


def finish_of(response):
    cands = getattr(response, "candidates", None)
    return str(cands[0].finish_reason) if cands else "NO_CANDIDATE"


def generate_complete(client, model, config, prompt, max_continuations, max_retries):
    """Returns (text, info). The text is the joined pieces; info['complete'] is False if it is still cut or empty."""
    text, usage, retries, continuations, finish = "", dict.fromkeys(USAGE_FIELDS, 0), 0, 0, ""
    contents = prompt
    while True:
        response, extra = ask(client, model, config, contents, retries=max_retries)
        retries += extra
        piece = response.text or ""
        finish = finish_of(response)
        meta = getattr(response, "usage_metadata", None)
        for k in USAGE_FIELDS:
            usage[k] += getattr(meta, k, None) or 0
        text += piece
        if "MAX_TOKENS" not in finish or not piece.strip() or continuations >= max_continuations:
            break
        continuations += 1
        contents = [types.Content(role="user", parts=[types.Part(text=prompt)]),
                    types.Content(role="model", parts=[types.Part(text=text)]),
                    types.Content(role="user", parts=[types.Part(text=CONTINUE)])]
    complete = bool(text.strip()) and "MAX_TOKENS" not in finish
    return text, {"complete": complete, "finish_reason": finish, "continuations": continuations,
                  "api_retries": retries, "usage": usage}


def _is_daily_429(err: BaseException) -> bool:
    if not isinstance(err, errors.APIError) or getattr(err, "code", None) != 429:
        return False
    blob = " ".join(
        str(x) for x in (err, getattr(err, "details", None), getattr(err, "response_json", None)) if x
    ).lower()
    return any(k in blob for k in ("per day", "perday", "daily"))
# "gemini-3.8-flash"
# "gemini-4-hydrogen"
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", default="gemini-4-hydrogen", help="model id of the Gemini API")
    ap.add_argument("--prompts-dir", default="prompts")
    ap.add_argument("--output-dir", default="output")
    ap.add_argument("--log", default="extraction_log.jsonl")
    ap.add_argument("--temperature", type=float, default=0.1)
    ap.add_argument("--max-output-tokens", type=int, default=None)
    ap.add_argument("--max-continuations", type=int, default=5)
    ap.add_argument("--system-file", help="text file used as the system instruction of every request")
    ap.add_argument("--only", help="comma-separated prompt names (without .txt) to run")
    ap.add_argument("--force", action="store_true", help="ask again even if the output file exists")
    ap.add_argument("--dry-run", action="store_true", help="list what would be sent, call nothing")
    ap.add_argument("--sleep", type=float, default=10.0,
                    help="seconds to sleep between prompts (default: 10.0)")
    ap.add_argument("--max-retries", type=int, default=2,
                    help="Maximum retry attempts per API request on transient errors (default: 2).")
    a = ap.parse_args()

    prompts_dir, output_dir = pathlib.Path(a.prompts_dir), pathlib.Path(a.output_dir)
    files = sorted(prompts_dir.glob("*.txt"))
    if not files:
        sys.exit("no .txt files in " + str(prompts_dir))
    if a.only:
        keep = {s.strip() for s in a.only.split(",") if s.strip()}
        files = [f for f in files if f.stem in keep]
    output_dir.mkdir(parents=True, exist_ok=True)
    todo = [f for f in files if a.force or not (output_dir / f.name).exists()]
    print("%d prompts, %d to run (%d already have an output)" % (len(files), len(todo), len(files) - len(todo)))

    if a.dry_run:
        for f in todo:
            print("  would send %s (%d chars)" % (f.name, len(f.read_text(encoding="utf-8-sig"))))
        return

    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        sys.exit("GEMINI_API_KEY environment variable is not set")
    client = genai.Client(api_key=api_key)
    system = pathlib.Path(a.system_file).read_text(encoding="utf-8-sig") if a.system_file else None
    config = types.GenerateContentConfig(
        system_instruction=system,
        temperature=a.temperature,
        max_output_tokens=a.max_output_tokens,
    )

    failed = []
    daily_quota_hit = False
    capacity_503_hit = False
    for idx, f in enumerate(todo, start=1):
        prompt = f.read_text(encoding="utf-8-sig")
        record = {"prompt": f.name, "model": a.model, "temperature": a.temperature,
                  "time": datetime.datetime.now().isoformat(timespec="seconds")}
        t0 = time.monotonic()
        try:
            text, info = generate_complete(client, a.model, config, prompt, a.max_continuations, a.max_retries)
        except Exception as e:  # keep going with the other prompts, unless daily quota or 503 capacity hit
            daily_quota_hit = _is_daily_429(e)
            capacity_503_hit = _is_503(e)
            record.update({
                "status": "daily_quota_exhausted" if daily_quota_hit else (
                    "unavailable_503" if capacity_503_hit else "error"
                ),
                "error": "%s: %s" % (type(e).__name__, e),
            })
            failed.append(f.name)
            tag = "DAILY_QUOTA" if daily_quota_hit else ("UNAVAILABLE_503" if capacity_503_hit else "ERROR")
            print("%s: %s %s" % (f.name, tag, record["error"]))
        else:
            record.update(info)
            if info["complete"]:
                tmp = output_dir / (f.name + ".tmp")
                tmp.write_text(text, encoding="utf-8")
                tmp.replace(output_dir / f.name)
                (output_dir / (f.stem + ".partial.txt")).unlink(missing_ok=True)
                record["status"] = "ok"
            else:
                if text.strip():
                    (output_dir / (f.stem + ".partial.txt")).write_text(text, encoding="utf-8")
                record["status"] = "incomplete"
                failed.append(f.name)
            print("%s: %s, %s, %d continuations, %.0fs, tokens %s"
                  % (f.name, record["status"], info["finish_reason"], info["continuations"],
                     time.monotonic() - t0, info["usage"]))
        record["seconds"] = round(time.monotonic() - t0, 1)
        with open(a.log, "a", encoding="utf-8") as lg:
            lg.write(json.dumps(record) + "\n")

        if daily_quota_hit or capacity_503_hit:
            break

        if idx < len(todo) and a.sleep > 0:
            time.sleep(a.sleep)

    print("done: %d ok, %d failed or incomplete%s"
          % (len(todo) - len(failed), len(failed), (": " + ", ".join(failed)) if failed else ""))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
