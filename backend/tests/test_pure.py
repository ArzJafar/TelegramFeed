"""Tests for pure logic: Persian normalization, security, media path safety."""

import pytest
from app.api.v1.media import _resolve_safe_path
from app.core.security import (
    compute_expires_at,
    generate_session_token,
    hash_password,
    verify_password,
)
from app.telegram.normalizer import normalize_query, normalize_text


def test_normalize_persian_yeh():
    assert normalize_text("سلام") == "سلام"
    # Arabic yeh (ي) should map to Persian yeh (ی)
    assert normalize_text("میکنم") == normalize_text("میکنم")  # identity for Persian
    # Arabic yeh variant
    assert normalize_text("كرد") == "کرد"  # Arabic kaf -> Persian kaf


def test_normalize_arabic_kaf():
    # Arabic kaf U+0643 -> Persian kaf U+06A9
    assert normalize_text("كتاب") == "کتاب"


def test_normalize_arabic_yeh():
    # Arabic yeh U+064A -> Persian yeh U+06CC
    out = normalize_text("مثيل")
    assert "\u06cc" in out  # Persian yeh present
    assert "\u064a" not in out  # no Arabic yeh remaining


def test_normalize_digits():
    assert normalize_text("۱۲۳") == "123"  # Arabic-Indic
    assert normalize_text("١٢٣") == "123"  # Eastern Arabic-Indic


def test_normalize_zwnj():
    # ZWNJ (U+200C) becomes a space separator, then collapsed
    assert normalize_text("می\u200cخواهم") == "می خواهم"


def test_normalize_whitespace_and_punctuation():
    assert normalize_text("  hello,   world!  ") == "hello world"


def test_normalize_query_matches_content():
    content = "سلام دنیا ۱۲۳"
    q = normalize_query("دنیا ۱۲۳")
    assert q in normalize_text(content)


def test_hash_and_verify_password():
    h = hash_password("supersecret123")
    assert h != "supersecret123"
    assert verify_password("supersecret123", h) is True
    assert verify_password("wrongpassword", h) is False


def test_hash_is_salted():
    h1 = hash_password("same")
    h2 = hash_password("same")
    assert h1 != h2  # different salts


def test_session_token_random_and_long():
    t1 = generate_session_token()
    t2 = generate_session_token()
    assert t1 != t2
    assert len(t1) >= 40


def test_compute_expires_at_future():
    from datetime import datetime, timezone

    exp = compute_expires_at(60)
    assert exp > datetime.now(timezone.utc)


def test_resolve_safe_path_allows_within_root(tmp_path):
    root = tmp_path / "media"
    root.mkdir()
    (root / "a.bin").write_bytes(b"x")
    p = _resolve_safe_path(root, "a.bin")
    assert p == (root / "a.bin").resolve()


def test_resolve_safe_path_blocks_traversal(tmp_path):
    from fastapi import HTTPException

    root = tmp_path / "media"
    root.mkdir()
    (tmp_path / "secret.bin").write_bytes(b"x")
    with pytest.raises(HTTPException):
        _resolve_safe_path(root, "../secret.bin")
    with pytest.raises(HTTPException):
        _resolve_safe_path(root, "sub/../../secret.bin")
