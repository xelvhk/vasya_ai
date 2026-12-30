from __future__ import annotations

import argparse
from dataclasses import dataclass
import importlib.util
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys


ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_APP_NAME = "Vasya AI"
EVENTKIT_PURPOSE_STRINGS = {
    "NSMicrophoneUsageDescription": "Вася использует микрофон для голосовых команд и диктовки.",
    "CFBundleIdentifier": "com.vasya.ai",
    "CFBundleShortVersionString": "0.7.0",
    "CFBundleVersion": "0.7.0b2",
    "NSCalendarsFullAccessUsageDescription": "Vasya AI reads calendars selected for Eva project sync. It does not change events.",
    "NSRemindersFullAccessUsageDescription": "Vasya AI reads reminder lists selected for Eva project sync. It does not change reminders.",
    "NSCalendarsUsageDescription": "Vasya AI reads calendars selected for Eva project sync. It does not change events.",
    "NSRemindersUsageDescription": "Vasya AI reads reminder lists selected for Eva project sync. It does not change reminders.",
}


@dataclass(frozen=True)
class MacOSAppBuildConfig:
    root_dir: Path
    app_name: str = DEFAULT_APP_NAME

    @property
    def dist_path(self) -> Path:
        return self.root_dir / "build" / "packaging" / "dist"

    @property
    def work_path(self) -> Path:
        return self.root_dir / "build" / "packaging" / "work"

    @property
    def spec_path(self) -> Path:
        return self.root_dir / "build" / "packaging" / "spec"

    @property
    def cache_path(self) -> Path:
        return self.root_dir / "build" / "packaging" / "cache"

    @property
    def assets_path(self) -> Path:
        return self.root_dir / "assets"

    @property
    def entrypoint(self) -> Path:
        return self.root_dir / "main.py"


def main() -> None:
    args = _parse_args(sys.argv[1:])
    exit_code = run_build(
        MacOSAppBuildConfig(root_dir=ROOT_DIR, app_name=args.name),
        dry_run=args.dry_run,
        allow_non_macos=args.allow_non_macos,
    )
    raise SystemExit(exit_code)


def _parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build a local unsigned macOS .app prototype")
    parser.add_argument("--dry-run", action="store_true", help="Print the PyInstaller command without running it")
    parser.add_argument("--name", default=DEFAULT_APP_NAME, help="macOS app bundle display name")
    parser.add_argument(
        "--allow-non-macos",
        action="store_true",
        help="Allow command generation on non-macOS hosts for CI/tests",
    )
    return parser.parse_args(argv)


def run_build(
    config: MacOSAppBuildConfig,
    *,
    dry_run: bool = False,
    allow_non_macos: bool = False,
) -> int:
    if sys.platform != "darwin" and not allow_non_macos:
        print("macOS packaging must run on macOS. Use --dry-run --allow-non-macos to inspect the command.")
        return 1

    if importlib.util.find_spec("PyInstaller") is not None:
        # Console-script shebangs can become stale when a virtualenv is moved.
        command = [
            sys.executable,
            "-m",
            "PyInstaller",
            *pyinstaller_command(config, pyinstaller="pyinstaller")[1:],
        ]
    else:
        pyinstaller = resolve_pyinstaller(config.root_dir)
        if pyinstaller is None:
            if dry_run:
                pyinstaller = "pyinstaller"
            else:
                print("PyInstaller is not installed. Run: .venv/bin/python -m pip install -r requirements-build.txt")
                return 1
        command = pyinstaller_command(config, pyinstaller=pyinstaller)
    if dry_run:
        print(" ".join(command))
        return 0

    subprocess.run(
        command,
        cwd=str(config.root_dir),
        env=pyinstaller_environment(config),
        check=True,
    )
    add_eventkit_purpose_strings(config.dist_path / f"{config.app_name}.app")
    print(f"Built app prototype under: {config.dist_path}")
    return 0


def add_eventkit_purpose_strings(app_path: Path) -> None:
    plist_path = app_path / "Contents" / "Info.plist"
    with plist_path.open("rb") as file:
        plist = plistlib.load(file)
    plist.update(EVENTKIT_PURPOSE_STRINGS)
    with plist_path.open("wb") as file:
        plistlib.dump(plist, file)
    # Refresh the outer signature after adding usage descriptions.
    if sys.platform == "darwin":
        identity = os.getenv("VASYA_DEVELOPER_ID") or "-"
        options = ["--options", "runtime", "--timestamp"] if identity != "-" else []
        subprocess.run(["/usr/bin/codesign", "--force", "--sign", identity, *options, str(app_path)], check=True)
        subprocess.run(["/usr/bin/codesign", "--verify", "--deep", "--strict", str(app_path)], check=True)


def resolve_pyinstaller(root_dir: Path) -> str | None:
    local_binary = root_dir / ".venv" / "bin" / "pyinstaller"
    if local_binary.exists():
        return str(local_binary)
    return shutil.which("pyinstaller")


def pyinstaller_command(config: MacOSAppBuildConfig, *, pyinstaller: str) -> list[str]:
    command = [
        pyinstaller,
        "--noconfirm",
        "--clean",
        "--windowed",
        "--collect-all", "wasmtime",
        "--exclude-module", "faster_whisper",
        "--collect-data", "dateparser",
        "--onedir",
        "--name",
        config.app_name,
        "--distpath",
        str(config.dist_path),
        "--workpath",
        str(config.work_path),
        "--specpath",
        str(config.spec_path),
        "--add-data",
        f"{config.assets_path}{os.pathsep}assets",
        "--add-data",
        f"{config.root_dir / 'scripts' / 'run_silero_tts.py'}{os.pathsep}scripts",
    ]
    if identity := os.getenv("VASYA_DEVELOPER_ID"):
        command.extend(("--codesign-identity", identity))
    if importlib.util.find_spec("EventKit") is not None:
        command.extend(("--hidden-import", "EventKit"))
    command.append(str(config.entrypoint))
    return command


def pyinstaller_environment(config: MacOSAppBuildConfig) -> dict[str, str]:
    env = dict(os.environ)
    env.setdefault("PYINSTALLER_CONFIG_DIR", str(config.cache_path))
    return env


if __name__ == "__main__":
    main()
