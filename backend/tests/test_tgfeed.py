"""Offline tests for tgfeed RSS parsing, HTTP client, web sync, and photo downloads."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Optional

import httpx
import pytest
from app import models  # noqa: F401 - register models
from app.models.base import Base
from app.models.bookmark import Bookmark
from app.models.channel import Channel
from app.models.media import Media
from app.models.post import Post
from app.models.post_media import PostMedia
from app.models.reading_state import ReadingState
from app.models.user import User
from app.tgfeed import media_downloader
from app.tgfeed.client import fetch_channel_feed, normalize_username
from app.tgfeed.media_downloader import (
    DownloadedPhoto,
    MediaDownloadError,
    detect_video_type,
    download_web_photo,
    download_web_video,
    validate_media_url,
)
from app.tgfeed.parser import (
    ParsedVideo,
    TgfeedError,
    extract_gallery,
    parse_feed,
    sanitize_html,
)
from app.tgfeed.sync import WebSyncService
from app.tgfeed.web_preview import fetch_channel_preview_videos
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

FIXTURE = Path(__file__).parent / "fixtures" / "linuxor.xml"
CDN = "https://cdn4.telesco.pe/file"


def _rss(items: str, title: str = "Test Channel") -> bytes:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/">
  <channel>
    <title>{title}</title>
    <link>https://t.me/testchannel</link>
    <description></description>
    <image><url>{CDN}/avatar.jpg</url></image>
    {items}
  </channel>
</rss>""".encode()


def _item(
    msg_id: int,
    raw_html: str,
    *,
    enclosure: str | None = None,
    title: str = "ignored item title",
    pub_date: str = "Thu, 25 Dec 2026 12:00:00 GMT",
) -> str:
    enc = f'<enclosure url="{enclosure}" type="image/jpeg" length="123" />' if enclosure else ""
    return f"""
  <item>
    <title>{title}</title>
    <link>https://t.me/testchannel/{msg_id}</link>
    <description></description>
    <content:encoded><![CDATA[{raw_html}]]></content:encoded>
    {enc}
    <guid>https://t.me/testchannel/{msg_id}</guid>
    <pubDate>{pub_date}</pubDate>
  </item>"""


# ---------------------------------------------------------------------------
# Parser
# ---------------------------------------------------------------------------


def test_parse_real_linuxor_fixture():
    parsed = parse_feed(FIXTURE.read_bytes())
    assert parsed.title == "Linuxor ?"
    assert parsed.avatar_url and parsed.avatar_url.startswith(CDN)
    assert len(parsed.items) == 20
    assert [item.message_id for item in parsed.items] == list(range(6935, 6955))
    first = parsed.items[0]
    assert first.tg_link == "https://t.me/linuxor/6935"
    assert first.sent_at == datetime(2026, 12, 25, 11, 14, 1, tzinfo=timezone.utc)
    assert first.sent_at.tzinfo is timezone.utc
    assert len(first.photo_urls) == 1
    assert first.photo_urls[0].startswith(CDN)
    assert "image-gallery" not in first.content
    assert "<img" not in first.content
    # Text with a gallery keeps the caption and uses gallery photos (not enclosure twice).
    assert "16" in first.content
    assert "inclusion-ai.org" in first.content
    assert "onclick" not in first.content
    # Gallery-less text-only post.
    no_photo = next(item for item in parsed.items if item.message_id == 6941)
    assert no_photo.photo_urls == []
    assert "Jack Dorsey" in no_photo.content
    assert no_photo.content_norm


def test_parse_single_photo_only_enclosure():
    xml = _rss(_item(10, "", enclosure=f"{CDN}/single.jpg"))
    parsed = parse_feed(xml)
    item = parsed.items[0]
    assert item.photo_urls == [f"{CDN}/single.jpg"]
    assert item.content == ""
    assert item.content_norm == ""


def test_parse_text_only_enclosure_is_link_preview_not_photo():
    xml = _rss(_item(11, "Look at this site", enclosure=f"{CDN}/preview.jpg"))
    item = parse_feed(xml).items[0]
    assert item.photo_urls == []
    assert item.content == "Look at this site"


