from contextlib import closing, nullcontext
from unittest.mock import Mock, patch

import numpy as np
import pytest

from voice import backends, stt, tinyasr


def test_revisions_never_execute_a_draft():
    state = tinyasr.Transcript()
    state.update([dict(type="partial", open=[dict(text="Удали")], tail=[dict(text="заметку")])])
    assert state.preview == "Удали заметку"
    assert state.text == ""
    state.update([dict(type="commit", words=[dict(text="Не удаляй.")])])
    assert state.preview == state.text == "Не удаляй."
    state.update([dict(type="replace", words=[dict(text="Нет"), dict(text="!", join=True)])])
    assert state.text == "Нет!"


def test_live_blocks_once_and_final_only(tmp_path, monkeypatch):
    stream = Mock()
    stream.push.side_effect = ["Открой", "Открой", "Открой окно"]
    stream.finish.return_value = "Открой окно."
    monkeypatch.setattr(stt, "STT_BACKEND", "tinyasr")
    monkeypatch.setattr(backends, "VOICE_PARTIAL_STT_ENABLED", True)
    monkeypatch.setattr(tinyasr, "Stream", lambda rate: stream)
    def feed(**kwargs):
        for _ in range(3):
            kwargs["callback"](np.full((1600, 1), 10000, np.int16), 1600, None, None)
        return nullcontext()

    previews = []
    monkeypatch.setattr(backends.sd, "InputStream", feed)
    result = backends.SoundDeviceVoiceInputBackend().record(
        str(tmp_path / "test.wav"), 0.31, 16000,
        partial_text_callback=previews.append,
        early_stop_callback=lambda _: pytest.fail("partial routed as command"),
    )
    assert stream.push.call_count == 3
    assert previews == ["Открой", "Открой окно"]
    assert result.transcription.text == "Открой окно."
    stream.close.assert_called_once()


def test_no_whisper_on_warmup_or_file(monkeypatch):
    monkeypatch.setattr(stt, "STT_BACKEND", "tinyasr")
    monkeypatch.setattr(stt, "_get_model", lambda *_: pytest.fail("Whisper loaded"))
    monkeypatch.setattr(tinyasr, "cache_complete", lambda: True)
    with patch.object(tinyasr, "runtime") as warm:
        stt.prewarm_stt_models()
        warm.assert_called_once()
    with patch.object(tinyasr, "segments", return_value=((0., 1., "Привет."),)):
        assert stt.transcribe("a.wav").text == "Привет."
        assert stt.transcribe_timed("a.wav")[0][2] == "Привет."


def test_corrupt_file_rejected(tmp_path):
    p = tmp_path / "tinyasr.wasm"
    p.write_bytes(b"bad")
    with pytest.raises(ValueError):
        tinyasr.verified(p)


def test_endpoint_is_reset_by_new_words():
    state = tinyasr.Transcript()
    state.update([dict(type="eou", p=0.98)])
    assert state.ended
    state.update([dict(type="partial", open=[dict(text="потом")], tail=[])])
    assert not state.ended


def test_streaming_respects_record_limit_and_reports_finalization(monkeypatch):
    from voice import session
    from voice.models import TranscriptionResult

    monkeypatch.setattr(session, "STT_BACKEND", "tinyasr")
    monkeypatch.setattr(session, "RECORD_SECONDS", 5)
    recording = backends.RecordingResult("input.wav", 4000,
        TranscriptionResult("Привет.", "ru", None, None), 27.0)
    with patch.object(session, "record_audio", return_value=recording) as record, \
         patch.object(session, "transcribe", side_effect=AssertionError("second pass")):
        result = session._capture_user_text(max_retries=1)
    assert record.call_args.args[1] == 5
    assert result.text == "Привет."
    assert result.stt_ms == 27.0


def test_real_model_with_local_cache():
    if not all((tinyasr.CACHE / name).is_file() for name in tinyasr.DIGESTS):
        pytest.skip("Offline test requires the TinyASR cache")
    with closing(tinyasr.Stream(44100)) as stream:
        for _ in range(10):
            assert not stream.push(np.zeros((4410, 1), dtype=np.int16))
        assert not stream.finish()


def test_endpoint_waits_for_silence(tmp_path, monkeypatch):
    stream = Mock()
    stream.transcript.ended = True
    stream.push.return_value = "Заметка."
    stream.finish.return_value = "Заметка."
    monkeypatch.setattr(stt, "STT_BACKEND", "tinyasr")
    monkeypatch.setattr(tinyasr, "Stream", lambda rate: stream)
    monkeypatch.setattr(backends, "VOICE_SILENCE_DURATION_SECONDS", 1.0)
    monkeypatch.setattr(backends, "VOICE_MIN_SPEECH_SECONDS", 0.3)

    def microphone(**options):
        for level in [9000] * 5 + [0] * 10:
            options["callback"](np.full((1600, 1), level, np.int16), 1600, None, None)
        return nullcontext()

    monkeypatch.setattr(backends.sd, "InputStream", microphone)
    backends.SoundDeviceVoiceInputBackend().record(
        str(tmp_path / "test.wav"), 1.5, 16000, partial_text_callback=lambda _: None
    )
    assert stream.push.call_count == 9


def test_prewarm_does_not_download_missing_assets(tmp_path, monkeypatch):
    monkeypatch.setattr(stt, "STT_BACKEND", "tinyasr")
    monkeypatch.setattr(tinyasr, "CACHE", tmp_path)
    with patch.object(tinyasr, "runtime") as runtime, patch.object(stt, "log_voice_event"):
        stt.prewarm_stt_models()
    runtime.assert_not_called()
