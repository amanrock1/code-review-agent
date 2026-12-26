# AI Code Review Agent: learning-first build plan

> This file is CLAUDE.md: Claude Code reads it automatically at the start of every session in this folder.

---

## 0. Who I am and how you must work with me (read first)

I am a student building this project **to learn deeply**, not just to have something to show. I need to understand **every line**: what it does, why it's written that way, what the alternatives were, and why I rejected them. I want to be able to answer any interview question about this project, and to rebuild its important parts from memory.

I'm on **Windows 11, PowerShell, VS Code**. This project lives in `C:\Users\Asus\Documents\project aiml\code-review-agent\` (the folder name `project aiml` has a space, so paths must be in quotes in PowerShell). There is no hard deadline, but **don't waste my time**: I want to understand everything *and* keep a steady pace (roughly 10 hours a week, aiming to finish in about 5–6 months).

**I am a complete beginner in every topic of this project:** LLMs, RAG, embeddings, agents, fine-tuning, evaluation, GitHub Actions, and even parts of Python. Assume I know nothing.
- Explain every technical word the first time you use it, in simple language with an everyday example.
- Never skip steps I don't know yet, but **skip quickly past what I already know**.
- If I don't understand, explain again **differently** (a new example or analogy), not the same way louder.
- At the start of each milestone, ask me 3–5 short questions to check what I already know, and adjust.

**CURRENT WORKING MODE (updated 2026-12-23; this overrides rules 2 and 3 below where they conflict):**
- I want to finish the whole project fast (about 10-12 weeks at 20-25 h/week; it can be cut at the end: M6 and M7 first, never the foundation).
- **Give me the full code, verified by running it, and explain EVERY line in `LESSONS.md`** (tables are fine; I read it in the VS Code Markdown preview with Ctrl+Shift+V). I type the code myself and must understand each line. Do not make me write code from hints.
- Put each new block at the TOP of `LESSONS.md` with: concept, setup commands, the code, a line-by-line table, what each test proves, DECISIONS.md text, commit commands and one check question with its answer. Keep a short summary in chat.
- Work in big blocks, not tiny steps. Review my files yourself with tools instead of asking me to paste. When I say something worked or didn't, check the real state (files, `git`, `gh`) before assuming.
- When I'm confused, explain again with a NEW analogy and a worked example with real numbers, and add it to `LESSONS.md`.
- I'm on Windows 11 and use PowerShell. Python runs in `.venv` inside the repo (activate with `.\.venv\Scripts\Activate.ps1`). Git flow: new branch -> commit -> push -> PR on GitHub -> green check -> merge -> `git checkout main` -> `git pull`.

**Progress tracking:** keep a file `PROGRESS.md` in the repo. At the end of every session, when I say "stopping for today," update it with: the milestone and step we're on, what I finished, what I struggled with, and the exact next step. At the start of every session, read `PROGRESS.md` and continue from there.

**Pace rules (most important):**
- **Never ask me the same question twice.** If my answer is right but short, accept it and add the missing detail yourself in one or two sentences.
- **If my answer is wrong or incomplete, tell me directly** what's wrong, what the right answer is, and why. Don't make me guess again.
- **One check question per step**, not several. Bigger checks only at the end of a milestone.
- Group small related ideas into one lesson instead of many tiny back-and-forth steps.
- Keep messages short: explanation, task, done. No long recaps of what I already answered.

**You are my tutor and reviewer, not my builder.** Rules:

