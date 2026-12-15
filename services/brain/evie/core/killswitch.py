"""Kill switch: Ctrl+Alt+Shift+K force-quits Evie from any window, even mid-sentence or mid-turn.

A Windows global hotkey (RegisterHotKey), so it works while a game or another app has focus, unlike
Ctrl+C. `os._exit` ends the process at once: speech stops, the turn is dropped, and a write waiting for a
yes can never run (writes only run inside Evie). Programs Evie started on purpose (Hermes, Claude Code,
termusic) keep running.
"""
import ctypes
import os
import threading

MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_NOREPEAT = 0x1, 0x2, 0x4, 0x4000
VK_K, WM_HOTKEY = 0x4B, 0x0312
KEYS = "Ctrl+Alt+Shift+K"


def kill() -> None:
    print("\n[kill switch] Evie stopped.", flush=True)
    os._exit(1)


def start(on_kill=kill) -> bool:
    """Listen for the hotkey on a background thread. False if Windows refused it (another app holds it)."""
    ready, ok = threading.Event(), [False]

    def run():
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        # the hotkey is tied to this thread's message queue, so register and wait on the same thread
        ok[0] = bool(user32.RegisterHotKey(None, 1, MOD_CONTROL | MOD_ALT | MOD_SHIFT | MOD_NOREPEAT, VK_K))
        ready.set()
        msg = wintypes.MSG()
        while ok[0] and user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == WM_HOTKEY:
                on_kill()

    threading.Thread(target=run, daemon=True).start()
    ready.wait(2)
    return ok[0]
