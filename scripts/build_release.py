"""Build per-platform zipapp and standalone CLI release assets."""

from __future__ import annotations

import argparse
import platform
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _run(command: list[str], *, cwd: Path = ROOT) -> None:
    subprocess.run(command, cwd=cwd, check=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", required=True, help="release asset platform label")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "dist" / "release")
    args = parser.parse_args()

    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    target = args.target
    if target == "macos":
        architecture = platform.machine().lower()
        if architecture in {"aarch64", "arm64"}:
            architecture = "arm64"
        elif architecture in {"amd64", "x86_64"}:
            architecture = "x86_64"
        target = f"macos-{architecture}"

    pyz_path = output_dir / f"forceaudiodevice-{target}.pyz"
    shiv = shutil.which("shiv")
    if shiv is None:
        raise SystemExit("shiv is not installed; sync with the release extra")

    _run(
        [
            shiv,
            "--entry-point",
            "forceaudiodevice.cli:main",
            "--output-file",
            str(pyz_path),
            "--reproducible",
            ".",
        ]
    )
    _run([sys.executable, str(pyz_path), "--version"])

    executable_name = f"forceaudiodevice-{target}"
    pyinstaller_command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--clean",
        "--noconfirm",
        "--onefile",
        "--name",
        executable_name,
        "--distpath",
        str(output_dir),
        "--workpath",
        str(ROOT / "build" / "pyinstaller" / target),
        "--specpath",
        str(ROOT / "build" / "spec" / target),
    ]
    if sys.platform == "win32":
        pyinstaller_command.extend(["--collect-all", "pycaw", "--collect-all", "comtypes"])
    pyinstaller_command.append("src/forceaudiodevice/__main__.py")
    _run(pyinstaller_command)

    executable_path = output_dir / executable_name
    if sys.platform == "win32":
        executable_path = executable_path.with_suffix(".exe")
    _run([str(executable_path), "--version"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
