"""Run only against installed packages on disposable hosted runners, without project imports."""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from urllib.request import urlopen


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


@contextmanager
def launch(binary, profile):
    env = dict(os.environ, VASYA_APP_DATA_DIR=str(profile))
    process = subprocess.Popen([binary], cwd=binary.parent, env=env)

    def wait(predicate, timeout=60):
        start = time.monotonic()
        while True:
            require(process.poll() is None, f"Application exited: {process.returncode}")
            if predicate():
                return
            if time.monotonic() - start > timeout:
                raise RuntimeError(f"Timeout waiting for {predicate.__name__} in {profile.name}")
            time.sleep(1)

    try:
        yield wait
    finally:
        if process.poll() is None:
            process.kill()
        process.wait(timeout=20)


@contextmanager
def deny_write(folder):
    folder.mkdir(parents=True, exist_ok=True)
    windows = sys.platform == "win32"
    if windows:
        user = subprocess.check_output(["whoami"], text=True).strip()
        subprocess.run(["icacls", folder, "/deny", user + ":(W)"], check=True)
    else:
        folder.chmod(0o500)
    try:
        try:
            (folder / "probe").mkdir()
        except PermissionError:
            pass
        else:
            raise RuntimeError("Write denial ineffective")
        yield
    finally:
        if windows:
            subprocess.run(["icacls", folder, "/remove:d", user], check=True)
        else:
            folder.chmod(0o700)


def check_failure(binary, profile, expected):
    pending = profile / "data/approved-setup.json"
    pending.parent.mkdir(parents=True, exist_ok=True)
    fixture = Path("packages/approved-setup.json").read_bytes()
    pending.write_bytes(fixture)
    report = profile / "logs/setup-result.txt"
    with launch(binary, profile) as wait:
        wait(report.is_file)
        result = report.read_text(encoding="utf-8")
        require(expected in result, result)
        require(pending.read_bytes() == fixture, "Lost progress")
        require(not any(p.is_file() for p in (profile / "cache").rglob("*")
                        if "tinyasr" in p.parts or "ollama-setup" in p.parts), "Unexpected download")
        time.sleep(4)
        wait(lambda: True)
        print("PASS", result, flush=True)
    report.unlink()


def main(binary, volume):
    require(os.getenv("SETUP_HOST") == "github-hosted" and os.getenv("GITHUB_ACTIONS") == "true",
            "Hosted runner required")
    require(binary.is_file() and not shutil.which("ollama"), "Expected clean host")
    free = shutil.disk_usage(volume).free
    require(0 < free < 300_000_000, "Expected small test volume")
    profile = Path(os.environ["RUNNER_TEMP"]) / "First launch"
    small = volume / "Limited"
    require(not profile.exists() and not small.exists(), "Dirty profile")
    config = profile / "config/.env"
    widget = profile / "data/avatar_widget.json"
    with launch(binary, profile) as wait:
        wait(widget.is_file)
        time.sleep(10)
        wait(lambda: True)
        state = json.loads(widget.read_text(encoding="utf-8"))
        require(state.get("first_run_done") or state.get("first_run_pending"), "Missing onboarding")
        original = hashlib.sha256(config.read_bytes()).digest()
        require(not (profile / "data/approved-setup.json").exists(), "Unexpected consent")
        require(not (profile / "cache/ollama-setup").exists(), "Unapproved download")
        print("PASS first launch, onboarding, isolated preferences", flush=True)

    print("Limited volume free bytes", free, flush=True)
    check_failure(binary, small, "Недостаточно места")
    with deny_write(profile / "cache/tinyasr"):
        check_failure(binary, profile, "Нет доступа на запись")

    with launch(binary, profile) as wait:
        report = profile / "logs/setup-result.txt"
        wait(report.is_file, 1200)
        result = report.read_text(encoding="utf-8")
        require("Готово" in result and not (profile / "data/approved-setup.json").exists(), result)
        require(original == hashlib.sha256(config.read_bytes()).digest(), "Preferences overwritten")
        model = "qwen2.5:1.5b"
        payload = json.dumps(dict(model=model, prompt="Reply OK", stream=False,
                                  options=dict(num_predict=16))).encode()
        with urlopen("http://127.0.0.1:11434/api/generate", data=payload, timeout=180) as response:
            reply = json.load(response)
        require(reply["done"] and reply["response"].strip(), "No local answer")
        print("PASS restored access, resumed setup, unchanged preferences, inference", model, flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
