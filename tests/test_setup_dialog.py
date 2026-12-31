"""Exercise the Qt welcome panel with an isolated profile and no network."""
import os
import subprocess
import sys
from pathlib import Path


def test_setup_dialog_background_retry_and_cancel(tmp_path):
    env = dict(os.environ, VASYA_APP_DATA_DIR=str(tmp_path), QT_QPA_PLATFORM="offscreen",
               OLLAMA_MODEL="llama3", STT_BACKEND="tinyasr")
    subprocess.run([sys.executable, "-c", _DIALOG_CHECK], env=env, check=True, timeout=30,
                   cwd=Path(__file__).resolve().parents[1])


_DIALOG_CHECK = """
import time
from unittest.mock import Mock
from PySide6.QtWidgets import QApplication
from scripts.ui.desktop_setup import DesktopSetup, setup

app = QApplication([])
def wait(condition):
    start = time.monotonic()
    while not condition():
        assert time.monotonic() - start < 8, setup.runner.message
        app.processEvents()
        time.sleep(0.01)

setup.installed = lambda: []
setup.available_space = lambda: 10**11
setup.tinyasr.install_asset = Mock()
setup.prepare_model = Mock(side_effect=setup.InterruptedPull())
widget = DesktopSetup(None)
widget.show()
wait(lambda: widget.install.isEnabled() and widget.plan)
assert not setup.prepare_model.called and not setup.pending()
assert 'TinyASR' in widget.summary.text() and 'ГБ' in widget.summary.text()
widget.install.click()
wait(lambda: 'Повтор' in setup.runner.message)
widget.close()
other = DesktopSetup(None)
other.show()
wait(lambda: other.cancel.isVisible())
other.cancel.click()
wait(lambda: not setup.runner.running)
assert setup.pending() is None
"""
