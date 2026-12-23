# PROGRESS

## Current position
**Milestone M-1 (Python and tools basics), step 4 of 5: first real API call.**
Last session: 2026-12-11. Resumed: 2026-12-23.

## Finished
- Knowledge check: comfortable reading Python, `try/except`, Git workflow (fork, branch, commit, push, PR), JSON basics.
- Lists vs dicts, default arguments (fixed during the check).
- `evens.py` (`keep_evens`) and `test_evens.py`: 3 tests.
- Virtual environment (`.venv`) and pytest; saw tests fail on purpose and read the output.
- `words.py` (`count_words`, reads `notes.txt`) and `test_words.py`: 2 tests pass.

## Struggled with / watch
- Forgot to save a file, so pytest collected 0 tests (unsaved editor changes are invisible to pytest).
- Missed the PEP 8 blank lines after a function and `encoding="utf-8"` in `open`.
- Wants a faster pace: short messages, one check question per step.

## Loose ends in `m1-practice`
- `evens.py` line 4 still says `== 1` (left from the break-it test). Change it back to `== 0`.
- Add `encoding="utf-8"` to `open` in `words.py`.
- `repo_info.py` (httpx call to the GitHub API) does not exist yet.

## Exact next step
1. Fix the two loose ends above.
2. `python -m pip install httpx` in the `(.venv)` terminal, write `repo_info.py`, run it.
   Expect Flask's info, then a 404 message for the made-up repo.
3. Make a Git commit yourself (M-1 exit check), then start M0.

## Not started
DECISIONS.md, PROBLEMS.md, LEARNING_LOG.md, INTERVIEW_QA.md (nothing worth recording yet except the unsaved-file problem).
