"""The channel numbers read through the sign-in: a pretend YouTube, no network."""
import datetime as dt, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import channel_kpis as ck


class Req:
    def __init__(self, v): self.v = v
    def execute(self): return self.v


class Fake:
    def channels(self): return self
    def playlistItems(self): return self
    def videos(self): return self
    def list(self, **k):
        if "mine" in k:
            return Req({"items": [{"contentDetails": {"relatedPlaylists": {"uploads": "UU1"}}, "statistics": {"subscriberCount": "40"}, "snippet": {"title": "Ours"}}]})
        if "playlistId" in k:
            return Req({"items": [{"contentDetails": {"videoId": "a"}}, {"contentDetails": {"videoId": "b"}}]})
        return Req({"items": [
            {"id": "a", "snippet": {"title": "A Short", "publishedAt": "2026-12-20T10:00:00Z"}, "statistics": {"viewCount": "200", "likeCount": "10"}, "contentDetails": {"duration": "PT57S"}},
            {"id": "b", "snippet": {"title": "A long one", "publishedAt": "2026-12-27T10:00:00Z"}, "statistics": {}, "contentDetails": {"duration": "PT10M3S"}}]})


def test_seconds():
    assert ck._secs("PT57S") == 57 and ck._secs("PT10M3S") == 603 and ck._secs("PT1H") == 3600 and ck._secs("") == 0


def test_rows():
    rows = ck.collect_api("ours", dt.date(2026, 12, 28), dt.datetime(2026, 12, 28, 12), yt=Fake())
    a, b = rows
    assert a["format"] == "short" and a["views"] == 200 and a["age_days"] == 8 and a["views_per_day"] == 25.0 and a["subs"] == 40 and a["channel"] == "ours"
    assert b["format"] == "long" and b["views"] == 0 and b["duration"] == 603
    assert set(ck.FIELDS) <= set(a) | {"snapshot_at"}


def test_no_sign_in():
    assert ck.collect_api("no-such-channel", dt.date(2026, 12, 28)) is None


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"): f(); print("ok", n)
    print("all passed")
