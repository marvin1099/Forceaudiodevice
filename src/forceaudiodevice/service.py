"""Platform-neutral validation and application of device policies."""

from __future__ import annotations

from forceaudiodevice.errors import DeviceNotFoundError, UnsupportedFeatureError
from forceaudiodevice.models import AudioDevice, AudioRole, DevicePolicy
from forceaudiodevice.platforms.base import AudioBackend


class AudioService:
    """Validate device IDs and apply policy through an audio backend."""

    def __init__(self, backend: AudioBackend) -> None:
        self.backend = backend

    def list_roles(self) -> list[AudioRole]:
        return self.backend.list_roles()

    def list_devices(self) -> list[AudioDevice]:
        return self.backend.list_devices()

    def get_default(self, role_id: str) -> str | None:
        return self.backend.get_default(role_id)

    def _role_map(self) -> dict[str, AudioRole]:
        return {role.id: role for role in self.backend.list_roles()}

    @staticmethod
    def _validate_device(role: AudioRole, device_id: str, devices: list[AudioDevice]) -> None:
        if not any(
            device.id == device_id and device.direction is role.direction for device in devices
        ):
            raise DeviceNotFoundError(
                f"no available {role.direction.value} device has ID '{device_id}' "
                f"for role '{role.id}'"
            )

    def set_default(self, role_id: str, device_id: str) -> bool:
        roles = self._role_map()
        try:
            role = roles[role_id]
        except KeyError as exc:
            supported = ", ".join(roles) or "none"
            raise UnsupportedFeatureError(
                f"role '{role_id}' is not exposed by this platform; supported roles: {supported}"
            ) from exc
        self._validate_device(role, device_id, self.backend.list_devices())
        return self.backend.set_default(role_id, device_id)

    def validate(self, policy: DevicePolicy) -> dict[str, str]:
        """Validate every assignment without changing any system defaults."""
        assignments = policy.assignments()
        if not assignments:
            raise UnsupportedFeatureError("the policy contains no configured device roles")

        roles = self._role_map()
        unknown = [role_id for role_id in assignments if role_id not in roles]
        if unknown:
            supported = ", ".join(roles) or "none"
            raise UnsupportedFeatureError(
                f"policy role(s) not exposed by this platform: {', '.join(unknown)}; "
                f"supported roles: {supported}"
            )

        devices = self.backend.list_devices()
        for role_id, device_id in assignments.items():
            self._validate_device(roles[role_id], device_id, devices)

        return assignments

    def apply(self, policy: DevicePolicy) -> list[str]:
        """Validate all assignments first, then apply changed role defaults."""
        assignments = self.validate(policy)
        changed: list[str] = []
        for role_id, device_id in assignments.items():
            if self.backend.set_default(role_id, device_id):
                changed.append(role_id)
        return changed
