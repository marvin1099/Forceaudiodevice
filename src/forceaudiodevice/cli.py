"""Command-line entry point."""

from __future__ import annotations

import argparse
import sys
import time
from collections.abc import Sequence
from pathlib import Path

from forceaudiodevice import __version__
from forceaudiodevice.config import (
    default_config_path,
    load_legacy_policy,
    load_profile_config,
    save_profile_config,
)
from forceaudiodevice.configurator import configure_profile
from forceaudiodevice.errors import ForceAudioDeviceError
from forceaudiodevice.models import AudioDevice, DevicePolicy, Direction, ProfileConfig
from forceaudiodevice.platforms.factory import create_backend
from forceaudiodevice.service import AudioService


def _config_argument(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--config",
        type=Path,
        default=default_config_path(),
        help=f"profile config JSON path (default: {default_config_path()})",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="forceaudiodevice",
        description="List and manage system playback and recording defaults.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("list", help="list audio roles, current defaults, and devices")
    commands.add_parser("status", help="show current defaults for all exposed roles")

    set_parser = commands.add_parser("set", help="set one default role")
    set_parser.add_argument("role_id", help="role ID shown by 'list'")
    set_parser.add_argument("device_id", help="exact ID shown by 'list'")

    init_parser = commands.add_parser("init", help="write an empty profile config")
    _config_argument(init_parser)
    init_parser.add_argument(
        "--force",
        action="store_true",
        help="replace an existing config file",
    )

    apply_parser = commands.add_parser(
        "apply", help="apply the active profile or select and apply another profile"
    )
    _config_argument(apply_parser)
    apply_parser.add_argument(
        "--profile",
        help="select this configured profile, persist it as active, and apply it now",
    )

    profile_parser = commands.add_parser("profile", help="list or create saved profiles")
    profile_commands = profile_parser.add_subparsers(dest="profile_command", required=True)
    profile_list_parser = profile_commands.add_parser("list", help="list saved profiles")
    _config_argument(profile_list_parser)
    profile_create_parser = profile_commands.add_parser(
        "create", help="create a fresh, empty profile"
    )
    profile_create_parser.add_argument("name")
    _config_argument(profile_create_parser)
    profile_copy_parser = profile_commands.add_parser(
        "copy", help="copy an existing profile to a new name"
    )
    profile_copy_parser.add_argument("source")
    profile_copy_parser.add_argument("destination")
    _config_argument(profile_copy_parser)

    configure_parser = commands.add_parser(
        "configure", help="interactively choose devices for a profile"
    )
    _config_argument(configure_parser)
    configure_parser.add_argument(
        "--profile",
        help="profile to edit (defaults to the currently active profile)",
    )

    watch_parser = commands.add_parser("watch", help="continuously enforce the active profile")
    _config_argument(watch_parser)
    watch_parser.add_argument(
        "--interval", type=float, default=1.0, help="poll interval in seconds"
    )
    watch_parser.add_argument(
        "--once", action="store_true", help="apply the active profile once, then exit"
    )

    import_parser = commands.add_parser(
        "import-legacy",
        help="convert an original four-key JSON config without applying it",
    )
    import_parser.add_argument("source", type=Path)
    import_parser.add_argument("--output", type=Path, default=default_config_path())

    return parser


def _service() -> AudioService:
    return AudioService(create_backend())


def _device_name(devices: list[AudioDevice], device_id: str | None, direction: Direction) -> str:
    if device_id is None:
        return "not set"
    device = next(
        (item for item in devices if item.id == device_id and item.direction is direction),
        None,
    )
    if device is None:
        return f"{device_id} (not currently available)"
    return f"{device.name} [{device.id}]"


def _print_devices(service: AudioService) -> None:
    devices = service.list_devices()
    roles = service.list_roles()
    defaults = {role.id: service.get_default(role.id) for role in roles}

    print(f"Backend: {service.backend.name}")
    print("Default roles:")
    for role in roles:
        current = _device_name(devices, defaults[role.id], role.direction)
        print(f"  {role.id:<28} {role.name}: {current}")
    print("Devices:")
    if not devices:
        print("  No audio devices were found.")
        return
    for device in devices:
        selected_roles = [
            role.id
            for role in roles
            if defaults[role.id] == device.id and role.direction is device.direction
        ]
        marker = "*" if selected_roles else " "
        role_text = f" ({', '.join(selected_roles)})" if selected_roles else ""
        print(f"{marker} {device.direction.value:<9} {device.name} [{device.id}]{role_text}")


def _print_status(service: AudioService) -> None:
    devices = service.list_devices()
    for role in service.list_roles():
        current = service.get_default(role.id)
        print(f"{role.id:<28} {_device_name(devices, current, role.direction)}")


def _print_apply_result(changed: list[str]) -> None:
    if not changed:
        print("All configured defaults already match.")
        return
    print("Updated defaults: " + ", ".join(changed))


def _run_watch(
    service: AudioService, config_path: Path, interval: float, once: bool = False
) -> None:
    if not once and interval <= 0:
        raise ValueError("--interval must be greater than zero")
    if once:
        _print_apply_result(service.apply(load_profile_config(config_path).active_policy))
        return
    print(f"Watching {config_path} every {interval:g}s; press Ctrl+C to stop.")
    last_policy: DevicePolicy | None = None
    while True:
        try:
            policy = load_profile_config(config_path).active_policy
            service.validate(policy)
            last_policy = policy
            _print_apply_result(service.apply(policy))
        except ForceAudioDeviceError as exc:
            print(f"forceaudiodevice: watch warning: {exc}", file=sys.stderr)
            if last_policy is not None:
                try:
                    _print_apply_result(service.apply(last_policy))
                except ForceAudioDeviceError as retry_exc:
                    print(
                        f"forceaudiodevice: watch warning: "
                        f"could not reapply last valid profile: {retry_exc}",
                        file=sys.stderr,
                    )
        time.sleep(interval)


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "init":
            if args.config.exists() and not args.force:
                raise ForceAudioDeviceError(
                    f"config already exists at '{args.config}'; use --force to replace it"
                )
            config = ProfileConfig({"default": DevicePolicy()})
            save_profile_config(args.config, config)
            print(f"Created {args.config}")
            print("Add role IDs under profiles.default.defaults from 'forceaudiodevice list'.")
            return 0

        if args.command == "import-legacy":
            policy = load_legacy_policy(args.source)
            save_profile_config(args.output, ProfileConfig({"default": policy}))
            print(f"Converted {args.source} to {args.output}")
            return 0

        if args.command == "profile":
            config = load_profile_config(args.config)
            if args.profile_command == "list":
                for name in config.profiles:
                    marker = "*" if name == config.active_profile else " "
                    suffix = " (active)" if name == config.active_profile else ""
                    print(f"{marker} {name}{suffix}")
                return 0

            if args.profile_command == "create":
                if args.name in config.profiles:
                    raise ValueError(f"profile '{args.name}' already exists")
                profiles = dict(config.profiles)
                profiles[args.name] = DevicePolicy()
                config = ProfileConfig(profiles, config.active_profile)
                save_profile_config(args.config, config)
                print(f"Created empty profile '{args.name}'")
                return 0

            if args.profile_command == "copy":
                if args.source not in config.profiles:
                    raise ValueError(f"profile '{args.source}' is not configured")
                if args.destination in config.profiles:
                    raise ValueError(f"profile '{args.destination}' already exists")
                profiles = dict(config.profiles)
                profiles[args.destination] = config.profiles[args.source]
                config = ProfileConfig(profiles, config.active_profile)
                save_profile_config(args.config, config)
                print(f"Copied profile '{args.source}' to '{args.destination}'")
                return 0

        service = _service()
        if args.command == "list":
            _print_devices(service)
        elif args.command == "status":
            _print_status(service)
        elif args.command == "set":
            changed = service.set_default(args.role_id, args.device_id)
            print(f"{'Updated' if changed else 'Already using'} {args.role_id}: {args.device_id}")
        elif args.command == "apply":
            config = load_profile_config(args.config)
            if args.profile is not None:
                config = config.select(args.profile)
                service.validate(config.active_policy)
                save_profile_config(args.config, config)
                print(f"Active profile: {config.active_profile}")
            _print_apply_result(service.apply(config.active_policy))
        elif args.command == "configure":
            if args.config.exists():
                config = load_profile_config(args.config)
            else:
                config = ProfileConfig({"default": DevicePolicy()})
            profile_name = args.profile or config.active_profile
            updated = configure_profile(service, config, profile_name)
            policy = updated.profiles[profile_name]
            if profile_name == updated.active_profile and policy.assignments():
                service.validate(policy)
            confirmation = input("Save these profile changes? [Y/n]: ").strip().lower()
            if confirmation in {"n", "no"}:
                print("Changes discarded.")
                return 0
            save_profile_config(args.config, updated)
            active_text = " (active)" if profile_name == updated.active_profile else ""
            print(f"Saved profile '{profile_name}'{active_text}.")
        elif args.command == "watch":
            _run_watch(service, args.config, args.interval, args.once)
        return 0
    except ForceAudioDeviceError as exc:
        print(f"forceaudiodevice: error: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"forceaudiodevice: error: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\nStopped.")
        return 130
    except EOFError:
        print("\nConfiguration canceled.", file=sys.stderr)
        return 130
