from codeward.licenses_data import (
    NETWORK_COPYLEFT,
    PERMISSIVE,
    STRONG_COPYLEFT,
    categorize,
    is_compatible,
    normalize,
)


def test_categorize_common_licenses():
    assert categorize("MIT") == PERMISSIVE
    assert categorize("Apache-2.0") == PERMISSIVE
    assert categorize("GPL-3.0") == STRONG_COPYLEFT
    assert categorize("AGPL-3.0") == NETWORK_COPYLEFT


def test_normalize_compound_expression():
    assert normalize("MIT OR Apache-2.0") == "mit"
    assert categorize("MIT OR Apache-2.0") == PERMISSIVE


def test_normalize_free_text():
    assert categorize("GNU General Public License v3") == STRONG_COPYLEFT
    assert categorize("Mozilla Public License 2.0") == "weak-copyleft"


def test_agpl_into_permissive_blocks():
    ok, hint = is_compatible(PERMISSIVE, NETWORK_COPYLEFT)
    assert ok is False
    assert hint == "block"


def test_gpl_into_mit_blocks():
    ok, hint = is_compatible(PERMISSIVE, STRONG_COPYLEFT)
    assert ok is False
    assert hint == "block"


def test_permissive_into_permissive_ok():
    ok, hint = is_compatible(PERMISSIVE, PERMISSIVE)
    assert ok is True
    assert hint == "ok"


def test_unknown_is_info_not_block():
    ok, hint = is_compatible(PERMISSIVE, "unknown")
    assert hint == "info"
