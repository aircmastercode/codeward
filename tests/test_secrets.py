from codeward.checks.secrets import _scan_line, _shannon_entropy
from codeward.config import Config
from codeward.models import Severity


def find(text: str, cfg: Config | None = None):
    return _scan_line("f.py", 1, text, cfg or Config())


def test_detects_aws_key():
    out = find('AWS_KEY = "AKIAIOSFODNN7EXAMPLE"')
    assert out and out[0].rule_id == "secrets/aws-access-key"
    assert out[0].severity == Severity.BLOCK


def test_detects_github_pat():
    token = "ghp_" + "a" * 36
    out = find(f'token = "{token}"')
    assert out and out[0].rule_id == "secrets/github-pat"


def test_detects_private_key():
    out = find("-----BEGIN RSA PRIVATE KEY-----")
    assert out and out[0].rule_id == "secrets/private-key"


def test_masks_secret_value():
    out = find('AWS_KEY = "AKIAIOSFODNN7EXAMPLE"')
    assert "AKIAIOSFODNN7EXAMPLE" not in out[0].evidence["match"]


def test_placeholder_not_flagged():
    out = find('password = "your-password-here"')
    assert out == []


def test_low_entropy_assignment_not_flagged():
    out = find('password = "aaaaaaaaaaaa"')
    assert out == []


def test_high_entropy_assignment_warns():
    out = find('api_secret = "f3Kd9LmZ2qWpR7xY1vBnC4tA"')
    assert out and out[0].rule_id == "secrets/generic-high-entropy"
    assert out[0].severity == Severity.WARN


def test_allowlist_suppresses():
    cfg = Config(allow_secrets=["AKIAIOSFODNN7EXAMPLE"])
    assert find('AWS_KEY = "AKIAIOSFODNN7EXAMPLE"', cfg) == []


def test_entropy_math():
    assert _shannon_entropy("aaaa") == 0.0
    assert _shannon_entropy("abcd") == 2.0
