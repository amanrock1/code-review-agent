# DECISIONS

## Diff parser: wrote it by hand instead of using the `unidiff` library
Chose a hand-written parser over `unidiff` because every review comment depends on exact line numbers, and I need to understand how hunk headers and counting work.
Trade-off: more code to maintain, and edge cases (e.g. an added line starting with `++ `, or file names with spaces) that I must test myself; the library already handles them.



## Finding functions: built-in `ast` instead of regex or a third-party parser
Chose `ast` because it is built in and gives exact start and end lines for every function, including methods and nested functions. A regex on `def` lines would break on multi-line signatures and cannot find where a function ends.
Trade-off: `ast.parse` fails on files with syntax errors, and only works for Python. When a changed line is in nested functions I return the innermost one, so the outer function's other code is not included.

## LLM calls: raw `httpx` instead of an SDK (ollama / google-genai packages)
Chose raw HTTP requests so I can see exactly what is sent and received, and so one small function can wrap both Ollama and Gemini.
Trade-off: I write retries, error handling and response parsing myself, which an SDK would give me.

## Structured output: Pydantic models + Ollama JSON schema instead of parsing free text
Chose to ask the model for JSON that matches a Pydantic schema (sent in Ollama's `format` field) and to validate every answer. Free text cannot be turned into a comment on an exact line.
Trade-off: the schema only guarantees the shape, not that the content is true; a small model may also answer `findings=[]` too often.

## One `Finding` model with a `type` field instead of three classes
Bug, security and edge-case findings share the same fields today (type, line, quote, trigger, expected, actual), so three classes would be duplication. Split later if the fields diverge.

## Invalid model output: retry once, then return an empty review
After two answers that fail validation we return no findings rather than guess. A wrong comment costs the user's trust; a missing one costs little.
