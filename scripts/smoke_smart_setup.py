"""Destructive interruption drill, only for fresh GitHub-hosted desktop runners."""
from contextlib import closing
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
from unittest.mock import patch

import requests

CRASH = 73
MIB = 1024**2


def check_host(env):
    if env.get("GITHUB_ACTIONS") != "true" or env.get("SETUP_HOST") != "github-hosted":
        raise RuntimeError("Requires a disposable GitHub-hosted runner")
    root = Path(env["RUNNER_TEMP"]).resolve() / "vasya-recovery"
    if Path(env["VASYA_APP_DATA_DIR"]).resolve() != root:
        raise RuntimeError("Requires a dedicated empty profile")
    return root


def interrupted_pull(completed, total):
    return 32 * MIB <= completed < total


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def first_run(setup, partial):
    require(setup.install.existing() is None and setup.installed() is None,
            "Ollama already present on runner")
    require(not setup.pending() and not setup.tinyasr.cache_complete(), "Dirty profile")
    small = setup.preview(8)
    plan = setup.preview(16)
    require(small.models == (setup.LIGHT,), "8 GiB recommendation")
    require(plan.installer and plan.models == (setup.LIGHT, setup.STANDARD)
            and len(plan.speech) == 3, "Incomplete clean-install plan")
    require(not partial.exists() and not setup.pending(), "Unexpected download before approval")
    print("CLEAN", platform.platform(), platform.machine(), plan.describe(), flush=True)
    setup.runner.start(plan)
    while setup.runner.running:
        if partial.exists() and partial.stat().st_size >= 8 * MIB:
            print("CRASH during installer download", partial.stat().st_size, flush=True)
            os._exit(CRASH)
        time.sleep(0.01)
    raise RuntimeError("Failed to interrupt installer: " + setup.runner.message)


def resume(setup, partial):
    plan = setup.pending()
    require(plan and plan.installer and not plan.speech, "No installer checkpoint")
    offset = partial.stat().st_size
    require(0 < offset < setup.install.PACKAGES[platform.system()].size, "Invalid partial size")
    print("RESTART offset", offset)
    pulls = []
    ranges = []
    cut = False
    send = requests.Session.send
    lines = requests.Response.iter_lines

    def observe(session, request, **kwargs):
        response = send(session, request, **kwargs)
        if request.headers.get("Range") == f"bytes={offset}-" and response.status_code == 206:
            ranges.append(response.headers.get("Content-Range", ""))
        return response

    def disconnect(response, *args, **kwargs):
        nonlocal cut
        if not response.url.endswith("/api/pull"):
            yield from lines(response, *args, **kwargs)
            return
        model = json.loads(response.request.body)["model"]
        pulls.append(model)
        print("PULL", model, flush=True)
        for line in lines(response, *args, **kwargs):
            data = json.loads(line) if line else {}
            if (not cut and model == setup.STANDARD and
                    interrupted_pull(data.get("completed", 0), data.get("total", 0))):
                require(setup.pending().models == (model,), "Lost completed model checkpoint")
                require(setup.LIGHT in setup.installed(), "First model missing")
                cut = True
                print("DISCONNECT", data["completed"], "of", data["total"], flush=True)
                response.close()
                raise requests.ConnectionError("deliberate close of local pull stream")
            yield line

    with patch.object(requests.Session, "send", observe), patch.object(requests.Response, "iter_lines", disconnect):
        setup.runner.start()  # No second plan or confirmation.
        last = ""
        while setup.runner.running:
            current = setup.runner.message
            if current != last and ("%" not in current or current.endswith("0%")):
                print(current, flush=True)
                last = current
            time.sleep(0.5)
    print("RANGE", ranges[:1], "PULLS", pulls, flush=True)
    require(not setup.pending(), setup.runner.message)
    require(any(span.startswith(f"bytes {offset}-") for span in ranges), "Missing HTTP 206 resume")
    require(cut and pulls.count(setup.LIGHT) == 1 and pulls.count(setup.STANDARD) >= 2,
            "Did not retry only the interrupted model")
    require(setup.install.existing() and not partial.exists(), "Ollama installation incomplete")
    require(setup.load_choice(setup.APP_PATHS.config_dir) == setup.STANDARD, "Wrong saved model")
    require(setup.preview(16).size == 0, "A second setup would download more files")
    import numpy as np
    with closing(setup.tinyasr.Stream(16000)) as stream:
        stream.push(np.zeros(16000, dtype=np.int16))
        require(not stream.finish(), "Expected silence")
    for model in (setup.LIGHT, setup.STANDARD):
        response = requests.post(setup.OLLAMA_URL, timeout=180, json={
            "model": model, "prompt": "Reply with OK.", "stream": False, "keep_alive": 0,
            "options": {"num_predict": 16, "temperature": 0, "num_ctx": 1024},
        })
        response.raise_for_status()
        result = response.json()
        require(result.get("done") and result["response"].strip(), "Inference failed")
        print("INFERENCE OK", model, result["eval_count"], flush=True)
    print("PASS installer resume, pull recovery, TinyASR, both models, idempotency")


def main():
    root = check_host(os.environ)
    if len(sys.argv) == 1:
        require(not root.exists(), "Test profile already exists")
        child = subprocess.run([sys.executable, "-u", "-m", "scripts.smoke_smart_setup", "first"], timeout=900)
        require(child.returncode == CRASH, f"Unexpected first process exit {child.returncode}")
    from services import smart_setup as setup
    pkg = setup.install.PACKAGES[platform.system()]
    partial = setup.APP_PATHS.cache_dir / "ollama-setup" / setup.install.VERSION / (pkg.name + ".part")
    if len(sys.argv) > 1:
        first_run(setup, partial)
    else:
        resume(setup, partial)


if __name__ == "__main__":
    main()
