from unittest.mock import Mock

import pytest
import requests

from config.app_paths import resolve_app_paths, ensure_app_directories
from services import smart_setup as setup


@pytest.fixture
def env(tmp_path, monkeypatch):
    paths = resolve_app_paths(environ={"VASYA_APP_DATA_DIR": str(tmp_path)})
    ensure_app_directories(paths)
    monkeypatch.setattr(setup, "APP_PATHS", paths)
    monkeypatch.setattr(setup, "OLLAMA_URL", "http://localhost:11434/api/generate")
    monkeypatch.setattr(setup, "STT_BACKEND", "tinyasr")
    monkeypatch.setattr(setup.platform, "system", lambda: "Darwin")
    monkeypatch.setattr(setup.install, "existing", lambda: None)
    monkeypatch.setattr(setup.tinyasr, "CACHE", tmp_path / "asr")
    monkeypatch.setattr(setup, "available_space", lambda: 10**11)
    monkeypatch.setattr(setup, "installed", lambda: None)
    return paths


def test_preview_never_installs(env, monkeypatch):
    monkeypatch.setattr(setup.install, "ensure_server", Mock(side_effect=AssertionError))
    plan = setup.preview(8)
    assert plan.models == ("qwen2.5:1.5b",)
    assert plan.installer and plan.size == 243099469 + 986061405 + 36223773
    assert setup.pending() is None
    assert len(setup.preview(16).models) == 2


def test_existing_install_preserved(env, monkeypatch):
    monkeypatch.setattr(setup, "installed", lambda: ["llama3:latest", "qwen2.5:1.5b"])
    plan = setup.preview(16)
    assert not plan.installer and plan.primary == "llama3" and not plan.models
    assert plan.size == 36223773


def test_resume_skips_completed_steps_and_does_not_expand_consent(env, monkeypatch):
    plan = setup.preview(16)
    setup.save(plan)
    monkeypatch.setattr(setup.install, "ensure_server", Mock())
    monkeypatch.setattr(setup.tinyasr, "install_asset", Mock())
    pull = Mock(side_effect=[True, requests.ConnectionError(), True])
    monkeypatch.setattr(setup, "prepare_model", pull)
    runner = setup.SetupRunner()
    runner.wait = lambda seconds: True  # Simulate application exit while offline.
    runner.run()
    assert setup.pending().models == (plan.models[1],)
    assert not setup.pending().speech
    setup.SetupRunner().run()
    assert setup.pending() is None
    assert [call.args[1] for call in pull.call_args_list] == [*plan.models, plan.models[1]]
    assert setup.load_choice(env.config_dir) == plan.primary


def test_retry_cancel_and_reject_corruption(env, monkeypatch):
    plan = setup.preview(8)
    setup.save(plan)
    runner = setup.SetupRunner()
    runner.cancel()
    assert setup.pending() is None
    setup.save(plan)
    path = setup.state_path()
    path.write_text(path.read_text().replace("qwen2.5:1.5b", "unknown"))
    assert setup.pending() is None


def test_no_space_keeps_progress(env, monkeypatch):
    setup.save(setup.preview(8))
    monkeypatch.setattr(setup, "available_space", lambda: 0)
    monkeypatch.setattr(setup.install, "ensure_server", Mock(side_effect=AssertionError))
    runner = setup.SetupRunner()
    runner.run()
    assert "места" in runner.message
    assert setup.pending()


def test_disconnected_pull_automatically_retries_without_second_click(env, monkeypatch):
    setup.save(setup.preview(8))
    monkeypatch.setattr(setup.install, "ensure_server", Mock())
    monkeypatch.setattr(setup.tinyasr, "install_asset", Mock())
    pull = Mock(side_effect=[setup.InterruptedPull(), requests.Timeout(), True])
    monkeypatch.setattr(setup, "prepare_model", pull)
    runner = setup.SetupRunner()
    runner.wait = Mock(return_value=False)
    runner.run()
    assert [c.args[0] for c in runner.wait.call_args_list] == [5, 10]
    assert pull.call_count == 3 and setup.pending() is None


