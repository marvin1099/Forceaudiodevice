"""Validated JSON configuration I/O."""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

from forceaudiodevice.errors import ConfigurationError
from forceaudiodevice.models import DevicePolicy, ProfileConfig


def default_config_path() -> Path:
    """Return the platform's user-level configuration path."""
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
        return base / "ForceAudioDevice" / "devices.json"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "ForceAudioDevice" / "devices.json"
    base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / "forceaudiodevice" / "devices.json"


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ConfigurationError(f"cannot read config '{path}': {exc}") from exc
    except json.JSONDecodeError as exc:
        raise ConfigurationError(
            f"invalid JSON in config '{path}' at line {exc.lineno}, column {exc.colno}: {exc.msg}"
        ) from exc
    except UnicodeError as exc:
        raise ConfigurationError(f"config '{path}' is not valid UTF-8: {exc}") from exc


def load_policy(path: Path) -> DevicePolicy:
    """Load the selected policy from a profile or single-policy config."""
    return load_profile_config(path).active_policy


def load_profile_config(path: Path) -> ProfileConfig:
    """Load a named-profile config or wrap an older single-policy config."""
    try:
        return ProfileConfig.from_mapping(_read_json(path))
    except ValueError as exc:
        raise ConfigurationError(f"invalid config '{path}': {exc}") from exc


def load_legacy_policy(path: Path) -> DevicePolicy:
    """Load an original four-key config for explicit migration."""
    try:
        return DevicePolicy.from_legacy_mapping(_read_json(path))
    except ValueError as exc:
        raise ConfigurationError(f"invalid legacy config '{path}': {exc}") from exc


def save_policy(path: Path, policy: DevicePolicy) -> None:
    """Atomically save a single-policy config for compatibility."""
    _save_mapping(path, policy.to_mapping())


def save_profile_config(path: Path, config: ProfileConfig) -> None:
    """Atomically save profiles and the selected active profile."""
    _save_mapping(path, config.to_mapping())


def _save_mapping(path: Path, mapping: dict[str, Any]) -> None:
    """Atomically save a validated config mapping as UTF-8 JSON."""
    temporary_path: Path | None = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as stream:
            temporary_path = Path(stream.name)
            json.dump(mapping, stream, indent=2)
            stream.write("\n")
        temporary_path.replace(path)
    except OSError as exc:
        raise ConfigurationError(f"cannot write config '{path}': {exc}") from exc
    finally:
        if temporary_path is not None and temporary_path.exists():
            try:
                temporary_path.unlink()
            except OSError:
                pass
