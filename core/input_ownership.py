"""Coordinate held Windows inputs across the application's workers."""

from functools import partial
import logging
import threading
from typing import Callable, TypeAlias

from core import win_input
from core.diagnostics import LOCAL

logger = logging.getLogger(__name__)

InputIdentity: TypeAlias = tuple[str, int, bool] | tuple[str, str]


class InputOwnership:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._held: dict[InputIdentity, tuple[threading.Event, Callable[[], bool]]] = {}

    def has_inputs(self, owner: threading.Event) -> bool:
        with self._lock:
            return any(holder is owner for holder, _release in self._held.values())

    def _press(
        self, identity: InputIdentity, owner: threading.Event, press: Callable[[], bool],
        release: Callable[[], bool], repeat: bool, cancel: threading.Event | None = None,
    ) -> bool:
        with self._lock:
            if owner.is_set() or (cancel is not None and cancel.is_set()):
                return False
            held = self._held.get(identity)
            if held is not None and (held[0] is not owner or not repeat):
                return False
            if not press():
                return False
            self._held[identity] = (owner, release)
            return True

    def _release(self, identity: InputIdentity, owner: threading.Event, release: Callable[[], bool]) -> bool:
        with self._lock:
            held = self._held.get(identity)
            if held is None or held[0] is not owner:
                return False
            if not release():
                return False
            del self._held[identity]
            return True

    def release_all(self, owner: threading.Event) -> None:
        with self._lock:
            for identity, (holder, release) in tuple(self._held.items()):
                if holder is not owner:
                    continue
                try:
                    if release():
                        del self._held[identity]
                        continue
                except Exception:
                    logger.warning("Input release raised an error during cleanup", extra=LOCAL)
                    continue
                logger.warning("Could not release input during cleanup", extra=LOCAL)

    def tap_alt(self, cancel: threading.Event) -> None:
        """Skip the focus fallback while either Alt key is owned."""
        left = self._key_identity("alt_l", None, None, None)
        right = self._key_identity("alt_r", None, None, None)
        with self._lock:
            if not cancel.is_set() and left not in self._held and right not in self._held:
                win_input._tap_vk_menu()

    @staticmethod
    def _key_identity(
        key_name: str | None, scan_code: int | None, extended: bool | None, vk: int | None,
    ) -> InputIdentity:
        scan, ext = win_input.resolve_key_scan(key_name, scan_code, extended, vk)
        return ("key", scan, ext)

    def key_down(
        self, owner: threading.Event, key_name: str | None = None, scan_code: int | None = None,
        extended: bool | None = None, vk: int | None = None, *, repeat: bool = False,
    ) -> bool:
        identity = self._key_identity(key_name, scan_code, extended, vk)
        args = dict(key_name=key_name, scan_code=scan_code, extended=extended, vk=vk)
        return self._press(
            identity, owner, partial(win_input.key_down, **args), partial(win_input.key_up, **args), repeat,
        )

    def key_up(
        self, owner: threading.Event, key_name: str | None = None, scan_code: int | None = None,
        extended: bool | None = None, vk: int | None = None,
    ) -> bool:
        identity = self._key_identity(key_name, scan_code, extended, vk)
        return self._release(
            identity, owner, partial(win_input.key_up, key_name=key_name, scan_code=scan_code, extended=extended, vk=vk),
        )

    def mouse_down(
        self, owner: threading.Event, button: str, x: int | None = None, y: int | None = None,
        *, repeat: bool = False, cancel: threading.Event | None = None,
    ) -> bool:
        args = (button,) if x is None or y is None else (button, x, y)
        press = partial(win_input.mouse_down, *args)
        return self._press(
            ("mouse", button), owner, press, partial(win_input.mouse_up, button=button), repeat, cancel,
        )

    def mouse_up(
        self, owner: threading.Event, button: str, x: int | None = None, y: int | None = None,
    ) -> bool:
        args = (button,) if x is None or y is None else (button, x, y)
        release = partial(win_input.mouse_up, *args)
        return self._release(("mouse", button), owner, release)
