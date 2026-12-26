# LESSONS: steps and explanations to look back at

Newest block first. Every new block of instructions gets added here.
All paths are in quotes because the folder name `project aiml` has a space.

---

## M2, Block B: strict JSON answers with Pydantic (CURRENT)

### First: close Block A (your `llm-call` branch)
Block A works (your `try_review.py` run returned an answer). Your commit `Add raw Ollama call` exists locally. Now:
```powershell
Remove-Item try_review.py
git status --short
```
Expected: `CLAUDE.md` and `PROGRESS.md` listed as modified (those are the saved notes). Then:
```powershell
git add CLAUDE.md PROGRESS.md LESSONS.md DECISIONS.md
git commit -m "Save notes"
git push -u origin llm-call
```
On GitHub: open the PR for `llm-call`, wait for the green check, **Merge**. Then:
```powershell
git checkout main
git pull
git checkout -b structured-review
python -m pip install pydantic
```
Expected: the last line ends with `Successfully installed ... pydantic-2...`.

Notes from your last run: `Ctrl+C` (the `KeyboardInterrupt`) happened because the first call after a restart waits for the model to load; just be patient the first time. And `ollama serve` saying `Only one usage of each socket address` meant Ollama was already running, which is fine. Also: your answer differed from mine for the same prompt even though temperature is 0. Temperature 0 makes answers MOSTLY repeatable, not guaranteed identical (small numeric differences between runs). Keep this in mind for M4: we measure over many cases, never trust one run.

### Goal
Block A returned free text. A program cannot reliably read "1. Integer Division: ...". We need the model to answer in a fixed shape (JSON), and we need to check that shape in code.

### Concepts
- **Structured output:** asking the model for JSON with exact field names instead of free text.
- **JSON schema:** a description of the allowed shape ("an object with a list called `findings`; each finding has these fields of these types"). Ollama accepts a schema in the request's `format` field and then only lets the model produce text that fits it. That guarantees valid JSON of the right SHAPE. It does NOT guarantee the content is true.
- **Pydantic:** a library where you describe the shape as a Python class. It then checks incoming data against that class. Wrong or missing data raises a `ValidationError` instead of silently passing bad data deeper into the program. Analogy: a bouncer with a guest list.
- **Why each field of a finding exists** (this is the M2 exit question):

| Field | Why it exists |
|---|---|
| `type` | `bug`, `security` or `edge_case`. `Literal[...]` means only those three words are accepted, so the model cannot invent categories. |
| `line` | Where the GitHub comment will go. In M3 we check this line really can receive a comment. |
| `quote` | The offending code, copied exactly. In M3 we check the quote really appears in the code; a made-up quote means a made-up finding. |
| `trigger` | A concrete input that breaks the code. Forces a specific, testable claim instead of "might be a problem". |
| `expected` | What the code should do for that input. |
| `actual` | What it really does. If `expected` and `actual` are the same or vague, the finding is junk. |

- **One `Finding` model, not three:** bug, security and edge case have the same fields today, so one class with a `type` field is enough. We split it only if their fields start to differ (rule: no abstraction before it is needed).

### Files to type

**1. Replace `reviewer/llm.py`** (adds an optional `system` message, an optional `schema`, and a clear error when Ollama is off):
```python
import httpx

OLLAMA_URL = "http://localhost:11434/api/chat"


def ask_ollama(
    prompt: str,
    model: str = "gemma3:1b",
    system: str | None = None,
    schema: dict | None = None,
) -> str:
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    payload = {
        "model": model,
        "messages": messages,
        "stream": False,
        "options": {"temperature": 0},
    }
    if schema:
        payload["format"] = schema

    try:
        response = httpx.post(OLLAMA_URL, json=payload, timeout=120)
    except httpx.ConnectError:
        raise RuntimeError("Cannot reach Ollama at " + OLLAMA_URL + ". Is it running?") from None
    response.raise_for_status()
    return response.json()["message"]["content"]
```
| Line | Meaning |
|---|---|
| `system: str \| None = None` | A new optional input. `str \| None` means "text or nothing"; `= None` means "nothing unless the caller gives it". Old calls without it still work. |
| `schema: dict \| None = None` | Optional JSON schema (a dict). |
| `messages = []` | Start an empty list of messages. |
| `if system:` | True when `system` is not None and not empty. |
| `messages.append({"role": "system", ...})` | The standing instructions go FIRST. |
| `messages.append({"role": "user", ...})` | Then the actual request. |
| `if schema: payload["format"] = schema` | Adds a new key to the dict only when a schema was given. `format` is Ollama's field for structured output. |
| `try: response = httpx.post(...)` | Try the request. |
| `except httpx.ConnectError:` | If the connection is refused (Ollama off, the error you saw), run this instead of crashing with 50 lines. |
| `raise RuntimeError("Cannot reach ... Is it running?") from None` | Raise a short, clear error. `from None` hides the long original traceback. |
| `response.raise_for_status()` / `return ...` | Same as before. |

**2. New file `reviewer/review.py`:**
```python
from typing import Callable, Literal

from pydantic import BaseModel, Field, ValidationError

from reviewer.llm import ask_ollama


class Finding(BaseModel):
    type: Literal["bug", "security", "edge_case"]
    line: int
    quote: str = Field(min_length=1)
    trigger: str = Field(min_length=1)
    expected: str = Field(min_length=1)
    actual: str = Field(min_length=1)


class Review(BaseModel):
    findings: list[Finding]


SYSTEM_PROMPT = """You are a strict Python code reviewer.
Report ONLY real defects that make the code give a wrong result or crash.
Every finding must name a concrete input (trigger) that breaks the code, what the code should do (expected) and what it really does (actual).
Do NOT report style, naming, missing docstrings, missing type hints, or missing input validation.
Each line of the code is prefixed with its line number and a colon. In "line" give that number. In "quote" copy the offending code exactly, WITHOUT the number prefix.
If you find no real defect, answer {"findings": []}."""


def number_lines(code: str, start: int) -> str:
    lines = code.splitlines()
    return "\n".join(f"{start + i}: {text}" for i, text in enumerate(lines))


def parse_review(text: str) -> Review:
    return Review.model_validate_json(text)


def review_function(
    code: str,
    start_line: int,
    ask: Callable[..., str] = ask_ollama,
    attempts: int = 2,
) -> Review:
    prompt = number_lines(code, start_line)
    schema = Review.model_json_schema()
    for _ in range(attempts):
        answer = ask(prompt, system=SYSTEM_PROMPT, schema=schema)
        try:
            return parse_review(answer)
        except ValidationError:
            continue
    return Review(findings=[])
```
| Line | Meaning |
|---|---|
| `from typing import Callable, Literal` | `Literal` = "only these exact values". `Callable` = the type hint for "a function". |
| `from pydantic import BaseModel, Field, ValidationError` | The three Pydantic pieces we use. |
| `class Finding(BaseModel):` | A class describing one finding. Inheriting from `BaseModel` gives it automatic checking. |
| `type: Literal["bug", "security", "edge_case"]` | Field `type`; only these three words are allowed. |
| `line: int` | Must be a whole number. |
| `quote: str = Field(min_length=1)` | Must be text AND at least 1 character, so an empty string is rejected. Same for `trigger`, `expected`, `actual`. |
| `class Review(BaseModel): findings: list[Finding]` | The whole answer: an object with one key, `findings`, a list of `Finding`s (possibly empty). |
| `SYSTEM_PROMPT = """..."""` | The standing instructions. The key rules: only real defects, each with a concrete trigger, no style comments, copy the code exactly, and an empty list is a valid answer ("stay silent when unsure" from the project plan). |
| `def number_lines(code, start):` | Puts real line numbers in front of the code so the model can report them. |
| `lines = code.splitlines()` | The code as a list of lines. |
| `f"{start + i}: {text}"` | An f-string: the line number, a colon, then the text. `start + i` is the real file line number. |
| `for i, text in enumerate(lines)` | `enumerate` gives a counter `i` (0, 1, 2, ...) together with each item. |
| `"\n".join(... for ... in ...)` | Builds all the numbered lines and glues them with newlines. |
| `def parse_review(text) -> Review:` | Turns the model's text into a checked `Review`. |
| `Review.model_validate_json(text)` | Pydantic: parse this JSON text AND check it against the class. Raises `ValidationError` if the text is not JSON, a field is missing or the wrong type, or `type` is not one of the three words. |
| `ask: Callable[..., str] = ask_ollama` | The function used to talk to the model is a PARAMETER, defaulting to the real one. Tests pass a fake, so they need no Ollama. |
| `attempts: int = 2` | One retry. |
| `schema = Review.model_json_schema()` | Pydantic writes the JSON schema of our class for us. We send it to Ollama in `format`. One definition, used for generating AND checking. |
| `for _ in range(attempts):` | Repeat up to 2 times. `_` is a throwaway name: we do not need the counter. |
| `answer = ask(prompt, system=SYSTEM_PROMPT, schema=schema)` | Call the model. |
| `try: return parse_review(answer)` | If valid, return immediately. |
| `except ValidationError: continue` | If invalid, go to the next attempt. |
| `return Review(findings=[])` | After 2 failures, give up with an EMPTY review. When unsure, say nothing. A wrong comment costs more than a missing one. |

