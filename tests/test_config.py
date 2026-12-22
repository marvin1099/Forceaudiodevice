import json

import pytest

from forceaudiodevice.config import (
    load_legacy_policy,
    load_policy,
    load_profile_config,
    save_policy,
    save_profile_config,
)
from forceaudiodevice.errors import ConfigurationError
from forceaudiodevice.models import DevicePolicy, ProfileConfig


def test_policy_round_trip_uses_versioned_role_mapping(tmp_path):
    policy = DevicePolicy(
        {
            "playback.console": "out-id",
            "recording.console": "in-id",
            "playback.communications": "call-out-id",
            "recording.communications": "call-in-id",
        }
    )
    path = tmp_path / "nested" / "devices.json"

    save_policy(path, policy)

    assert load_policy(path) == policy
    assert json.loads(path.read_text(encoding="utf-8")) == {
        "version": 1,
        "defaults": {
            "playback.console": "out-id",
            "recording.console": "in-id",
            "playback.communications": "call-out-id",
            "recording.communications": "call-in-id",
        },
    }


def test_profile_config_round_trip_preserves_active_profile(tmp_path):
    config = ProfileConfig(
        {
            "default": DevicePolicy({"playback": "speakers"}),
            "gaming": DevicePolicy({"playback": "headset", "recording": None}),
        },
        active_profile="gaming",
    )
    path = tmp_path / "profiles.json"

    save_profile_config(path, config)

    assert load_profile_config(path) == config
    assert load_policy(path) == config.profiles["gaming"]
    assert json.loads(path.read_text(encoding="utf-8")) == {
        "version": 2,
        "active_profile": "gaming",
        "profiles": {
            "default": {"defaults": {"playback": "speakers"}},
            "gaming": {"defaults": {"playback": "headset", "recording": None}},
        },
    }


def test_existing_single_policy_config_loads_as_default_profile(tmp_path):
    path = tmp_path / "single-policy.json"
    save_policy(path, DevicePolicy({"playback": "speakers"}))

    config = load_profile_config(path)

    assert config.active_profile == "default"
    assert config.active_policy == DevicePolicy({"playback": "speakers"})


def test_legacy_config_keys_expand_to_all_windows_role_defaults(tmp_path):
    path = tmp_path / "old.json"
    path.write_text(
        json.dumps(
            {
                "Default Speaker": "out-id",
                "Default Microfon": "in-id",
                "Default Communication Speaker": "call-out-id",
                "Default Communication Microfon": "call-in-id",
            }
        ),
        encoding="utf-8",
    )

    policy = load_legacy_policy(path)

    assert policy.defaults == {
        "playback.console": "out-id",
        "playback.multimedia": "out-id",
        "recording.console": "in-id",
        "recording.multimedia": "in-id",
        "playback.communications": "call-out-id",
        "recording.communications": "call-in-id",
    }


@pytest.mark.parametrize(
    "mapping",
    [
        {"version": True, "defaults": {}},
        {"version": 2, "defaults": {}},
        {"version": 1, "devices": {}},
        {"version": 1, "defaults": {"not a role": "id"}},
        {"version": 1, "defaults": {"playback": ""}},
        {"version": 1, "defaults": {"playback": 12}},
        {
            "version": 2,
            "active_profile": "missing",
            "profiles": {"default": {"defaults": {}}},
        },
        {
            "version": 2,
            "active_profile": "default",
            "profiles": {"bad profile": {"defaults": {}}},
        },
    ],
)
def test_invalid_config_is_rejected(mapping):
    with pytest.raises(ValueError):
        ProfileConfig.from_mapping(mapping)


def test_invalid_json_is_reported_without_replacing_it(tmp_path):
    path = tmp_path / "devices.json"
    path.write_text("{invalid", encoding="utf-8")

    with pytest.raises(ConfigurationError, match="invalid JSON"):
        load_policy(path)

    assert path.read_text(encoding="utf-8") == "{invalid"


def test_old_config_can_be_loaded_by_general_loader(tmp_path):
    path = tmp_path / "legacy.json"
    path.write_text(json.dumps({"Default Speaker": "out-id"}), encoding="utf-8")

    assert load_policy(path).defaults["playback.console"] == "out-id"
    assert load_policy(path).defaults["playback.multimedia"] == "out-id"


def test_empty_legacy_string_means_unconfigured():
    policy = DevicePolicy.from_legacy_mapping({"Default Speaker": ""})

    assert policy.assignments() == {}


def test_device_policy_rejects_empty_direct_value():
    with pytest.raises(ValueError, match="non-empty"):
        DevicePolicy({"playback": "  "})
