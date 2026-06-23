from codeward.gitutil import _parse_unified_diff


def test_parse_unified_diff_added_lines():
    raw = """diff --git a/requirements.txt b/requirements.txt
index e69de29..1234567 100644
--- a/requirements.txt
+++ b/requirements.txt
@@ -0,0 +1,2 @@
+requests==2.31.0
+evil-package
"""
    result = _parse_unified_diff(raw)
    assert "requirements.txt" in result.files
    added = result.added["requirements.txt"]
    assert added == [(1, "requests==2.31.0"), (2, "evil-package")]


def test_parse_unified_diff_hunks_group_contiguous():
    raw = """diff --git a/app.py b/app.py
--- a/app.py
+++ b/app.py
@@ -10,0 +11,2 @@
+line eleven
+line twelve
@@ -20,0 +30,1 @@
+line thirty
"""
    result = _parse_unified_diff(raw)
    hunks = result.hunks()
    assert len(hunks) == 2
    assert hunks[0].start_line == 11
    assert hunks[0].added_lines == ["line eleven", "line twelve"]
    assert hunks[1].start_line == 30


def test_parse_unified_diff_ignores_deletions():
    raw = """diff --git a/x.py b/x.py
--- a/x.py
+++ b/x.py
@@ -1,2 +1,1 @@
-old line
 context
"""
    result = _parse_unified_diff(raw)
    assert result.added["x.py"] == []
