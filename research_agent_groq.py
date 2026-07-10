"""
Composio Take-Home: AI Research Agent (GROQ VERSION - highest free limits)
============================================================================

Same job, different engine. This version uses:

1. Tavily (tavily.com) — free search API, 1,000 searches/month, no card.
2. Groq (console.groq.com) — free LLM inference, no card, and MUCH higher
   daily limits than Gemini: 14,400 requests/day (vs Gemini's much
   tighter daily caps). Runs open-source models (Llama 3.3 70B here),
   not GPT/Gemini/Claude, but that's plenty capable for structured
   extraction like this task.

HOW TO GET YOUR TWO FREE KEYS (5 minutes, no card anywhere):
1. Go to https://tavily.com -> sign up (email) -> copy API key (tvly-...)
2. Go to https://console.groq.com -> sign up with email/Google -> click
   "API Keys" in the left sidebar -> "Create API Key" -> copy it
   (starts with gsk_...)

HOW TO RUN:
1. pip install groq tavily-python
2. In THIS SAME terminal window (env vars don't persist across windows):
   Windows:  set TAVILY_API_KEY=tvly-your-key-here
             set GROQ_API_KEY=gsk_your-key-here
   Mac/Linux: export TAVILY_API_KEY=tvly-your-key-here
              export GROQ_API_KEY=gsk_your-key-here
3. python research_agent_groq.py
   -> writes results_pass1.csv, skips apps already succeeded, and
      automatically retries any that failed on the previous run.
"""

import csv
import json
import os
import re
import time
from pathlib import Path

from groq import Groq
from tavily import TavilyClient

INPUT_CSV = "apps.csv"
OUTPUT_CSV = "results_pass1.csv"
MODEL = "llama-3.3-70b-versatile"

FIELDNAMES = [
    "app_name", "category", "one_line_description",
    "auth_method", "self_serve", "api_surface", "mcp_exists",
    "buildability_verdict", "blocker_reason",
    "evidence_url", "confidence", "agent_notes",
]

SCHEMA_INSTRUCTIONS = """Based ONLY on the search results provided below,
fill in this exact JSON schema for the app. Do not use outside knowledge
if it contradicts the search results. If the search results don't clearly
answer a field, set it to "Unclear" and lower confidence.

Distinguish "has a public API" from "a developer can self-serve get
credentials for free/trial" - these are different questions.

Output ONLY the JSON object, no prose, no markdown fences, no commentary:

{
  "one_line_description": "string",
  "auth_method": "OAuth2 | API key | Basic | Token | Other | Unclear",
  "self_serve": "Free self-serve | Free trial | Paid-plan-gated | Partner-gated | Contact-sales | Unclear",
  "api_surface": "short string e.g. 'REST, broad' or 'No public API'",
  "mcp_exists": "Yes-official | Yes-community | No | Unclear",
  "buildability_verdict": "Ready today | Ready with friction | Blocked",
  "blocker_reason": "short string, empty if not blocked",
  "evidence_url": "best matching URL from the search results",
  "confidence": "High | Medium | Low",
  "agent_notes": "1 sentence on anything ambiguous, worth a human double-check"
}
"""


def call_groq_with_retry(client, prompt, max_retries=5):
    """Retries on rate-limit errors with increasing wait times."""
    for attempt in range(max_retries):
        try:
            resp = client.chat.completions.create(
                model=MODEL,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.2,
            )
            return resp.choices[0].message.content
        except Exception as e:
            msg = str(e)
            is_retryable = "429" in msg or "rate_limit" in msg.lower() or "503" in msg
            if is_retryable and attempt < max_retries - 1:
                wait = 15 * (attempt + 1)
                print(f"    rate-limited, waiting {wait}s (attempt {attempt+1}/{max_retries})...")
                time.sleep(wait)
                continue
            raise


def research_app(tavily, client, app_name, category, hint_url):
    query = f"{app_name} API authentication developer documentation"
    search_result = tavily.search(
        query=query, search_depth="basic", max_results=5,
        include_raw_content=False,
    )
    snippets = "\n\n".join(
        f"URL: {r['url']}\nTitle: {r['title']}\nContent: {r['content']}"
        for r in search_result.get("results", [])
    )
    if not snippets:
        return None, "no_search_results"

    prompt = (
        f"App: {app_name}\nCategory: {category}\nHint: {hint_url}\n\n"
        f"Search results:\n{snippets}\n\n{SCHEMA_INSTRUCTIONS}"
    )
    raw = call_groq_with_retry(client, prompt).strip()
    raw = re.sub(r"^```json\s*|\s*```$", "", raw)

    try:
        return json.loads(raw), None
    except json.JSONDecodeError as e:
        return None, f"json_parse_error: {e} | raw={raw[:200]}"


def already_done(output_path):
    """Returns successful app names, and clears failed rows from the
    file so they get automatically retried on the next run."""
    if not Path(output_path).exists():
        return set()
    with open(output_path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    good_rows = [r for r in rows if "AGENT ERROR" not in r.get("agent_notes", "")]
    failed_count = len(rows) - len(good_rows)
    if failed_count:
        print(f"Clearing {failed_count} previously-failed rows so they get retried...")
        with open(output_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
            writer.writeheader()
            writer.writerows(good_rows)

    return {r["app_name"] for r in good_rows}


def main():
    tavily = TavilyClient(api_key=os.environ["TAVILY_API_KEY"])
    client = Groq(api_key=os.environ["GROQ_API_KEY"])

    done = already_done(OUTPUT_CSV)
    write_header = not Path(OUTPUT_CSV).exists()

    with open(OUTPUT_CSV, "a", newline="", encoding="utf-8") as out_f:
        writer = csv.DictWriter(out_f, fieldnames=FIELDNAMES)
        if write_header:
            writer.writeheader()

        with open(INPUT_CSV, newline="", encoding="utf-8") as in_f:
            apps = list(csv.DictReader(in_f))

        for i, row in enumerate(apps, 1):
            name = row["app_name"]
            if name in done:
                print(f"[{i}/{len(apps)}] skip: {name}")
                continue

            print(f"[{i}/{len(apps)}] researching: {name} ...")
            try:
                data, err = research_app(
                    tavily, client, name, row["category"], row["hint_url"]
                )
            except Exception as e:
                data, err = None, f"exception: {e}"

            record = {"app_name": name, "category": row["category"]}
            if data:
                record.update({k: data.get(k, "") for k in FIELDNAMES if k not in record})
            else:
                record.update({k: "" for k in FIELDNAMES if k not in record})
                record["confidence"] = "Low"
                record["agent_notes"] = f"AGENT ERROR: {err}"

            writer.writerow(record)
            out_f.flush()
            time.sleep(3)  # stay under 30 RPM comfortably

    print(f"\nDone. Results in {OUTPUT_CSV}")


if __name__ == "__main__":
    main()
