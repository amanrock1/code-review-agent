# DECISIONS

## Diff parser: wrote it by hand instead of using the `unidiff` library
Chose a hand-written parser over `unidiff` because every review comment depends on exact line numbers, and I need to understand how hunk headers and counting work.
Trade-off: more code to maintain, and edge cases (e.g. an added line starting with `++ `, or file names with spaces) that I must test myself; the library already handles them.
