from forceaudiodevice.models import Direction
from forceaudiodevice.platforms.macos import (
    _SELECTOR_DEFAULT_INPUT,
    _SELECTOR_DEFAULT_OUTPUT,
    _SELECTOR_DEFAULT_SYSTEM_OUTPUT,
    MacDeviceRecord,
    MacOSBackend,
)


class FakeCoreAudio:
    def __init__(self):
        self.devices = [
            MacDeviceRecord(10, "uid-output", "Headphones", True, False),
            MacDeviceRecord(11, "uid-input", "USB microphone", False, True),
            MacDeviceRecord(12, "uid-duplex", "Headset", True, True),
        ]
        self.defaults = {
            _SELECTOR_DEFAULT_OUTPUT: 10,
            _SELECTOR_DEFAULT_INPUT: 11,
            _SELECTOR_DEFAULT_SYSTEM_OUTPUT: 10,
        }
        self.set_calls = []

    def enumerate_devices(self):
        return self.devices

    def default_device_id(self, selector):
        return self.defaults.get(selector)

    def set_default_device(self, selector, device_id):
        self.set_calls.append((selector, device_id))
        self.defaults[selector] = device_id


def test_macos_exposes_regular_and_system_sounds_roles():
    backend = MacOSBackend(FakeCoreAudio())

    assert [(role.id, role.direction) for role in backend.list_roles()] == [
        ("playback", Direction.PLAYBACK),
        ("recording", Direction.RECORDING),
        ("system-sounds-playback", Direction.PLAYBACK),
    ]


def test_macos_device_enumeration_uses_uid_and_reports_duplex():
    devices = MacOSBackend(FakeCoreAudio()).list_devices()

    assert [(device.id, device.direction) for device in devices] == [
        ("uid-output", Direction.PLAYBACK),
        ("uid-input", Direction.RECORDING),
        ("uid-duplex", Direction.PLAYBACK),
        ("uid-duplex", Direction.RECORDING),
    ]


def test_macos_system_sounds_output_is_independent_from_regular_output():
    core_audio = FakeCoreAudio()
    backend = MacOSBackend(core_audio)

    assert backend.set_default("system-sounds-playback", "uid-duplex") is True

    assert core_audio.set_calls == [(_SELECTOR_DEFAULT_SYSTEM_OUTPUT, 12)]
    assert backend.get_default("system-sounds-playback") == "uid-duplex"
    assert backend.get_default("playback") == "uid-output"
