from __future__ import annotations

from typing import Protocol


class ActivityObservationError(RuntimeError):
    """Raised when local foreground-window observation cannot be initialized."""


class WindowMetadataApi(Protocol):
    def foreground_window(self) -> int | None: ...

    def window_title(self, handle: int) -> str: ...

    def window_class(self, handle: int) -> str: ...

    def executable_name(self, handle: int) -> str | None: ...

    def application_name(self, handle: int) -> str | None: ...

    def system_idle_seconds(self) -> float | None: ...
