from codeward.models import Severity
from codeward.registry import PackageInfo
from codeward.scoring import levenshtein, nearest_known, score_package


def test_levenshtein_basic():
    assert levenshtein("requests", "requests") == 0
    assert levenshtein("requests", "reqeusts") == 2  # transposition = 2 edits
    assert levenshtein("flask", "flassk") == 1
    assert levenshtein("abc", "xyz", max_distance=2) == 3  # exceeds cap -> cap+1


def test_nearest_known_finds_typosquat():
    near = nearest_known("reqests", "pypi", max_distance=2)
    assert near is not None
    assert near[0] == "requests"


def test_nearest_known_ignores_exact_popular():
    assert nearest_known("requests", "pypi", max_distance=2) is None


def test_nonexistent_package_blocks():
    info = PackageInfo(name="totally-made-up-xyz", ecosystem="pypi", exists=False)
    sev, reasons, _ = score_package(info)
    assert sev == Severity.BLOCK
    assert any("does not exist" in r for r in reasons)


def test_network_error_is_info_not_block():
    info = PackageInfo(name="x", ecosystem="pypi", exists=False, error="http 503")
    sev, reasons, ev = score_package(info)
    assert sev == Severity.INFO
    assert ev["unverified"] is True


def test_healthy_package_is_clean():
    info = PackageInfo(
        name="requests",
        ecosystem="pypi",
        exists=True,
        first_release="2011-02-14",
        latest_version="2.31.0",
        version_count=160,
        monthly_downloads=50_000_000,
        repo_url="https://github.com/psf/requests",
        license="Apache-2.0",
    )
    sev, _, _ = score_package(info)
    assert sev is None


def test_typosquat_existing_package_flags_high():
    # exists, but low downloads, single version, no repo, close to "requests"
    info = PackageInfo(
        name="reqeusts",
        ecosystem="pypi",
        exists=True,
        first_release=None,
        latest_version="0.0.1",
        version_count=1,
        monthly_downloads=3,
        repo_url=None,
    )
    sev, reasons, ev = score_package(info, new_days=30)
    assert sev in (Severity.WARN, Severity.BLOCK)
    assert ev["risk_score"] >= 3
