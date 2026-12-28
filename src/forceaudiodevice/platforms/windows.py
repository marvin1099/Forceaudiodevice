"""Windows Core Audio adapter implemented with Pycaw."""

from __future__ import annotations

from typing import Any

from forceaudiodevice.errors import BackendError
from forceaudiodevice.models import AudioDevice, AudioRole, Direction


class WindowsBackend:
    """Set Windows endpoint defaults for Console, Multimedia, and Communications."""

    name = "Windows Core Audio (Pycaw)"

    def __init__(
        self,
        audio_utilities: Any | None = None,
        *,
        data_flow: Any | None = None,
        device_state: Any | None = None,
        roles: Any | None = None,
    ) -> None:
        if audio_utilities is None or data_flow is None or device_state is None or roles is None:
            try:
                from pycaw.constants import DEVICE_STATE, EDataFlow, ERole
                from pycaw.pycaw import AudioUtilities
            except ImportError as exc:
                raise BackendError(
                    "Windows support requires Pycaw; reinstall ForceAudioDevice with "
                    "'python -m pip install .'"
                ) from exc
            audio_utilities = audio_utilities or AudioUtilities
            data_flow = data_flow or EDataFlow
            device_state = device_state or DEVICE_STATE
            roles = roles or ERole
        self._audio = audio_utilities
        self._data_flow = data_flow
        self._device_state = device_state
        self._role_specs = {
            f"{direction.value}.{label}": (direction, getattr(roles, native_name))
            for direction in Direction
            for label, native_name in (
                ("console", "eConsole"),
                ("multimedia", "eMultimedia"),
                ("communications", "eCommunications"),
            )
        }

    def list_roles(self) -> list[AudioRole]:
        return [
            AudioRole(role_id, f"{direction.value.title()} — {role_name.title()}", direction)
            for role_id, (direction, _native_role) in self._role_specs.items()
            for role_name in (role_id.split(".", 1)[1],)
        ]

    def _flow_for(self, direction: Direction) -> Any:
        if direction is Direction.PLAYBACK:
            return self._data_flow.eRender
        return self._data_flow.eCapture

    @staticmethod
    def _enum_value(value: Any) -> Any:
        return getattr(value, "value", value)

    def list_devices(self) -> list[AudioDevice]:
        try:
            endpoints = self._audio.GetAllDevices(
                data_flow=self._enum_value(self._data_flow.eAll),
                device_state=self._enum_value(self._device_state.ACTIVE),
            )
            result: list[AudioDevice] = []
            for endpoint in endpoints:
                flow = self._audio.GetEndpointDataFlow(endpoint.id, outputType=1)
                if flow == self._enum_value(self._data_flow.eRender):
                    direction = Direction.PLAYBACK
                elif flow == self._enum_value(self._data_flow.eCapture):
                    direction = Direction.RECORDING
                else:
                    continue
                name = endpoint.FriendlyName or endpoint.id
                result.append(AudioDevice(id=endpoint.id, name=str(name), direction=direction))
            return result
        except Exception as exc:
            raise BackendError(f"could not enumerate Windows audio endpoints: {exc}") from exc

    def _get_native_default(self, direction: Direction, native_role: Any) -> str | None:
        try:
            enumerator = self._audio.GetDeviceEnumerator()
            endpoint = enumerator.GetDefaultAudioEndpoint(
                self._enum_value(self._flow_for(direction)),
                self._enum_value(native_role),
            )
            return None if endpoint is None else str(endpoint.GetId())
        except Exception as exc:
            raise BackendError(f"could not read Windows {direction.value} default: {exc}") from exc

    def get_default(self, role_id: str) -> str | None:
        try:
            direction, native_role = self._role_specs[role_id]
        except KeyError as exc:
            raise BackendError(f"Windows does not expose audio role '{role_id}'") from exc
        return self._get_native_default(direction, native_role)

    def set_default(self, role_id: str, device_id: str) -> bool:
        try:
            direction, native_role = self._role_specs[role_id]
        except KeyError as exc:
            raise BackendError(f"Windows does not expose audio role '{role_id}'") from exc
        if self._get_native_default(direction, native_role) == device_id:
            return False
        try:
            self._audio.SetDefaultDevice(device_id, roles=[native_role])
        except Exception as exc:
            raise BackendError(
                f"could not set Windows {role_id} default to '{device_id}': {exc}"
            ) from exc
        return True
