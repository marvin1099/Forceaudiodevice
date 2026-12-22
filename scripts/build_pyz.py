"""Build the cross-platform Python zipapp release."""

from __future__ import annotations

import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    if sys.platform != "win32" or platform.machine().lower() not in {"amd64", "x86_64"}:
        raise SystemExit("build the universal .pyz on 64-bit Windows")

    uv = shutil.which("uv")
    shiv = shutil.which("shiv")
    if uv is None or shiv is None:
        raise SystemExit("uv and shiv must be installed to build the universal .pyz")

    output_dir = ROOT / "dist" / "release"
    output_dir.mkdir(parents=True, exist_ok=True)
    pyz_path = output_dir / "forceaudiodevice.pyz"
    with tempfile.TemporaryDirectory(prefix="forceaudiodevice-pyz-") as temp_dir:
        temporary_path = Path(temp_dir)
        site_packages = temporary_path / "site-packages"
        requirements = temporary_path / "requirements.txt"
        subprocess.run(
            [
                uv,
                "export",
                "--locked",
                "--extra",
                "pyz",
                "--no-dev",
                "--no-emit-project",
                "--format",
                "requirements.txt",
                "--output-file",
                str(requirements),
            ],
            cwd=ROOT,
            check=True,
        )
        subprocess.run(
            [
                uv,
                "pip",
                "install",
                "--target",
                str(site_packages),
                "--require-hashes",
                "--requirements",
                str(requirements),
            ],
            cwd=ROOT,
            check=True,
        )
        subprocess.run(
            [uv, "pip", "install", "--target", str(site_packages), "--no-deps", str(ROOT)],
            cwd=ROOT,
            check=True,
        )
        subprocess.run(
            [
                shiv,
                "--site-packages",
                str(site_packages),
                "--entry-point",
                "forceaudiodevice.cli:main",
                "--output-file",
                str(pyz_path),
                "--reproducible",
            ],
            cwd=ROOT,
            check=True,
        )
    subprocess.run([sys.executable, str(pyz_path), "--version"], cwd=ROOT, check=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
