from unittest.mock import Mock, patch
import sys
import types

from voice import backends


def test_reuse_and_cancel(tmp_path, monkeypatch):
    backend = backends.PiperTTSBackend()
    model = tmp_path / "voice.onnx"
    model.touch()
    voice = Mock()
    load = Mock(return_value=voice)
    monkeypatch.setitem(sys.modules, "piper", types.SimpleNamespace(
        PiperVoice=types.SimpleNamespace(load=load), SynthesisConfig=Mock()))
    monkeypatch.setattr(backends, "_resolve_piper_command", lambda: [sys.executable, "-m", "piper"])
    monkeypatch.setattr(backends, "get_profile_model_path", lambda profile: model)
    monkeypatch.setattr(backends.sd, "stop", Mock())
    backend._play_audio_file = Mock()

    def synthesize(text, file, syn_config):
        assert backend.is_speaking()
        file.setparams((1, 2, 16000, 0, "NONE", ""))
        file.writeframes(bytes(32))
        if text == "Стоп":
            backend.stop()

    voice.synthesize_wav.side_effect = synthesize
    with patch.object(backends.subprocess, "Popen", side_effect=AssertionError):
        backend.speak("Привет")
        backend.speak("Стоп")
        assert backend._play_audio_file.call_count == 1
        assert load.call_count == 1
        assert not backend.is_speaking()
        model.write_bytes(b"new")
        backend.speak("Ещё")
        assert load.call_count == 2


def test_cli_fallback_and_custom_commands(tmp_path, monkeypatch):
    backend = backends.PiperTTSBackend()
    backend._render_short = Mock(side_effect=RuntimeError("unavailable"))
    backend._play_audio_file = Mock()
    monkeypatch.setattr(backends, "get_profile_model_path", lambda profile: tmp_path / "voice.onnx")
    command = [sys.executable, "-m", "piper"]
    monkeypatch.setattr(backends, "_resolve_piper_command", lambda: command)
    with patch.object(backends.subprocess, "Popen") as start:
        start.return_value.returncode = 1
        backend.speak("Привет")
        backend.speak("А" * 241)
        command[:] = ["custom-piper"]
        backend.speak("Проверка")
        assert start.call_count == 3
        assert start.call_args.args[0][0] == "custom-piper"
        backend._render_short.assert_called_once()
        backend._play_audio_file.assert_not_called()
        assert not backend.is_speaking()
