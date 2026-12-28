"""PulseAudio-compatible and native PipeWire/WirePlumber adapters."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from collections.abc import Callable
from typing import Any

from forceaudiodevice.errors import BackendError, DeviceNotFoundError
from forceaudiodevice.models import AudioDevice, AudioRole, Direction

PulseFactory = Callable[..., Any]
CommandRunner = Callable[..., Any]


class PulseAudioBackend:
    """Use libpulse through pulsectl (also works with PipeWire's pulse server)."""

    name = "PulseAudio protocol (pulsectl)"

    def __init__(self, pulse_factory: PulseFactory | None = None) -> None:
        if pulse_factory is None:
            try:
                import pulsectl
            except ImportError as exc:
                raise BackendError(
                    "Linux PulseAudio support requires pulsectl; install the Linux package "
                    "dependencies with 'python -m pip install .'"
                ) from exc
            pulse_factory = pulsectl.Pulse
        self._pulse_factory = pulse_factory

    def list_roles(self) -> list[AudioRole]:
        return [
            AudioRole("playback", "Default playback", Direction.PLAYBACK),
            AudioRole("recording", "Default recording", Direction.RECORDING),
        ]

    def is_available(self) -> bool:
        try:
            with self._pulse_factory("forceaudiodevice-probe") as pulse:
                pulse.server_info()
            return True
        except Exception:
            return False

    def list_devices(self) -> list[AudioDevice]:
        try:
            with self._pulse_factory("forceaudiodevice") as pulse:
                sinks = [
                    AudioDevice(device.name, device.description or device.name, Direction.PLAYBACK)
                    for device in pulse.sink_list()
                ]
                sources = [
                    AudioDevice(device.name, device.description or device.name, Direction.RECORDING)
                    for device in pulse.source_list()
                ]
                return sinks + sources
        except Exception as exc:
            raise BackendError(f"could not list PulseAudio/PipeWire devices: {exc}") from exc

    @staticmethod
    def _direction_for(role_id: str) -> Direction:
        if role_id == "playback":
            return Direction.PLAYBACK
        if role_id == "recording":
            return Direction.RECORDING
        raise BackendError(f"PulseAudio does not expose audio role '{role_id}'")

    def get_default(self, role_id: str) -> str | None:
        direction = self._direction_for(role_id)
        try:
            with self._pulse_factory("forceaudiodevice") as pulse:
                info = pulse.server_info()
                target = (
                    info.default_sink_name
                    if direction is Direction.PLAYBACK
                    else info.default_source_name
                )
                return None if not target else str(target)
        except Exception as exc:
            raise BackendError(f"could not read Linux {role_id} default: {exc}") from exc

    def set_default(self, role_id: str, device_id: str) -> bool:
        direction = self._direction_for(role_id)
        current = self.get_default(role_id)
        if current == device_id:
            return False
        try:
            with self._pulse_factory("forceaudiodevice") as pulse:
                devices = (
                    pulse.sink_list() if direction is Direction.PLAYBACK else pulse.source_list()
                )
                endpoint = next((device for device in devices if device.name == device_id), None)
                if endpoint is None:
                    raise DeviceNotFoundError(f"device '{device_id}' is no longer available")
                pulse.default_set(endpoint)
        except DeviceNotFoundError:
            raise
        except Exception as exc:
            raise BackendError(f"could not set Linux {role_id} default: {exc}") from exc
        return True


class PipeWireBackend:
    """Use WirePlumber's wpctl with node names obtained from PipeWire's JSON dump."""

    name = "PipeWire/WirePlumber (wpctl)"
    _DEFAULTS = {
        Direction.PLAYBACK: "@DEFAULT_AUDIO_SINK@",
        Direction.RECORDING: "@DEFAULT_AUDIO_SOURCE@",
    }

    def __init__(self, command_runner: CommandRunner | None = None) -> None:
        self._command_runner = command_runner or subprocess.run

    def list_roles(self) -> list[AudioRole]:
        return [
            AudioRole("playback", "Default playback", Direction.PLAYBACK),
            AudioRole("recording", "Default recording", Direction.RECORDING),
        ]

    @staticmethod
    def is_available() -> bool:
        return shutil.which("wpctl") is not None and shutil.which("pw-dump") is not None

    def _run(self, *args: str) -> str:
        try:
            completed = self._command_runner(
                list(args),
                check=True,
                capture_output=True,
                text=True,
                timeout=10,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            raise BackendError(f"PipeWire command '{args[0]}' failed: {exc}") from exc
        return str(completed.stdout)

    def _nodes(self) -> list[tuple[int, str, str]]:
        try:
            data = json.loads(self._run("pw-dump"))
        except json.JSONDecodeError as exc:
            raise BackendError(f"pw-dump returned invalid JSON: {exc}") from exc
        if not isinstance(data, list):
            raise BackendError("pw-dump returned an unexpected JSON structure")
        nodes: list[tuple[int, str, str]] = []
        for entry in data:
            if not isinstance(entry, dict) or entry.get("type") != "PipeWire:Interface:Node":
                continue
            info = entry.get("info", {})
            props = info.get("props", {}) if isinstance(info, dict) else {}
            if not isinstance(props, dict):
                continue
            media_class = props.get("media.class")
            if media_class not in {"Audio/Sink", "Audio/Source"}:
                continue
            node_name = props.get("node.name")
            node_id = entry.get("id")
            if isinstance(node_id, int) and isinstance(node_name, str) and node_name:
                nodes.append((node_id, node_name, str(media_class)))
        return nodes

    @staticmethod
    def _matches_direction(media_class: str, direction: Direction) -> bool:
        if direction is Direction.PLAYBACK:
            return media_class == "Audio/Sink"
        return media_class == "Audio/Source"

    def list_devices(self) -> list[AudioDevice]:
        devices: list[AudioDevice] = []
        for _node_id, node_name, media_class in self._nodes():
            if media_class == "Audio/Sink":
                devices.append(AudioDevice(node_name, node_name, Direction.PLAYBACK))
            elif media_class == "Audio/Source":
                devices.append(AudioDevice(node_name, node_name, Direction.RECORDING))
        return devices

    @staticmethod
    def _direction_for(role_id: str) -> Direction:
        if role_id == "playback":
            return Direction.PLAYBACK
        if role_id == "recording":
            return Direction.RECORDING
        raise BackendError(f"PipeWire/WirePlumber does not expose audio role '{role_id}'")

    def get_default(self, role_id: str) -> str | None:
        direction = self._direction_for(role_id)
        token = self._DEFAULTS[direction]
        output = self._run("wpctl", "inspect", token)
        match = re.search(r'^\s*[* ]*node\.name\s*=\s*"([^"]+)"\s*$', output, re.MULTILINE)
        return match.group(1) if match else None

    def set_default(self, role_id: str, device_id: str) -> bool:
        direction = self._direction_for(role_id)
        if self.get_default(role_id) == device_id:
            return False
        matches = [
            node_id
            for node_id, node_name, media_class in self._nodes()
            if node_name == device_id and self._matches_direction(media_class, direction)
        ]
        if not matches:
            raise DeviceNotFoundError(f"PipeWire device '{device_id}' is not an available endpoint")
        self._run("wpctl", "set-default", str(matches[0]))
        return True