def test_parse_album_gallery_order_and_strip_markers():
    raw = (
        "Album caption"
        f'<br><br><div class="image-gallery"><p><img src="{CDN}/p1.jpg" alt="Image" /></p>'
        f'<p><img src="{CDN}/p2.jpg" alt="Image" /></p>'
        f'<p><img src="{CDN}/p3.jpg" alt="Image" /></p></div>'
    )
    xml = _rss(_item(12, raw, enclosure=f"{CDN}/p1.jpg"))
    item = parse_feed(xml).items[0]
    assert item.content == "Album caption"
    assert item.photo_urls == [
        f"{CDN}/p1.jpg",
        f"{CDN}/p2.jpg",
        f"{CDN}/p3.jpg",
    ]
    assert "<div" not in item.content


def test_extract_gallery_ignores_non_trailing_or_missing_gallery():
    raw = f'<div class="image-gallery"><img src="{CDN}/a.jpg"></div> tail'
    content, photos = extract_gallery(raw)
    assert content == raw
    assert photos == []
    assert extract_gallery("") == ("", [])


def test_parse_unsupported_message_keeps_note_and_link():
    xml = _rss(_item(13, "<p>TGFEED_UNSUPPORTED</p>", enclosure=f"{CDN}/x.jpg"))
    item = parse_feed(xml).items[0]
    assert item.photo_urls == []
    assert "unsupported" in item.content.lower()
    assert "Open in Telegram" in item.content
    assert item.tg_link == "https://t.me/testchannel/13"
    assert "TGFEED_UNSUPPORTED" not in item.content


def test_parse_empty_feed_is_error():
    with pytest.raises(TgfeedError, match="empty"):
        parse_feed(_rss(""))


def test_parse_invalid_rss_is_error():
    with pytest.raises(TgfeedError):
        parse_feed(b"<not-xml")


def test_sanitize_malicious_html():
    dirty = (
        "<script>alert(1)</script><style>body{}</style>"
        '<p onclick="evil()" style="color:red">Hello <span>world</span> '
        "<tg-spoiler>secret</tg-spoiler></p>"
        '<a href="javascript:alert(1)">bad link</a>'
        '<a href="https://example.com" onclick="evil()">good link</a>'
        '<img src="https://evil.example/x.png" onerror="alert(2)">'
        '<iframe src="https://evil.example"></iframe>'
    )
    clean = sanitize_html(dirty)
    assert "alert(1)" not in clean
    assert "body{}" not in clean
    assert "onclick" not in clean
    assert "onerror" not in clean
    assert "javascript:" not in clean
    assert "evil.example" not in clean
    assert "Hello world secret" in clean
    assert "bad link" in clean
    assert 'href="https://example.com"' in clean
    assert 'rel="noopener noreferrer"' in clean
    assert "good link" in clean


def test_sanitize_drops_script_text_but_unwraps_unknown_tags():
    clean = sanitize_html("<script>secret()</script><custom-tag>visible</custom-tag>")
    assert "secret" not in clean
    assert "visible" in clean
    assert "custom-tag" not in clean


# ---------------------------------------------------------------------------
# Client
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("@Linuxor", "linuxor"),
        ("linuxor", "linuxor"),
        ("https://t.me/Linuxor/", "linuxor"),
        ("https://t.me/s/Linuxor", "linuxor"),
        ("t.me/Linuxor", "linuxor"),
        ("  @LINUXOR  ", "linuxor"),
    ],
)
def test_normalize_username_valid(raw, expected):
    assert normalize_username(raw) == expected


@pytest.mark.parametrize(
    "raw",
    ["", "@x", "ab", "bad-name", "https://evil.example/linuxor", "https://t.me/+invite", "@@@@"],
)
def test_normalize_username_invalid(raw):
    with pytest.raises(TgfeedError):
        normalize_username(raw)


async def test_client_builds_contract_url_and_parses_rss(monkeypatch):
    seen: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["method"] = request.method
        return httpx.Response(200, content=FIXTURE.read_bytes())

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        parsed = await fetch_channel_feed(
            "https://t.me/s/Linuxor/", client=client, base_url="http://tgfeed:8080"
        )
    assert parsed.title == "Linuxor ?"
    assert seen["url"] == ("http://tgfeed:8080/telegram/channel/linuxor?format=rss&cache_ttl=0")
    assert seen["method"] == "GET"


async def test_client_parses_http_500_json_error():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"error": "upstream t.me request failed"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(TgfeedError, match=r"upstream t\.me request failed"):
            await fetch_channel_feed("linuxor", client=client, base_url="http://tgfeed:8080")