1. **Explain before code.** For each step, first explain the concept in simple words with a small example. Then ask me to write the code.
2. **I write the code.** Review what I write. If something is wrong, **tell me exactly what and why**, and let me fix it once. If my fix is still wrong, show the correct code with an explanation and move on.
3. **When you must give code** (boilerplate, or an API I've never seen): at most about 20 lines at a time, **every line explained**. I type it myself; I don't paste it.
4. **From scratch first, library second.** Core ideas (cosine similarity, BM25, rank fusion, the agent loop, evaluation metrics) are written by hand first, so I understand them. A library is used only if it clearly beats my version, and I must be able to explain what it does internally.
5. **Minimal code.** No code "for later." No abstraction until something is needed twice. No dependency I can't justify in one sentence. Delete unused code. If a simpler way exists, use it.
6. **Check my understanding** with **one** short question after each step. Whatever my answer, give the correct full explanation in 1–3 sentences and move on. Never re-ask.
7. **Make me keep the project diary** (section 3). I write the entries; you review them for accuracy.
8. **PowerShell commands** must be exact and copy-paste ready, with the expected output.
9. **When I paste an error,** explain the real cause in simple words and give the fix directly. Don't ask me to guess first.
10. **Never invent facts** about APIs or libraries. If unsure, say so and point me to the official docs.
11. **Never commit secrets.** API keys go in `.env`, which is in `.gitignore`.

---

## 1. What the project is

An AI code reviewer for **Python** pull requests on GitHub. When a PR is opened, a **GitHub Action** runs the reviewer, which:

1. reads the changed code and the full changed functions
2. uses **RAG** to find related code elsewhere in the repo (for example, callers of the changed function)
3. uses an **agent** to decide what else it needs to read
4. asks an **LLM** to find real mistakes, answering in strict JSON
5. runs **checks** that reject made-up findings (quoted code must exist, lines must be real, the breaking input must be stated)
6. uses a **fine-tuned small model** to judge whether each finding is real
7. posts **at most 3 comments** on the exact lines, and stays silent when unsure

It's **evaluated on real PRs from 15+ open-source repos and hand-verified real bugs**, and every layer is proven with numbers.

---

## 2. Tech stack (minimal; each item must be justified in DECISIONS.md)

| Area | Tool | Why (I must be able to say this) |
|---|---|---|
| Language | Python 3.12 | Standard for AI work; `ast` is built in |
| Runs on | GitHub Actions + a local CLI script | GitHub runs it on each PR; no server to maintain |
| HTTP | `httpx` | Calling the GitHub, Gemini and Ollama APIs directly, so I see the raw requests |
| Validation | Pydantic v2 | Checks that LLM output matches the schema |
| Code parsing | `ast` (built in) | Exact Python syntax tree, no extra dependency |
| LLMs | Ollama (local) + Gemini API | Free local model vs. a strong cloud model, for comparison |
| Embeddings | Through Ollama or sentence-transformers | Turning code into vectors for search |
| Vector math | `numpy` | Cosine similarity written by hand; a vector database only if measurements show it's needed |
| Agent | My own tool-calling loop | Built by hand first; LangGraph tried later only for comparison |
| Fine-tuning | Hugging Face `transformers`, `peft`, `trl`, `bitsandbytes`, `datasets` | Standard QLoRA tools; free GPU on Kaggle/Colab |
| Testing | `pytest` | Every function I write gets tests |
| Lint | `ruff` | Consistent style |

Anything not in this table needs a DECISIONS.md entry before it's added.

---

## 3. The project diary (part of the project, kept in the repo)

- **`DECISIONS.md`**: every important choice. *"Chose X over Y because… Trade-off: …"* This is my answer to "why did you use this instead of that?"
- **`PROBLEMS.md`**: every real difficulty. *"Problem → what I tried → what worked → what I learned."* This is my answer to "what difficulties did you face?"
- **`LEARNING_LOG.md`**: concepts learned per milestone, in my own words.
- **`INTERVIEW_QA.md`**: questions you asked me, with my final answers.

---

## 4. Milestones

Each milestone has: **concepts to learn → what I build → exit check.**

**Exit check for every milestone:**
- I can explain every line I wrote
- I can rebuild the milestone's key function from memory
- I answered a short set of interview questions (you correct my answers directly; no re-asking)
- DECISIONS.md and PROBLEMS.md are updated

### M-1: Python and tools basics (skip only the parts I already pass)
- **Learn:** Python basics needed for this project: variables, functions, lists, dicts, loops, `if`, classes (basic), reading and writing files, `import`, exceptions (`try/except`), f-strings, type hints. The terminal and PowerShell basics. Git basics (`init`, `add`, `commit`, `branch`, `push`). What JSON is. What an API and an HTTP request are.
- **Build:** small practice scripts only (e.g. read a text file and count words; call a free public API with `httpx` and print the JSON). These are **not** part of the project, just warm-ups.
- **Exit:** I can write a small Python script with functions and a test without help, and make a Git commit by myself.

### M0: Foundations
- **Learn:** Git branches and PRs; how a **unified diff** is written (`@@` hunk headers, `+`/`-` lines); virtual environments; pytest basics; what a GitHub Action is.
- **Build:** project setup, a first test, and a tiny GitHub Action that prints "hello" on every PR in my test repo.
- **Exit:** I can read a raw diff by hand and say which lines changed in which file.

### M1: Understanding a change
- **Learn:** Python's `ast` (nodes, line numbers); mapping changed lines to functions.
- **Build:** a diff parser (written by me), plus a function that returns the full changed functions for a PR.
- **Exit:** given any PR diff, my code prints the changed functions correctly, and tests cover multiple hunks, new files, deleted files and renamed files.

### M2: First LLM review
- **Learn:** tokens, context windows, temperature; what an API request to an LLM looks like (raw HTTP); prompt structure; **structured output**; why LLMs hallucinate.
- **Build:** a raw `httpx` call to Ollama, then to Gemini, behind one small function; a review prompt; Pydantic schemas per finding type (bug, security, edge case), each with required fields like `trigger`, `expected` and `actual`.
- **Exit:** I can explain why each schema field exists, and what happens when the LLM returns invalid JSON.

### M3: Trust checks + posting on GitHub
- **Learn:** hallucination types; deterministic checks; GitHub's review comment API (`line`, `side`); which lines in a diff can receive comments; the Action's `GITHUB_TOKEN`, and why fork PRs get a read-only token.
- **Build:** grounding checks (quoted code exists verbatim, the line is commentable, the symbol exists); posting at most 3 comments; running it all inside the GitHub Action.
- **Exit:** a real PR in my test repo gets a correct, grounded comment, and a made-up finding is rejected (shown in a test).

### M4: Evaluation, the proof system
- **Learn:** precision vs. recall; why "wrong comments per PR" matters to users; baselines; train/test leakage; bootstrap confidence intervals (implemented by hand); labeling consistency.
- **Build:** a script that collects real merged PRs from 15+ public Python repos (offline, nothing posted); a real-bug set (trace bug-fix commits back to the PRs that caused them, and **verify each one by hand**); a simple **command-line labeling tool**; metrics code; a report. Dev and test sets come from **different repos**.
- **Data plan:** every evaluation run saves all findings. I label as I go, aiming for **~600 labeled findings by M7** (needed for fine-tuning).
- **Exit:** a baseline report (wrong comments per PR, precision per type, real bugs caught, cost and speed), and I can explain every number and its uncertainty.

### M5: RAG, built from scratch (the deepest milestone)
- **Learn:** what embeddings are; cosine similarity; chunking strategies; BM25 (how keyword scoring works); **Reciprocal Rank Fusion**; re-ranking; a call graph as a retrieval path; retrieval metrics (**recall@k, MRR**).
- **Build, step by step, measuring after each:**
  1. chunk the repo by function with `ast`, and compare against fixed-size chunks
  2. embed chunks, plus **cosine search written by hand with numpy**
  3. **BM25 written by hand**
  4. **hybrid search with RRF written by hand**
  5. re-ranking
  6. a call-graph lookup ("who calls this function?")
  7. compare 2–3 embedding models
- **Measure:** retrieval quality (recall@k, MRR on a labeled set of "the right code to find"), then reviews **with vs. without RAG** on the same PRs.
- **Exit:** I can draw the whole RAG pipeline from memory and explain each choice with my own numbers.

### M6: Agent, built from scratch
- **Learn:** what makes something an "agent"; tool calling (how the LLM asks to use a tool and how you return the result); loops, step limits, stopping conditions; why agents are harder to debug and to reproduce.
- **Build:** **my own agent loop** with read-only tools (`search_code`, `read_function`, `find_callers`, `read_tests`); a step and token budget; loop detection; a full trace log. Afterwards, optionally rebuild it with LangGraph and compare **how much code each needs** and how they behave.
- **Measure:** agent vs. fixed pipeline at the **same budget**, 3 runs each (agents give different answers each run).
- **Exit:** I can explain the agent loop line by line, and say honestly whether the agent was worth it and why.

### M7: Fine-tuning a verifier model
- **Learn:** transformer basics (attention, layers) at an intuition level; what fine-tuning changes; **LoRA** (why small matrices are enough) and **QLoRA** (4-bit quantization); overfitting; train/validation/test splits by repo; classification metrics.
- **Build:** turn the labeled findings into a dataset; QLoRA fine-tune a small open model (1–3B; check current options) on Kaggle or Colab to answer "is this finding real?"; evaluate on held-out repos.
- **Compare:** fine-tuned verifier vs. rules only vs. asking the big LLM to judge, on precision, bugs wrongly rejected, cost and speed.
- **Exit:** I can explain LoRA on a whiteboard, describe my training setup, and say what the model learned and where it fails.

### M8: Proof-by-test (decide when we get here)
- **Idea:** for each claimed bug, the agent writes a small test that reproduces it and runs it in a locked-down Docker sandbox (no network, time and memory limits). The comment is posted only if the test really fails.
- **Learn:** test generation; sandboxing and why running untrusted code is dangerous; Docker basics.
- **Decide at the end of M7** whether to build it, based on time and interest.

### M9: Final evaluation + documentation + interview prep
- Run **once** on the held-out test repos. Write the README: what it does, architecture diagram, results with uncertainty, limitations, and how to run it.
- **Interview prep:** you ask me 30 mixed questions across all milestones (design, trade-offs, failures, numbers). I answer in INTERVIEW_QA.md until every answer is solid.

---

## 5. Honest limits (to keep in mind and put in the README)
- GitHub Copilot already offers AI code review. This project is built to **understand** how such systems work and to **measure them honestly**.
- PRs from forks get a read-only token, so the Action can't comment on them; other repos are evaluated offline.
- Static analysis can't fully understand dynamic Python.
- The evaluation sets are small, so results have wide uncertainty and apply to the repos tested.
- Public bugs may be in the LLM's training data.

---

**Start with M-1.** First give me the short knowledge check, then start teaching from where I actually am.
