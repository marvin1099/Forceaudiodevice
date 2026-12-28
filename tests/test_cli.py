import json

from forceaudiodevice import cli
from forceaudiodevice.config import (
    load_policy,
    load_profile_config,
    save_profile_config,
)
from forceaudiodevice.models import AudioDevice, AudioRole, DevicePolicy, Direction, ProfileConfig
from forceaudiodevice.service import AudioService


class FakeBackend:
    name = "fake"

    def __init__(self):
        self.defaults = {}
        self.calls = []

    def list_roles(self):
        return [AudioRole("playback", "Default playback", Direction.PLAYBACK)]

    def list_devices(self):
        return [
            AudioDevice("out-id", "Speaker", Direction.PLAYBACK),
            AudioDevice("headset-id", "Headset", Direction.PLAYBACK),
        ]

    def get_default(self, role_id):
        return self.defaults.get(role_id)

    def set_default(self, role_id, device_id):
        self.calls.append((role_id, device_id))
        changed = self.defaults.get(role_id) != device_id
        self.defaults[role_id] = device_id
        return changed


def test_init_writes_blank_config_without_constructing_backend(tmp_path, capsys):
    path = tmp_path / "nested" / "devices.json"

    assert cli.main(["init", "--config", str(path)]) == 0

    assert load_policy(path).defaults == {}
    assert "Created" in capsys.readouterr().out


def test_cli_set_uses_platform_role_and_validated_device(monkeypatch, capsys):
    backend = FakeBackend()
    monkeypatch.setattr(cli, "_service", lambda: AudioService(backend))

    assert cli.main(["set", "playback", "out-id"]) == 0

    assert backend.calls == [("playback", "out-id")]
    assert "Updated playback" in capsys.readouterr().out


def test_cli_import_legacy_converts_without_backend(tmp_path):
    source = tmp_path / "legacy.json"
    output = tmp_path / "modern.json"
    source.write_text(json.dumps({"Default Speaker": "old-out-id"}), encoding="utf-8")

    assert cli.main(["import-legacy", str(source), "--output", str(output)]) == 0

    policy = load_policy(output)
    assert policy.defaults["playback.console"] == "old-out-id"
    assert policy.defaults["playback.multimedia"] == "old-out-id"


def test_apply_profile_persists_selection_and_applies_it(monkeypatch, tmp_path, capsys):
    backend = FakeBackend()
    monkeypatch.setattr(cli, "_service", lambda: AudioService(backend))
    path = tmp_path / "profiles.json"
    save_profile_config(
        path,
        ProfileConfig(
            {
                "default": DevicePolicy({"playback": "out-id"}),
                "gaming": DevicePolicy({"playback": "headset-id"}),
            }
        ),
    )

    assert cli.main(["apply", "--config", str(path), "--profile", "gaming"]) == 0

    assert load_profile_config(path).active_profile == "gaming"
    assert backend.calls == [("playback", "headset-id")]
    assert "Active profile: gaming" in capsys.readouterr().out


def test_apply_without_profile_uses_persisted_active_profile(monkeypatch, tmp_path):
    backend = FakeBackend()
    monkeypatch.setattr(cli, "_service", lambda: AudioService(backend))
    path = tmp_path / "profiles.json"
    save_profile_config(
        path,
        ProfileConfig(
            {
                "default": DevicePolicy({"playback": "out-id"}),
                "gaming": DevicePolicy({"playback": "headset-id"}),
            },
            active_profile="gaming",
        ),
    )

    assert cli.main(["apply", "--config", str(path)]) == 0

    assert backend.calls == [("playback", "headset-id")]


def test_profile_create_and_copy_leave_active_profile_unchanged(monkeypatch, tmp_path):
    backend = FakeBackend()
    monkeypatch.setattr(cli, "_service", lambda: backend)
    path = tmp_path / "profiles.json"
    save_profile_config(
        path,
        ProfileConfig({"default": DevicePolicy({"playback": "out-id"})}),
    )

    assert cli.main(["profile", "create", "fresh", "--config", str(path)]) == 0
    assert cli.main(["profile", "copy", "default", "gaming", "--config", str(path)]) == 0

    config = load_profile_config(path)
    assert config.active_profile == "default"
    assert config.profiles["fresh"] == DevicePolicy()
    assert config.profiles["gaming"] == config.profiles["default"]
    assert backend.calls == []


def test_configure_interactively_saves_a_new_profile(monkeypatch, tmp_path):
    backend = FakeBackend()
    monkeypatch.setattr(cli, "_service", lambda: AudioService(backend))
    inputs = iter(["2", ""])
    monkeypatch.setattr("builtins.input", lambda _prompt: next(inputs))
    path = tmp_path / "profiles.json"
    save_profile_config(path, ProfileConfig({"default": DevicePolicy()}))

    assert cli.main(["configure", "--config", str(path), "--profile", "gaming"]) == 0

    config = load_profile_config(path)
    assert config.active_profile == "default"
    assert config.profiles["gaming"] == DevicePolicy({"playback": "headset-id"})
    assert backend.calls == []


def test_invalid_profile_is_not_activated_or_applied(monkeypatch, tmp_path, capsys):
    backend = FakeBackend()
    monkeypatch.setattr(cli, "_service", lambda: AudioService(backend))
    path = tmp_path / "profiles.json"
    save_profile_config(
        path,
        ProfileConfig(
            {
                "default": DevicePolicy({"playback": "out-id"}),
                "gaming": DevicePolicy({"playback": "missing-id"}),
            }
        ),
    )

    assert cli.main(["apply", "--config", str(path), "--profile", "gaming"]) == 2

    assert load_profile_config(path).active_profile == "default"
    assert backend.calls == []
    assert "no available playback device" in capsys.readouterr().err


def test_watch_once_applies_active_profile_and_exits(monkeypatch, tmp_path):
    backend = FakeBackend()
    monkeypatch.setattr(cli, "_service", lambda: AudioService(backend))
    monkeypatch.setattr(
        cli.time, "sleep", lambda _interval: (_ for _ in ()).throw(AssertionError("sleep called"))
    )
    path = tmp_path / "profiles.json"
    save_profile_config(
        path,
        ProfileConfig(
            {
                "default": DevicePolicy({"playback": "out-id"}),
                "gaming": DevicePolicy({"playback": "headset-id"}),
            },
            active_profile="gaming",
        ),
    )

    assert cli.main(["watch", "--config", str(path), "--once", "--interval", "0"]) == 0

    assert backend.calls == [("playback", "headset-id")]


def test_watch_picks_up_a_persisted_profile_switch(monkeypatch, tmp_path):
    backend = FakeBackend()
    monkeypatch.setattr(cli, "_service", lambda: AudioService(backend))
    path = tmp_path / "profiles.json"
    save_profile_config(
        path,
        ProfileConfig(
            {
                "default": DevicePolicy({"playback": "out-id"}),
                "gaming": DevicePolicy({"playback": "headset-id"}),
            }
        ),
    )
    sleep_calls = 0

    def switch_after_first_pass(_interval):
        nonlocal sleep_calls
        sleep_calls += 1
        if sleep_calls == 1:
            config = load_profile_config(path).select("gaming")
            save_profile_config(path, config)
        else:
            raise KeyboardInterrupt

    monkeypatch.setattr(cli.time, "sleep", switch_after_first_pass)

    assert cli.main(["watch", "--config", str(path), "--interval", "0.01"]) == 130

    assert backend.calls == [
        ("playback", "out-id"),
        ("playback", "headset-id"),
    ]
