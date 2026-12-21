"""Desktop setup checks. Downloads and GitHub requests require a button click."""
import json
from urllib.parse import urlsplit

import requests
from packaging.version import Version

RELEASES = "https://github.com/xelvhk/vasya_ai/releases/latest"


def local_api(url):
    endpoint = urlsplit(url)
    if (endpoint.scheme != "http" or endpoint.username is not None
            or endpoint.hostname not in {"localhost", "127.0.0.1", "::1"}):
        raise ValueError("Only local Ollama is supported")
    return f"http://{endpoint.netloc}/api"


def has_model(model, names):
    return model in names or (":" not in model and f"{model}:latest" in names)


def consume_pull(lines, progress):
    for line in lines:
        if not line:
            continue
        data = json.loads(line)
        if data.get("error"):
            raise RuntimeError("Ollama rejected download")
        if data.get("status") == "success":
            return
        if data.get("total", 0) > 0:
            progress(min(100, max(0, int(100 * data.get("completed", 0) / data["total"]))))
    raise RuntimeError("Incomplete download")


def prepare_model(url, model, download, progress):
    api = local_api(url)
    with requests.Session() as session:
        session.trust_env = False
        response = session.get(api + "/tags", timeout=4, allow_redirects=False)
        response.raise_for_status()
        if has_model(model, [item["name"] for item in response.json()["models"]]):
            return True
        if not download:
            return False
        with session.post(api + "/pull", json={"model": model, "stream": True},
                          stream=True, timeout=(5, 120), allow_redirects=False) as response:
            response.raise_for_status()
            consume_pull(response.iter_lines(), progress)
        return True


def newer(tag, current):
    return Version(tag) > Version(current)


def check_update(current):
    response = requests.get("https://api.github.com/repos/xelvhk/vasya_ai/releases/latest", timeout=6)
    response.raise_for_status()
    return newer(response.json()["tag_name"], current)
