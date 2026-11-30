"""Плитка открывает готовую вкладку, а не плодит двойников."""
import os
import sys

ROOT = os.environ.get("STB_ROOT", "/opt/stb")
sys.path.insert(0, os.path.join(ROOT, "lib"))

import stbtabs  # noqa: E402


class FakeConn:
    def __init__(self, tabs):
        self._tabs = tabs
        self.scripts = []

    def chrome(self):
        return None

    def js(self, script):
        self.scripts.append(script)
        if "map(t =>" in script:
            return self._tabs
        if "gBrowser.selectedTab" in script:
            return True
        return True


def test_same_app_prefix():
    assert stbtabs.same_app("https://www.youtube.com/watch?v=abc", "https://www.youtube.com/")
    assert stbtabs.same_app("http://misc.chech:9095/series/war-2026/131",
                            "http://misc.chech:9095/series")
    assert stbtabs.same_app("http://misc.chech:9095/series", "http://misc.chech:9095/series/")


def test_same_app_different():
    assert not stbtabs.same_app("http://misc.chech:9095/series-2", "http://misc.chech:9095/series")
    assert not stbtabs.same_app("https://www.youtube.com.evil.org/", "https://www.youtube.com")


def test_focuses_existing_tab():
    tabs = [{"id": 3, "url": "http://127.0.0.1:8090/", "selected": True},
            {"id": 11, "url": "https://www.youtube.com/watch?v=x", "selected": False}]
    conn = FakeConn(tabs)
    assert stbtabs.open_or_focus("https://www.youtube.com/", conn) == "existing"
    assert any("selectedTab" in s and "11" in s for s in conn.scripts)
    assert not any("addTab" in s for s in conn.scripts)


def test_opens_new_when_absent():
    tabs = [{"id": 3, "url": "http://127.0.0.1:8090/", "selected": True}]
    conn = FakeConn(tabs)
    assert stbtabs.open_or_focus("http://misc.chech:9095/series", conn) == "new"
    assert any("addTab" in s for s in conn.scripts)
