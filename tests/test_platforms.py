from __future__ import annotations

import sys
import types

from khewvew.activity.platforms.base import ActivityObservationError
from khewvew.platforms import (
    application_data_directory,
    create_window_metadata_api,
)


def test_platform_factory_selects_platform_adapters(monkeypatch) -> None:
    from khewvew.platforms import macos, windows

    windows_api = object()
    macos_api = object()
    monkeypatch.setattr(windows, "Win32WindowMetadataApi", lambda: windows_api)
    monkeypatch.setattr(macos, "MacOSWindowMetadataApi", lambda: macos_api)

    monkeypatch.setattr(sys, "platform", "win32")
    assert create_window_metadata_api() is windows_api

    monkeypatch.setattr(sys, "platform", "darwin")
    assert create_window_metadata_api() is macos_api


def test_activity_observation_is_unavailable_on_unsupported_platform(
    monkeypatch,
) -> None:
    monkeypatch.setattr(sys, "platform", "freebsd14")

    try:
        create_window_metadata_api()
    except ActivityObservationError as error:
        assert "not supported" in str(error)
    else:
        raise AssertionError("Unsupported operating systems must not select an adapter.")


def test_macos_uses_native_app_and_window_metadata(monkeypatch) -> None:
    from khewvew.platforms.macos import MacOSWindowMetadataApi

    class FakeURL:
        def path(self) -> str:
            return "/Applications/Browser.app/Contents/MacOS/Browser"

    class FakeApplication:
        def processIdentifier(self) -> int:
            return 42

        def localizedName(self) -> str:
            return "Browser"

        def executableURL(self) -> FakeURL:
            return FakeURL()

    application = FakeApplication()

    class FakeWorkspace:
        def frontmostApplication(self) -> FakeApplication:
            return application

    class FakeWorkspaceFactory:
        @staticmethod
        def sharedWorkspace() -> FakeWorkspace:
            return FakeWorkspace()

    class FakeRunningApplication:
        @staticmethod
        def runningApplicationWithProcessIdentifier_(
            process_id: int,
        ) -> FakeApplication | None:
            return application if process_id == 42 else None

    appkit = types.ModuleType("AppKit")
    appkit.NSWorkspace = FakeWorkspaceFactory
    appkit.NSRunningApplication = FakeRunningApplication
    quartz = types.ModuleType("Quartz")
    quartz.kCGWindowOwnerPID = "owner"
    quartz.kCGWindowLayer = "layer"
    quartz.kCGWindowName = "name"
    quartz.kCGWindowListOptionOnScreenOnly = 1
    quartz.kCGWindowListExcludeDesktopElements = 2
    quartz.kCGNullWindowID = 0
    quartz.kCGEventSourceStateCombinedSessionState = 3
    quartz.kCGAnyInputEventType = 4
    quartz.CGWindowListCopyWindowInfo = lambda _options, _window: [
        {"owner": 42, "layer": 0, "name": "Lecture"}
    ]
    quartz.CGEventSourceSecondsSinceLastEventType = lambda _state, _event: 15.0
    objc = types.ModuleType("objc")
    objc.error = RuntimeError
    monkeypatch.setitem(sys.modules, "objc", objc)
    monkeypatch.setitem(sys.modules, "AppKit", appkit)
    monkeypatch.setitem(sys.modules, "Quartz", quartz)

    api = MacOSWindowMetadataApi()

    assert api.foreground_window() == 42
    assert api.application_name(42) == "Browser"
    assert api.executable_name(42) == "Browser"
    assert api.window_title(42) == "Lecture"
    assert api.system_idle_seconds() == 15.0


def test_windows_adapter_preserves_foreground_metadata_and_idle_tracking(
    monkeypatch,
) -> None:
    from khewvew.platforms.windows import Win32WindowMetadataApi

    calls: list[tuple[object, ...]] = []
    pywintypes = types.ModuleType("pywintypes")
    pywintypes.error = OSError
    win32api = types.ModuleType("win32api")
    win32api.OpenProcess = lambda access, inherit, process: (
        calls.append(("open", access, inherit, process)) or 99
    )
    win32api.CloseHandle = lambda handle: calls.append(("close", handle))
    win32api.GetLastInputInfo = lambda: 950
    win32api.GetTickCount = lambda: 1000
    win32con = types.ModuleType("win32con")
    win32con.PROCESS_QUERY_INFORMATION = 1
    win32con.PROCESS_VM_READ = 2
    win32gui = types.ModuleType("win32gui")
    win32gui.GetForegroundWindow = lambda: 123
    win32gui.GetWindowText = lambda handle: "Editor - notes"
    win32gui.GetClassName = lambda handle: "EditorWindow"
    win32process = types.ModuleType("win32process")
    win32process.GetWindowThreadProcessId = lambda handle: (4, 7)
    win32process.GetModuleFileNameEx = lambda handle, module: r"C:\Apps\editor.exe"
    for name, module in (
        ("pywintypes", pywintypes),
        ("win32api", win32api),
        ("win32con", win32con),
        ("win32gui", win32gui),
        ("win32process", win32process),
    ):
        monkeypatch.setitem(sys.modules, name, module)

    api = Win32WindowMetadataApi()

    assert api.foreground_window() == 123
    assert api.window_title(123) == "Editor - notes"
    assert api.window_class(123) == "EditorWindow"
    assert api.executable_name(123) == "editor.exe"
    assert api.application_name(123) is None
    assert api.system_idle_seconds() == 0.05
    assert ("open", 3, False, 7) in calls
    assert ("close", 99) in calls


def test_application_data_directory_uses_native_os_locations(
    monkeypatch,
    tmp_path,
) -> None:
    from khewvew import platforms

    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setenv("HOME", str(tmp_path))
    assert application_data_directory() == (
        tmp_path / "Library" / "Application Support" / "KhewVew"
    )

    monkeypatch.setattr(platforms.sys, "platform", "win32")
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "Local"))
    assert application_data_directory() == tmp_path / "Local" / "KhewVew"

    monkeypatch.setenv("LOCALAPPDATA", "")
    monkeypatch.setenv("HOME", str(tmp_path))
    assert application_data_directory() == (
        tmp_path / "AppData" / "Local" / "KhewVew"
    )

    monkeypatch.setattr(platforms.sys, "platform", "linux")
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    assert application_data_directory() == tmp_path / "state" / "KhewVew"
