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
