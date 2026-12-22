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
