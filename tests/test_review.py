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
