from reviewer.diff_parser import parse_diff        # bring in the function we're about to write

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
"""                                                 # the diff as one text block (triple quotes allow many lines)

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

def test_one_hunk():
    assert parse_diff(GREET_DIFF) == {"greet.py": [2, 3, 4]}   # the answer you worked out by hand