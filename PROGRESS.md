# PROGRESS

Last updated: 2026-12-23 (end of session 2). Read this first at the start of every session.

## Where we are
**M0 and M1 are finished and merged. M2 Block A (raw Ollama call, `reviewer/llm.py`) WORKS and is committed locally on `llm-call` (PR not merged yet). M2 Block B (Pydantic structured output) is written in `LESSONS.md` and verified (9 tests pass; live run on `gemma3:1b` works but the 1B model finds nothing with a strict prompt and hallucinates with a loose one). Next: user closes Block A (PR + merge), then types Block B. Then Block C: Gemini behind the same function, compare models.**
(The numbered list below is the older Block A list; the top of `LESSONS.md` is the source of truth for what to do next. Ollama quirk: after an auto-update the server can be down for a while; start the Ollama app or leave `ollama serve` running; `qwen2.5-coder:3b` download keeps dropping, retry `ollama pull`.)
Current branch: `llm-call` (created from up-to-date `main`, nothing committed on it yet except this file and CLAUDE.md edits).

## Finished
- **M-1:** Python basics, pytest, venv, file reading, `httpx` API call (practice code is in `..\m1-practice`, not in this repo). Not part of the project.
- **M0:** repo on GitHub (`amanrock1/code-review-agent`), `.gitignore`, hello GitHub Action (`.github/workflows/hello.yml`, runs on every PR, green), the branch -> commit -> push -> PR -> merge routine (PRs #2, #3, #4 merged).
- **M1 Block A:** `reviewer/diff_parser.py` `parse_diff()` (new-file line numbers of added lines per file) + 6 tests.
- **M1 Block B:** `reviewer/functions.py` `changed_functions()` and `functions_in_diff()` (uses `ast`, innermost function) + 7 tests. 13 tests pass.
- `DECISIONS.md`: hand-written parser vs `unidiff`; `ast` for finding functions.
- M2 knowledge check answered (LLM predicts next token; token = piece of text; temperature = randomness; hallucination explained to them).

## What was hard
- Counting lines in a diff: the "finger" (`new_line`) idea needed 3 explanations. The version that worked: "a diff is a recipe for building the new file; kept and new lines get a number, deleted lines do not." See `LESSONS.md`, "From zero".
- Forgetting to save files (pytest saw an empty file); a file created in the wrong place so no PR button; a merge conflict because `hello.yml` was also created on GitHub's web editor.
- Honest background: they built a hackathon project with Ollama using AI and know the terms but not the mechanics. Treat LLM topics as new.

## Exact next steps (in this order)
1. `ollama list` and check which models are downloaded. If none: `ollama pull qwen2.5-coder:3b` (or another small model from ollama.com/library).
2. `.\.venv\Scripts\Activate.ps1`, then `python -m pip install httpx`.
3. Type `reviewer/llm.py` (`ask_ollama`), exactly as in `LESSONS.md` section "M2, Block A". Test it with the one-line `python -c` command from the file. NOTE: I have not run the Ollama request against this machine yet; if a field name is wrong, fix it from https://github.com/ollama/ollama/blob/main/docs/api.md.
4. Ask the model to review the buggy `discount` function (command in `LESSONS.md`) and look at the free-text answer.
5. Add the DECISIONS.md entry (raw `httpx` instead of an SDK), commit on `llm-call`, PR, merge.
6. **M2 Block B (next block, not written yet):** system prompt + strict JSON output + Pydantic schemas (bug / security / edge case, with `trigger`, `expected`, `actual`) + what happens on invalid JSON + the same call for Gemini behind one function.

## Plan and pace
- Target: whole plan in about 10-12 weeks at 20-25 h/week (user wants it fast, "1-2 months" is the stretch goal). If time runs out, cut the end (M6 agent, M7 fine-tuning), never the foundation.
- Milestones left: M2, M3 (first end-to-end reviewer, about 6-8 weeks in), M4 evaluation, M5 RAG, M6 agent, M7 fine-tuning, M8 optional, M9.

## Not started
`PROBLEMS.md`, `LEARNING_LOG.md`, `INTERVIEW_QA.md` (the student writes these; good first PROBLEMS entries: unsaved file / pytest collected 0 items; PR conflict on `hello.yml`; "finger" counting confusion).
