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
