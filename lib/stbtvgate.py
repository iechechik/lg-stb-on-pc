"""Ввод с пульта, пока телевизор выключен, дальше не передаётся.

Зачем: экран погашен, человек не видит, что нажимает, а события уходили в
приставку — после включения телевизора указатель оказывался не там, а фильм
стоял на паузе (01.12.2026).

Знание о состоянии — у демона телевизора: он один с ним разговаривает, он же
запоминает свою команду «выключить», поэтому спящий телевизор для него не
«неизвестно», а «погашен». Здесь только кэш на пару секунд, чтобы поток
событий не заваливал демона вопросами.
"""
import time

import stbtvcmd

TTL = 2.0                      # как часто спрашиваем демон, секунды
WAKING = "/run/stb/waking"     # отметка идущего пробуждения (ставит кнопка питания)
_state = {"at": -1e9, "off": False, "power": ""}
_lost = {"at": -1e9, "n": 0}


def refresh(now=None):
    """Спросить демон (с кэшем). True — телевизор выключен."""
    now = time.monotonic() if now is None else now
    if now - _state["at"] < TTL:
        return _state["off"]
    # Отметку ставим до запроса: движение указателя идёт пачкой, иначе десяток
    # событий поднимет столько же параллельных вопросов к демону.
    _state["at"] = now
    try:
        state = stbtvcmd.tv_state_cached(timeout=1) or {}
    except Exception:  # noqa: BLE001
        state = {}
    power = str(state.get("power") or "")
    _state.update(power=power, off=bool(power) and power in stbtvcmd.SLEEP_STATES)
    return _state["off"]


def waking():
    """Телевизор просыпается: он уже отвечает, но панель ещё не светится."""
    import os  # noqa: PLC0415

    return os.path.exists(WAKING)


def tv_off(now=None):
    """Ввод передавать не надо: телевизор погашен или ещё не показывает."""
    if waking():
        return True
    return refresh(now)


def reason():
    """Почему ввод закрыт — для журнала."""
    if waking():
        return "просыпается"
    return _state["power"] or "состояние сна"


def power_text():
    """Последнее известное состояние — для журнала."""
    return _state["power"]


def reset():
    """Сбросить кэш (после команды питания состояние заведомо новое)."""
    _state.update(at=-1e9, off=False, power="")


def note_drop(now=None):
    """Сколько событий отброшено с прошлой записи (0 — писать не надо)."""
    now = time.monotonic() if now is None else now
    _lost["n"] += 1
    if now - _lost["at"] >= 2.0:
        _lost["at"] = now
        count, _lost["n"] = _lost["n"], 0
        return count
    return 0
