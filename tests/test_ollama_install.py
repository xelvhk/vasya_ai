from hashlib import sha256
from unittest.mock import Mock

import pytest
import requests

from services import ollama_install as install


def response(data, status=200, span=""):
    result = Mock(status_code=status, headers={"Content-Range": span})
    result.__enter__ = Mock(return_value=result)
    result.__exit__ = Mock(return_value=False)
    result.iter_content.return_value = [data]
    return result


@pytest.mark.parametrize("supports_range", [True, False])
def test_resume_or_restart_without_appending_full_download(tmp_path, supports_range):
    pkg = install.Package("Ollama.dmg", 6, sha256(b"abcdef").hexdigest())
    get = Mock(side_effect=[response(b"abc"), response(b"def", 206, "bytes 3-5/6")
                            if supports_range else response(b"abcdef")])
    with pytest.raises(requests.ConnectionError):
        install.download(pkg, tmp_path, Mock(), get=get)
    path = install.download(pkg, tmp_path, Mock(), get=get)
    assert path.read_bytes() == b"abcdef"
    assert get.call_args.kwargs["headers"]["Range"] == "bytes=3-"
    assert install.download(pkg, tmp_path, Mock(), get=get) == path
    assert get.call_count == 2


def test_reject_corrupt_or_overlong_package(tmp_path):
    pkg = install.Package("OllamaSetup.exe", 3, sha256(b"abc").hexdigest())
    for bad in [b"bad", b"abcd"]:
        with pytest.raises(install.SetupError):
            install.download(pkg, tmp_path, Mock(), get=Mock(return_value=response(bad)))
        assert not (tmp_path / pkg.name).exists()


def test_running_or_unapproved_server_never_downloads(tmp_path, monkeypatch):
    monkeypatch.setattr(install, "download", Mock(side_effect=AssertionError))
    monkeypatch.setattr(install, "existing", lambda: None)
    install.ensure_server(True, tmp_path, lambda: True, Mock())
    with pytest.raises(install.SetupError):
        install.ensure_server(False, tmp_path, lambda: False, Mock())


@pytest.mark.parametrize("system", ["Windows", "Darwin"])
def test_install_only_when_authorized(tmp_path, monkeypatch, system):
    monkeypatch.setattr(install.platform, "system", lambda: system)
    pkg = install.PACKAGES[system]
    image = tmp_path / pkg.name
    image.touch()
    monkeypatch.setattr(install, "download", Mock(return_value=image))
    monkeypatch.setattr(install, "existing", Mock(side_effect=[None, None, tmp_path / "installed"]))
    setup = Mock()
    monkeypatch.setattr(install.subprocess, "run", setup)
    monkeypatch.setattr(install, "_install_mac", setup)
    install.ensure_server(True, tmp_path, Mock(side_effect=[False, True]), Mock())
    setup.assert_called_once()
    assert not image.exists()


def test_wrong_range_is_never_appended(tmp_path):
    pkg = install.Package("Ollama.dmg", 6, sha256(b"abcdef").hexdigest())
    (tmp_path / "Ollama.dmg.part").write_bytes(b"abc")
    with pytest.raises(requests.ConnectionError):
        install.download(pkg, tmp_path, Mock(), get=Mock(return_value=response(b"abc", 206, "bytes 0-2/6")))
    assert not (tmp_path / pkg.name).exists()


def test_mac_starts_bundled_server_without_gui(tmp_path, monkeypatch):
    app = tmp_path / "Ollama.app"
    cli = app / "Contents/Resources/ollama"
    cli.parent.mkdir(parents=True)
    cli.touch()
    monkeypatch.setattr(install, "existing", lambda: app)
    monkeypatch.setattr(install.subprocess, "run", Mock(side_effect=AssertionError))
    launch = Mock()
    monkeypatch.setattr(install.subprocess, "Popen", launch)
    monkeypatch.setattr(install.time, "sleep", Mock())
    monkeypatch.setenv("OLLAMA_HOST", "0.0.0.0")
    install.ensure_server(False, tmp_path, Mock(side_effect=[False, False, True]), Mock())
    launch.assert_called_once()
    assert launch.call_args.args[0] == [cli, "serve"]
    assert launch.call_args.kwargs["env"]["OLLAMA_HOST"] == "127.0.0.1:11434"