def test_desktop_requires_approval_to_download_asr(env, monkeypatch):
    monkeypatch.setattr(setup.tinyasr, "APP_PATHS", env)
    monkeypatch.setattr(setup.tinyasr, "urlopen", Mock(side_effect=AssertionError))
    with pytest.raises(RuntimeError, match="TinyASR"):
        setup.tinyasr.asset("tinyasr.wasm")


def test_closed_server_does_not_replace_already_configured_model(env, monkeypatch):
    setup.save(setup.preview(16))
    monkeypatch.setattr(setup, "installed", lambda: ["llama3:latest"])
    monkeypatch.setattr(setup.install, "ensure_server", Mock())
    monkeypatch.setattr(setup.tinyasr, "install_asset", Mock())
    monkeypatch.setattr(setup, "prepare_model", Mock())
    setup.SetupRunner().run()
    assert setup.load_choice(env.config_dir) is None


def test_cancel_while_downloading_does_not_restore_state(env, monkeypatch):
    setup.save(setup.preview(8))
    runner = setup.SetupRunner()
    monkeypatch.setattr(setup.tinyasr, "install_asset", lambda name: runner.cancel())
    monkeypatch.setattr(setup.install, "ensure_server", Mock(side_effect=AssertionError))
    runner.run()
    assert setup.pending() is None


def test_real_worker_reopens_checkpoint_without_another_confirmation(env, monkeypatch):
    from threading import Event
    import time

    waiting = Event()
    runner = setup.SetupRunner()
    monkeypatch.setattr(setup.install, "ensure_server", Mock())
    monkeypatch.setattr(setup.tinyasr, "install_asset", Mock())
    pull = Mock(side_effect=[requests.Timeout(), True])
    monkeypatch.setattr(setup, "prepare_model", pull)
    runner.wait = lambda seconds: waiting.set() or True
    runner.start()
    assert not runner.running and not pull.called
    runner.start(setup.preview(8))
    assert waiting.wait(3)
    deadline = time.monotonic() + 3
    while runner.running and time.monotonic() < deadline:
        time.sleep(0.01)
    assert not runner.running and setup.pending()
    restarted = setup.SetupRunner()
    restarted.start()
    while restarted.running and time.monotonic() < deadline:
        time.sleep(0.01)
    assert not restarted.running and not setup.pending()
    assert pull.call_count == 2


def test_preview_is_small_on_windows_and_respects_user_choice(env, monkeypatch):
    monkeypatch.setattr(setup.platform, "system", lambda: "Windows")
    plan = setup.preview(8)
    assert plan.primary == setup.LIGHT and plan.size == 3131654370
    setup.choose_model(env.config_dir, setup.STANDARD)
    assert setup.preview(8).primary == setup.STANDARD


def test_corrupt_speech_asset_is_repaired_only_with_consent(env, monkeypatch):
    from hashlib import sha256
    from io import BytesIO

    name = "tinyasr.wasm"
    cache = setup.tinyasr.CACHE
    cache.mkdir()
    (cache / name).write_bytes(b"corrupt")
    monkeypatch.setitem(setup.tinyasr.DIGESTS, name, sha256(b"valid").hexdigest())
    source = Mock(return_value=BytesIO(b"valid"))
    monkeypatch.setattr(setup.tinyasr, "urlopen", source)
    assert name in setup.preview(8).speech
    source.assert_not_called()
    setup.tinyasr.install_asset(name)
    assert name not in setup.preview(8).speech


def test_packaged_setup_diagnostics(env, monkeypatch):
    plan = setup.preview(8)
    runner = setup.SetupRunner()
    monkeypatch.setattr(setup, "available_space", lambda: 0)
    runner._worker(plan)
    report = env.log_file("setup-result.txt")
    assert not report.exists()
    monkeypatch.setenv("VASYA_VERIFY_STT_RUNTIME", "1")
    runner._worker(None)
    assert "Недостаточно места" in report.read_text(encoding="utf-8")
    monkeypatch.setattr(setup, "available_space", lambda: 10**11)
    monkeypatch.setattr(setup.tinyasr, "install_asset", Mock(side_effect=PermissionError))
    runner._worker(None)
    assert "Нет доступа на запись" in report.read_text(encoding="utf-8")
    assert setup.pending() == plan