async def test_client_unreachable_tgfeed_is_error():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(TgfeedError, match="unreachable"):
            await fetch_channel_feed("linuxor", client=client, base_url="http://tgfeed:8080")


async def test_fetch_preview_retries_without_proxy(monkeypatch):
    """プリプロキسی تلاش شکست بخورد، تلاش دوم مستقیماً (بدون پراکسی) باید نجح کند."""
    html = Path("/tmp/tme_linuxor_real.html").read_bytes()
    tried: list[bool] = []

    class _FakeResponse:
        def __init__(self, status: int, headers: dict, content: bytes):
            self.status_code = status
            self.headers = headers
            self._content = content

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        def aiter_bytes(self, chunk_size: int = 65536):
            async def _gen():
                yield self._content

            return _gen()

    class _FakeClient:
        def __init__(self, *, trust_env: bool, **kwargs):
            self.trust_env = trust_env
            tried.append(trust_env)

        def stream(self, method: str, url: str, headers: Optional[dict] = None):
            if self.trust_env:
                # simulated: proxy blocks public t.me
                raise httpx.ConnectError("blocked by proxy", request=httpx.Request("GET", url))
            return _FakeResponse(200, {"content-type": "text/html"}, html)

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def aclose(self):
            return None

    monkeypatch.setattr(httpx, "AsyncClient", _FakeClient)

    videos = await fetch_channel_preview_videos("linuxor")

    # اول پراکسی (True) rồi مستقیماً (False) تلاش شده باشد
    assert tried == [True, False]
    # ویدیو پیام ۷۰۱۹ استخراج شده باشد
    assert 7019 in videos
    assert videos[7019][0].video_url is not None
    assert videos[7019][0].video_url.startswith(CDN)


# ---------------------------------------------------------------------------
# Media downloader security
# ---------------------------------------------------------------------------


PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def test_validate_media_url_policy():
    assert validate_media_url(f"{CDN}/a.jpg") == f"{CDN}/a.jpg"
    for bad in (
        "http://cdn4.telesco.pe/file/a.jpg",
        "https://evil.example/a.jpg",
        "https://telesco.pe.evil.example/a.jpg",
        "https://telesco.pe@evil.example/a.jpg",
        "https://127.0.0.1/a.jpg",
        "https://cdn4.telesco.pe:8443/a.jpg",
        "ftp://cdn4.telesco.pe/a.jpg",
        "",
    ):
        with pytest.raises(MediaDownloadError):
            validate_media_url(bad)


def test_detect_image_type_rejects_html_and_svg():
    assert media_downloader.detect_image_type(b"<html>no</html>") is None
    assert media_downloader.detect_image_type(b"<svg xmlns='http://www.w3.org/2000/svg'>") is None
    assert media_downloader.detect_image_type(PNG) == ("image/png", "png")


MP4 = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00" + b"\x00" * 64
WEBM = b"\x1a\x45\xdf\xa3" + b"webm" + b"\x00" * 60
MKV = b"\x1a\x45\xdf\xa3" + b"matroska" + b"\x00" * 60
MOV = b"\x00\x00\x00\x14ftypqt  " + b"\x00" * 60


def test_detect_video_type():
    assert detect_video_type(MP4) == ("video/mp4", "mp4")
    assert detect_video_type(WEBM) == ("video/webm", "webm")
    assert detect_video_type(MKV) == ("video/x-matroska", "mkv")
    assert detect_video_type(MOV) == ("video/quicktime", "mov")
    assert detect_video_type(b"<html>not a video</html>") is None
    assert detect_video_type(PNG) is None
    assert detect_video_type(b"") is None


