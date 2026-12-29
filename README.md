# ForceAudioDevice

List audio devices, choose system defaults, and keep a selected setup enforced.
Create named profiles for different activities and switch them from scripts or
other automation.

[Primary repository: Codeberg](https://codeberg.org/marvin1099/Forceaudiodevice) ·
[GitHub mirror](https://github.com/marvin1099/Forceaudiodevice)

## Install

### Recommended: install from source with uv

```sh
git clone https://codeberg.org/marvin1099/Forceaudiodevice.git
cd Forceaudiodevice
uv tool install .
forceaudiodevice --help
```

Python 3.10 or later is required.

### Prebuilt releases

GitHub Actions builds standalone CLI executables for Linux x86_64, Windows
x86_64, and macOS on x86_64 and ARM64. Download them from [Codeberg Releases](https://codeberg.org/marvin1099/Forceaudiodevice/releases)
(primary) or [GitHub Releases](https://github.com/marvin1099/Forceaudiodevice/releases)
(mirror). The executables do not require a separate Python install.

```sh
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
Run `watch` to keep enforcing the active profile; `watch --once` applies it once
and exits. Automation can call `apply --profile NAME` when an app, game, or call
starts.

`configure` is an interactive terminal wizard. Enter keeps a setting, `0`
leaves that role unchanged, and a device number assigns it. It saves the
profile without activating a different one.

See [configuration details](docs/configuration.md) for the profile format and
config paths.

## Start at login

To keep enforcing the active profile in the background, configure your OS to
start `forceaudiodevice watch` at login. See the
[start-at-login instructions](docs/configuration.md#start-at-login) for Windows,
Linux, and macOS.

## Platform support

| Platform | Supported defaults |
| --- | --- |
| Windows 10/11 | Playback and recording: Console, Multimedia, Communications |
| Linux: PulseAudio / PipeWire Pulse | Playback and recording |
| Linux: PipeWire with WirePlumber | Playback and recording |
| macOS | Playback, recording, and separate system-sounds output |

On current Windows versions (10/11), Console and Multimedia defaults move
together. Leave Multimedia unset in Windows profiles to avoid conflicting
assignments. Linux and macOS do not expose Windows-style communication defaults.
See [platform details and limitations](docs/platform-support.md) for more
information and version caveats.

> Linux support is mainly for cross-platform convenience and changing the
> system playback/recording defaults. For per-app routing (for example, games
> to speakers and calls to headphones), use PipeWire/WirePlumber policy or
> PulseAudio configuration; that is outside this tool's scope.

## Development

```sh
uv sync --locked --extra dev
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run mypy src/forceaudiodevice
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for build and CI instructions.
