"""Shared audio-backend contract."""

from __future__ import annotations

from typing import Protocol

from forceaudiodevice.models import AudioDevice, AudioRole


class AudioBackend(Protocol):
    """Operations required by the platform-neutral policy service."""

    name: str

    def list_roles(self) -> list[AudioRole]:
        """Return every default role exposed by the current operating system."""

    def list_devices(self) -> list[AudioDevice]:
        """Return currently available playback and recording endpoints."""

    def get_default(self, role_id: str) -> str | None:
        """Return the current endpoint ID for a role, if one is selected."""

    def set_default(self, role_id: str, device_id: str) -> bool:
        """Set a role and return whether the backend changed system state."""
