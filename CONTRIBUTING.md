# Contributing

## Architecture

- `models.py` defines platform-neutral endpoints, roles, individual policies,
  and named profile configurations.
- `config.py` owns versioned JSON parsing, writing, and legacy-config
  conversion.
- `configurator.py` provides the dependency-free interactive terminal profile
  editor.
- `service.py` validates every selected role and endpoint against the roles
  exposed by the selected backend before a profile is activated or applied.
- `platforms/` contains Windows Pycaw, Linux PulseAudio-compatible and native
  PipeWire/WirePlumber, and macOS Core Audio adapters.
  `platforms/factory.py` selects an available backend.
- `cli.py` exposes device listing, status, profile management/configuration,
  single-role changes, profile apply, and watch commands. `apply --profile
  NAME` persists the active profile; `watch` continuously enforces it.

Adapters must not modify defaults during construction, listing, or status
queries. A change happens only through `set`, `apply`, or `watch`. Keep
platform limitations explicit in `list_roles()` and test them with contract
tests. Role IDs must remain stable in a user's config; resolve transient
runtime identifiers (such as PipeWire object IDs) when applying a change.

## Local checks

```sh
uv sync --locked --extra dev
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run mypy src/forceaudiodevice
uv build
```

If uv is unavailable, the pip equivalent is
`python -m pip install -e ".[dev]"`, followed by each command above as
`python -m <tool>`.

All backend tests use fake endpoint libraries or mocked command results. They
must not select or change the developer machine's audio devices. The Linux
`list` and `status` commands are read-only and can be used to inspect an
available session manually.

## CI

GitHub Actions runs lint, formatting, type checking, and mocked tests on
Windows, Linux, and macOS with the minimum and current Python versions. A
separate OS matrix builds the source distribution and wheel. Real audio
hardware is not required in CI.

## Release assets

Pushing a `v*` tag runs `.github/workflows/release.yml`. It validates the
project, builds one universal `.pyz` on 64-bit Windows, tests that zipapp on
all three operating systems, and builds native CLI executables on Linux,
Windows, and macOS.

Build the universal `.pyz` on 64-bit Windows:

```sh
uv sync --locked --extra pyz --extra pyz-build
uv run --locked --extra pyz --extra pyz-build python scripts/build_pyz.py
```

Build a native executable on the current platform:

```sh
uv sync --locked --extra release
uv run --locked --extra release python scripts/build_release.py --target linux-x86_64
```

Use `windows-x86_64` or `macos` as the target on those platforms.
