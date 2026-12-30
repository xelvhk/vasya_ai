from threading import Event
from unittest.mock import Mock

import pytest

from core.orchestrator import ProcessResult
from services import chat_service as chat
from voice import session, tts


def stream():
    return chat._generate_chat_reply_streaming(
        "test", model="test", allow_greeting=False, num_predict=80,
    )


@pytest.fixture
def dialogue(monkeypatch):
    for name in ("start_runtime_prewarm_async", "_log_voice_perf", "log_interaction_event"):
        monkeypatch.setattr(session, name, Mock())
    monkeypatch.setattr(session, "get_morning_show_message", lambda: None)
    monkeypatch.setattr(session.dictation_mode_store, "is_enabled", lambda: False)
    monkeypatch.setattr(session, "_capture_user_text", lambda **kw: session.CaptureOutcome(text="Вопрос"))
    monkeypatch.setattr(session, "_try_local_fast_lane", lambda _: None)
    monkeypatch.setattr(session, "process_text_detailed", lambda _: ProcessResult(intent="chat", response=stream()))
    monkeypatch.setattr(session, "_load_runtime_auto_interrupt_config", lambda: {"enabled": False}, raising=False)
    monkeypatch.setattr(session.assistant_state, "set", Mock())
    monkeypatch.setattr(chat, "log_voice_event", Mock())
    monkeypatch.setattr(tts, "get_tts_backend", Mock())
    heard = []

    def play(text, config, on_chunk):
        on_chunk(text)
        heard.append(text)
        return session.BargeInOutcome(None, 10)

    monkeypatch.setattr(session, "_speak_with_barge_in", play)
    return heard


def test_overlaps_generation_and_speaks_each_sentence_once(dialogue, monkeypatch):
    started, next_token = Event(), Event()
    play = session._speak_with_barge_in

    def blocking(text, config, on_chunk):
        started.set()
        assert next_token.wait(2)
        return play(text, config, on_chunk)

    def tokens(*args, **kwargs):
        yield "Конечно! Значение равно 3."
        assert not started.is_set()
        yield "14. Теперь"
        assert started.wait(2)
        next_token.set()
        yield " всё понятно."

    monkeypatch.setattr(session, "_speak_with_barge_in", blocking)
    monkeypatch.setattr(chat, "generate_stream", tokens)
    session.run_voice_interaction()
    assert dialogue == ["Значение равно 3.14.", "Теперь всё понятно."]
    assert session._log_voice_perf.call_args.kwargs["metrics"]["tts_ms"] == 20


def test_stop_drops_remainder_and_closes_stream(dialogue, monkeypatch):
    closed = Event()

    def tokens(*args, **kwargs):
        try:
            yield "Вот начало. Остальное"
            tts.stop_speaking()
            yield " не читать."
            pytest.fail("continued after stop")
        finally:
            closed.set()

    monkeypatch.setattr(chat, "generate_stream", tokens)
    session.run_voice_interaction()
    assert closed.is_set()
    assert dialogue in ([], ["Вот начало."])


def test_single_sentence_and_text_only(dialogue, monkeypatch):
    monkeypatch.setattr(chat, "generate_stream", lambda *a, **kw: iter(["Один", " ответ."]))
    session.run_voice_interaction()
    assert dialogue == ["Один ответ."]
    monkeypatch.setattr(chat, "generate_stream", lambda *a, **kw: iter(["Первое. ", "Второе."]))
    assert stream() == "Первое. Второе."
    assert dialogue == ["Один ответ."]


def test_close_after_two_complete_sentences(dialogue, monkeypatch):
    def tokens(*args, **kwargs):
        yield "Конечно! Начало. Продолжение"
        yield " здесь. Лишнее"
        pytest.fail("two-sentence voice reply already complete")

    monkeypatch.setattr(chat, "generate_stream", tokens)
    session.run_voice_interaction()
    assert dialogue == ["Начало.", "Продолжение здесь."]


def test_failure_resets_voice_context(dialogue, monkeypatch):
    def broken(*args, **kwargs):
        yield "Начало. Следом"
        raise RuntimeError("offline")

    monkeypatch.setattr(chat, "generate_stream", broken)
    with pytest.raises(RuntimeError, match="offline"):
        session.run_voice_interaction()
    assert dialogue == ["Начало."]
    monkeypatch.setattr(chat, "generate_stream", lambda *a, **kw: iter(["Новый ответ. Ещё текст."]))
    assert stream() == "Новый ответ. Ещё текст."
    assert dialogue == ["Начало."]


def test_voice_interruption_routes_new_turn_once(dialogue, monkeypatch):
    def interrupt(text, config, on_chunk):
        dialogue.append(text)
        if len(dialogue) == 1:
            tts.stop_speaking()
            return session.BargeInOutcome("покажи задачи", 10)
        return session.BargeInOutcome(None, 5)

    def route(text):
        if text == "покажи задачи":
            return ProcessResult(intent="get_tasks", response="Одна задача.")
        return ProcessResult(intent="chat", response=stream())

    monkeypatch.setattr(session, "process_text_detailed", route)
    monkeypatch.setattr(session, "_speak_with_barge_in", interrupt)
    monkeypatch.setattr(chat, "generate_stream", lambda *a, **kw: iter(["Начало. ", "Второе."]))
    session.run_voice_interaction()
    assert dialogue == ["Начало.", "Одна задача."]
