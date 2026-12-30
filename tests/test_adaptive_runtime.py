from unittest.mock import Mock, patch

import pytest

from services import model_memory as memory, ollama_client as client, runtime_prewarm_service as warm

G = 1024**3


@pytest.fixture
def policy(monkeypatch):
    monkeypatch.setattr(memory, "OLLAMA_URL", "http://localhost:11434/api/generate")
    monkeypatch.setattr(memory, "ADAPTIVE_MODELS", True)
    monkeypatch.setattr(memory, "get_installed_models", lambda: ["llama3:latest", "qwen2.5:1.5b"])
    return memory.MemoryPolicy()


def test_pressure_recovery_and_notice(policy):
    with patch.object(memory, "read_memory", side_effect=[(16*G, G), (16*G, 3*G), (16*G, 5*G)]):
        first = policy.choose("llama3")
        assert first.model == "qwen2.5:1.5b" and first.notify
        assert first.keep_alive == "1m"
        second = policy.choose("llama3")
        assert second.model == first.model and not second.notify
        assert policy.choose("llama3").model == "llama3"


def test_small_machine_warms_only_light_once(policy, monkeypatch):
    monkeypatch.setattr(memory, "read_memory", lambda: (8*G, 3*G))
    monkeypatch.setattr(warm, "policy", policy)
    monkeypatch.setattr(warm, "OLLAMA_FAST_MODEL", "llama3")
    monkeypatch.setattr(warm, "VOICE_RUNTIME_PREWARM_OLLAMA_CHAT", True)
    with patch.object(warm, "ensure_ollama_running"), patch.object(warm, "generate") as generate:
        warm._prewarm_ollama()
    generate.assert_called_once_with("", model="qwen2.5:1.5b", keep_alive="1m")
    assert policy.choose("llama3").notify


def test_missing_light_skips_background_only(policy, monkeypatch):
    monkeypatch.setattr(memory, "read_memory", lambda: (8*G, 2*G))
    monkeypatch.setattr(memory, "get_installed_models", lambda: ["llama3:latest"])
    assert policy.choose("llama3", background=True).model is None
    assert policy.choose("llama3").model == "llama3"


def test_no_probe_for_remote(policy, monkeypatch):
    monkeypatch.setattr(memory, "OLLAMA_URL", "https://example.org/api/generate")
    monkeypatch.setattr(memory, "read_memory", Mock(side_effect=AssertionError))
    assert policy.choose("custom").model == "custom"


def test_unknown_memory_keeps_default(policy, monkeypatch):
    monkeypatch.setattr(memory, "read_memory", lambda: None)
    assert policy.choose("llama3") == memory.Selection("llama3")


def test_stream_retention():
    response = Mock()
    response.iter_lines.return_value = ['{"response":"да","done":true}']
    with patch.object(client, "ensure_ollama_running"), patch.object(
        client.requests, "post", return_value=response
    ) as post:
        assert list(client.generate_stream("test", keep_alive="1m")) == ["да"]
    assert post.call_args.kwargs["json"]["keep_alive"] == "1m"


@pytest.mark.parametrize("streaming", [True, False])
def test_chat_uses_selected_model_and_retention(policy, monkeypatch, streaming):
    from services import chat_service as chat

    monkeypatch.setattr(memory, "read_memory", lambda: (8*G, 3*G))
    monkeypatch.setattr(chat, "policy", policy)
    monkeypatch.setattr(chat, "OLLAMA_CHAT_STREAM", streaming)
    monkeypatch.setattr(chat, "generate_chat_reply_local_fast", lambda _: None)
    monkeypatch.setattr(chat, "_resolve_reply_model", lambda **kwargs: "llama3")
    monkeypatch.setattr(chat, "_build_memory_context", lambda _: "")
    monkeypatch.setattr(chat, "_build_chat_prompt", lambda *args, **kwargs: "test")
    monkeypatch.setattr(chat, "_should_greet", lambda _: False)
    monkeypatch.setattr(chat, "_should_use_quick_chat", lambda *args, **kwargs: True)
    for name in ("conversation_memory", "child_mode_store", "conversation_tone",
                 "user_profile_memory", "assistant_state", "log_voice_event"):
        monkeypatch.setattr(chat, name, Mock())
    send = Mock(return_value=["Ответ."] if streaming else "Ответ.")
    monkeypatch.setattr(chat, "generate_stream" if streaming else "generate", send)
    chat.generate_chat_reply("Тест")
    assert send.call_args.kwargs["model"] == "qwen2.5:1.5b"
    assert send.call_args.kwargs["keep_alive"] == "1m"
    assert "Мало памяти" in chat.assistant_state.set.call_args_list[0].args[1]


def test_critical_pressure_skips_even_light_model(policy, monkeypatch):
    monkeypatch.setattr(memory, "read_memory", lambda: (8*G, G//2))
    assert policy.choose("qwen2.5:1.5b", background=True).model is None


def test_custom_model_preserved(policy, monkeypatch):
    monkeypatch.setattr(memory, "read_memory", lambda: (8*G, 2*G))
    assert policy.choose("custom").model == "custom"


def test_router_shortens_retention_without_switching_model(policy, monkeypatch):
    from core import intent_parser

    monkeypatch.setattr(memory, "read_memory", lambda: (8*G, 2*G))
    monkeypatch.setattr(intent_parser, "policy", policy)
    monkeypatch.setattr(intent_parser, "OLLAMA_FAST_MODEL", "llama3")
    with patch.object(intent_parser, "generate", return_value='{"intent":"chat","data":{}}') as send:
        intent_parser.parse_intent("Пожалуйста, запиши мне встречу с командой завтра")
    assert send.call_args.kwargs["model"] == "llama3"
    assert send.call_args.kwargs["keep_alive"] == "1m"
