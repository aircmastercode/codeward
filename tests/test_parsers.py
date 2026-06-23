from pathlib import Path

from codeward.parsers import (
    ecosystem_for,
    is_manifest,
    normalize_pypi,
    parse_manifest,
)


def test_is_manifest():
    assert is_manifest("requirements.txt")
    assert is_manifest("requirements-dev.txt")
    assert is_manifest("package.json")
    assert is_manifest("pyproject.toml")
    assert not is_manifest("main.py")


def test_ecosystem_for():
    assert ecosystem_for("requirements.txt") == "pypi"
    assert ecosystem_for("package.json") == "npm"
    assert ecosystem_for("main.py") is None


def test_normalize_pypi():
    assert normalize_pypi("Flask_SQLAlchemy") == "flask-sqlalchemy"
    assert normalize_pypi("Foo.Bar") == "foo-bar"


def test_parse_requirements(tmp_path: Path):
    (tmp_path / "requirements.txt").write_text(
        "# a comment\n"
        "requests==2.31.0\n"
        "flask>=2.0\n"
        "django[argon2]~=4.2\n"
        "-r other.txt\n"
        "git+https://github.com/x/y.git\n"
        "package-with-marker; python_version<'3.9'\n"
    )
    deps = parse_manifest(tmp_path, "requirements.txt")
    names = {d.name for d in deps}
    assert "requests" in names
    assert "flask" in names
    assert "django" in names
    assert "package-with-marker" in names
    # comments, -r includes and VCS urls are not deps
    assert "other.txt" not in names
    versions = {d.name: d.version for d in deps}
    assert versions["requests"] == "2.31.0"


def test_parse_package_json(tmp_path: Path):
    (tmp_path / "package.json").write_text(
        '{\n  "name": "x",\n  "dependencies": {\n    "express": "^4.18.0",\n'
        '    "left-pad": "1.3.0"\n  },\n  "devDependencies": {"jest": "^29"}\n}\n'
    )
    deps = parse_manifest(tmp_path, "package.json")
    by_name = {d.name: d for d in deps}
    assert set(by_name) == {"express", "left-pad", "jest"}
    assert by_name["express"].ecosystem == "npm"
    # line numbers point at the declaration
    assert by_name["express"].line >= 1


def test_parse_pyproject(tmp_path: Path):
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "x"\ndependencies = ["requests>=2", "httpx"]\n'
        '[project.optional-dependencies]\ndev = ["pytest"]\n'
    )
    deps = parse_manifest(tmp_path, "pyproject.toml")
    names = {d.name for d in deps}
    assert {"requests", "httpx", "pytest"} <= names
