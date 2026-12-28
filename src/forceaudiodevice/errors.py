"""Errors raised by configuration, backend, and policy operations."""


class ForceAudioDeviceError(Exception):
    """Base class for expected application errors."""


class ConfigurationError(ForceAudioDeviceError):
    """A policy file is malformed or cannot be used."""


class BackendError(ForceAudioDeviceError):
    """An audio backend failed or is unavailable."""


class PlatformNotSupportedError(BackendError):
    """The current platform has no implemented audio adapter."""


class UnsupportedFeatureError(BackendError):
    """The platform cannot represent a requested audio policy."""


class DeviceNotFoundError(BackendError):
    """A configured audio endpoint is not currently available."""
