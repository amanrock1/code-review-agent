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
