import pytest

from youtube_mcp import youtube


# ---------- branding ----------

def test_branding_keeps_title_and_unchanged_fields():
    current = {"channel": {"title": "My Channel", "description": "old", "keywords": "a b"}}
    body = youtube.merge_channel_branding(current, description="new")
    assert body == {"channel": {"title": "My Channel", "description": "new", "keywords": "a b"}}


def test_branding_maps_field_names():
    body = youtube.merge_channel_branding({"channel": {"title": "T"}}, country="UZ",
                                          default_language="uz", trailer_video_id="abc")
    assert body["channel"] == {"title": "T", "country": "UZ", "defaultLanguage": "uz",
                               "unsubscribedTrailer": "abc"}


# ---------- video merge ----------

VIDEO = {
    "id": "vid1",
    "snippet": {"title": "Old", "description": "desc", "categoryId": "22", "tags": ["x"],
                "defaultLanguage": "uz"},
    "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": False},
}


def test_merge_video_changes_only_given_fields():
    body = youtube.merge_video(VIDEO, title="New")
    assert body["snippet"] == {"title": "New", "description": "desc", "categoryId": "22",
                               "tags": ["x"], "defaultLanguage": "uz"}
    assert body["status"]["privacyStatus"] == "private"


def test_merge_video_empty_tags_clears():
    assert youtube.merge_video(VIDEO, tags=[])["snippet"]["tags"] == []


def test_merge_video_schedule_requires_private():
    with pytest.raises(ValueError):
        youtube.merge_video(VIDEO, privacy="public", publish_at="2027-01-01T00:00:00Z")
    body = youtube.merge_video(VIDEO, publish_at="2027-01-01T00:00:00Z")
    assert body["status"]["publishAt"] == "2027-01-01T00:00:00Z"


def test_merge_video_going_public_drops_old_schedule():
    scheduled = {**VIDEO, "status": {"privacyStatus": "private", "publishAt": "2027-01-01T00:00:00Z"}}
    assert "publishAt" not in youtube.merge_video(scheduled, privacy="public")["status"]
    assert youtube.merge_video(scheduled, title="x")["status"]["publishAt"] == "2027-01-01T00:00:00Z"


def test_merge_video_rejects_bad_privacy():
    with pytest.raises(ValueError):
        youtube.merge_video(VIDEO, privacy="secret")


# ---------- file checks ----------

def test_file_checks(tmp_path):
    with pytest.raises(FileNotFoundError):
        youtube._file(str(tmp_path / "missing.png"), youtube.IMAGE_TYPES)
    gif = tmp_path / "a.gif"
    gif.write_bytes(b"x")
    with pytest.raises(ValueError, match="unsupported"):
        youtube._file(str(gif), youtube.IMAGE_TYPES)
    big = tmp_path / "big.jpg"
    big.write_bytes(b"x" * (youtube.THUMBNAIL_MAX_BYTES + 1))
    with pytest.raises(ValueError, match="limit"):
        youtube._file(str(big), youtube.IMAGE_TYPES, youtube.THUMBNAIL_MAX_BYTES)
    ok = tmp_path / "ok.PNG"
    ok.write_bytes(b"x")
    assert youtube._file(str(ok), youtube.IMAGE_TYPES)[1] == "image/png"


# ---------- calls against a fake client ----------

class _Req:
    def __init__(self, result):
        self.result = result

    def execute(self):
        return self.result


class FakeYT:
    """Records calls; returns canned responses."""

    def __init__(self, channel):
        self.channel = channel
        self.calls = []

    def channels(self):
        outer = self

        class C:
            def list(self, **kw):
                outer.calls.append(("channels.list", kw))
                return _Req({"items": [outer.channel]})

            def update(self, **kw):
                outer.calls.append(("channels.update", kw))
                return _Req(kw["body"])
        return C()


def test_update_channel_details_sends_current_title():
    yt = FakeYT({"id": "UC1", "brandingSettings": {"channel": {"title": "Me", "description": "a"}}})
    youtube.update_channel_details(yt, keywords="ai coding")
    name, kw = yt.calls[-1]
    assert name == "channels.update" and kw["part"] == "brandingSettings"
    assert kw["body"] == {"id": "UC1", "brandingSettings": {"channel": {
        "title": "Me", "description": "a", "keywords": "ai coding"}}}


def test_get_my_channel_without_channel_errors():
    yt = FakeYT(None)
    yt.channels = lambda: type("C", (), {"list": lambda self, **kw: _Req({"items": []})})()
    with pytest.raises(RuntimeError, match="no YouTube channel"):
        youtube.get_my_channel(yt)
