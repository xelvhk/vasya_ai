from unittest.mock import Mock

import numpy as np
import pytest

from scripts import benchmark_voice_replay as replay
from voice import backends, tinyasr


def test_replay_measures_audio_time_and_detects_cutoff(tmp_path, monkeypatch):
    monkeypatch.setattr(backends, "VOICE_EARLY_FAST_INTENT_ENABLED", True)
    monkeypatch.setattr(backends, "VOICE_PARTIAL_STT_ENABLED", True)
    stream = Mock()
    stream.transcript.ended = True
    stream.push.side_effect = ["", "", "Да"] + ["Да"] * 8
    stream.finish.return_value = "Да."
    monkeypatch.setattr(tinyasr, "Stream", lambda rate: stream)
    monkeypatch.setattr(backends, "VOICE_MIN_SPEECH_SECONDS", 0.2)
    monkeypatch.setattr(backends, "VOICE_SILENCE_DURATION_SECONDS", 1.0)
    audio = np.repeat(np.array([0, 9000, 9000, 0, 0, 0, 0, 9000], dtype=np.int16), 1600)
    result = replay.replay(audio, 16000, "да нет", tmp_path / "out.wav")
    assert result["first_preview_audio_ms"] == 200
    assert result["cutoff"]
    assert result["silence_ms"] is None
    assert not result["exact"]
    assert "Да" not in str(result)


def test_missing_samples_do_not_count_as_instant_responses():
    assert replay.stats([None]) == {"count": 0, "median": None, "p95": None}
    assert replay.stats([None, 400, 800]) == {"count": 2, "median": 600, "p95": 800}


def test_silence_rejected(tmp_path):
    with pytest.raises(ValueError, match="speech"):
        replay.replay(np.zeros(16000, np.int16), 16000, "", tmp_path / "out.wav")


@pytest.mark.parametrize("phrase,expected", [
    ("Который сейчас час?", 500), ("Покажи мои задачи.", 500),
    ("Удали задачу.", 1000), ("Напомни завтра", 1000), ("Который час в", 1000),
])
def test_short_pause_only_for_complete_queries(tmp_path, monkeypatch, phrase, expected):
    monkeypatch.setattr(backends, "VOICE_EARLY_FAST_INTENT_ENABLED", True)
    monkeypatch.setattr(backends, "VOICE_PARTIAL_STT_ENABLED", True)
    stream = Mock()
    stream.transcript.ended = False
    stream.push.return_value = stream.finish.return_value = phrase
    monkeypatch.setattr(tinyasr, "Stream", lambda rate: stream)
    monkeypatch.setattr(backends, "VOICE_SILENCE_DURATION_SECONDS", 1.0)
    monkeypatch.setattr(backends, "VOICE_MIN_SPEECH_SECONDS", 0.2)
    result = replay.replay(np.full(16000, 9000, np.int16), 16000, phrase, tmp_path / "out.wav")
    assert result["silence_ms"] == expected
