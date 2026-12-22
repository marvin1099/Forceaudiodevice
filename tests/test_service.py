import pytest

from forceaudiodevice.errors import DeviceNotFoundError, UnsupportedFeatureError
from forceaudiodevice.models import AudioDevice, AudioRole, DevicePolicy, Direction
from forceaudiodevice.service import AudioService


class FakeBackend:
    name = "fake"

    def __init__(self, roles=None):
        self.roles = roles or [
            AudioRole("playback.console", "Playback Console", Direction.PLAYBACK),
            AudioRole("playback.multimedia", "Playback Multimedia", Direction.PLAYBACK),
            AudioRole("playback.communications", "Playback Communications", Direction.PLAYBACK),
            AudioRole("recording.console", "Recording Console", Direction.RECORDING),
            AudioRole("recording.multimedia", "Recording Multimedia", Direction.RECORDING),
            AudioRole("recording.communications", "Recording Communications", Direction.RECORDING),
        ]
        self.devices = [
            AudioDevice("out-a", "Output A", Direction.PLAYBACK),
            AudioDevice("out-b", "Output B", Direction.PLAYBACK),
            AudioDevice("in-a", "Input A", Direction.RECORDING),
            AudioDevice("in-b", "Input B", Direction.RECORDING),
        ]
        self.defaults = {}
        self.calls = []

    def list_roles(self):
        return self.roles

    def list_devices(self):
        return self.devices

    def get_default(self, role_id):
        return self.defaults.get(role_id)

    def set_default(self, role_id, device_id):
        self.calls.append((role_id, device_id))
        changed = self.defaults.get(role_id) != device_id
        self.defaults[role_id] = device_id
        return changed


def test_apply_sets_every_configured_os_role():
    backend = FakeBackend()
    service = AudioService(backend)
    policy = DevicePolicy(
        {
            "playback.console": "out-a",
            "playback.multimedia": "out-a",
            "playback.communications": "out-b",
            "recording.console": "in-a",
            "recording.multimedia": "in-a",
            "recording.communications": "in-b",
        }
    )

    changed = service.apply(policy)

    assert changed == list(policy.assignments())
    assert backend.calls == list(policy.assignments().items())


def test_apply_validates_all_devices_before_first_change():
    backend = FakeBackend()

    with pytest.raises(DeviceNotFoundError, match="missing"):
        AudioService(backend).apply(
            DevicePolicy(
                {
                    "playback.console": "out-a",
                    "recording.console": "missing",
                    "playback.communications": "out-b",
                }
            )
        )

    assert backend.calls == []


def test_apply_rejects_wrong_direction_before_change():
    backend = FakeBackend()

    with pytest.raises(DeviceNotFoundError, match="recording"):
        AudioService(backend).apply(DevicePolicy({"recording.console": "out-a"}))

    assert backend.calls == []


def test_platform_specific_role_is_rejected_before_change():
    backend = FakeBackend(
        [
            AudioRole("playback", "Default playback", Direction.PLAYBACK),
            AudioRole("recording", "Default recording", Direction.RECORDING),
        ]
    )

    with pytest.raises(UnsupportedFeatureError, match="not exposed"):
        AudioService(backend).apply(
            DevicePolicy({"playback": "out-a", "playback.communications": "out-b"})
        )

    assert backend.calls == []


def test_apply_empty_policy_is_rejected():
    with pytest.raises(UnsupportedFeatureError, match="no configured"):
        AudioService(FakeBackend()).apply(DevicePolicy())
