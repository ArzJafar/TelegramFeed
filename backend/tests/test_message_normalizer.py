"""Regression tests for message normalization and Post model compatibility.

Covers:
- normalize_message returns split post/media dicts
- Post(**post_data) accepts all fields (no TypeError)
- Media fields (mime_type, file_id, width, height, duration_sec) are NOT in post dict
- Text-only messages produce media=None
- Media messages preserve all media metadata
"""

from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

from app.telegram.message_normalizer import normalize_message


def _make_message(
    media=None,
    message_id=1,
    date=None,
    text="hello",
    views=5,
    forwards=1,
    replies=None,
    edit_date=None,
):
    """Build a minimal Telethon Message-like object."""
    msg = MagicMock()
    msg.id = message_id
    msg.date = date or datetime.now(timezone.utc)
    msg.message = text
    msg.views = views
    msg.forwards = forwards
    msg.replies = replies
    msg.edit_date = edit_date
    msg.grouped_id = None
    msg.media = media
    return msg


def _media_dict(
    media_type="photo",
    mime_type="image/png",
    file_id="12345",
    original_name=None,
    width=None,
    height=None,
    duration_sec=None,
):
    return {
        "media_type": media_type,
        "mime_type": mime_type,
        "original_name": original_name,
        "file_id": file_id,
        "width": width,
        "height": height,
        "duration_sec": duration_sec,
    }


def test_normalize_message_returns_post_and_media_keys():
    msg = _make_message()
    result = normalize_message(msg, channel_id=-1001)
    assert "post" in result
    assert "media" in result


def test_text_only_message_has_no_media():
    msg = _make_message(media=None)
    result = normalize_message(msg, channel_id=-1001)
    assert result["media"] is None
    post = result["post"]
    assert post["channel_id"] == -1001
    assert post["message_id"] == 1
    assert post["content"] == "hello"


def test_post_dict_has_no_media_fields():
    """mime_type, file_id, width, height, duration_sec must NOT be in post dict."""
    msg = _make_message()
    result = normalize_message(msg, channel_id=-1001)
    post = result["post"]
    for key in ("mime_type", "file_id", "original_name", "width", "height", "duration_sec"):
        assert key not in post, f"Post must not contain {key}"


def test_post_model_accepts_post_data():
    """Post(**post_data) must not raise TypeError."""
    from app.models.post import Post

    msg = _make_message()
    result = normalize_message(msg, channel_id=-1001)
    post = Post(**result["post"])
    assert post.channel_id == -1001
    assert post.message_id == 1


def test_media_fields_in_media_subdict():
    """Media fields go to result["media"], not result["post"]."""
    msg = _make_message(media=object())
    with patch("app.telegram.message_normalizer._extract_media", return_value=_media_dict()):
        result = normalize_message(msg, channel_id=-1001)
    assert result["media"] is not None
    assert result["media"]["mime_type"] == "image/png"
    assert result["media"]["file_id"] == "12345"
    assert result["media"]["original_name"] is None
    assert result["media"]["width"] is None
    assert result["media"]["height"] is None
    assert result["media"]["duration_sec"] is None
    # Post dict must NOT have media fields
    post = result["post"]
    for key in ("mime_type", "file_id", "original_name", "width", "height", "duration_sec"):
        assert key not in post
    assert post["media_type"] == "photo"


def test_document_media_fields():
    msg = _make_message(media=object())
    media_info = _media_dict(
        media_type="document",
        mime_type="application/pdf",
        original_name="report.pdf",
        file_id="67890",
    )
    with patch("app.telegram.message_normalizer._extract_media", return_value=media_info):
        result = normalize_message(msg, channel_id=-1001)
    assert result["media"]["mime_type"] == "application/pdf"
    assert result["media"]["original_name"] == "report.pdf"
    assert result["media"]["file_id"] == "67890"
    assert result["post"]["media_type"] == "document"


def test_edited_message_fields():
    edit = datetime.now(timezone.utc)
    msg = _make_message(edit_date=edit)
    result = normalize_message(msg, channel_id=-1001)
    assert result["post"]["is_edited"] is True
    assert result["post"]["edited_at"] == edit


def test_tg_link_with_username():
    msg = _make_message()
    result = normalize_message(msg, channel_id=-1001, username="linuxor")
    assert result["post"]["tg_link"] == "https://t.me/linuxor/1"


def test_tg_link_with_telegram_id():
    msg = _make_message()
    result = normalize_message(msg, channel_id=-1001, telegram_id=-1001234567890)
    assert result["post"]["tg_link"] == "https://t.me/c/1234567890/1"


def test_sync_post_creation_with_media_fields():
    """Integration: sync.py passes post_data (not media fields) to Post(**data)."""
    from app.models.post import Post

    msg = _make_message(media=object())
    media_info = _media_dict(
        media_type="photo", mime_type="image/png", original_name="screenshot.png", file_id="67890"
    )
    with patch("app.telegram.message_normalizer._extract_media", return_value=media_info):
        result = normalize_message(msg, channel_id=-1001, username="linuxor")

    # Post creation must succeed - this was the bug: mime_type etc. invalid for Post
    post = Post(**result["post"])
    assert post.channel_id == -1001
    assert post.message_id == 1
    assert post.media_type == "photo"
    assert post.tg_link == "https://t.me/linuxor/1"

    # Media fields are in result["media"], not in post
    media = result["media"]
    assert media["mime_type"] == "image/png"
    assert media["original_name"] == "screenshot.png"
    assert media["file_id"] == "67890"