async def test_download_rejects_redirect_to_disallowed_host(tmp_path):
    requested: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requested.append(str(request.url))
        return httpx.Response(302, headers={"location": "https://evil.example/payload.png"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(MediaDownloadError, match="not an allowed"):
            await download_web_photo(
                f"{CDN}/a.jpg",
                media_root=tmp_path,
                channel_id=1,
                message_id=2,
                position=0,
                max_size_bytes=1024,
                client=client,
            )
    assert len(requested) == 1
    assert not any(p.is_file() for p in tmp_path.rglob("*"))


async def test_download_follows_allowed_redirect_and_writes_atomically(tmp_path):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/file/start.jpg":
            return httpx.Response(302, headers={"location": f"{CDN}/final.png"})
        return httpx.Response(200, content=PNG, headers={"content-type": "image/png"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        result = await download_web_photo(
            f"{CDN}/start.jpg",
            media_root=tmp_path,
            channel_id=7,
            message_id=42,
            position=1,
            max_size_bytes=1024,
            client=client,
        )
    assert result.mime_type == "image/png"
    assert result.storage_path == "7/web-42-1.png"
    assert (tmp_path / result.storage_path).read_bytes() == PNG
    assert result.size_bytes == len(PNG)
    assert list((tmp_path / "7").glob("*.tmp")) == []


async def test_download_enforces_size_limit_while_streaming(tmp_path):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=PNG + b"x" * 4096)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(MediaDownloadError, match="size limit"):
            await download_web_photo(
                f"{CDN}/big.png",
                media_root=tmp_path,
                channel_id=1,
                message_id=1,
                position=0,
                max_size_bytes=128,
                client=client,
            )
    assert not any(p.is_file() for p in tmp_path.rglob("*"))


async def test_download_rejects_non_image(tmp_path):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"<html>not an image</html>")

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(MediaDownloadError, match="not a supported image"):
            await download_web_photo(
                f"{CDN}/fake.jpg",
                media_root=tmp_path,
                channel_id=1,
                message_id=1,
                position=0,
                max_size_bytes=1024,
                client=client,
            )
    assert not any(p.is_file() for p in tmp_path.rglob("*"))


async def test_download_web_video_success(tmp_path):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=MP4, headers={"content-type": "video/mp4"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        result = await download_web_video(
            f"{CDN}/clip.mp4",
            media_root=tmp_path,
            channel_id=9,
            message_id=7019,
            position=0,
            max_size_bytes=1024,
            client=client,
        )
    assert result.mime_type == "video/mp4"
    assert result.storage_path == "9/web-7019-0.mp4"
    assert (tmp_path / result.storage_path).read_bytes() == MP4
    assert result.size_bytes == len(MP4)


async def test_download_web_video_rejects_non_video(tmp_path):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"<html>not a video</html>")

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(MediaDownloadError, match="not a supported video"):
            await download_web_video(
                f"{CDN}/fake.mp4",
                media_root=tmp_path,
                channel_id=1,
                message_id=1,
                position=0,
                max_size_bytes=1024,
                client=client,
            )
    assert not any(p.is_file() for p in tmp_path.rglob("*"))


# ---------------------------------------------------------------------------
# Web sync service
# ---------------------------------------------------------------------------

TABLES = [
    Base.metadata.tables[name]
    for name in (
        "users",
        "categories",
        "channels",
        "media",
        "posts",
        "post_media",
        "reading_states",
        "bookmarks",
        "synchronization_states",
        "sync_jobs",
    )
]


async def _make_session(tmp_path):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'sync.db'}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all, tables=TABLES)
    Session = async_sessionmaker(engine, expire_on_commit=False)
    return engine, Session


def _parsed(*items):
    from app.tgfeed.parser import ParsedChannel

    return ParsedChannel(title="Test Channel", avatar_url=f"{CDN}/avatar.jpg", items=list(items))


def _post(
    msg_id: int,
    content: str,
    photos: list[str] | None = None,
    videos: list[ParsedVideo] | None = None,
):
    from app.tgfeed.parser import ParsedPost

    return ParsedPost(
        message_id=msg_id,
        tg_link=f"https://t.me/testchannel/{msg_id}",
        sent_at=datetime(2026, 12, 25, 12, 0, tzinfo=timezone.utc),
        content=content,
        content_norm=content,
        photo_urls=photos or [],
        videos=videos or [],
    )


def _fake_settings(tmp_path, enabled: bool = True):
    return SimpleNamespace(media_enabled=enabled, media_root=str(tmp_path / "media"))


@pytest.fixture
async def seeded(tmp_path, monkeypatch):
    engine, Session = await _make_session(tmp_path)
    async with Session() as session:
        session.add(User(id=1, username="admin", password_hash="x", role="admin"))
        channel = Channel(
            title="testchannel",
            username="testchannel",
            url="https://t.me/testchannel",
            source="web",
        )
        session.add(channel)
        await session.commit()
        channel_id = channel.id
    monkeypatch.setattr("app.tgfeed.sync.get_settings", lambda: _fake_settings(tmp_path))
    yield Session, channel_id, tmp_path
    await engine.dispose()