**3. New file `tests/test_review.py`:**
```python
import pytest
from pydantic import ValidationError

from reviewer.review import Review, number_lines, parse_review, review_function

GOOD = """{"findings": [{"type": "bug", "line": 11, "quote": "price * percent // 100",
"trigger": "price=9.99, percent=15", "expected": "8.4915", "actual": "8.99"}]}"""


def test_number_lines():
    assert number_lines("a\nb", 8) == "8: a\n9: b"


def test_parse_valid_review():
    review = parse_review(GOOD)
    assert review.findings[0].line == 11
    assert review.findings[0].type == "bug"


def test_parse_empty_findings_is_valid():
    assert parse_review('{"findings": []}') == Review(findings=[])


def test_not_json_is_rejected():
    with pytest.raises(ValidationError):
        parse_review("here are some bugs: ...")


def test_missing_field_is_rejected():
    with pytest.raises(ValidationError):
        parse_review('{"findings": [{"type": "bug", "line": 1}]}')


def test_unknown_type_is_rejected():
    bad = GOOD.replace('"bug"', '"style"')
    with pytest.raises(ValidationError):
        parse_review(bad)


def test_empty_trigger_is_rejected():
    bad = GOOD.replace('"price=9.99, percent=15"', '""')
    with pytest.raises(ValidationError):
        parse_review(bad)


def test_retry_after_invalid_json():
    answers = iter(["not json", GOOD])

    def fake_ask(prompt, system=None, schema=None):
        return next(answers)

    review = review_function("code", 1, ask=fake_ask)
    assert len(review.findings) == 1


def test_gives_up_after_two_invalid_answers():
    def fake_ask(prompt, system=None, schema=None):
        return "still not json"

    assert review_function("code", 1, ask=fake_ask) == Review(findings=[])
```
| Test | What it proves |
|---|---|
| `test_number_lines` | Numbering starts at the real file line (8, 9), not at 1. |
| `test_parse_valid_review` | A correct answer becomes a `Review` whose fields we can read (`review.findings[0].line`). |
| `test_parse_empty_findings_is_valid` | "Nothing found" is a legal answer, not an error. |
| `test_not_json_is_rejected` | Plain prose raises `ValidationError`. `pytest.raises(X)` means "this block must raise X, or the test fails". |
| `test_missing_field_is_rejected` | A finding without `quote`, `trigger` and so on is refused. |
| `test_unknown_type_is_rejected` | `"style"` is not one of the three allowed types. `GOOD.replace(...)` makes a broken copy of the good answer. |
| `test_empty_trigger_is_rejected` | `min_length=1` works: an empty trigger is refused. |
| `test_retry_after_invalid_json` | `iter([...])` plus `next(...)` hands out the answers one by one: the first call returns junk, the second a good answer. The fake function replaces the real model. The result must be the good finding. |
| `test_gives_up_after_two_invalid_answers` | Two junk answers end in an empty `Review`, not a crash. |

The example in `GOOD` is accurate: `9.99 * 15 // 100` is `1.0` (floor division), so the code returns `9.99 - 1.0 = 8.99`, while the intended result is `9.99 - 1.4985 = 8.4915`.

Run `python -m pytest`. Expected: `22 passed` (13 old + 9 new). I ran this exact code: 9 passed.

### Run it for real
Create/replace `try_review.py` (throwaway, do not commit):
```python
from reviewer.review import review_function

CODE = '''def discount(price, percent):
    if percent > 100:
        raise ValueError("percent too big")
    return price - price * percent // 100'''

print(review_function(CODE, 8))
```
Run `python try_review.py`.

### What I got, honestly (live, `gemma3:1b`)
- With my strict prompt, the output was always valid JSON of the right shape (so the schema in `format` works on your Ollama), but it was `findings=[]` for ALL of: the `//` bug, `sum(nums) / len(nums)` on an empty list, `items[len(items)]` and an SQL string concatenation. It stayed silent even on real bugs.
- With a looser prompt ("look for bugs"), it did report findings, but they were mostly junk: `quote` held a sentence instead of code, the clean `total()` function was flagged with `expected: '0', actual: '0'`, and `items[len(items)]` was described with a wrong `actual` (it really raises `IndexError`).

This is a real, useful result:
1. A strict prompt on a tiny model gives silence (it misses real bugs).
2. A loose prompt gives confident nonsense (hallucinations).
3. The schema fixes the SHAPE only. The M3 checks (is the `quote` really in the code? are `expected` and `actual` different?) are exactly what would catch the junk above.
4. A bigger model will do better. That is why Block C adds Gemini behind the same function, and why `qwen2.5-coder:3b` is worth finishing downloading.

### Add to DECISIONS.md
```markdown
## Structured output: Pydantic models + Ollama JSON schema instead of parsing free text
Chose to ask the model for JSON that matches a Pydantic schema (sent in Ollama's `format` field) and to validate every answer. Free text cannot be turned into a comment on an exact line.
Trade-off: the schema only guarantees the shape, not that the content is true; a small model may also answer `findings=[]` too often.

## One `Finding` model with a `type` field instead of three classes
Bug, security and edge-case findings share the same fields today (type, line, quote, trigger, expected, actual), so three classes would be duplication. Split later if the fields diverge.

## Invalid model output: retry once, then return an empty review
After two answers that fail validation we return no findings rather than guess. A wrong comment costs the user's trust; a missing one costs little.
```

### Commit
```powershell
git add reviewer/llm.py reviewer/review.py tests/test_review.py DECISIONS.md LESSONS.md
git commit -m "Structured review output with Pydantic"
git push -u origin structured-review
```
Then PR, green check, merge, `git checkout main`, `git pull`.

### Check question
What happens when the LLM returns invalid JSON, and why is an empty review the right last resort?
(Answer: Pydantic raises `ValidationError`; we retry once because model output can vary; after two failures we return `Review(findings=[])`. Posting nothing is better than posting something unchecked, because a wrong comment erodes trust far more than a missed one.)

### Next: Block C
Gemini behind the same `ask` function (needs an API key stored in `.env`, never committed), then compare `gemma3:1b`, `qwen2.5-coder:3b` and Gemini on the same snippets.

---

## M2, Block A: talking to an LLM with a raw HTTP call (done after you merge it)

### Finish M1 first (3 minutes)
Your state: PR #3 (`diff-parser`) is still open, and `changed-functions` is pushed but has no PR yet. `LESSONS.md` also has uncommitted edits. In order:
```powershell
cd "C:\Users\Asus\Documents\project aiml\code-review-agent"
git add LESSONS.md
git commit -m "Update lessons"
git push
```
1. On GitHub merge **PR #3** (`diff-parser`) first: open it, wait for the green check, **Merge pull request**.
2. Open a PR for `changed-functions` (**Compare & pull request**), green check, **Merge**.
3. Back in the terminal:
```powershell
git checkout main
git pull
git checkout -b llm-call
```
Expected from `git pull`: it lists `reviewer/diff_parser.py`, `reviewer/functions.py` and both test files. M1 is then finished.

