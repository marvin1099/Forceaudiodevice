"""macOS Core Audio adapter for regular and system-sounds defaults."""

from __future__ import annotations

import ctypes
import struct
from dataclasses import dataclass
from typing import Any

from forceaudiodevice.errors import BackendError, DeviceNotFoundError
from forceaudiodevice.models import AudioDevice, AudioRole, Direction

_SYSTEM_OBJECT = 1
_GLOBAL_SCOPE = int.from_bytes(b"glob", "big")
_INPUT_SCOPE = int.from_bytes(b"inpt", "big")
_OUTPUT_SCOPE = int.from_bytes(b"outp", "big")
_MAIN_ELEMENT = 0
_SELECTOR_DEVICES = int.from_bytes(b"dev#", "big")
_SELECTOR_DEFAULT_INPUT = int.from_bytes(b"dIn ", "big")
_SELECTOR_DEFAULT_OUTPUT = int.from_bytes(b"dOut", "big")
_SELECTOR_DEFAULT_SYSTEM_OUTPUT = int.from_bytes(b"sOut", "big")
_SELECTOR_NAME = int.from_bytes(b"lnam", "big")
_SELECTOR_UID = int.from_bytes(b"uid ", "big")
_SELECTOR_STREAMS = int.from_bytes(b"stm#", "big")
_UTF8_ENCODING = 0x08000100


class _PropertyAddress(ctypes.Structure):
    _fields_ = [
        ("selector", ctypes.c_uint32),
        ("scope", ctypes.c_uint32),
        ("element", ctypes.c_uint32),
    ]


@dataclass(frozen=True, slots=True)
class MacDeviceRecord:
    """Native device details returned by the Core Audio wrapper."""

    object_id: int
    uid: str
    name: str
    has_playback: bool
    has_recording: bool


class _CoreAudioAPI:
    """Small ctypes wrapper around Core Audio's public AudioObject API."""

    def __init__(self) -> None:
        try:
            self._audio = ctypes.CDLL("/System/Library/Frameworks/CoreAudio.framework/CoreAudio")
            self._foundation = ctypes.CDLL(
                "/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation"
            )
        except OSError as exc:
            raise BackendError(f"could not load macOS Core Audio frameworks: {exc}") from exc

        address_pointer = ctypes.POINTER(_PropertyAddress)
        self._audio.AudioObjectGetPropertyDataSize.argtypes = [
            ctypes.c_uint32,
            address_pointer,
            ctypes.c_uint32,
            ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_uint32),
        ]
        self._audio.AudioObjectGetPropertyDataSize.restype = ctypes.c_int32
        self._audio.AudioObjectGetPropertyData.argtypes = [
            ctypes.c_uint32,
            address_pointer,
            ctypes.c_uint32,
            ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_uint32),
            ctypes.c_void_p,
        ]
        self._audio.AudioObjectGetPropertyData.restype = ctypes.c_int32
        self._audio.AudioObjectIsPropertySettable.argtypes = [
            ctypes.c_uint32,
            address_pointer,
            ctypes.POINTER(ctypes.c_bool),
        ]
        self._audio.AudioObjectIsPropertySettable.restype = ctypes.c_int32
        self._audio.AudioObjectSetPropertyData.argtypes = [
            ctypes.c_uint32,
            address_pointer,
            ctypes.c_uint32,
            ctypes.c_void_p,
            ctypes.c_uint32,
            ctypes.c_void_p,
        ]
        self._audio.AudioObjectSetPropertyData.restype = ctypes.c_int32

        self._foundation.CFStringGetLength.argtypes = [ctypes.c_void_p]
        self._foundation.CFStringGetLength.restype = ctypes.c_long
        self._foundation.CFStringGetMaximumSizeForEncoding.argtypes = [
            ctypes.c_long,
            ctypes.c_uint32,
        ]
        self._foundation.CFStringGetMaximumSizeForEncoding.restype = ctypes.c_long
        self._foundation.CFStringGetCString.argtypes = [
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_long,
            ctypes.c_uint32,
        ]
        self._foundation.CFStringGetCString.restype = ctypes.c_bool
        self._foundation.CFRelease.argtypes = [ctypes.c_void_p]
        self._foundation.CFRelease.restype = None

    @staticmethod
    def _address(selector: int, scope: int = _GLOBAL_SCOPE) -> _PropertyAddress:
        return _PropertyAddress(selector, scope, _MAIN_ELEMENT)

    @staticmethod
    def _check(status: int, operation: str) -> None:
        if status != 0:
            raise BackendError(f"Core Audio {operation} failed with OSStatus {status:#x}")

    def _property_size(
        self,
        object_id: int,
        selector: int,
        scope: int = _GLOBAL_SCOPE,
        *,
        optional: bool = False,
    ) -> int:
        address = self._address(selector, scope)
        size = ctypes.c_uint32()
        status = self._audio.AudioObjectGetPropertyDataSize(
            object_id, ctypes.byref(address), 0, None, ctypes.byref(size)
        )
        if status != 0 and optional:
            return 0
        self._check(status, "property size query")
        return size.value

    def _property_data(self, object_id: int, selector: int, scope: int = _GLOBAL_SCOPE) -> bytes:
        size = self._property_size(object_id, selector, scope)
        if size == 0:
            return b""
        address = self._address(selector, scope)
        buffer = ctypes.create_string_buffer(size)
        data_size = ctypes.c_uint32(size)
        status = self._audio.AudioObjectGetPropertyData(
            object_id,
            ctypes.byref(address),
            0,
            None,
            ctypes.byref(data_size),
            ctypes.cast(buffer, ctypes.c_void_p),
        )
        self._check(status, "property read")
        return buffer.raw[: data_size.value]

    def _string_property(self, object_id: int, selector: int) -> str:
        raw = self._property_data(object_id, selector)
        if len(raw) < ctypes.sizeof(ctypes.c_void_p):
            return ""
        pointer = ctypes.c_void_p.from_buffer_copy(raw).value
        if pointer is None:
            return ""
        length = self._foundation.CFStringGetLength(pointer)
        max_size = self._foundation.CFStringGetMaximumSizeForEncoding(length, _UTF8_ENCODING) + 1
        buffer = ctypes.create_string_buffer(max_size)
        try:
            converted = self._foundation.CFStringGetCString(
                pointer, ctypes.cast(buffer, ctypes.c_void_p), max_size, _UTF8_ENCODING
            )
            if not converted:
                raise BackendError("Core Audio could not convert a device string to UTF-8")
            return buffer.value.decode("utf-8")
        finally:
            self._foundation.CFRelease(pointer)

    def enumerate_devices(self) -> list[MacDeviceRecord]:
        raw_ids = self._property_data(_SYSTEM_OBJECT, _SELECTOR_DEVICES)
        if len(raw_ids) % ctypes.sizeof(ctypes.c_uint32):
            raise BackendError("Core Audio returned a malformed device-ID array")
        count = len(raw_ids) // ctypes.sizeof(ctypes.c_uint32)
        device_ids = (ctypes.c_uint32 * count).from_buffer_copy(raw_ids)
        devices: list[MacDeviceRecord] = []
        for object_id in device_ids:
            try:
                uid = self._string_property(object_id, _SELECTOR_UID)
                name = self._string_property(object_id, _SELECTOR_NAME)
                has_playback = (
                    self._property_size(object_id, _SELECTOR_STREAMS, _OUTPUT_SCOPE, optional=True)
                    > 0
                )
                has_recording = (
                    self._property_size(object_id, _SELECTOR_STREAMS, _INPUT_SCOPE, optional=True)
                    > 0
                )
            except BackendError:
                continue
            if uid and name and (has_playback or has_recording):
                devices.append(MacDeviceRecord(object_id, uid, name, has_playback, has_recording))
        return devices

    def default_device_id(self, selector: int) -> int | None:
        raw = self._property_data(_SYSTEM_OBJECT, selector)
        if len(raw) < ctypes.sizeof(ctypes.c_uint32):
            return None
        object_id = struct.unpack_from("=I", raw)[0]
        return object_id or None

    def set_default_device(self, selector: int, object_id: int) -> None:
        address = self._address(selector)
        settable = ctypes.c_bool()
        status = self._audio.AudioObjectIsPropertySettable(
            _SYSTEM_OBJECT, ctypes.byref(address), ctypes.byref(settable)
        )
        self._check(status, "settable-property query")
        if not settable.value:
            raise BackendError("Core Audio reports that this default-device property is read-only")
        value = ctypes.c_uint32(object_id)
        status = self._audio.AudioObjectSetPropertyData(
            _SYSTEM_OBJECT,
            ctypes.byref(address),
            0,
            None,
            ctypes.sizeof(value),
            ctypes.byref(value),
        )
        self._check(status, "default-device update")