def _fake_download(calls: list, fail_once: bool = False):
    async def fake(url, *, media_root, channel_id, message_id, position, **_kwargs):
        calls.append((url, message_id, position))
        if fail_once and len(calls) == 1:
            raise MediaDownloadError("transient failure")
        rel = f"{channel_id}/web-{message_id}-{position}.png"
        dest = Path(media_root) / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(PNG)
        return DownloadedPhoto(
            storage_path=rel,
            mime_type="image/png",
            size_bytes=len(PNG),
            sha256="abc",
        )

    return fake


async def test_web_sync_fetches_posts_photos_and_is_idempotent(seeded, monkeypatch):
    Session, channel_id, _ = seeded
    parsed = _parsed(
        _post(2, "second", [f"{CDN}/b.jpg", f"{CDN}/c.jpg"]),
        _post(1, "first", [f"{CDN}/a.jpg"]),
        _post(3, "text only"),
    )
    fetched = []

    async def fake_fetch(username):
        fetched.append(username)
        return parsed

    downloads: list = []
    monkeypatch.setattr("app.tgfeed.sync.fetch_channel_feed", fake_fetch)
    monkeypatch.setattr("app.tgfeed.sync.download_web_photo", _fake_download(downloads))

    async with Session() as session:
        channel = await session.get(Channel, channel_id)
        stats = await WebSyncService(session).sync_channel(channel)

    assert stats["status"] == "ok"
    assert stats["fetched"] == 3
    assert stats["inserted"] == 3
    assert stats["updated"] == 0
    assert stats["last_message_id"] == 3
    assert fetched == ["testchannel"]
    # Downloads happened in post/position order, once each.
    assert [d[1:] for d in downloads] == [(1, 0), (2, 0), (2, 1)]

    async with Session() as session:
        channel = await session.get(Channel, channel_id)
        assert channel.title == "Test Channel"
        assert channel.avatar_url == f"{CDN}/avatar.jpg"
        assert channel.last_sync_status == "ok"
        assert channel.last_sync_error is None
        assert channel.synced_message_id == 3
        posts = (await session.execute(select(Post).order_by(Post.message_id))).scalars().all()
        assert [p.message_id for p in posts] == [1, 2, 3]
        assert posts[1].media_file_id is not None
        links = (
            (
                await session.execute(
                    select(PostMedia).where(PostMedia.message_id == 2).order_by(PostMedia.position)
                )
            )
            .scalars()
            .all()
        )
        assert [link.position for link in links] == [0, 1]
        media_ids = [link.media_id for link in links]
        media_rows = (
            (await session.execute(select(Media).where(Media.id.in_(media_ids)))).scalars().all()
        )
        assert len(media_rows) == 2
        assert {m.file_id for m in media_rows} == {"web:1:2:0", "web:1:2:1"}
        assert all(m.storage_path for m in media_rows)

    # Second sync: same data -> no duplicate posts/media, no re-download.
    async with Session() as session:
        channel = await session.get(Channel, channel_id)
        stats2 = await WebSyncService(session).sync_channel(channel)
    assert stats2["inserted"] == 0
    assert stats2["updated"] == 0
    assert len(downloads) == 3

    async with Session() as session:
        posts = (await session.execute(select(Post))).scalars().all()
        links = (await session.execute(select(PostMedia))).scalars().all()
        assert len(posts) == 3
        assert len(links) == 3


