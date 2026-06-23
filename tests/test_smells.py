from codeward.checks.smells import _deterministic
from codeward.config import Config
from codeward.gitutil import Hunk
from codeward.models import Severity


def smells(code: str):
    hunk = Hunk(file="f.py", start_line=1, added_lines=code.splitlines())
    return _deterministic(hunk, Config())


def test_silent_except():
    out = smells("try:\n    x()\nexcept: pass")
    assert any(f.rule_id == "smells/silent-except" for f in out)


def test_tls_verify_disabled_blocks():
    out = smells("requests.get(url, verify=False)")
    f = [x for x in out if x.rule_id == "smells/tls-verify-disabled"]
    assert f and f[0].severity == Severity.BLOCK


def test_shell_injection():
    out = smells("subprocess.run(cmd, shell=True)")
    assert any(f.rule_id == "smells/shell-injection" for f in out)


def test_sql_fstring_injection():
    out = smells('cursor.execute(f"SELECT * FROM users WHERE id = {uid}")')
    assert any(f.rule_id == "smells/sql-fstring" for f in out)


def test_insecure_hash():
    out = smells("hashlib.md5(password)")
    assert any(f.rule_id == "smells/insecure-hash" for f in out)


def test_clean_code_no_smells():
    out = smells("def add(a, b):\n    return a + b")
    assert out == []
