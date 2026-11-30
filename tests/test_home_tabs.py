"""Home закрывает вкладку и всё, что появилось после ухода с сетки."""
import json
import os
import sys

ROOT = os.environ.get("STB_ROOT", "/opt/stb")
sys.path.insert(0, os.path.join(ROOT, "lib"))

import stbtabs  # noqa: E402

GRID_URL = "http://127.0.0.1:8090/"


class FakeConn:
    """Заглушка Marionette: отдаёт заданные вкладки и запоминает закрытия."""

    def __init__(self, tabs):
        self._tabs = tabs
        self.closed = []
        self.scripts = []

    def chrome(self):
        return None

    def js(self, script):
        self.scripts.append(script)
        if "map(t =>" in script:
            return self._tabs
        ids = json.loads(script.split("const ids = ", 1)[1].split(";", 1)[0])
        self.closed.extend(ids)
        return len(ids)


def run(tmp_path, monkeypatch, tabs, baseline):
    monkeypatch.setattr(stbtabs, "BASELINE", str(tmp_path / "baseline.json"))
    if baseline is None:
        try:
            os.remove(stbtabs.BASELINE)
        except OSError:
            pass
    else:
        with open(stbtabs.BASELINE, "w", encoding="utf-8") as f:
            json.dump(baseline, f)
    conn = FakeConn(tabs)
    return stbtabs.close_new_tabs(conn), conn


def test_closes_tab_opened_after_grid(tmp_path, monkeypatch):
    tabs = [{"id": 3, "url": GRID_URL, "selected": False},
            {"id": 11, "url": "https://www.youtube.com/", "selected": True}]
    closed, conn = run(tmp_path, monkeypatch, tabs, {"ids": [3], "urls": [GRID_URL]})
    assert closed == 1
    assert conn.closed == [11]


def test_selected_closes_even_if_it_was_on_grid(tmp_path, monkeypatch):
    # стоим в сонарре — Home закрывает именно его, как просил пользователь
    sonarr = "http://192.168.1.253:8989/series"
    tabs = [{"id": 3, "url": GRID_URL, "selected": False},
            {"id": 5, "url": sonarr, "selected": True}]
    closed, conn = run(tmp_path, monkeypatch, tabs, {"ids": [3, 5], "urls": [GRID_URL, sonarr]})
    assert closed == 1
    assert conn.closed == [5]


def test_keeps_other_tabs_that_were_open_before(tmp_path, monkeypatch):
    # сонарр висел на сетке и не выбран, поиски появились позже
    sonarr = "http://192.168.1.253:8989/series"
    tabs = [{"id": 3, "url": GRID_URL, "selected": False},
            {"id": 5, "url": sonarr, "selected": False},
            {"id": 11, "url": "https://www.google.com/search?q=x", "selected": True}]
    closed, conn = run(tmp_path, monkeypatch, tabs,
                       {"ids": [3, 5], "urls": [GRID_URL, sonarr]})
    assert closed == 1
    assert conn.closed == [11]


def test_grid_is_never_closed(tmp_path, monkeypatch):
    tabs = [{"id": 3, "url": GRID_URL, "selected": True}]
    closed, conn = run(tmp_path, monkeypatch, tabs, {"ids": [], "urls": []})
    assert closed == 0
    assert conn.closed == []


def test_without_baseline_closes_only_selected(tmp_path, monkeypatch):
    tabs = [{"id": 3, "url": GRID_URL, "selected": False},
            {"id": 5, "url": "http://192.168.1.253:8989/series", "selected": False},
            {"id": 11, "url": "https://www.youtube.com/", "selected": True}]
    closed, conn = run(tmp_path, monkeypatch, tabs, None)
    assert closed == 1
    assert conn.closed == [11]


def test_snapshot_records_current_tabs(tmp_path, monkeypatch):
    monkeypatch.setattr(stbtabs, "BASELINE", str(tmp_path / "baseline.json"))
    conn = FakeConn([{"id": 3, "url": GRID_URL, "selected": True},
                     {"id": 5, "url": "http://x/", "selected": False}])
    data = stbtabs._save_baseline(conn.js(stbtabs.LIST_TABS))
    assert data["ids"] == [3, 5]
    assert data["urls"] == [GRID_URL, "http://x/"]
