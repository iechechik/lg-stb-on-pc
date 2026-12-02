"""Заставка не запирает кнопки, тишина не считается во время фильма."""
import os
import sys
import types

ROOT = os.environ.get("STB_ROOT", "/opt/stb")
sys.path.insert(0, os.path.join(ROOT, "lib"))

import stbscreensaver  # noqa: E402


def marks(tmp_path):
    return (tmp_path / "stb-screenblank", tmp_path / "stb-tv-blanked")


def prepare(tmp_path, monkeypatch, panel_ok, dim_ok):
    dimmed, blanked = marks(tmp_path)
    dimmed.write_text("on", encoding="utf-8")
    blanked.write_text("on", encoding="utf-8")
    monkeypatch.setattr(stbscreensaver, "user_env", lambda: {"XDG_RUNTIME_DIR": str(tmp_path)})
    monkeypatch.setattr(stbscreensaver, "tv_screen", lambda on: panel_ok)
    monkeypatch.setattr(stbscreensaver, "screen_dim", lambda on: dim_ok)
    monkeypatch.setattr(stbscreensaver, "log_to", lambda *a, **k: None)
    return dimmed, blanked


def test_marks_cleared_when_restore_fails(tmp_path, monkeypatch):
    # именно это ломало пульт: неудача оставляла отметку, и кнопки съедались
    dimmed, blanked = prepare(tmp_path, monkeypatch, panel_ok=False, dim_ok=False)
    assert stbscreensaver.close_splash_now() is False
    assert not dimmed.exists()
    assert not blanked.exists()


def test_marks_cleared_when_restore_works(tmp_path, monkeypatch):
    dimmed, blanked = prepare(tmp_path, monkeypatch, panel_ok=True, dim_ok=True)
    assert stbscreensaver.close_splash_now() is True
    assert not dimmed.exists()
    assert not blanked.exists()


def fake4k(monkeypatch, player, playing):
    mod = types.ModuleType("stb4k")
    mod.player_active = lambda: player
    mod.playing = lambda: playing
    monkeypatch.setitem(sys.modules, "stb4k", mod)


def test_watching_when_player_window_active(monkeypatch):
    fake4k(monkeypatch, player=True, playing=(0, False, 0, 0))
    assert stbscreensaver.watching_now() is True


def test_watching_when_session_plays(monkeypatch):
    fake4k(monkeypatch, player=False, playing=(2160, False, 23.98, 3840))
    assert stbscreensaver.watching_now() is True


def test_not_watching_on_pause_only(monkeypatch):
    fake4k(monkeypatch, player=False, playing=(2160, True, 23.98, 3840))
    assert stbscreensaver.watching_now() is False


def test_not_watching_without_session(monkeypatch):
    fake4k(monkeypatch, player=False, playing=(0, False, 0, 0))
    assert stbscreensaver.watching_now() is False


def test_paused_window_is_not_watching(monkeypatch):
    # окно плеера открыто, но фильм на паузе — экран должен гаснуть по таймеру
    fake4k(monkeypatch, player=True, playing=(2160, True, 23.98, 3840))
    assert stbscreensaver.watching_now() is False


def test_window_kept_whole_when_server_silent(monkeypatch):
    # сессии не видно (сервер молчит) — не гасим, если окно плеера активно
    fake4k(monkeypatch, player=True, playing=(0, False, 0, 0))
    assert stbscreensaver.watching_now() is True
