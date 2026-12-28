from enum import IntEnum
from types import SimpleNamespace

from forceaudiodevice.models import Direction
from forceaudiodevice.platforms.windows import WindowsBackend


class Flow(IntEnum):
    RENDER = 0
    CAPTURE = 1
    ALL = 2


class NativeRole(IntEnum):
    CONSOLE = 0
    MULTIMEDIA = 1
    COMMUNICATIONS = 2


class FakeEndpoint:
    def __init__(self, device_id):
        self.device_id = device_id

    def GetId(self):
        return self.device_id


class FakeWindowsAudio:
    def __init__(self):
        self.defaults = {}
        self.set_calls = []
        self.endpoints = [
            SimpleNamespace(id="out-id", FriendlyName="Speaker"),
            SimpleNamespace(id="in-id", FriendlyName="Microphone"),
        ]

    def GetAllDevices(self, **_kwargs):
        return self.endpoints

    def GetEndpointDataFlow(self, device_id, outputType=0):
        assert outputType == 1
        return Flow.RENDER if device_id == "out-id" else Flow.CAPTURE

    def GetDeviceEnumerator(self):
        return self

    def GetDefaultAudioEndpoint(self, flow, role):
        if (flow, role) not in self.defaults:
            return None
        return FakeEndpoint(self.defaults[(flow, role)])

    def SetDefaultDevice(self, device_id, roles):
        self.set_calls.append((device_id, roles))
        flow = Flow.RENDER if device_id == "out-id" else Flow.CAPTURE
        for role in roles:
            self.defaults[(flow, role)] = device_id


def backend():
    return WindowsBackend(
        FakeWindowsAudio(),
        data_flow=SimpleNamespace(
            eRender=Flow.RENDER,
            eCapture=Flow.CAPTURE,
            eAll=Flow.ALL,
        ),
        device_state=SimpleNamespace(ACTIVE=1),
        roles=SimpleNamespace(
            eConsole=NativeRole.CONSOLE,
            eMultimedia=NativeRole.MULTIMEDIA,
            eCommunications=NativeRole.COMMUNICATIONS,
        ),
    )


def test_windows_exposes_all_six_native_role_combinations():
    assert [role.id for role in backend().list_roles()] == [
        "playback.console",
        "playback.multimedia",
        "playback.communications",
        "recording.console",
        "recording.multimedia",
        "recording.communications",
    ]


def test_windows_enumeration_maps_render_and_capture_directions():
    devices = backend().list_devices()

    assert [(item.id, item.direction) for item in devices] == [
        ("out-id", Direction.PLAYBACK),
        ("in-id", Direction.RECORDING),
    ]


def test_windows_sets_a_single_native_role():
    audio_backend = backend()

    assert audio_backend.set_default("playback.console", "out-id") is True
    assert audio_backend._audio.set_calls == [("out-id", [NativeRole.CONSOLE])]
    assert audio_backend.get_default("playback.console") == "out-id"
    assert audio_backend.set_default("playback.console", "out-id") is False


def test_windows_communication_default_is_independent():
    audio_backend = backend()

    assert audio_backend.set_default("recording.communications", "in-id") is True
    assert audio_backend._audio.set_calls == [("in-id", [NativeRole.COMMUNICATIONS])]
    assert audio_backend.get_default("recording.communications") == "in-id"
