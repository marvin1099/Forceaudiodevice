# Configuration and profiles

The config file stores named device policies and the selected profile. Device
IDs must match the IDs shown by `forceaudiodevice list`.

```json
{
  "version": 2,
  "active_profile": "default",
  "profiles": {
    "default": {
      "defaults": {
        "playback": "output-device-id",
        "recording": "input-device-id"
      }
    },
    "gaming": {
      "defaults": {
        "playback": "headset-device-id"
      }
    }
  }
}
```

Only include role IDs exposed by the current OS. A `null` value leaves that
role unchanged. Profile names start with a lowercase letter and may contain
lowercase letters, digits, hyphens, and underscores.

On the tested Windows 11 build, Console and Multimedia follow the same default
for playback and recording. Leave `playback.multimedia` and
`recording.multimedia` unset in Windows profiles. If a migrated legacy profile
contains either Multimedia assignment, remove it when changing the
corresponding Console default; otherwise the stale assignment can switch both
roles back when the profile is applied. See
[Windows platform notes](platform-support.md) for the version caveat.

`init` creates an empty `default` profile. `profile create NAME` creates an
empty profile; `profile copy SOURCE DEST` copies an existing one. Edit profiles
with `configure --profile NAME`, or edit the JSON directly. `apply --profile
NAME` validates the profile, saves it as active, and applies it. A running
`watch` process then keeps enforcing that selection.

Version-1 single-policy files remain readable as a `default` profile. Convert
the original four-key config format with:

```sh
forceaudiodevice import-legacy old-devices.json
```

The default config path is:

- Windows: `%APPDATA%\ForceAudioDevice\devices.json`
- Linux: `$XDG_CONFIG_HOME/forceaudiodevice/devices.json`, or
  `~/.config/forceaudiodevice/devices.json`
- macOS: `~/Library/Application Support/ForceAudioDevice/devices.json`

Use `--config PATH` to select another file. `apply` and `watch` must use the
same path for profile switches to update the watched active profile.

## Start at login

These options start `forceaudiodevice watch` for the current user at login.
Replace the example executable paths with the actual path on your system.

### Windows

1. Press `Win+R`, enter `shell:startup`, and press Enter.
2. Create a shortcut to `forceaudiodevice.exe`.
3. In the shortcut's **Target** field, append `watch` after the executable path,
   for example: `"C:\path\to\forceaudiodevice.exe" watch`.

### Linux

Create `~/.config/autostart/forceaudiodevice-watch.desktop`:

```ini
[Desktop Entry]
Type=Application
Name=ForceAudioDevice Watch
Exec="/absolute/path/to/forceaudiodevice" watch
Terminal=false
```

Use the full path to the executable in `Exec`; desktop autostart entries do not
expand `~` or run commands through a shell. Quote the executable path if it
contains spaces.

### macOS

Create `~/Library/LaunchAgents/com.forceaudiodevice.watch.plist` with the
following contents, replacing the executable path:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.forceaudiodevice.watch</string>
    <key>ProgramArguments</key>
    <array>
        <string>/absolute/path/to/forceaudiodevice</string>
        <string>watch</string>
    </array>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <true/>
</dict>
</plist>
```

LaunchAgents in this folder start for the user when they log in. `KeepAlive`
asks `launchd` to restart the watcher if it exits.
