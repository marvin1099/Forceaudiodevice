"""Interactive terminal configuration for device profiles."""

from __future__ import annotations

from collections.abc import Callable

from forceaudiodevice.models import AudioDevice, AudioRole, DevicePolicy, ProfileConfig
from forceaudiodevice.service import AudioService

InputFunction = Callable[[str], str]


def _show_current(role: AudioRole, device_id: str | None, devices: list[AudioDevice]) -> str:
    if device_id is None:
        return "leave unchanged"
    device = next(
        (
            candidate
            for candidate in devices
            if candidate.id == device_id and candidate.direction is role.direction
        ),
        None,
    )
    if device is None:
        return f"{device_id} (not currently available)"
    return f"{device.name} [{device.id}]"


def configure_profile(
    service: AudioService,
    config: ProfileConfig,
    profile_name: str,
    input_fn: InputFunction | None = None,
) -> ProfileConfig:
    """Prompt for assignments and return an updated profile config."""
    prompt = input_fn or input
    current_policy = config.profiles.get(profile_name, DevicePolicy())
    if profile_name not in config.profiles:
        ProfileConfig({profile_name: current_policy}, profile_name)
    defaults = dict(current_policy.defaults)
    devices = service.list_devices()

    print(f"Configuring profile '{profile_name}'.")
    print("Press Enter to keep the current value, or enter 0 to leave a role unchanged.")
    for role in service.list_roles():
        role_devices = [device for device in devices if device.direction is role.direction]
        current_id = defaults.get(role.id)
        print(f"\n{role.name} ({role.id}) — current: {_show_current(role, current_id, devices)}")
        if not role_devices:
            print("  No compatible devices are currently available.")
        for index, device in enumerate(role_devices, start=1):
            print(f"  {index}) {device.name} [{device.id}]")

        while True:
            answer = prompt("Device number [Enter keeps current, 0 leaves unchanged]: ").strip()
            if not answer:
                break
            if answer == "0":
                defaults[role.id] = None
                break
            if answer.isdecimal() and 1 <= int(answer) <= len(role_devices):
                defaults[role.id] = role_devices[int(answer) - 1].id
                break
            if role_devices:
                print(f"Enter a number from 1 to {len(role_devices)}, 0, or press Enter.")
            else:
                print("No devices are available; enter 0 or press Enter.")

    profiles = dict(config.profiles)
    profiles[profile_name] = DevicePolicy(defaults)
    return ProfileConfig(profiles, config.active_profile)