async def test_web_sync_preserves_read_bookmark_state_and_detects_real_edits(seeded, monkeypatch):
    Session, channel_id, _ = seeded
    state = {"parsed": _parsed(_post(1, "original"), _post(2, "keep"))}

    async def fake_fetch(username):
        return state["parsed"]

    monkeypatch.setattr("app.tgfeed.sync.fetch_channel_feed", fake_fetch)
    monkeypatch.setattr("app.tgfeed.sync.download_web_photo", _fake_download([]))

    async with Session() as session:
        channel = await session.get(Channel, channel_id)
        await WebSyncService(session).sync_channel(channel)
        reading = await session.get(
            ReadingState, {"user_id": 1, "channel_id": channel_id, "message_id": 1}
        )
        reading.is_read = True
        session.add(Bookmark(user_id=1, channel_id=channel_id, message_id=1))
        post = await session.get(Post, {"channel_id": channel_id, "message_id": 1})
        post.views = 123
        post.forwards = 7
        post.replies = 2
        await session.commit()

    # Same feed: no edit flagged.
    async with Session() as session:
        channel = await session.get(Channel, channel_id)
        stats = await WebSyncService(session).sync_channel(channel)
    assert stats["updated"] == 0
    async with Session() as session:
        post = await session.get(Post, {"channel_id": channel_id, "message_id": 1})
        assert post.is_edited is False

    # One changed post: only that one is updated and flagged edited.
    state["parsed"] = _parsed(_post(1, "changed"), _post(2, "keep"))
    async with Session() as session:
        channel = await session.get(Channel, channel_id)
        stats = await WebSyncService(session).sync_channel(channel)
    assert stats["updated"] == 1
    async with Session() as session:
        post = await session.get(Post, {"channel_id": channel_id, "message_id": 1})
        assert post.content == "changed"
        assert post.is_edited is True
        assert post.edited_at is not None
        assert post.views == 123 and post.forwards == 7 and post.replies == 2
        reading = await session.get(
            ReadingState, {"user_id": 1, "channel_id": channel_id, "message_id": 1}
        )
        assert reading.is_read is True
        bookmark = await session.get(
            Bookmark, {"user_id": 1, "channel_id": channel_id, "message_id": 1}
        )
        assert bookmark is not None


async def test_web_sync_retries_failed_photo_without_duplicates(seeded, monkeypatch):
    Session, channel_id, tmp_path = seeded
    parsed = _parsed(_post(1, "photo", [f"{CDN}/a.jpg"]))
    downloads: list = []

    async def fake_fetch(username):
        return parsed

    monkeypatch.setattr("app.tgfeed.sync.fetch_channel_feed", fake_fetch)
    monkeypatch.setattr(
        "app.tgfeed.sync.download_web_photo", _fake_download(downloads, fail_once=True)
    )

    async with Session() as session:
        channel = await session.get(Channel, channel_id)
        stats = await WebSyncService(session).sync_channel(channel)
    assert stats["status"] == "ok"
    async with Session() as session:
        media = (await session.execute(select(Media))).scalars().one()
        assert media.storage_path == ""
        post = await session.get(Post, {"channel_id": channel_id, "message_id": 1})
        assert post.media_type == "photo"
        assert post.media_file_id == media.id

    # Next sync downloads the missing photo and keeps the same Media row/link.
    async with Session() as session:
        channel = await session.get(Channel, channel_id)
        await WebSyncService(session).sync_channel(channel)
    async with Session() as session:
        media_rows = (await session.execute(select(Media))).scalars().all()
        assert len(media_rows) == 1
        assert media_rows[0].storage_path.endswith("web-1-0.png")
        assert (tmp_path / "media" / media_rows[0].storage_path).exists()
        links = (await session.execute(select(PostMedia))).scalars().all()
        assert len(links) == 1
    assert len(downloads) == 2

    # Third sync: already present on disk, no extra download.
    async with Session() as session:
        channel = await session.get(Channel, channel_id)
        await WebSyncService(session).sync_channel(channel)
    assert len(downloads) == 2


async def test_web_sync_skips_download_when_media_disabled(seeded, monkeypatch):
    Session, channel_id, _ = seeded
    monkeypatch.setattr(
        "app.tgfeed.sync.get_settings", lambda: _fake_settings(Path("/tmp"), enabled=False)
    )
    downloads: list = []

    async def fake_fetch(username):
        return _parsed(_post(1, "photo", [f"{CDN}/a.jpg"]))

    monkeypatch.setattr("app.tgfeed.sync.fetch_channel_feed", fake_fetch)
    monkeypatch.setattr("app.tgfeed.sync.download_web_photo", _fake_download(downloads))
    async with Session() as session:
        channel = await session.get(Channel, channel_id)
        await WebSyncService(session).sync_channel(channel)
    assert downloads == []


