"""Select the best adapter available on the current operating system."""

from __future__ import annotations

import sys

from forceaudiodevice.errors import BackendError, PlatformNotSupportedError
from forceaudiodevice.platforms.base import AudioBackend
from forceaudiodevice.platforms.linux import PipeWireBackend, PulseAudioBackend
from forceaudiodevice.platforms.macos import MacOSBackend
from forceaudiodevice.platforms.windows import WindowsBackend


def create_backend(system: str | None = None) -> AudioBackend:
    """Create the native audio adapter without changing any system defaults."""
    current = system or sys.platform
    if current == "win32":
        return WindowsBackend()
    if current.startswith("linux"):
        try:
            pulse_backend = PulseAudioBackend()
        except BackendError:
            pulse_backend = None
        if pulse_backend is not None and pulse_backend.is_available():
            return pulse_backend
        if PipeWireBackend.is_available():
            return PipeWireBackend()
        raise BackendError(
            "no supported Linux audio service found; start PulseAudio/pipewire-pulse, or "
            "install WirePlumber's wpctl and PipeWire's pw-dump"
        )
    if current == "darwin":
        return MacOSBackend()
    raise PlatformNotSupportedError(f"audio defaults are not supported on platform '{current}'")
