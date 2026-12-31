"""Install a pinned official Ollama build in the current user's account."""
from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import platform
import shutil
import subprocess
import tempfile
import time

import requests

VERSION = "v0.40.26"


class SetupError(Exception):
    """Safe, actionable message for the welcome window."""


@dataclass(frozen=True)
class Package:
    name: str
    size: int
    digest: str


PACKAGES = {
    "Darwin": Package("Ollama.dmg", 243099469,
                      "41e75b01adc3a8623fd3005867eb8226158d2bcbdbe1312f90b99bfcb222b763"),
    "Windows": Package("OllamaSetup.exe", 2109369192,
                       "c9863bd8abebee1edc956b10513ee80e553e8a9e23c23b3b2ba342e9d4ffcd66"),
}


def _verified(path, pkg):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest() == pkg.digest


def download(pkg, folder, progress, *, get=requests.get):
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    target = folder / pkg.name
    partial = folder / (pkg.name + ".part")
    if target.is_symlink() or partial.is_symlink():
        raise SetupError("Проверь папку загрузок Васи.")
    if target.exists() and target.stat().st_size == pkg.size and _verified(target, pkg):
        return target
    offset = partial.stat().st_size if partial.exists() else 0
    if offset > pkg.size:
        partial.unlink()
        offset = 0
    if offset < pkg.size:
        url = f"https://github.com/ollama/ollama/releases/download/{VERSION}/{pkg.name}"
        headers = {"Accept-Encoding": "identity"}
        if offset:
            headers["Range"] = f"bytes={offset}-"
        with get(url, headers=headers, stream=True, timeout=(8, 45)) as result:
            result.raise_for_status()
            if result.status_code == 200:
                offset = 0
            elif (result.status_code != 206 or
                  result.headers.get("Content-Range") != f"bytes {offset}-{pkg.size-1}/{pkg.size}"):
                partial.unlink(missing_ok=True)
                raise requests.ConnectionError("Unexpected byte range")
            with partial.open("ab" if offset else "wb") as file:
                for chunk in result.iter_content(512 * 1024):
                    if offset + len(chunk) > pkg.size:
                        raise SetupError("Размер пакета Ollama не совпадает. Установка остановлена.")
                    file.write(chunk)
                    offset += len(chunk)
                    progress(f"Ollama · {offset * 100 // pkg.size}%")
        if offset < pkg.size:
            raise requests.ConnectionError("Incomplete package")
    progress("Проверяю SHA-256 установщика Ollama…")
    if not _verified(partial, pkg):
        partial.unlink(missing_ok=True)
        raise SetupError("Проверка SHA-256 не пройдена. Установщик не запущен.")
    partial.replace(target)
    return target


def mac_apps():
    return (Path("/Applications/Ollama.app"), Path.home() / "Applications/Ollama.app")


def existing():
    if platform.system() == "Darwin":
        for app in mac_apps():
            if app.is_dir():
                return app
    if platform.system() == "Windows" and os.getenv("LOCALAPPDATA"):
        exe = Path(os.environ["LOCALAPPDATA"]) / "Programs/Ollama/ollama.exe"
        if exe.is_file():
            return exe
    path = shutil.which("ollama")
    if path and Path(path).is_absolute() and Path(path).parent != Path.cwd():
        return Path(path)
    return None


def _install_mac(image):
    destination = mac_apps()[1]
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        mount = Path(tmp) / "volume"
        mount.mkdir()
        subprocess.run(["/usr/bin/hdiutil", "attach", "-readonly", "-nobrowse",
                        "-mountpoint", mount, image], check=True, timeout=120)
        try:
            staged = Path(tmp) / "Ollama.app"
            subprocess.run(["/usr/bin/ditto", mount / "Ollama.app", staged], check=True, timeout=180)
            subprocess.run(["/usr/bin/codesign", "--verify", "--deep", "--strict", staged],
                           check=True, timeout=120)
            subprocess.run(["/usr/sbin/spctl", "--assess", "--type", "execute", staged],
                           check=True, timeout=120)
            if not existing() and not destination.is_symlink():
                staged.rename(destination)
        finally:
            subprocess.run(["/usr/bin/hdiutil", "detach", mount], check=True, timeout=60)


def ensure_server(approved, cache, probe, progress):
    if probe():
        return
    app = existing()
    if not app:
        system = platform.system()
        if not approved or system not in PACKAGES:
            raise SetupError("Запусти Ollama или заново открой мастер установки.")
        image = download(PACKAGES[system], cache / VERSION, progress)
        progress("Устанавливаю Ollama. Подтверди запрос системы, если он появится.")
        if not existing():
            if system == "Darwin":
                _install_mac(image)
            else:
                subprocess.run([image, "/SILENT", "/NORESTART"], check=True, timeout=900)
        app = existing()
        if not app:
            raise SetupError("Не вижу установленную Ollama. Проверь разрешения и повтори.")
        image.unlink(missing_ok=True)
    if probe():
        return
    progress("Запускаю локальную Ollama…")
    # First launch of the macOS GUI may wait for a Move to Applications dialog.
    # Start the bundled server directly, including after a setup restart.
    if app.suffix == ".app":
        app = app / "Contents/Resources/ollama"
        if not app.is_file():
            raise SetupError("В Ollama.app нет сервера. Проверь установку Ollama.")
    env = dict(os.environ, OLLAMA_HOST="127.0.0.1:11434")
    subprocess.Popen([app, "serve"], env=env, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    for _ in range(30):
        time.sleep(1)
        if probe():
            return
    raise SetupError("Ollama не запустилась. Открой её и повтори проверку.")