async def test_web_sync_records_video_post(seeded, monkeypatch):
    Session, channel_id, tmp_path = seeded
    video_url = f"{CDN}/clip.mp4"
    parsed = _parsed(
        _post(
            7019,
            "text with video",
            videos=[
                ParsedVideo(
                    video_url=video_url,
                    thumbnail_url=f"{CDN}/thumb.jpg",
                    duration_sec=12,
                    width=2304,
                    height=1728,
                )
            ],
        )
    )

    async def fake_fetch(username):
        return parsed

    downloads: list = []

    async def fake_download_video(url, *, media_root, channel_id, message_id, position, **_kwargs):
        downloads.append((url, message_id, position))
        rel = f"{channel_id}/web-{message_id}-{position}.mp4"
        dest = Path(media_root) / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(MP4)
        return DownloadedPhoto(
            storage_path=rel,
            mime_type="video/mp4",
            size_bytes=len(MP4),
            sha256="abc",
        )

    monkeypatch.setattr("app.tgfeed.sync.fetch_channel_feed", fake_fetch)
    monkeypatch.setattr("app.tgfeed.sync.download_web_video", fake_download_video)

    async with Session() as session:
        channel = await session.get(Channel, channel_id)
        stats = await WebSyncService(session).sync_channel(channel)

    assert stats["status"] == "ok"
    assert stats["inserted"] == 1
    assert stats["fetched"] == 1
    assert [d[1:] for d in downloads] == [(7019, 0)]

    async with Session() as session:
        post = await session.get(Post, {"channel_id": channel_id, "message_id": 7019})
        assert post is not None
        assert post.media_type == "video"
        assert post.media_file_id is not None
        media = await session.get(Media, post.media_file_id)
        assert media is not None
        assert media.mime_type == "video/mp4"
        assert media.storage_path.endswith("web-7019-0.mp4")
        assert media.duration_sec == 12
        assert media.width == 2304
        assert media.height == 1728
        assert media.source_url == video_url
        assert (tmp_path / "media" / media.storage_path).exists()


async def test_web_sync_keeps_dropped_posts(seeded, monkeypatch):
    Session, channel_id, _ = seeded
    state = {"parsed": _parsed(_post(1, "old"), _post(2, "new"))}

    async def fake_fetch(username):
        return state["parsed"]

    monkeypatch.setattr("app.tgfeed.sync.fetch_channel_feed", fake_fetch)
    monkeypatch.setattr("app.tgfeed.sync.download_web_photo", _fake_download([]))
    async with Session() as session:
        channel = await session.get(Channel, channel_id)
        await WebSyncService(session).sync_channel(channel)

    state["parsed"] = _parsed(_post(2, "new"))
    async with Session() as session:
        channel = await session.get(Channel, channel_id)
        await WebSyncService(session).sync_channel(channel)
    async with Session() as session:
        ids = (await session.execute(select(Post.message_id))).scalars().all()
        assert sorted(ids) == [1, 2]


async def test_web_sync_logs_possible_gap_warning(seeded, monkeypatch, caplog):
    Session, channel_id, _ = seeded
    state = {"parsed": _parsed(_post(10, "ten"))}

    async def fake_fetch(username):
        return state["parsed"]

    monkeypatch.setattr("app.tgfeed.sync.fetch_channel_feed", fake_fetch)
    monkeypatch.setattr("app.tgfeed.sync.download_web_photo", _fake_download([]))
    async with Session() as session:
        channel = await session.get(Channel, channel_id)
        await WebSyncService(session).sync_channel(channel)

    state["parsed"] = _parsed(_post(30, "thirty"))
    with caplog.at_level(logging.WARNING, logger="telegramfeed.tgfeed.sync"):
        async with Session() as session:
            channel = await session.get(Channel, channel_id)
            await WebSyncService(session).sync_channel(channel)
    assert any("Possible gap" in record.message for record in caplog.records)


async def test_web_sync_error_and_recovery(seeded, monkeypatch):
    Session, channel_id, _ = seeded
    mode = {"fail": True}

    async def fake_fetch(username):
        if mode["fail"]:
            raise TgfeedError("tgfeed error (HTTP 500): upstream down")
        return _parsed(_post(1, "recovered"))

    monkeypatch.setattr("app.tgfeed.sync.fetch_channel_feed", fake_fetch)
    monkeypatch.setattr("app.tgfeed.sync.download_web_photo", _fake_download([]))

    async with Session() as session:
        channel = await session.get(Channel, channel_id)
        stats = await WebSyncService(session).sync_channel(channel)
    assert stats["status"] == "error"
    async with Session() as session:
        channel = await session.get(Channel, channel_id)
        assert channel.last_sync_status == "error"
        assert "upstream down" in channel.last_sync_error
        assert (await session.execute(select(Post))).scalars().all() == []

    mode["fail"] = False
    async with Session() as session:
        channel = await session.get(Channel, channel_id)
        stats = await WebSyncService(session).sync_channel(channel)
    assert stats["status"] == "ok"
    async with Session() as session:
        channel = await session.get(Channel, channel_id)
        assert channel.last_sync_status == "ok"
        assert channel.last_sync_error is None
        assert channel.last_sync_at is not None
        assert len((await session.execute(select(Post))).scalars().all()) == 1


