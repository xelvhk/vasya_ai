import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import build_macos_doctor as doctor


class DesktopReleaseTests(unittest.TestCase):
    def test_doctor_uses_running_interpreter(self):
        with patch.object(doctor.importlib.util, 'find_spec', return_value=True), patch.object(doctor, 'resolve_pyinstaller', return_value='/stale/bin/pyinstaller'), \
             patch.object(doctor.subprocess, 'run') as run:
            doctor.run_build(doctor.MacOSDoctorBuildConfig(Path('/repo')), allow_non_macos=True)
        self.assertEqual(run.call_args.args[0][:3], [sys.executable, '-m', 'PyInstaller'])

    def test_frozen_profile_is_isolated(self):
        from scripts.smoke_macos_unpacked_zip import run_unpacked_doctor
        with patch('subprocess.run') as run:
            run.return_value.returncode = 0
            run.return_value.stdout = run.return_value.stderr = ""
            run_unpacked_doctor(Path('/tmp/test'), timeout_seconds=1)
        self.assertEqual(run.call_args.kwargs['env']['VASYA_APP_DATA_DIR'], str(Path('/tmp/test/profile')))

    def test_pull_requires_success_and_reports_progress(self):
        from services.desktop_setup import consume_pull
        progress = []
        consume_pull([b'{"total":10,"completed":5}', b'{"status":"success"}'], progress.append)
        self.assertIn(50, progress)
        for incomplete in ([b'{"status":"starting"}'], [b'{"error":"failed"}'], []):
            with self.assertRaises(RuntimeError):
                consume_pull(incomplete, progress.append)

    def test_model_check_and_local_boundary(self):
        from services.desktop_setup import local_api, has_model
        self.assertTrue(has_model('llama3', ['llama3:latest']))
        self.assertFalse(has_model('llama3', ['llama3:8b']))
        self.assertEqual(local_api('http://localhost:11434/api/generate'), 'http://localhost:11434/api')
        with self.assertRaises(ValueError):
            local_api('http://localhost@example.org/api/generate')

    def test_release_comparison(self):
        from services.desktop_setup import newer
        self.assertTrue(newer('v0.7.0-beta.3', '0.7.0-beta.2'))
        self.assertTrue(newer('v0.7.0', '0.7.0-beta.3'))
        self.assertTrue(newer('v0.10.0', '0.9.0'))
        self.assertFalse(newer('v0.6.0', '0.7.0'))
        self.assertFalse(newer('v0.7.0', '0.7.0'))

    def test_choice_preserves_config_and_rejects_bad_state(self):
        import tempfile
        from config.desktop_model import choose_model, load_choice
        with tempfile.TemporaryDirectory() as root:
            directory = Path(root)
            config = directory / '.env'
            config.write_text('OLLAMA_MODEL=custom')
            self.assertIsNone(load_choice(directory))
            choose_model(directory, 'qwen2.5:1.5b')
            self.assertEqual(load_choice(directory), 'qwen2.5:1.5b')
            self.assertEqual(config.read_text(), 'OLLAMA_MODEL=custom')
            with self.assertRaises(ValueError):
                choose_model(directory, '../bad')
            choose_model(directory, None)
            self.assertIsNone(load_choice(directory))

    def test_windows_tts_keeps_input_out_of_command(self):
        import os
        from voice import backends
        with patch.dict(os.environ, {'SystemRoot': 'C:/Windows'}), \
             patch('subprocess.CREATE_NO_WINDOW', 0, create=True), patch('subprocess.Popen') as popen:
            process = popen.return_value.__enter__.return_value
            process.returncode = 0
            text = 'Привет! $name "test"'
            backends.WindowsTTSBackend().speak(text)
            self.assertNotIn(text, repr(popen.call_args))
            process.communicate.assert_called_once_with(text.encode('utf-8'))

    def test_hotkeys_normalize_mac_option_for_pynput(self):
        from utils.hotkeys import normalize_hotkey_combination
        self.assertEqual(normalize_hotkey_combination('<cmd>+<option>+space'), '<cmd>+<alt>+<space>')

    def test_artifact_rejects_private_state(self):
        from scripts.check_desktop_payload import forbidden
        for path in ('_internal/assets/.env', 'Vasya AI.app/data/avatar_widget.json',
                     'assets/credentials.json', 'assets/user.sqlite', '../untrusted'):
            self.assertTrue(forbidden(path), path)
        self.assertFalse(forbidden('assets/skins/pixel_vasya/manifest.json'))


def test_beta_installer_versions_match_release():
    from scripts.build_macos_app import EVENTKIT_PURPOSE_STRINGS as info

    root = Path(__file__).resolve().parents[1]
    version = (root / ".env.example").read_text(encoding="utf-8").splitlines()[0].removeprefix("APP_VERSION=")
    base, beta = version.split("-beta.")
    assert info["CFBundleShortVersionString"] == base
    assert info["CFBundleVersion"] == f"{base}b{beta}"
    installer = (root / "packaging/windows.iss").read_text(encoding="utf-8").splitlines()
    assert f"AppVersion={base} Beta {beta}" in installer
    assert f"VersionInfoVersion={base}.{beta}" in installer
    assert f'APP_VERSION = "{version}" if getattr(sys, "frozen", False)' in (
        root / "config/settings.py"
    ).read_text(encoding="utf-8")