class MacOSBackend:
    """Manage macOS regular input/output and separate system-sounds output."""

    name = "macOS Core Audio"
    _ROLE_SPECS = {
        "playback": (_SELECTOR_DEFAULT_OUTPUT, Direction.PLAYBACK),
        "recording": (_SELECTOR_DEFAULT_INPUT, Direction.RECORDING),
        "system-sounds-playback": (_SELECTOR_DEFAULT_SYSTEM_OUTPUT, Direction.PLAYBACK),
    }

    def __init__(self, core_audio_api: Any | None = None) -> None:
        self._api = core_audio_api or _CoreAudioAPI()

    def list_roles(self) -> list[AudioRole]:
        return [
            AudioRole("playback", "Default output", Direction.PLAYBACK),
            AudioRole("recording", "Default input", Direction.RECORDING),
            AudioRole(
                "system-sounds-playback",
                "System-sounds output",
                Direction.PLAYBACK,
            ),
        ]

    def list_devices(self) -> list[AudioDevice]:
        devices: list[AudioDevice] = []
        for record in self._api.enumerate_devices():
            if record.has_playback:
                devices.append(AudioDevice(record.uid, record.name, Direction.PLAYBACK))
            if record.has_recording:
                devices.append(AudioDevice(record.uid, record.name, Direction.RECORDING))
        return devices

    def get_default(self, role_id: str) -> str | None:
        try:
            selector, _direction = self._ROLE_SPECS[role_id]
        except KeyError as exc:
            raise BackendError(f"Core Audio does not expose role '{role_id}'") from exc
        object_id = self._api.default_device_id(selector)
        if object_id is None:
            return None
        device = next(
            (record for record in self._api.enumerate_devices() if record.object_id == object_id),
            None,
        )
        return device.uid if device is not None else None

    def set_default(self, role_id: str, device_id: str) -> bool:
        try:
            selector, direction = self._ROLE_SPECS[role_id]
        except KeyError as exc:
            raise BackendError(f"Core Audio does not expose role '{role_id}'") from exc
        record = next(
            (
                item
                for item in self._api.enumerate_devices()
                if item.uid == device_id
                and (item.has_playback if direction is Direction.PLAYBACK else item.has_recording)
            ),
            None,
        )
        if record is None:
            raise DeviceNotFoundError(
                f"macOS device '{device_id}' is not an available {direction.value} endpoint"
            )
        if self._api.default_device_id(selector) == record.object_id:
            return False
        self._api.set_default_device(selector, record.object_id)
        return True
