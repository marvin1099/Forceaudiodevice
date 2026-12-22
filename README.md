# ForceAudioDevice

List audio devices, choose system defaults, and keep a selected setup enforced.
Create named profiles for different activities and switch them from scripts or
other automation.

## Install

### Recommended: install from source with uv

```sh
git clone https://github.com/marvin1099/Forceaudiodevice.git
cd Forceaudiodevice
uv tool install .
forceaudiodevice --help
```

Python 3.10 or later is required.

### Prebuilt releases

On each `v*` tag, GitHub Actions publishes one cross-platform `.pyz` and
standalone CLI executables for Linux, Windows, and macOS. Download them from
[GitHub Releases](https://github.com/marvin1099/Forceaudiodevice/releases).
The `.pyz` requires CPython 3.10 or later (64-bit on Windows); native
executables do not require a separate Python install.

```sh
python forceaudiodevice.pyz list
./forceaudiodevice-linux-x86_64 list
```

### pip

From a checkout, `python -m pip install .` is also supported. On Linux,
PulseAudio or PipeWire's `pipewire-pulse` must be running. Native PipeWire
without Pulse compatibility uses WirePlumber's `wpctl` and PipeWire's `pw-dump`.

## Quick start

```sh
forceaudiodevice list
forceaudiodevice set playback DEVICE_ID
forceaudiodevice status
```

Role and device IDs are platform-specific; copy them from `list`.

## Profiles and automation

Initialize a config, then create or copy profiles and configure their devices:

```sh
forceaudiodevice init
forceaudiodevice profile create calls
forceaudiodevice profile copy default gaming
forceaudiodevice profile list
forceaudiodevice configure --profile gaming
```

Activate a profile with:

```sh
forceaudiodevice apply --profile gaming
```

This validates the profile, saves it as active, and applies it immediately.
Run `watch` to keep enforcing the active profile; start it at login if you want
enforcement to continue in the background. `watch --once` applies the active
profile once and exits. Automation can call `apply --profile NAME` when an app,
game, or call starts.

`configure` is an interactive terminal wizard. Enter keeps a setting, `0`
leaves that role unchanged, and a device number assigns it. It saves the
profile without activating a different one.

See [configuration details](docs/configuration.md) for the profile format and
config paths.

## Platform support

| Platform | Supported defaults |
| --- | --- |
| Windows 10/11 | Playback and recording: Console, Multimedia, Communications |
| Linux: PulseAudio / PipeWire Pulse | Playback and recording |
| Linux: PipeWire with WirePlumber | Playback and recording |
| macOS | Playback, recording, and separate system-sounds output |

Linux and macOS do not expose Windows-style communication defaults. See
[platform details and limitations](docs/platform-support.md).

## Development

```sh
uv sync --locked --extra dev
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run mypy src/forceaudiodevice
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for build and CI instructions.
