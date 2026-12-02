#!/usr/bin/env python3
"""stbx11 — указатель на самом экране через XTest, без запуска процессов.

Раньше каждое движение указателя запускало xdotool: 25 процессов в секунду
на слабом i3. Здесь движение — один вызов библиотеки X11.

    p = LocalPointer()
    p.move(3.4, -1.2)      дробные доли не теряются
    p.click()              левая кнопка
    p.scroll(+1)           колесо
"""
import os


class LocalPointer:
    def __init__(self, dpy=None):
        from Xlib import display  # noqa: PLC0415

        self.d = display.Display(dpy or os.environ.get("DISPLAY", ":0"))
        self.root = self.d.screen().root
        self.rx = 0.0
        self.ry = 0.0

    def move(self, dx, dy):
        """Сдвиг указателя с накоплением долей: медленное движение не залипает."""
        self.rx += dx
        self.ry += dy
        ix, iy = int(self.rx), int(self.ry)
        if not (ix or iy):
            return
        self.rx -= ix
        self.ry -= iy
        from Xlib import X  # noqa: PLC0415
        from Xlib.ext import xtest  # noqa: PLC0415

        pos = self.root.query_pointer()
        xtest.fake_input(self.d, X.MotionNotify, x=pos.root_x + ix, y=pos.root_y + iy)
        self.d.sync()

    def where(self):
        """Где указатель: (x, y, окно, имя окна).

        Нужно журналу: без координат не понять, куда пришёлся тап — по картинке
        или по панели управления. Раньше это спрашивали у xdotool, и он в
        полноэкранном режиме отвечал «нет окна».
        """
        pos = self.root.query_pointer()
        child = pos.child
        # Под указателем часто внутреннее окно без имени: поднимаемся до
        # верхнего уровня (его родитель — корень), у него имя и есть.
        try:
            while child is not None and child.query_tree().parent not in (None, self.root):
                child = child.query_tree().parent
        except Exception:  # noqa: BLE001
            pass
        name = ""
        wid = 0
        if child is not None:
            wid = int(child.id)
            try:
                prop = child.get_full_property(self.d.intern_atom("_NET_WM_NAME"), 0)
                if prop and prop.value:
                    value = prop.value
                    name = value.decode("utf-8", "replace") if isinstance(value, bytes) else str(value)
                else:
                    prop = child.get_wm_name()
                    if isinstance(prop, bytes):
                        name = prop.decode("utf-8", "replace")
                    elif prop:
                        name = str(prop)
            except Exception:  # noqa: BLE001
                name = ""
        return pos.root_x, pos.root_y, wid, name

    def raise_active(self):
        """Поднять активное окно: клик должен достаться тому, с кем работаем."""
        try:
            from Xlib import X  # noqa: PLC0415

            prop = self.root.get_full_property(self.d.intern_atom("_NET_ACTIVE_WINDOW"), 0)
            if not prop or not prop.value:
                return 0
            wid = int(prop.value[0])
            if not wid:
                return 0
            win = self.d.create_resource_object("window", wid)
            win.configure(stack_mode=X.Above)
            self.d.sync()
            return wid
        except Exception:  # noqa: BLE001
            return 0

    def click(self, button=1):
        from Xlib import X  # noqa: PLC0415
        from Xlib.ext import xtest  # noqa: PLC0415

        xtest.fake_input(self.d, X.ButtonPress, button)
        self.d.sync()
        xtest.fake_input(self.d, X.ButtonRelease, button)
        self.d.sync()

    def scroll(self, dy):
        button = 4 if dy > 0 else 5
        for _ in range(max(1, abs(int(dy)))):
            self.click(button)


def open_pointer():
    """Указатель XTest или None, если библиотеки нет (тогда зовём xdotool)."""
    try:
        return LocalPointer()
    except Exception:  # noqa: BLE001
        return None
