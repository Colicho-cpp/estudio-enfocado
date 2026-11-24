"""Detección de distracciones mirando la ventana activa de Windows.

Cada segundo se lee el título de la ventana en primer plano y el nombre de su
programa, y se comparan con las reglas (palabras clave). En el navegador el
título es el de la pestaña activa, así se detecta "Instagram • Fotos y videos -
Google Chrome". No se bloquea nada: solo se avisa y se registra.
"""

import os
import sys
import time
from dataclasses import dataclass

from PySide6.QtCore import QObject, QTimer, Signal

GRACE_SECONDS = 3  # vistazos más cortos que esto no cuentan como distracción


@dataclass
class WindowInfo:
    title: str
    process: str
    pid: int


if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes

    _user32 = ctypes.WinDLL("user32", use_last_error=True)
    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _user32.GetForegroundWindow.restype = wintypes.HWND
    _user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    _user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    _user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    _kernel32.OpenProcess.restype = wintypes.HANDLE
    _kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    _kernel32.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
    _kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    _PROCESS_QUERY_LIMITED_INFORMATION = 0x1000

    def foreground_window():
        hwnd = _user32.GetForegroundWindow()
        if not hwnd:
            return None
        length = _user32.GetWindowTextLengthW(hwnd)
        buf = ctypes.create_unicode_buffer(length + 1)
        _user32.GetWindowTextW(hwnd, buf, length + 1)
        pid = wintypes.DWORD()
        _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        process = ""
        handle = _kernel32.OpenProcess(_PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
        if handle:
            size = wintypes.DWORD(1024)
            path = ctypes.create_unicode_buffer(1024)
            if _kernel32.QueryFullProcessImageNameW(handle, 0, path, ctypes.byref(size)):
                process = os.path.basename(path.value)
            _kernel32.CloseHandle(handle)
        return WindowInfo(buf.value, process, pid.value)
else:  # pragma: no cover - la app está pensada para Windows
    def foreground_window():
        return None


def parse_keywords(text):
    return [k.strip().lower() for k in text.split(",") if k.strip()]


def match_rule(info, rules):
    """Devuelve el nombre de la primera regla que coincide con la ventana, o None."""
    if info is None:
        return None
    title = info.title.lower()
    process = info.process.lower()
    for rule in rules:
        for kw in parse_keywords(rule["keywords"]):
            if kw in title or kw in process:
                return rule["name"]
    return None


class DistractionMonitor(QObject):
    """Vigila la ventana activa mientras la sesión está corriendo."""

    started = Signal(str)          # nombre de la distracción
    ended = Signal(str, float)     # nombre, segundos

    def __init__(self, db, session, parent=None):
        super().__init__(parent)
        self.db = db
        self.session = session
        self._own_pid = os.getpid()
        self._rules = []
        self._candidate = None
        self._first_seen = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self.poll)
        session.state_changed.connect(self._on_state)

    @property
    def enabled(self):
        return self.db.flag("detect_distractions", True)

    def reload_rules(self):
        self._rules = [dict(r) for r in self.db.rules(only_enabled=True)]

    def _on_state(self):
        if self.session.running and self.enabled:
            self.reload_rules()
            self._candidate = None
            if not self._timer.isActive():
                self._timer.start()
        else:
            self._timer.stop()
            self._candidate = None

    def poll(self):
        info = foreground_window()
        if info is not None and info.pid == self._own_pid:
            info = None
        self.check(match_rule(info, self._rules))

    def check(self, name, now=None):
        """Avanza la máquina de estados con la regla detectada ahora (o None)."""
        now = time.monotonic() if now is None else now
        current = self.session.distraction_name
        if name is None:
            self._candidate = None
            if current:
                self._end(now)
            return
        if current == name:
            return
        if current:
            self._end(now)
        if self._candidate != name:
            self._candidate = name
            self._first_seen = now
            return
        if now - self._first_seen >= GRACE_SECONDS:
            self.session.begin_distraction(name, since=self._first_seen)
            self._candidate = None
            self.started.emit(name)

    def _end(self, now):
        name = self.session.distraction_name
        secs = self.session.end_distraction(now)
        if name:
            self.ended.emit(name, secs)