### M2 knowledge check (answer in one line each, a guess is fine)
1. What do you think an LLM does when you send it text? What does it produce?
2. What is a "token"? 
3. What does "temperature" do, if you have seen that word?
4. Why might an LLM say something that is false but sounds confident?

### Concepts (short version)
- **LLM (large language model):** a program that reads text and predicts what text should come next, one small piece at a time. Analogy: phone autocomplete, but trained on a huge amount of text, so its guesses are good enough to write code and explanations.
- **Token:** the small piece of text a model reads and writes. A token is a word or part of a word. Rule of thumb: about 4 characters of English, so 100 tokens is roughly 75 words. Costs and limits are counted in tokens.
- **Context window:** the most tokens a model can handle in one go (your prompt plus its answer together). Too long a prompt and the model cannot read it all. This is why we send one changed function, not the whole repo.
- **Temperature:** how adventurous the next-token choice is. 0 means "always pick the most likely token" (repeatable, best for reviewing code). Higher values mean more random, more creative.
- **Prompt and messages:** you send a list of messages, each with a `role`: `system` (standing instructions: "you are a strict code reviewer"), `user` (your request), `assistant` (the model's earlier replies).
- **Hallucination:** the model states something false confidently, because it predicts plausible text, it does not look facts up. This is the main enemy of the whole project (M3 builds checks against it).
- **Ollama:** a program that runs open models on your own computer and offers a small web server at `http://localhost:11434`. Our Python code talks to it with the same kind of HTTP request as the GitHub API call you made in M-1.

### Setup
1. Start the **Ollama** app from the Windows Start menu (it runs in the system tray). Check the server is up:
   ```powershell
   Invoke-RestMethod http://localhost:11434
   ```
   Expected: `Ollama is running`.
2. Download a small model (a few GB, once). `qwen2.5-coder:3b` is a small model trained for code. Other options are at https://ollama.com/library; pick a different small one if your computer is slow or short on disk.
   ```powershell
   ollama pull qwen2.5-coder:3b
   ollama list
   ```
   Expected: the model name appears in the list.
3. Install the HTTP library in the project's venv:
   ```powershell
   .\.venv\Scripts\Activate.ps1
   python -m pip install httpx
   ```
   Expected: ends with `Successfully installed ... httpx-...`.

### What the request looks like (raw HTTP, no library magic)
You send a `POST` to `http://localhost:11434/api/chat` with a JSON body:
```json
{
  "model": "qwen2.5-coder:3b",
  "messages": [{"role": "user", "content": "Say hi in 5 words"}],
  "stream": false,
  "options": {"temperature": 0}
}
```
The reply is JSON too. The part we need is `message.content`, the model's text.
(`"stream": false` means "send the whole answer at once", not word by word.)
Official reference: https://github.com/ollama/ollama/blob/main/docs/api.md. I have not run this against your Ollama yet (it was not running when I checked), so if a field name differs, the error will say so and we fix it from the docs.

### File to type: `reviewer/llm.py`
```python
import httpx

OLLAMA_URL = "http://localhost:11434/api/chat"


def ask_ollama(prompt: str, model: str = "qwen2.5-coder:3b") -> str:
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
        "options": {"temperature": 0},
    }
    response = httpx.post(OLLAMA_URL, json=payload, timeout=120)
    response.raise_for_status()
    return response.json()["message"]["content"]
```
| Line | Meaning |
|---|---|
| `import httpx` | The HTTP library you used in M-1. |
| `OLLAMA_URL = "..."` | The address of the chat endpoint. CAPITALS by convention: a constant that never changes. |
| `def ask_ollama(prompt: str, model: str = "qwen2.5-coder:3b") -> str:` | Takes the text to send and (optionally) a model name, a default argument like `min_len=4` in M-1. Returns the model's answer as text. |
| `payload = {...}` | The JSON body, built as a Python dict. |
| `"messages": [{"role": "user", "content": prompt}]` | A list with one message from the user. Later we add a `system` message here. |
| `"stream": False` | Python's `False` becomes JSON `false`: give the whole answer at once. |
| `"options": {"temperature": 0}` | Temperature 0: the most predictable answers. |
| `response = httpx.post(OLLAMA_URL, json=payload, timeout=120)` | Sends a POST. `json=payload` turns the dict into JSON text and adds the header saying it is JSON. `timeout=120` waits up to 120 seconds: httpx's default is 5 seconds, far too short for a model that is thinking. |
| `response.raise_for_status()` | Raises an error for 404, 500 etc. (as in M-1) instead of silently carrying on. |
| `return response.json()["message"]["content"]` | `.json()` turns the reply into a dict; then pick the `message`, then its `content`. |

Try it:
```powershell
python -c "from reviewer.llm import ask_ollama; print(ask_ollama('Say hi in 5 words'))"
```
Expected: a short greeting (the first call is slow while the model loads into memory).

### Put M1 and M2 together by hand (USE THIS FILE VERSION, not the one-liner below it)
PowerShell mangles the quote marks inside a long `python -c "..."` one-liner (you got `SyntaxError: unterminated string literal`). A small file avoids the problem. Create **`try_review.py`** in the repo root (a throwaway file: do NOT commit it, delete it afterwards):
```python
from reviewer.llm import ask_ollama

CODE = '''def discount(price, percent):
    if percent > 100:
        raise ValueError("percent too big")
    return price - price * percent // 100
'''

question = "Find real bugs in this Python function. Be brief.\n\n" + CODE
print(ask_ollama(question))
```
| Line | Meaning |
|---|---|
| `from reviewer.llm import ask_ollama` | Reuse the function from `llm.py`. |
| `CODE = '''...'''` | Triple single quotes make a multi-line string, and double quotes inside it need no escaping. This is the function we want reviewed. |
| `question = "..." + CODE` | The instruction, two newlines (`\n\n`), then the code, joined with `+`. |
| `print(ask_ollama(question))` | Send it and show the answer. |

Run it from the repo root: `python try_review.py`

**What I got with `gemma3:1b`:** it did point at `// 100` (integer division truncates), which is the real bug. But it also listed "no docstring" and "no return type" as bugs, and "does not validate input", which are not bugs. A small model mixes one real finding with noise. This is exactly why the project has strict output rules and checks.

Old one-liner version (breaks in PowerShell, kept for reference):
```powershell
python -c "from reviewer.llm import ask_ollama; code = 'def discount(price, percent):\n    if percent > 100:\n        raise ValueError(\"percent too big\")\n    return price - price * percent // 100'; print(ask_ollama('Find real bugs in this Python function. Be brief.\n\n' + code))"
```
Read the answer. Did it notice `//`? Run it twice. With temperature 0 you should get the same answer; without it, answers would vary.

**What you will see, and why it matters:** the answer is free-form text. It may or may not mention the bug, and it may invent problems that are not there. We cannot feed free text into a program that must post on exact lines. Next block fixes that: ask for strict JSON and validate it with Pydantic.

### Add to DECISIONS.md
```markdown
## LLM calls: raw `httpx` instead of an SDK (ollama / google-genai packages)
Chose raw HTTP requests so I can see exactly what is sent and received, and so one small function can wrap both Ollama and Gemini.
Trade-off: I write retries, error handling and response parsing myself, which an SDK would give me.
```

### Commit
```powershell
git add reviewer/llm.py DECISIONS.md LESSONS.md
git commit -m "Add raw Ollama call"
git push -u origin llm-call
```
Then PR, green check, merge (same routine).

### Check question
Why do we set temperature to 0 for code review? (Answer: we want the same input to give the same answer, so results are repeatable and measurable in M4. Creativity is not wanted when judging code.)

---

## M1, Block B: from changed lines to full changed functions (done after you merge it)

### First: finish Block A
```powershell
Remove-Item real.diff
```
Block A is already pushed on branch `diff-parser`. On GitHub open the PR (**Compare & pull request**), wait for the green `hello` check, **Merge pull request**. Then:
```powershell
git checkout main
git pull
git checkout -b changed-functions
```
(Your parser printed `{'PROGRESS.md': [3]}` for the real PR #2 diff. That is correct: one line was added, new-file line 3.)

### Goal
Block A told us WHICH LINES changed. The reviewer also needs the WHOLE FUNCTION around each changed line, because the LLM cannot judge `x = 1` without seeing the function it lives in.

### A concrete example (run with the real code)
`shop.py` after the PR:
```python
def total(prices):                                   # line 1
    result = 0
    for p in prices:
        result += p
    return result                                    # line 5


def discount(price, percent):                        # line 8
    if percent > 100:                                # line 9
        raise ValueError("percent too big")          # line 10  changed
    return price - price * percent // 100            # line 11  changed ("/" became "//")


def greet(name):                                     # line 14
    return "Hi " + name
```
The PR's diff:
```
@@ -8,4 +8,4 @@
 def discount(price, percent):
     if percent > 100:
-        raise ValueError("too big")
-    return price - price * percent / 100
+        raise ValueError("percent too big")
+    return price - price * percent // 100
```
- **Block A** (`parse_diff`) turns the diff text into `{'shop.py': [10, 11]}`. Two numbers: not enough to review anything.
- **Block B** (`functions_in_diff`) opens `shop.py`, asks `ast` where each function starts and ends, and finds lines 10 and 11 are inside `discount` (lines 8 to 11). It returns the name `discount`, the range `8 11`, and the full text:
  ```
  def discount(price, percent):
      if percent > 100:
          raise ValueError("percent too big")
      return price - price * percent // 100
  ```
- `total` and `greet` are NOT returned: nothing in them changed.

**Why it matters:** the LLM will read this function text. Seeing only `// 100` on one line, it cannot tell what the code should do. Seeing the whole function, it can notice that `//` is integer division and rounds the discount down, which is probably a bug.

Pipeline so far: diff text -> changed line numbers (Block A) -> whole changed functions (Block B) -> send to the LLM (M2).

### New concepts

**AST (Abstract Syntax Tree).** When Python runs your code, it first turns the text into a tree of parts: a file contains functions, a function contains statements, a statement contains expressions. Analogy: the table of contents of a book (parts > chapters > sections), but for code. Python's built-in `ast` module gives us this tree, so we can ask "which function spans lines 3 to 5?" without guessing from the text.

**Nodes and line numbers.** Every function in the tree is a node of type `ast.FunctionDef` (or `ast.AsyncFunctionDef` for `async def`). It has:
- `node.name`: the function's name
- `node.lineno`: the line where it starts (the `def` line)
- `node.end_lineno`: the line where it ends

So "line N is inside function f" means `f.lineno <= N <= f.end_lineno`. (Python lets you chain comparisons like that.)

**Methods and nested functions.** A method inside a class is also a `FunctionDef`. A function defined inside another function is also a `FunctionDef`, so one changed line can sit inside TWO functions. We choose the **innermost** one (the one that starts latest), because it is the most specific code the change belongs to.

### What you write

**File 1: `reviewer/functions.py`** (type it yourself)
```python
import ast
from pathlib import Path

from reviewer.diff_parser import parse_diff


def changed_functions(source: str, changed_lines: list[int]) -> list[tuple[str, int, int, str]]:
    tree = ast.parse(source)
    functions = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            functions.append(node)

    found = {}
    for n in changed_lines:
        best = None
        for f in functions:
            if f.lineno <= n <= f.end_lineno:
                if best is None or f.lineno > best.lineno:
                    best = f
        if best is not None:
            found[best.lineno] = best

    lines = source.splitlines()
    result = []
    for start in sorted(found):
        f = found[start]
        text = "\n".join(lines[f.lineno - 1 : f.end_lineno])
        result.append((f.name, f.lineno, f.end_lineno, text))
    return result


def functions_in_diff(diff_text: str, repo_dir: str) -> dict[str, list[tuple[str, int, int, str]]]:
    result = {}
    for path, lines in parse_diff(diff_text).items():
        if path.endswith(".py"):
            source = (Path(repo_dir) / path).read_text(encoding="utf-8")
            result[path] = changed_functions(source, lines)
    return result
```

### Line by line: `changed_functions`
| Line | Meaning |
|---|---|
| `import ast` | Loads Python's built-in syntax-tree tool. |
| `from pathlib import Path` | `Path` is Python's tool for file paths. It joins paths with `/` and reads files, and it works on Windows and Linux. |
| `from reviewer.diff_parser import parse_diff` | Reuses the parser from Block A. Code written once, used again. |
| `def changed_functions(source: str, changed_lines: list[int]) -> list[tuple[str, int, int, str]]:` | Input: the whole text of a Python file, and the line numbers that changed. Output: a list of tuples. A tuple is a fixed group of values; here each is `(name, start line, end line, full text)`. |
| `tree = ast.parse(source)` | Turns the text into the syntax tree. It raises `SyntaxError` if the file isn't valid Python. |
| `functions = []` | An empty list to collect every function in the file. |
| `for node in ast.walk(tree):` | `ast.walk` visits every node in the tree, at every depth (including methods and nested functions). |
| `if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):` | `isinstance(x, T)` asks "is x of type T?". Giving a tuple of types means "any of these". Everything that is not a function (classes, imports, ...) is skipped. |
| `functions.append(node)` | Keep this function node. |
| `found = {}` | A dict: start line of a function -> its node. Using the start line as the key means the same function can only be stored once, even if 5 of its lines changed. |
| `for n in changed_lines:` | Take each changed line number `n` in turn. |
| `best = None` | "No function found yet for this line." |
| `for f in functions:` | Check every function. |
| `if f.lineno <= n <= f.end_lineno:` | Is line `n` inside this function? |
| `if best is None or f.lineno > best.lineno:` | Keep it if we have nothing yet, or if it starts LATER than the current best. Later start = more deeply nested = innermost. |
| `best = f` | Remember this function. |
| `if best is not None:` | Some lines (imports, module-level code) are not in any function; skip those. |
| `found[best.lineno] = best` | Store it. Storing the same key twice just overwrites, so duplicates vanish. |
| `lines = source.splitlines()` | The file as a list of lines. Index 0 is line 1. |
| `result = []` | The list we will return. |
| `for start in sorted(found):` | Loop over the start lines in increasing order, so the output follows the file order. |
| `f = found[start]` | Look the node up again. |
| `text = "\n".join(lines[f.lineno - 1 : f.end_lineno])` | Slicing `lines[a:b]` takes items from index `a` up to but NOT including `b`. Line numbers start at 1 but list indexes at 0, so the start is `lineno - 1`; the end `end_lineno` works as is. `"\n".join(...)` glues the lines back together with newlines. |
| `result.append((f.name, f.lineno, f.end_lineno, text))` | Add one tuple (note the double brackets: `append(...)` around a tuple `(...)`). |
| `return result` | Done. |

### Line by line: `functions_in_diff`
| Line | Meaning |
|---|---|
| `def functions_in_diff(diff_text: str, repo_dir: str) -> dict[...]:` | Input: the diff text, and the folder where the repo's new files are checked out. Output: file path -> list of changed functions. |
| `for path, lines in parse_diff(diff_text).items():` | Runs Block A's parser. `.items()` gives each key AND value of the dict, so we get the file path and its changed lines together. |
| `if path.endswith(".py"):` | Only Python files can be parsed with `ast`. README changes etc. are skipped. |
| `source = (Path(repo_dir) / path).read_text(encoding="utf-8")` | `Path(repo_dir) / path` joins the folder and the file path (the `/` is Path's join operator). `.read_text(...)` reads the whole file as a string. This is the NEW version of the file, the one our line numbers refer to. |
| `result[path] = changed_functions(source, lines)` | Block B's function does the real work for each file. |

### File 2: `tests/test_functions.py`
```python
from reviewer.functions import changed_functions, functions_in_diff

SOURCE = """import os

def one():
    x = 1
    return x


def two():
    return 2


class Box:
    def size(self):
        return 3


def outer():
    def inner():
        return 4
    return inner()
"""

GREET_NEW = """def greet(name):
    if not name:
        return "Hello stranger"
    return "Hello " + name


def add(a, b):
    return a + b
"""

GREET_DIFF = """diff --git a/greet.py b/greet.py
--- a/greet.py
+++ b/greet.py
@@ -1,6 +1,8 @@
 def greet(name):
-    return "Hello " + name
+    if not name:
+        return "Hello stranger"
+    return "Hello " + name
 
 
 def add(a, b):
     return a + b
"""


def test_line_inside_function():
    result = changed_functions(SOURCE, [4])
    assert result == [("one", 3, 5, "def one():\n    x = 1\n    return x")]


def test_line_outside_any_function():
    assert changed_functions(SOURCE, [1]) == []


def test_two_lines_same_function_gives_one_result():
    result = changed_functions(SOURCE, [4, 5])
    assert len(result) == 1
    assert result[0][0] == "one"


def test_two_different_functions():
    names = [r[0] for r in changed_functions(SOURCE, [4, 9])]
    assert names == ["one", "two"]


def test_method_in_class():
    assert changed_functions(SOURCE, [14])[0][0] == "size"


def test_nested_function_gives_innermost():
    assert changed_functions(SOURCE, [19])[0][0] == "inner"


def test_functions_in_diff(tmp_path):
    (tmp_path / "greet.py").write_text(GREET_NEW, encoding="utf-8")
    result = functions_in_diff(GREET_DIFF, str(tmp_path))
    assert list(result) == ["greet.py"]
    assert result["greet.py"][0][:3] == ("greet", 1, 4)
```
(The blank-looking context lines inside `GREET_DIFF` must again contain exactly one space.)

### Line numbers of `SOURCE` (count them, this is what the tests rely on)
| Line | Code |
|---|---|
| 1 | `import os` |
| 3-5 | `def one(): ... return x` |
| 8-9 | `def two(): return 2` |
| 12-14 | `class Box:` with method `size` on 13-14 |
| 17-20 | `def outer():` containing `def inner():` on 18-19 |

### What each test proves
| Test | Why it matters |
|---|---|
| `test_line_inside_function` | Basic case: line 4 gives function `one` (lines 3-5) and its full text. |
| `test_line_outside_any_function` | Line 1 is `import os`, not in a function: empty list, no crash. |
| `test_two_lines_same_function_gives_one_result` | Lines 4 and 5 are both in `one`: it must appear ONCE (the dict key does this). |
| `test_two_different_functions` | Lines 4 and 9 give `one` and `two`, in file order. `[r[0] for r in ...]` is a list comprehension: "build a list by taking `r[0]`, the name, from each result". |
| `test_method_in_class` | A method is found by name too. |
| `test_nested_function_gives_innermost` | Line 19 is inside `outer` AND `inner`; we want `inner`. |
| `test_functions_in_diff` | End to end: the diff plus a real file on disk. `tmp_path` is a pytest feature: a fresh empty temporary folder given to the test, deleted afterwards. `write_text` creates the file in it. `[:3]` slices the tuple to its first three items (name, start, end). Expected `("greet", 1, 4)`: lines 2-4, the changed ones, are inside `greet` which spans 1-4. |

Run `python -m pytest`. Expected: `13 passed` (6 old + 7 new). I ran this exact code: 7 passed.

### Real-world check (30 seconds)
Ask your own parser code a question about itself:
```powershell
python -c "from reviewer.functions import changed_functions; src = open('reviewer/diff_parser.py', encoding='utf-8').read(); print(changed_functions(src, [20])[0][3])"
```
It should print the whole `parse_diff` function, because line 20 is inside it.

### Add to DECISIONS.md (type this)
```markdown
## Finding functions: built-in `ast` instead of regex or a third-party parser
Chose `ast` because it is built in and gives exact start and end lines for every function, including methods and nested functions. A regex on `def` lines would break on multi-line signatures and cannot find where a function ends.
Trade-off: `ast.parse` fails on files with syntax errors, and only works for Python. When a changed line is in nested functions I return the innermost one, so the outer function's other code is not included.
```

### Commit
```powershell
git add reviewer tests DECISIONS.md LESSONS.md
git commit -m "Find changed functions with ast"
git push -u origin changed-functions
```
Then PR on GitHub, green check, merge, `git checkout main`, `git pull`.

### Check question
Why do we return the innermost function for a changed line, and what is the downside?
(Answer: the innermost function is the most specific code the change belongs to, and the smallest piece the LLM has to read. The downside is that for a change inside a nested helper, the LLM does not see the outer function around it, which may hold important context. We can add that later if measurements show it matters.)

---

## M1, Block A: the diff parser (done)

**Goal:** a function that reads the raw text of a PR diff and tells us which *new-file* line numbers were added in each file.
We need new-file numbers because GitHub comments attach to lines of the new version of the file.

### Concept: walk the diff line by line, keep two pieces of state
- the **current file** path
- the **new-file line counter**

| Line starts with | Meaning | What to do |
|---|---|---|
| `diff --git` | a new file section begins | reset your state |
| `+++ b/path` | the new path | remember the path |
| `+++ /dev/null` | the file was deleted | skip this file |
| `@@ -a,b +c,d @@` | a new hunk | set counter to `c` (regex: `re.search(r"\+(\d+)", line)`) |
| `+` (inside a hunk) | added line | record the counter, then counter + 1 |
| space | unchanged context line | counter + 1 |
| `-` | removed line | nothing (it is not in the new file) |
| `\` (`\ No newline at end of file`) | note, not code | ignore |

A rename needs no special code: the new path is in `+++ b/new_name`.

### Setup (once)
```powershell
cd "C:\Users\Asus\Documents\project aiml\code-review-agent"
git checkout main
git pull
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install pytest
mkdir reviewer, tests
```
Then create an empty file `reviewer\__init__.py`.
Expected: prompt starts with `(.venv)`.

### What you write
1. `reviewer/diff_parser.py` with `parse_diff(diff_text: str) -> dict[str, list[int]]`
   (file path -> new-file line numbers of its added lines).
2. `tests/test_diff_parser.py` using `from reviewer.diff_parser import parse_diff`. Hand-written diff strings for:
   one hunk, **two hunks**, **new file**, **deleted file**, **rename**, **two files** in one diff.
3. Real-world check: open any merged PR on GitHub, add `.diff` to the end of the URL, save the text, run your parser on it.
4. `DECISIONS.md`: 3 lines on why you wrote the parser by hand instead of using a library such as `unidiff`.

Run tests: `python -m pytest`  (save every file first with Ctrl+S!)
Commit when green.

**Check question:** why do we track *new-file* line numbers, not old-file ones, when posting comments?

---

## M1, Block A: the full parser, explained line by line

### Your checklist for this block (tick them off in order)
1. Read the section **"The idea: the finger"** below until it makes sense.
2. Create `tests/test_diff_parser.py` (code below), run `python -m pytest`. It must FAIL with an import error. That is correct.
3. Create `reviewer/diff_parser.py` (code below), run `python -m pytest` until you see `1 passed`.
4. Add 5 more tests (list below). Fix the parser whenever one fails.
5. Real-world check: open a merged PR on GitHub, add `.diff` to the end of the URL, save the text, run your parser on it.
6. Write 3 lines in `DECISIONS.md`: why you wrote the parser by hand instead of using a library like `unidiff`.
7. Commit with the Git routine (new branch, commit, push, PR, merge).
8. Answer the two check questions at the very end of this section.

### From zero: what are we even computing? (read this FIRST)

**Goal:** for each file in a PR, find which lines of the NEW file are brand-new lines.

**A diff is a recipe for building the new file from the old one.** You read it top to bottom and write the new file. Each line is an instruction:
- starts with a **space**: "keep this line"
- starts with **`-`**: "throw this old line away"
- starts with **`+`**: "write this brand-new line"

While writing, you number the lines of the new file 1, 2, 3, ... Kept lines and brand-new lines get a number. Thrown-away lines get NO number (they are not in the new file).

**The answer is the numbers of the brand-new lines.** So `{"new.py": [1, 2, 3]}` means: in `new.py`, lines 1, 2 and 3 are new. And `{"greet.py": [2, 3, 4]}` means: in `greet.py`, lines 2, 3 and 4 are new.

**The "finger" is just the variable `new_line`**: the number the NEXT line you write will get. It starts at the number after the `+` in the `@@` line, and goes up by 1 each time you keep or write a line. A thrown-away line does NOT move it.

**Example `new.py`** (answer `[1, 2, 3]`): the hunk is `@@ -0,0 +1,3 @@`, then three `+` lines. `+1,3` means "the new file starts at line 1". `-0,0` means the old file had nothing (the file is brand new).

| Instruction | Number it gets | Brand-new? | `new_line` afterwards |
|---|---|---|---|
| start (`@@ ... +1`) | | | 1 |
| `+line one` | 1 | yes, record 1 | 2 |
| `+line two` | 2 | yes, record 2 | 3 |
| `+line three` | 3 | yes, record 3 | 4 |

**Example `greet.py`** (answer `[2, 3, 4]`):

| Instruction | What you do | Number it gets | Brand-new? | `new_line` afterwards |
|---|---|---|---|---|
| start (`@@ ... +1`) | | | | 1 |
| ` def greet(name):` | keep | 1 | no | 2 |
| `-    return "Hello " + name` | throw away | none | no | 2 (no change) |
| `+    if not name:` | write new | 2 | yes, record 2 | 3 |
| `+        return "Hello stranger"` | write new | 3 | yes, record 3 | 4 |
| `+    return "Hello " + name` | write new | 4 | yes, record 4 | 5 |
| 4 kept lines | keep | 5, 6, 7, 8 | no | 9 |

The finger ends at 9 only because the new file has 8 lines.

**Check exercise:** `@@ -5,2 +5,3 @@` followed by ` x = 1`, `+y = 2`, ` z = 3`.
Answer: start finger = 5. ` x = 1` is line 5 (keep), finger 6. `+y = 2` is line 6 (new, record 6), finger 7. ` z = 3` is line 7 (keep), finger 8. Result `[6]`.

### The idea: the finger (a second telling, with the old/new side-by-side table)

**Why is this hard?** A diff squashes TWO files (old and new) into ONE list of lines. Here is `greet.py` before and after, side by side:

| Line number | OLD file | NEW file |
|---|---|---|
| 1 | `def greet(name):` | `def greet(name):` |
| 2 | `return "Hello " + name` | `if not name:` |
| 3 | (blank) | `return "Hello stranger"` |
| 4 | (blank) | `return "Hello " + name` |
| 5 | `def add(a, b):` | (blank) |
| 6 | `return a + b` | (blank) |
| 7 | | `def add(a, b):` |
| 8 | | `return a + b` |

The diff shows every line only once:
- a line starting with a **space** exists in **both** files (shown once)
- a line starting with **`-`** exists only in the **old** file
- a line starting with **`+`** exists only in the **new** file

**Our goal:** the NEW-file line numbers of the `+` lines (GitHub comments attach to the new version).

**The diff never prints line numbers, so we count them with a "finger".**
`new_line` is the number under your finger. It means: *"the number the NEXT new-file line will get."*

Rules for the finger:
| You read | Is it in the new file? | What you do |
|---|---|---|
| `@@ ... +1 ...` | n/a | put your finger on line **1** (the number after `+`) |
| space line | yes | it takes the number under your finger, then the finger moves down by 1 |
| `-` line | **no** | finger does NOT move |
| `+` line | yes | it takes the number under your finger: **write that number down**, then the finger moves down by 1 |

**Walk through it with the greet.py diff** (finger starts on 1):
1. ` def greet(name):` is a space line. It is new-file line 1. Finger moves to 2.
2. `-    return "Hello " + name` is a `-` line. Not in the new file. Finger stays on 2.
3. `+    if not name:` is a `+` line. It gets the number under the finger, **2**. Write down 2. Finger moves to 3.
4. `+        return "Hello stranger"` gets **3**. Write down 3. Finger moves to 4.
5. `+    return "Hello " + name` gets **4**. Write down 4. Finger moves to 5.
6. The 4 remaining space lines move the finger to 9. Nothing is written down.

Numbers written down: `[2, 3, 4]`. This is the result.

**Why the code records FIRST and adds 1 AFTER:** the line takes the number that is under the finger right now; only then does the finger move on. If you added 1 first, you would record 3, 4, 5, and every comment would land one line too low.

**Second worked example** (the mini check):
```
@@ -10,3 +10,3 @@
 a
-b
+B
 c
```
- `@@ ... +10 ...`: finger on 10
- ` a`: it is line 10, finger moves to 11
- `-b`: not in the new file, finger stays on 11
- `+B`: gets 11, **record 11**, finger moves to 12
- ` c`: line 12, finger moves to 13

Answer: `[11]`. Note that `b` (old line 11) was replaced by `B` (new line 11), so they happen to share a number here. That is only a coincidence of this example; in the greet.py example, old line 2 and new line 2 were different lines of code.

### Step 2: the test file `tests/test_diff_parser.py`
```python
from reviewer.diff_parser import parse_diff

GREET_DIFF = """diff --git a/greet.py b/greet.py
--- a/greet.py
+++ b/greet.py
@@ -1,6 +1,8 @@
 def greet(name):
-    return "Hello " + name
+    if not name:
+        return "Hello stranger"
+    return "Hello " + name
 
 
 def add(a, b):
     return a + b
"""


def test_one_hunk():
    assert parse_diff(GREET_DIFF) == {"greet.py": [2, 3, 4]}
```
- `from reviewer.diff_parser import parse_diff` brings the function we are about to write into this file.
- The text between `"""` and `"""` is one string spanning many lines.
- The two blank-looking lines inside it must each contain **exactly one space**. In a real diff, an empty unchanged line is written as a single space.
- `assert A == B` crashes (the test fails) if A is not equal to B.
- Run `python -m pytest`. Expect an error saying `reviewer.diff_parser` has no `parse_diff`. That is the goal: a failing test first.

### Step 4: five more tests (you write the diff strings yourself)
| Test | What to put in the diff | Expected result |
|---|---|---|
| two hunks | two `@@` blocks in one file, e.g. `@@ -1,3 +1,3 @@` and later `@@ -20,3 +20,4 @@`, each with a `+` line | line numbers from BOTH blocks in one list (the counter restarts at each `@@`) |
| new file | `--- /dev/null`, `+++ b/new.py`, `@@ -0,0 +1,3 @@`, three `+` lines | `{"new.py": [1, 2, 3]}` |
| deleted file | `--- a/old.py`, `+++ /dev/null`, `@@ -1,2 +0,0 @@`, two `-` lines | `{}` (nothing to comment on) |
| rename | `rename from a.py`, `rename to b.py`, `--- a/a.py`, `+++ b/b.py`, one hunk with a `+` line | the key is the NEW name `b.py` |
| two files | two `diff --git` sections one after the other | two keys; the counter did not leak from file 1 into file 2 |

Tip: for each one, work out the expected answer by hand with the finger BEFORE you write the assert. If your parser disagrees, find out who is wrong, you or the code.

---

### The finished parser (type it yourself, do not paste), then read the table

```python
import re


def parse_diff(diff_text: str) -> dict[str, list[int]]:
    result: dict[str, list[int]] = {}
    current_file = None
    new_line = 0

    for line in diff_text.splitlines():
        if line.startswith("diff --git"):
            current_file = None
            new_line = 0
        elif line.startswith("+++ "):
            path = line[len("+++ "):]
            if path == "/dev/null":
                current_file = None
            else:
                current_file = path[2:]
                result[current_file] = []
        elif line.startswith("@@"):
            new_line = int(re.search(r"\+(\d+)", line).group(1))
        elif line.startswith("+") and current_file is not None:
            result[current_file].append(new_line)
            new_line += 1
        elif line.startswith(" ") and current_file is not None:
            new_line += 1
    return result
```

### What each line does
| Line | Explanation |
|---|---|
| `import re` | Loads Python's built-in tool for finding patterns in text (regular expressions). |
| `def parse_diff(diff_text: str) -> dict[str, list[int]]:` | Defines the function. Input: one big text. Output: a dict whose keys are file paths (text) and whose values are lists of whole numbers. The hints are notes only; Python does not enforce them. |
| `result: dict[str, list[int]] = {}` | The answer we build up. Starts empty. Example at the end: `{"greet.py": [2, 3, 4]}`. |
| `current_file = None` | `None` means "no value". Which file we are inside right now. We don't know yet, so None. |
| `new_line = 0` | The line number we are on in the NEW version of the file. The diff never prints line numbers, so we count them ourselves. |
| `for line in diff_text.splitlines():` | `splitlines()` cuts the text into a list of lines. The loop visits them one at a time, in order. |
| `if line.startswith("diff --git"):` | `startswith` is True when the line begins with that text. This line marks a new file section. |
| `current_file = None` / `new_line = 0` | Forget the previous file and its counter, so nothing leaks from one file into the next. |
| `elif line.startswith("+++ "):` | The header that names the new file. Checked BEFORE the plain `+` rule below, otherwise this header would count as an added line. |
| `path = line[len("+++ "):]` | Slicing. `len("+++ ")` is 4, so `line[4:]` means "everything from character 4 on", which drops the `+++ ` prefix. |
| `if path == "/dev/null":` | `/dev/null` means "no file". The new side being empty means the file was deleted, so there is nothing to review. |
| `current_file = None` | Setting None makes every later line of this file get ignored (the `is not None` checks below). |
| `current_file = path[2:]` | The path looks like `b/greet.py`. `[2:]` removes the first 2 characters (`b/`). |
| `result[current_file] = []` | Creates an empty list for this file in the answer, ready to receive line numbers. |
| `elif line.startswith("@@"):` | A hunk header such as `@@ -1,6 +1,8 @@`. |
| `new_line = int(re.search(r"\+(\d+)", line).group(1))` | The regex means: a literal `+` (written `\+`), then one or more digits (`\d+`), and the brackets `( )` capture the digits. `re.search` finds the first match, `.group(1)` gives the captured text (`"1"`), `int(...)` turns it into the number 1. That is where the new file's counting starts. |
| `elif line.startswith("+") and current_file is not None:` | An added line, inside a file we care about. (`+++ ` lines were already handled above and never reach here.) |
| `result[current_file].append(new_line)` | Records this line's number in the file's list. |
| `new_line += 1` | Moves the counter to the next line. Same as `new_line = new_line + 1`. |
| `elif line.startswith(" ") and current_file is not None:` | An unchanged context line (starts with one space). It exists in the new file, so it takes a number but is not recorded. |
| `new_line += 1` | Counter moves on. |
| (no branch for `-`) | A removed line is not in the new file, so the counter must not move. Lines like `--- a/greet.py` and `\ No newline at end of file` also fall through and are ignored. |
| `return result` | After the loop, hand back the finished dict. |

### Why `current_file is not None`?
For a deleted file `current_file` is None. Without the check, `result[None]` would crash with a `KeyError` (there is no such key).

### Trace on the greet.py diff (finger = the value of `new_line`)
Read the columns left to right: the finger position BEFORE the line, what the code does, then the finger position AFTER.

| Diff line | Finger before | What the code does | Written down | Finger after |
|---|---|---|---|---|
| `diff --git ...` | any | reset everything | - | 0 |
| `--- a/greet.py` | 0 | no branch matches, ignored | - | 0 |
| `+++ b/greet.py` | 0 | `current_file = "greet.py"`, `result = {"greet.py": []}` | - | 0 |
| `@@ -1,6 +1,8 @@` | 0 | regex finds `+1`, finger goes to 1 | - | 1 |
| ` def greet(name):` | 1 | space line: new-file line 1, move on | - | 2 |
| `-    return "Hello " + name` | 2 | `-` line: not in the new file | - | 2 |
| `+    if not name:` | 2 | `+` line: take number 2, move on | **2** | 3 |
| `+        return "Hello stranger"` | 3 | `+` line | **3** | 4 |
| `+    return "Hello " + name` | 4 | `+` line | **4** | 5 |
| 4 more space lines | 5 | each moves the finger down by 1 | - | 9 |

Result: `{"greet.py": [2, 3, 4]}`, which matches the answer you worked out by hand.

### Check questions for this block
1. Why must the `+++ ` check come BEFORE the plain `+` check in the `if / elif` chain?
   (Answer: a header line like `+++ b/greet.py` also starts with `+`. If the `+` branch came first, the header would be treated as an added line and recorded as a line number.)
2. Why do we track NEW-file line numbers, not old-file ones, when posting comments?
   (Answer: GitHub review comments attach to lines of the new version of the file, the code that would exist after merging. Old-file numbers point at code that is being removed.)

### Known weak spots (test them in Step 4)
- An added line whose text starts with `++ ` would look like a `+++ ` header.
- Some tools strip the single space of an empty context line, so it arrives as an empty string.
- File names containing spaces.

---

## M1, Block A, Step 4 to 7: extra tests, real diff, DECISIONS, commit

### Step 4: add these 5 tests (type them below `test_one_hunk`)
I ran all of these against your parser: **5 passed**. The test data goes at the top of the file (next to `GREET_DIFF`), and the test functions at the bottom.

```python
TWO_HUNKS = """diff --git a/calc.py b/calc.py
--- a/calc.py
+++ b/calc.py
@@ -1,2 +1,3 @@
 def add(a, b):
+    print("adding")
     return a + b
@@ -20,2 +21,3 @@
 def sub(a, b):
+    print("subtracting")
     return a - b
"""

NEW_FILE = """diff --git a/new.py b/new.py
new file mode 100644
--- /dev/null
+++ b/new.py
@@ -0,0 +1,3 @@
+line one
+line two
+line three
"""

DELETED_FILE = """diff --git a/old.py b/old.py
deleted file mode 100644
--- a/old.py
+++ /dev/null
@@ -1,2 +0,0 @@
-line one
-line two
"""

RENAMED_FILE = """diff --git a/a.py b/b.py
similarity index 90%
rename from a.py
rename to b.py
--- a/a.py
+++ b/b.py
@@ -1,2 +1,3 @@
 x = 1
+y = 2
 z = 3
"""

TWO_FILES = """diff --git a/one.py b/one.py
--- a/one.py
+++ b/one.py
@@ -1,2 +1,3 @@
 a = 1
+b = 2
 c = 3
diff --git a/two.py b/two.py
--- a/two.py
+++ b/two.py
@@ -5,2 +5,3 @@
 d = 4
+e = 5
 f = 6
"""


def test_two_hunks():
    assert parse_diff(TWO_HUNKS) == {"calc.py": [2, 22]}


def test_new_file():
    assert parse_diff(NEW_FILE) == {"new.py": [1, 2, 3]}


def test_deleted_file():
    assert parse_diff(DELETED_FILE) == {}


def test_renamed_file():
    assert parse_diff(RENAMED_FILE) == {"b.py": [2]}


def test_two_files():
    assert parse_diff(TWO_FILES) == {"one.py": [2], "two.py": [6]}
```
Indentation matters: inside the diff strings, the first character of each line is the diff marker (`+`, `-` or a space). A context line such as `     return a + b` is one marker space plus the 4 spaces of Python indentation.

### What each test means (with the finger)

**General pattern of every test.** A constant (written in CAPITALS by convention, meaning "this never changes") holds a diff as text. The test function (its name must start with `test_` or pytest ignores it) calls `parse_diff` on it and uses `assert` to compare the result with the answer we worked out by hand.

**1. `TWO_HUNKS`**: one file, two separate change blocks.
- First `@@ ... +1 ...`: finger on 1. ` def add` is line 1, finger to 2. `+print("adding")` takes **2**, finger to 3. ` return a + b` finger to 4.
- Second `@@ -20,2 +21,3 @@`: **the finger jumps to 21**, because `new_line` is overwritten at every `@@`. ` def sub` is line 21, finger to 22. `+print("subtracting")` takes **22**.
- Result `[2, 22]`: both blocks land in the same list. This proves the counter restarts correctly at each hunk.

**2. `NEW_FILE`**: a file that did not exist before.
- `new file mode 100644` has no matching branch, so it is ignored. `--- /dev/null` starts with `-`, also ignored.
- `+++ b/new.py` sets the current file. `@@ -0,0 +1,3 @@`: the new side starts at line 1 (the old side `-0,0` means "nothing").
- Three `+` lines take 1, 2, 3. Result `{"new.py": [1, 2, 3]}`.

**3. `DELETED_FILE`**: a file that was removed.
- `+++ /dev/null` means "no new file". The parser sets `current_file = None` and never creates a key.
- The `@@ -1,2 +0,0 @@` line still gets parsed (the regex finds `+0`), and the two `-` lines are ignored.
- Result `{}`: a deleted file produces nothing to review. An empty dict is the correct answer, not an error.

**4. `RENAMED_FILE`**: `a.py` renamed to `b.py` with one added line.
- `similarity index 90%`, `rename from a.py`, `rename to b.py` match no branch, so they are ignored. The parser only needs the `+++ b/b.py` line.
- Finger starts on 1: ` x = 1` takes 1, finger to 2. `+y = 2` takes **2**.
- Result `{"b.py": [2]}`: the key is the **new** name, which is the file that exists after the PR.

**5. `TWO_FILES`**: two files in one diff.
- `one.py`: finger 1, ` a = 1` moves it to 2, `+b = 2` records **2**.
- `diff --git a/two.py ...` resets `current_file` and `new_line`. In `two.py`, `@@ ... +5` puts the finger on 5, ` d = 4` moves it to 6, `+e = 5` records **6**.
- Result has two keys. This proves nothing leaked from file 1 into file 2.

Run `python -m pytest`. Expected: `6 passed`.

### Step 5: run the parser on a real PR diff
Your own merged PR #2 is a real diff and it is public. Download it (this saves a file `real.diff` in the current folder):
```powershell
Invoke-WebRequest "https://github.com/amanrock1/code-review-agent/pull/2.diff" -OutFile real.diff
```
Then run the parser on it:
```powershell
python -c "from reviewer.diff_parser import parse_diff; print(parse_diff(open('real.diff', encoding='utf-8').read()))"
```
Line by line:
- `Invoke-WebRequest URL -OutFile real.diff`: PowerShell's built-in way to download a URL into a file. Adding `.diff` to any GitHub PR URL gives the raw diff text.
- `python -c "..."`: runs the quoted Python code directly, without a file.
- `from reviewer.diff_parser import parse_diff`: loads your function.
- `open('real.diff', encoding='utf-8').read()`: reads the whole file as one string.
- `print(parse_diff(...))`: shows the answer.

Expected: one key, `'PROGRESS.md'`, with a list of the line number(s) that PR added. Open `real.diff` in VS Code and check one number with the finger. **Do not commit `real.diff`**; delete it afterwards with `Remove-Item real.diff`.

### Step 6: `DECISIONS.md` (create it in the repo root, type this)
```markdown
# DECISIONS

## Diff parser: wrote it by hand instead of using the `unidiff` library
Chose a hand-written parser over `unidiff` because every review comment depends on exact line numbers, and I need to understand how hunk headers and counting work.
Trade-off: more code to maintain, and edge cases (e.g. an added line starting with `++ `, or file names with spaces) that I must test myself; the library already handles them.
```
- `#` and `##` are Markdown headings.
- A DECISIONS entry always has the same shape: what I chose, over what, why, and the trade-off. It is your answer to "why did you do it this way?" in an interview.

### Step 7: commit with the branch routine
```powershell
git checkout -b diff-parser
git add reviewer tests DECISIONS.md LESSONS.md
git commit -m "Add diff parser with tests"
git push -u origin diff-parser
```
- `git checkout -b diff-parser`: create and switch to a new branch.
- `git add reviewer tests DECISIONS.md LESSONS.md`: choose exactly these paths. We name them one by one so `real.diff` and `.venv` can never slip in.
- Then on GitHub: **Compare & pull request**, **Create pull request**, wait for the green `hello` check, **Merge pull request**. Back in the terminal: `git checkout main` and `git pull`.

---

## M0: what we did (finished)

### The Git + PR routine (use this for every change from now on)
```powershell
git checkout main
git pull                          # get the latest main
git checkout -b my-branch-name    # new branch
# ...edit files, SAVE them...
git status --short                # shows what changed
git --no-pager diff               # shows the diff (read it!)
git add file1 file2
git commit -m "Short message"
git push -u origin my-branch-name
```
Then on GitHub: **Compare & pull request** -> **Create pull request** -> wait for green check -> **Merge pull request**.
After merging: `git checkout main` then `git pull`.

### Reading a diff
```
@@ -1,6 +1,8 @@
```
- `-1,6`: in the OLD file, start at line 1, 6 lines shown
- `+1,8`: in the NEW file, start at line 1, 8 lines shown
- `-` line = removed, `+` line = added, a leading space = unchanged context
- Line numbers are not written; you count them.

### The GitHub Action
File `.github/workflows/hello.yml`:
```yaml
name: Hello
on:
  pull_request:
jobs:
  hello:
    runs-on: ubuntu-latest
    steps:
      - run: echo "hello from a PR"
```
- `on: pull_request` is the trigger: it runs when a PR is opened or updated.
- `runs-on` is the temporary computer GitHub gives the job.
- Indentation uses spaces, never tabs.
- A workflow file only runs if it exists on the PR's base branch or in the PR, and the PR has **no merge conflicts**.

### Things that went wrong (and why)
| Problem | Cause | Fix |
|---|---|---|
| pytest: `collected 0 items` | test file not saved (dot on the VS Code tab) | Ctrl+S, or turn on File -> Auto Save |
| No "Compare & pull request" button | the new branch had no commit different from main (file was never created) | create + save the file, `git status --short`, commit, push |
| PR says "This branch has conflicts", Checks 0 | `hello.yml` was also created on `main` through GitHub's web editor, so both sides added the same file | close the PR, `git pull` on main, start a fresh branch |
| `.venv` not active | terminal not activated | `.\.venv\Scripts\Activate.ps1`, the prompt then starts with `(.venv)` |

### Handy commands
| Command | What it shows |
|---|---|
| `git status` | what changed, what is staged |
| `git branch --show-current` | which branch you are on |
| `git log --oneline --decorate -5` | last 5 commits and where branches point |
| `python -m pytest` | run all tests |
| `python -m pip install NAME` | install a library into the active venv |

---

## M-1: Python warm-ups (finished, folder `m1-practice`)
- `keep_evens`: `return` gives a value back; `print` only shows it. Tests need `return`.
- `count_words`: dict counting with `if word in result`.
- Read a file: `with open("notes.txt", encoding="utf-8") as f: text = f.read()`
- API call: `httpx.get(url)`, `response.raise_for_status()`, `response.json()`, `404` = not found.
- Type hints (`list[int]`, `-> int`) are notes for humans and tools; Python does not enforce them.
