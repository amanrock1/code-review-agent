# LESSONS: steps and explanations to look back at

Newest block first. Every new block of instructions gets added here.
All paths are in quotes because the folder name `project aiml` has a space.

---

## M1, Block A: the diff parser (CURRENT)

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
