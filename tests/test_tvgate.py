"""Сторож питания: ввод с пульта при выключенном телевизоре не передаётся.

Знание о состоянии держит демон телевизора; про пробуждение знает отметка
/run/stb/waking, которую ставит кнопка питания (панель светится позже ответа).
"""
import pytest

import stbtvcmd
import stbtvgate


@pytest.fixture(autouse=True)
def fresh(monkeypatch, tmp_path):
    calls = []

    def install(state):
        def tv_state_cached(timeout=1):
            calls.append(1)
            return state
        monkeypatch.setattr(stbtvcmd, "tv_state_cached", tv_state_cached)

    monkeypatch.setattr(stbtvgate, "WAKING", str(tmp_path / "waking"))
    stbtvgate.reset()
    yield install, calls
    stbtvgate.reset()


def test_standby_is_off(fresh):
    install, _ = fresh
    install({"power": "Standby"})
    assert stbtvgate.tv_off() is True


def test_screen_off_is_off(fresh):
    # демон так помечает телевизор после своей команды «выключить»
    install, _ = fresh
    install({"power": "Screen Off"})
    assert stbtvgate.tv_off() is True


def test_active_is_on(fresh):
    install, _ = fresh
    install({"power": "Active"})
    assert stbtvgate.tv_off() is False


def test_waking_blocks_even_if_active(fresh):
    # телевизор уже ответил, но панель ещё не светится
    install, _ = fresh
    install({"power": "Active"})
    io_open(stbtvgate.WAKING)
    assert stbtvgate.tv_off() is True


def test_waking_flag_gone_opens_input(fresh):
    install, _ = fresh
    install({"power": "Active"})
    io_open(stbtvgate.WAKING)
    assert stbtvgate.tv_off() is True
    remove(stbtvgate.WAKING)
    assert stbtvgate.tv_off() is False


def test_unknown_passes_input(fresh):
    # демон ничего не знает (перезапуск, чужой пульт) — глушить пульт нельзя
    install, _ = fresh
    install({})
    assert stbtvgate.tv_off() is False
    install({"power": None})
    stbtvgate.reset()
    assert stbtvgate.tv_off() is False


def test_state_cached_between_events(fresh):
    install, calls = fresh
    install({"power": "Screen Off"})
    stbtvgate.tv_off(now=100.0)
    stbtvgate.tv_off(now=100.5)
    assert len(calls) == 1
    assert stbtvgate.tv_off(now=101.0) is True


def test_cache_expires(fresh):
    install, calls = fresh
    install({"power": "Screen Off"})
    stbtvgate.tv_off(now=100.0)
    stbtvgate.tv_off(now=103.0)
    assert len(calls) == 2


def test_daemon_error_passes_input(monkeypatch):
    def boom(timeout=1):
        raise OSError("демона нет")
    monkeypatch.setattr(stbtvcmd, "tv_state_cached", boom)
    stbtvgate.reset()
    assert stbtvgate.tv_off() is False


def test_power_text_kept(fresh):
    install, _ = fresh
    install({"power": "Screen Off"})
    stbtvgate.tv_off(now=100.0)
    assert stbtvgate.power_text() == "Screen Off"


def test_drop_notice_not_flooded(fresh):
    assert stbtvgate.note_drop(now=100.0) == 1
    assert stbtvgate.note_drop(now=100.1) == 0
    assert stbtvgate.note_drop(now=100.2) == 0
    assert stbtvgate.note_drop(now=102.5) == 3


def test_reset_forgets_state(fresh):
    install, calls = fresh
    install({"power": "Screen Off"})
    stbtvgate.tv_off(now=100.0)
    stbtvgate.reset()
    stbtvgate.tv_off(now=100.1)
    assert len(calls) == 2


def io_open(path):
    with open(path, "w", encoding="utf-8") as f:
        f.write("1\n")


def remove(path):
    import os
    os.unlink(path)
