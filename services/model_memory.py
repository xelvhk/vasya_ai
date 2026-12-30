"""Per-request local chat selection. Never install models or change saved choices."""
from dataclasses import dataclass
from threading import Lock
from urllib.parse import urlparse

import psutil

from config.settings import ADAPTIVE_MODELS, OLLAMA_URL
from services.ollama_client import get_installed_models

_GIB = 1024**3
_LIGHT = ("qwen2.5:1.5b", "llama3.2:1b")
_PRIMARY = {"llama3", "llama3:latest", "qwen2.5:3b", "llama3.2:3b", "phi3:mini",
            "gemma2:2b", "gemma3:4b"}


def read_memory() -> tuple[int, int] | None:
    try:
        info = psutil.virtual_memory()
        return info.total, info.available
    except (OSError, psutil.Error, NotImplementedError):
        return None


@dataclass(frozen=True)
class Selection:
    model: str | None
    keep_alive: str | None = None
    notify: bool = False
    single_model: bool = False


class MemoryPolicy:
    def __init__(self):
        self._lock = Lock()
        self._limited = False
        self._notified = False

    def _memory_state(self) -> tuple[bool, bool, int] | None:
        if not ADAPTIVE_MODELS or urlparse(OLLAMA_URL).hostname not in {"localhost", "127.0.0.1", "::1"}:
            return None
        sample = read_memory()
        if sample is None:
            return None
        total, available = sample
        small = total <= 8 * _GIB
        # Separate entry and recovery thresholds prevent switching on every turn.
        with self._lock:
            enter, recover = (4, 5) if small else (2, 4)
            threshold = recover if self._limited else enter
            self._limited = available < threshold * _GIB
            if not self._limited:
                self._notified = False
            return self._limited, small, available

    def router_retention(self, configured: str) -> str:
        # Keep explicit retention overrides and the trained command router intact.
        if configured != "15m":
            return configured
        state = self._memory_state()
        if state is None:
            return configured
        limited, small, _ = state
        if limited:
            return "1m"
        return "3m" if small else configured

    def choose(self, preferred: str, *, background: bool = False) -> Selection:
        state = self._memory_state()
        if state is None:
            return Selection(preferred)
        limited, small, available = state
        if not limited:
            return Selection(preferred, "3m" if small else None, single_model=small)
        if background and available < _GIB:
            return Selection(None, single_model=True)
        model = preferred
        if preferred.lower() in _PRIMARY:
            installed = set(get_installed_models())
            model = next((name for name in _LIGHT if name in installed), preferred)
        if background and model not in _LIGHT:
            return Selection(None, single_model=True)
        notify = False
        if not background and model != preferred:
            with self._lock:
                notify = not self._notified
                self._notified = True
        return Selection(model, "1m", notify, single_model=True)


policy = MemoryPolicy()