async def test_web_sync_never_touches_telegram_client(seeded, monkeypatch):
    Session, channel_id, _ = seeded

    class ExplodingClient:
        async def require_config(self, *args, **kwargs):
            raise AssertionError("telegram_client must not be used for web sync")

        async def get_client(self, *args, **kwargs):
            raise AssertionError("telegram_client must not be used for web sync")

    monkeypatch.setattr("app.telegram.client.telegram_client", ExplodingClient())

    async def fake_fetch(username):
        return _parsed(_post(1, "web only"))

    monkeypatch.setattr("app.tgfeed.sync.fetch_channel_feed", fake_fetch)
    monkeypatch.setattr("app.tgfeed.sync.download_web_photo", _fake_download([]))
    async with Session() as session:
        channel = await session.get(Channel, channel_id)
        stats = await WebSyncService(session).sync_channel(channel)
    assert stats["status"] == "ok"


async def test_worker_dispatches_web_job_without_telegram(seeded, monkeypatch):
    Session, channel_id, _ = seeded
    import app.worker.main as worker_main
    from app.models.sync_job import SyncJob

    class ExplodingTelegramSync:
        def __init__(self, *args, **kwargs):
            raise AssertionError("TelegramSyncService must not be constructed for web jobs")

    monkeypatch.setattr(worker_main, "SessionLocal", Session)
    monkeypatch.setattr(worker_main, "TelegramSyncService", ExplodingTelegramSync)

    async def fake_fetch(username):
        return _parsed(_post(5, "from worker"))

    monkeypatch.setattr("app.tgfeed.sync.fetch_channel_feed", fake_fetch)
    monkeypatch.setattr("app.tgfeed.sync.download_web_photo", _fake_download([]))

    async with Session() as session:
        job = SyncJob(channel_id=channel_id, mode="manual", status="pending")
        session.add(job)
        await session.commit()
        job_id = job.id
        job_obj = SyncJob(id=job_id, channel_id=channel_id, mode="manual", status="pending")
    await worker_main._run_job(job_obj)
    async with Session() as session:
        job = await session.get(SyncJob, job_id)
        assert job.status == "ok"
        post = await session.get(Post, {"channel_id": channel_id, "message_id": 5})
        assert post is not None


async def test_worker_web_error_marks_job_pending_and_channel_error(seeded, monkeypatch):
    Session, channel_id, _ = seeded
    import app.worker.main as worker_main
    from app.models.sync_job import SyncJob

    monkeypatch.setattr(worker_main, "SessionLocal", Session)

    async def fail_fetch(username):
        raise TgfeedError("tgfeed error (HTTP 500): upstream down")

    async def ok_fetch(username):
        return _parsed(_post(7, "recovered by worker"))

    current = {"fetch": fail_fetch}
    monkeypatch.setattr("app.tgfeed.sync.fetch_channel_feed", lambda u: current["fetch"](u))
    monkeypatch.setattr("app.tgfeed.sync.download_web_photo", _fake_download([]))

    async with Session() as session:
        job = SyncJob(
            channel_id=channel_id,
            mode="manual",
            status="pending",
            attempts=1,
            max_attempts=5,
        )
        session.add(job)
        await session.commit()
        job_id = job.id

    await worker_main._run_job(
        SyncJob(id=job_id, channel_id=channel_id, mode="manual", status="pending", attempts=1)
    )

    async with Session() as session:
        job = await session.get(SyncJob, job_id)
        assert job.status == "pending"
        assert job.run_after is not None
        channel = await session.get(Channel, channel_id)
        assert channel.last_sync_status == "error"
        assert "upstream down" in channel.last_sync_error

    current["fetch"] = ok_fetch
    await worker_main._run_job(
        SyncJob(id=job_id, channel_id=channel_id, mode="manual", status="pending", attempts=1)
    )
    async with Session() as session:
        job = await session.get(SyncJob, job_id)
        assert job.status == "ok"
        channel = await session.get(Channel, channel_id)
        assert channel.last_sync_status == "ok"
        assert channel.last_sync_error is None
        post = await session.get(Post, {"channel_id": channel_id, "message_id": 7})
        assert post is not None
