# Platform support and audio API notes

Roles are exposed by each adapter instead of being forced into a single
cross-platform list. `forceaudiodevice list` shows the roles available on the
current OS.

## Windows

The Windows adapter uses [Pycaw](https://github.com/AndreMiras/pycaw), which
wraps Windows Core Audio. It enumerates active render (playback) and capture
(recording) endpoints and exposes the `eConsole`, `eMultimedia`, and
`eCommunications` roles for each direction:

- `playback.console`, `playback.multimedia`,
  `playback.communications`
- `recording.console`, `recording.multimedia`,
  `recording.communications`

The adapter exposes all six role IDs, but they are not necessarily independent.
On the Windows 11 test guest (build 26300), setting either Console or
Multimedia changed both roles to the same endpoint for playback and recording.
Communications remained independently selectable. This was verified by setting
each role separately and reading all defaults back.

For Windows profiles on that tested build, use Console for the regular
playback/recording default and Communications for calls. Leave Multimedia
unspecified. If a profile assigns different endpoints to Console and
Multimedia, applying one role can move both to that role's endpoint, so the
assignments cannot reliably be enforced independently. `list` and `status`
still expose Multimedia because it is a Core Audio role.

For backward compatibility, importing a legacy regular playback/recording
target still populates both Console and Multimedia. When changing that target
in a migrated Windows profile, remove the stale Multimedia assignment as well;
otherwise it can move Console back to the old endpoint when the profile is
applied.

Microsoft documents that Windows Vista's Sound UI assigned all three roles to
one device, while Windows 7 added a separate default communications device.
That describes the UI behavior, not the per-role side effect measured above.
Pycaw's default-device operation uses Windows PolicyConfig COM interfaces, an
OS API surface which may change independently of the public Core Audio
enumeration interfaces. The Console/Multimedia coupling is not documented as a
cross-version guarantee. This guidance treats it as the current Windows 10/11
behavior, but this project's live test was on Windows 11 build 26300. An
[independent report](https://zenn.dev/gsnhjj/articles/go-windows-ipolicyconfig-default-audio)
also reproduces it on Windows 11 25H2 build 26200. We have not found a
single-role API test that confirms when the behavior first appeared; the Vista
and Windows 7 Sound UI history does not prove the private API behavior on those
versions.

The code targets Windows 10/11. Hardware, driver, and older-Windows
compatibility are not covered by the Linux development machine; the CI
Windows job runs mocked backend contracts and does not change the runner's
audio defaults.

## Linux: PulseAudio and PipeWire Pulse compatibility

The preferred Linux adapter is [pulsectl](https://github.com/mk-fg/python-pulse-control),
a maintained Python client for the PulseAudio protocol. It can communicate
with PulseAudio or with PipeWire's `pipewire-pulse` service. IDs are the
server's sink/source names.

It exposes `playback` and `recording`, corresponding to the server's one
default sink and one default source. Neither the PulseAudio default API nor
PipeWire's PulseAudio compatibility layer exposes separate system-wide
communication roles. Applications may request their own endpoint, and an
existing stream may stay on its current endpoint. Access to the user's Pulse
socket is required; a container or sandbox may need an audio socket permission.

## Linux: native PipeWire with WirePlumber

If no PulseAudio-compatible server is reachable, the fallback uses
WirePlumber's `wpctl` and PipeWire's `pw-dump`. It exposes `playback` and
`recording`, and maps stable `node.name` properties to current PipeWire object
IDs each time it applies a change, so runtime object IDs are never saved in a
policy.

The fallback requires both commands in `PATH` and a running PipeWire daemon
managed by WirePlumber. The adapter exposes `Audio/Sink` and `Audio/Source`
nodes; duplex nodes are not selectable through `wpctl set-default`. Other
PipeWire session managers and custom node policies have not been validated.
There are no separate communication defaults.

## macOS

The macOS adapter uses the public Core Audio `AudioObject` C API through
Python's standard `ctypes` library; it has no extra Python dependency. It
exposes:

- `playback`: `kAudioHardwarePropertyDefaultOutputDevice`
- `recording`: `kAudioHardwarePropertyDefaultInputDevice`
- `system-sounds-playback`: `kAudioHardwarePropertyDefaultSystemOutputDevice`

The system-sounds output is an independent route for system-generated sounds
such as alerts. It is not a communication playback role. Core Audio does not
expose separate system-wide communication playback and recording defaults.

The adapter uses Core Audio device UIDs as saved IDs, resolving them to current
`AudioDeviceID` values at the time of a change. It checks at runtime whether a
default property is writable and reports a clear backend error if not. The
adapter has mocked contract tests, but no macOS machine or audio hardware is
available in this development environment; real-device behavior,
macOS-version compatibility, and system-sounds property writability still
need validation on macOS before release claims are made.

## Not supported

- ALSA-only Linux setups without PulseAudio or WirePlumber.
- Other Linux session managers (for example, PipeWire without WirePlumber) not
  covered by these adapters.
- Per-application routing or moving streams that are already open.
- Automatic startup registration. Use the OS's service/task tools explicitly
  if a persistent `watch` process is wanted.
- Independent Linux/macOS communication defaults; these are not exposed by the
  system APIs used here.

## API references

- [Pycaw project and default-device support](https://github.com/AndreMiras/pycaw)
- [Windows Core Audio endpoint roles](https://learn.microsoft.com/en-us/windows/win32/coreaudio/device-roles)
- [PulseAudio protocol](https://www.freedesktop.org/wiki/Software/PulseAudio/)
- [PipeWire PulseAudio protocol](https://docs.pipewire.org/page_module_protocol_pulse.html)
- [WirePlumber `wpctl` manual](https://pipewire.pages.freedesktop.org/wireplumber/tools/wpctl.html)
- [Apple Core Audio](https://developer.apple.com/documentation/coreaudio)
- [Apple: default output vs. system output device](https://developer.apple.com/library/archive/qa/qa1016/_index.html)
