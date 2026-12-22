"""Shared, platform-neutral audio and policy models."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import Enum
from types import MappingProxyType
from typing import Any


class Direction(str, Enum):
    """Audio data flow relative to the computer."""

    PLAYBACK = "playback"
    RECORDING = "recording"


_ROLE_ID = re.compile(r"[a-z][a-z0-9]*(?:[.-][a-z0-9]+)*\Z")
_PROFILE_NAME = re.compile(r"[a-z][a-z0-9_-]*\Z")


@dataclass(frozen=True, slots=True)
class AudioRole:
    """A default role supported by a specific operating-system backend."""

    id: str
    name: str
    direction: Direction

    def __post_init__(self) -> None:
        if not isinstance(self.id, str) or not _ROLE_ID.fullmatch(self.id):
            raise ValueError(f"invalid role ID: {self.id!r}")
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("role name must not be empty")
        if not isinstance(self.direction, Direction):
            raise ValueError(f"invalid role direction: {self.direction!r}")


@dataclass(frozen=True, slots=True)
class AudioDevice:
    """An endpoint advertised by a platform backend."""

    id: str
    name: str
    direction: Direction

    def __post_init__(self) -> None:
        if not isinstance(self.id, str) or not self.id.strip():
            raise ValueError("device ID must be a non-empty string")
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("device name must be a non-empty string")
        if not isinstance(self.direction, Direction):
            raise ValueError(f"invalid device direction: {self.direction!r}")


@dataclass(frozen=True, slots=True)
class DevicePolicy:
    """Validated mapping from platform role IDs to desired endpoint IDs."""

    defaults: Mapping[str, str | None] = field(default_factory=dict)

    VERSION = 1
    _LEGACY_FIELDS = {
        "Default Speaker": ("playback.console", "playback.multimedia"),
        "Default Microfon": ("recording.console", "recording.multimedia"),
        "Default Communication Speaker": ("playback.communications",),
        "Default Communication Microfon": ("recording.communications",),
    }

    def __post_init__(self) -> None:
        if not isinstance(self.defaults, Mapping):
            raise ValueError("'defaults' must be an object mapping role IDs to device IDs")
        validated: dict[str, str | None] = {}
        for role_id, device_id in self.defaults.items():
            if not isinstance(role_id, str) or not _ROLE_ID.fullmatch(role_id):
                raise ValueError(f"invalid role ID: {role_id!r}")
            if device_id is not None and (not isinstance(device_id, str) or not device_id.strip()):
                raise ValueError(f"default for '{role_id}' must be a non-empty ID or null")
            validated[role_id] = device_id
        object.__setattr__(self, "defaults", MappingProxyType(validated))

    def assignments(self) -> dict[str, str]:
        """Return configured, non-null role assignments."""
        return {
            role_id: device_id
            for role_id, device_id in self.defaults.items()
            if device_id is not None
        }

    def to_mapping(self) -> dict[str, Any]:
        return {"version": self.VERSION, "defaults": dict(self.defaults)}

    @classmethod
    def from_mapping(cls, data: Any) -> DevicePolicy:
        if not isinstance(data, dict):
            raise ValueError("configuration root must be a JSON object")
        if "version" not in data and any(key in data for key in cls._LEGACY_FIELDS):
            return cls.from_legacy_mapping(data)
        if set(data) != {"version", "defaults"}:
            raise ValueError("configuration must contain exactly 'version' and 'defaults'")
        version = data["version"]
        if type(version) is not int or version != cls.VERSION:
            raise ValueError(f"unsupported configuration version: {version!r}")
        defaults = data["defaults"]
        if not isinstance(defaults, dict):
            raise ValueError("'defaults' must be a JSON object")
        try:
            return cls(defaults=defaults)
        except ValueError as exc:
            raise ValueError(f"invalid defaults: {exc}") from exc

    @classmethod
    def from_legacy_mapping(cls, data: Any) -> DevicePolicy:
        """Convert the original four labels into all Windows roles they represent."""
        if not isinstance(data, dict):
            raise ValueError("legacy configuration root must be a JSON object")
        defaults: dict[str, str | None] = {}
        for legacy_key, role_ids in cls._LEGACY_FIELDS.items():
            value = data.get(legacy_key)
            if value == "":
                value = None
            if value is not None and (not isinstance(value, str) or not value.strip()):
                raise ValueError(f"legacy value '{legacy_key}' must be a device ID or empty")
            defaults.update({role_id: value for role_id in role_ids})
        return cls(defaults=defaults)


@dataclass(frozen=True, slots=True)
class ProfileConfig:
    """Named device policies and the profile the watcher should enforce."""

    profiles: Mapping[str, DevicePolicy]
    active_profile: str = "default"

    VERSION = 2

    def __post_init__(self) -> None:
        if not isinstance(self.profiles, Mapping) or not self.profiles:
            raise ValueError("'profiles' must be a non-empty object")

        validated: dict[str, DevicePolicy] = {}
        for name, policy in self.profiles.items():
            if not isinstance(name, str) or not _PROFILE_NAME.fullmatch(name):
                raise ValueError(f"invalid profile name: {name!r}")
            if not isinstance(policy, DevicePolicy):
                raise ValueError(f"profile '{name}' must contain a device policy")
            validated[name] = policy

        if not isinstance(self.active_profile, str) or self.active_profile not in validated:
            raise ValueError(f"active profile {self.active_profile!r} is not present in 'profiles'")
        object.__setattr__(self, "profiles", MappingProxyType(validated))

    @property
    def active_policy(self) -> DevicePolicy:
        """Return the policy selected for application and watch enforcement."""
        return self.profiles[self.active_profile]

    def select(self, profile_name: str) -> ProfileConfig:
        """Return a copy with a different configured profile selected."""
        if profile_name not in self.profiles:
            available = ", ".join(self.profiles)
            raise ValueError(
                f"profile '{profile_name}' is not configured; available profiles: {available}"
            )
        return ProfileConfig(self.profiles, profile_name)

    def to_mapping(self) -> dict[str, Any]:
        return {
            "version": self.VERSION,
            "active_profile": self.active_profile,
            "profiles": {
                name: {"defaults": dict(policy.defaults)} for name, policy in self.profiles.items()
            },
        }

    @classmethod
    def from_mapping(cls, data: Any) -> ProfileConfig:
        """Load a profile config, or wrap an existing single-policy config."""
        if not isinstance(data, dict):
            raise ValueError("configuration root must be a JSON object")

        if data.get("version") != cls.VERSION:
            return cls({"default": DevicePolicy.from_mapping(data)})

        if type(data.get("version")) is not int:
            raise ValueError(f"unsupported configuration version: {data.get('version')!r}")
        if set(data) != {"version", "active_profile", "profiles"}:
            raise ValueError(
                "profile configuration must contain exactly "
                "'version', 'active_profile', and 'profiles'"
            )

        raw_profiles = data["profiles"]
        if not isinstance(raw_profiles, dict):
            raise ValueError("'profiles' must be a JSON object")

        profiles: dict[str, DevicePolicy] = {}
        for name, raw_policy in raw_profiles.items():
            if not isinstance(raw_policy, dict) or set(raw_policy) != {"defaults"}:
                raise ValueError(f"profile '{name}' must contain exactly 'defaults'")
            defaults = raw_policy["defaults"]
            if not isinstance(defaults, dict):
                raise ValueError(f"'defaults' for profile '{name}' must be a JSON object")
            try:
                profiles[name] = DevicePolicy(defaults=defaults)
            except ValueError as exc:
                raise ValueError(f"invalid profile '{name}': {exc}") from exc

        try:
            return cls(profiles=profiles, active_profile=data["active_profile"])
        except ValueError as exc:
            raise ValueError(f"invalid profile configuration: {exc}") from exc
