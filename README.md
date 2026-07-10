# Composio Take-Home — Research Agent

## What's in here
- `apps.csv` — the 100 apps from the brief, with category.
- `research_agent_free.py` — **USE THIS ONE.** Same agent, but built on
  two genuinely free services (no credit card anywhere): Tavily for
  search, Google Gemini (AI Studio) for extraction.
- `research_agent.py` — the paid-API version (Anthropic). Only use this
  if you already have Anthropic API billing set up; otherwise ignore it.
- `results_pass1_seed.csv` — 4 apps (Salesforce, HubSpot, Stripe,
  Pipedrive) already hand-researched and verified as a starting seed.
  Rename this to `results_pass1.csv` before running the agent, and it
  will skip these 4 and continue with the rest.
- `verify_sample.py` — samples ~18 apps from your results, lets you
  hand-check them against the real docs, and reports accuracy.

## Getting your two free keys (5 minutes, no card anywhere)
1. Go to **tavily.com** -> sign up with email -> copy your API key
   (starts with `tvly-`) from the dashboard.
2. Go to **aistudio.google.com** -> sign in with your normal Google
   account -> click "Get API key" -> "Create API key" -> copy it.

## Run order (this is your actual workflow, in order)

1. `pip install google-generativeai tavily-python`
2. `export TAVILY_API_KEY=tvly-your-key-here`
3. `export GOOGLE_API_KEY=your-gemini-key-here`
4. `cp results_pass1_seed.csv results_pass1.csv` (start from the 4
   already-verified rows instead of redoing them)
5. `python research_agent_free.py`
   - Takes a while (100 apps, ~1 web search call each). It writes to
     results_pass1.csv as it goes, and skips apps already done if you
     re-run it after a crash.
4. `python verify_sample.py --sample`
   - Creates verify_sheet.csv with a random, category-balanced sample.
5. Open verify_sheet.csv, and for each row, open the evidence_url and
   check if auth_method / self_serve / api_surface / mcp_exists /
   buildability_verdict are actually correct. Type "Correct" or "Wrong"
   in the matching human_verdict_ column. If wrong, note the real answer
   in human_notes.
6. `python verify_sample.py --score`
   - Prints your pass-1 accuracy, broken down by field, and lists every
     specific miss.
7. Look at the misses. Find the pattern in what the agent got wrong
   (e.g. "it kept confusing 'has an API' with 'self-serve API'").
   Fix that in the SYSTEM_PROMPT inside research_agent.py.
8. Re-run research_agent.py ONLY on the apps that were wrong or
   low-confidence (delete their rows from results_pass1.csv, or point
   the script at a smaller CSV of just those apps and merge the output
   into results_pass2.csv).
9. `python verify_sample.py --score --file results_pass2.csv`
   - Compare this % against step 6's % on the same sample apps. This
     before/after number is your verification proof for the case study.

## Notes for the write-up
- Every field the agent couldn't verify is marked "Unclear" rather than
  guessed — that's intentional, not a gap. Report those honestly.
- `agent_notes` on each row flags what the agent itself thought was
  ambiguous — use this to explain "where it needed a human" in the
  case study without having to re-derive it from scratch.
