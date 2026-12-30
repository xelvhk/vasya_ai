from dotenv import load_dotenv
import os
from pathlib import Path
import sys

from config.app_paths import ensure_app_directories, resolve_app_paths
from config.desktop_model import load_choice
from config.runtime_env import ensure_runtime_env_file

_BASE_DIR = Path(__file__).resolve().parent.parent


def _dotenv_path_for_runtime() -> Path:
    paths = resolve_app_paths(
        packaged=getattr(sys, "frozen", False),
        source_root=_BASE_DIR,
    )
    if not paths.source_compat:
        ensure_app_directories(paths)
        ensure_runtime_env_file(paths.config_dir)
    return paths.env_file


load_dotenv(dotenv_path=_dotenv_path_for_runtime())

APP_PATHS = resolve_app_paths(
    packaged=getattr(sys, "frozen", False),
    source_root=_BASE_DIR,
)
if not APP_PATHS.source_compat:
    ensure_app_directories(APP_PATHS)


def _runtime_path(
    env_name: str,
    default: Path,
    *,
    legacy_default: str | None = None,
) -> str:
    raw_value = os.getenv(env_name)
    if raw_value is None or not raw_value.strip():
        return str(default)
    value = raw_value.strip()
    if not APP_PATHS.source_compat and legacy_default and value == legacy_default:
        return str(default)
    path = Path(value).expanduser()
    if path.is_absolute():
        return str(path)
    base = _BASE_DIR if APP_PATHS.source_compat else APP_PATHS.root
    return str(base / path)


APP_VERSION = "0.7.0-beta.3" if getattr(sys, "frozen", False) else os.getenv("APP_VERSION", "0.7.0-beta.3")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434/api/generate")
DESKTOP_MODEL = load_choice(APP_PATHS.config_dir) if not APP_PATHS.source_compat else None
OLLAMA_MODEL = DESKTOP_MODEL or os.getenv("OLLAMA_MODEL", "llama3")
OLLAMA_FAST_MODEL = DESKTOP_MODEL or os.getenv("OLLAMA_FAST_MODEL", OLLAMA_MODEL)
OLLAMA_REASONING_MODEL = DESKTOP_MODEL or os.getenv("OLLAMA_REASONING_MODEL", OLLAMA_MODEL)
OLLAMA_FAST_THINK = os.getenv("OLLAMA_FAST_THINK", "false").lower() == "true"
OLLAMA_FAST_TEMPERATURE = float(os.getenv("OLLAMA_FAST_TEMPERATURE", "0.1"))
OLLAMA_FAST_NUM_PREDICT = int(os.getenv("OLLAMA_FAST_NUM_PREDICT", "120"))
OLLAMA_FAST_KEEP_ALIVE = os.getenv("OLLAMA_FAST_KEEP_ALIVE", "15m")
ADAPTIVE_MODELS = os.getenv("OLLAMA_ADAPTIVE_MODELS", "true").lower() == "true"
OLLAMA_CHAT_MODEL = DESKTOP_MODEL or os.getenv("OLLAMA_CHAT_MODEL", "auto")
OLLAMA_CHAT_MODEL_CANDIDATES = tuple(
    candidate.strip()
    for candidate in os.getenv(
        "OLLAMA_CHAT_MODEL_CANDIDATES",
        "qwen2.5:3b,llama3.2:3b,phi3:mini,qwen2.5:1.5b,llama3.2:1b,gemma2:2b,gemma3:4b",
    ).split(",")
    if candidate.strip()
)
OLLAMA_CHAT_STREAM = os.getenv("OLLAMA_CHAT_STREAM", "true").lower() == "true"
OLLAMA_CHAT_THINK = os.getenv("OLLAMA_CHAT_THINK", "false").lower() == "true"
OLLAMA_CHAT_TEMPERATURE = float(os.getenv("OLLAMA_CHAT_TEMPERATURE", "0.25"))
OLLAMA_CHAT_NUM_PREDICT = int(os.getenv("OLLAMA_CHAT_NUM_PREDICT", "120"))
OLLAMA_CHAT_QUICK_ENABLED = os.getenv("OLLAMA_CHAT_QUICK_ENABLED", "true").lower() == "true"
OLLAMA_CHAT_QUICK_MAX_WORDS = int(os.getenv("OLLAMA_CHAT_QUICK_MAX_WORDS", "10"))
OLLAMA_CHAT_QUICK_NUM_PREDICT = int(os.getenv("OLLAMA_CHAT_QUICK_NUM_PREDICT", "96"))
OLLAMA_CHAT_QUICK_MODEL = os.getenv("OLLAMA_CHAT_QUICK_MODEL", "fast").strip().lower()
AUDIO_FILENAME = _runtime_path(
    "AUDIO_FILENAME",
    APP_PATHS.cache_path("audio") / "input.wav",
    legacy_default="input.wav",
)
RECORD_SECONDS = int(os.getenv("RECORD_SECONDS", "5"))
VOICE_ULTRA_FAST_MODE = os.getenv("VOICE_ULTRA_FAST_MODE", "true").lower() == "true"
VOICE_ULTRA_FAST_SKIP_CONFIRM_FOR_FAST_INTENTS = os.getenv(
    "VOICE_ULTRA_FAST_SKIP_CONFIRM_FOR_FAST_INTENTS",
    "true",
).lower() == "true"
VOICE_ULTRA_FAST_MAX_RECORD_SECONDS = float(
    os.getenv("VOICE_ULTRA_FAST_MAX_RECORD_SECONDS", "2.8")
)
VOICE_SPEED_REPORT_WINDOW = int(os.getenv("VOICE_SPEED_REPORT_WINDOW", "30"))
VOICE_RUNTIME_PREWARM_ENABLED = os.getenv(
    "VOICE_RUNTIME_PREWARM_ENABLED",
    "true",
).lower() == "true"
VOICE_RUNTIME_PREWARM_ON_WIDGET_START = os.getenv(
    "VOICE_RUNTIME_PREWARM_ON_WIDGET_START",
    "true",
).lower() == "true"
VOICE_RUNTIME_PREWARM_STT = os.getenv(
    "VOICE_RUNTIME_PREWARM_STT",
    "true",
).lower() == "true"
VOICE_RUNTIME_PREWARM_OLLAMA = os.getenv(
    "VOICE_RUNTIME_PREWARM_OLLAMA",
    "true",
).lower() == "true"
VOICE_RUNTIME_PREWARM_OLLAMA_CHAT = os.getenv(
    "VOICE_RUNTIME_PREWARM_OLLAMA_CHAT",
    "false",
).lower() == "true"
VOICE_RUNTIME_PREWARM_OLLAMA_TIMEOUT_SECONDS = float(
    os.getenv("VOICE_RUNTIME_PREWARM_OLLAMA_TIMEOUT_SECONDS", "7.0")
)
VOICE_EARLY_FAST_IMMEDIATE_INTENTS = os.getenv(
    "VOICE_EARLY_FAST_IMMEDIATE_INTENTS",
    "true",
).lower() == "true"
AGENT_ROUTING_PROFILE = os.getenv("AGENT_ROUTING_PROFILE", "rolepack_v1").strip()
CHAT_PROMPT_PACK_PROFILE = os.getenv("CHAT_PROMPT_PACK_PROFILE", "dynamic_v1").strip()
MORNING_SHOW_ENABLED = os.getenv("MORNING_SHOW_ENABLED", "true").lower() == "true"
MORNING_SHOW_CITY = os.getenv("MORNING_SHOW_CITY", "Moscow").strip()
MORNING_SHOW_HOUR_LIMIT = int(os.getenv("MORNING_SHOW_HOUR_LIMIT", "12"))
MORNING_SHOW_PREWARM_ENABLED = os.getenv(
    "MORNING_SHOW_PREWARM_ENABLED",
    "true",
).lower() == "true"
MORNING_SHOW_WEATHER_CACHE_MINUTES = int(
    os.getenv("MORNING_SHOW_WEATHER_CACHE_MINUTES", "30")
)
MORNING_SHOW_STATE_FILE = _runtime_path(
    "MORNING_SHOW_STATE_FILE",
    APP_PATHS.state_file("morning_show_state.json"),
    legacy_default="storage/morning_show_state.json",
)
VOICE_START_TIMEOUT_SECONDS = float(os.getenv("VOICE_START_TIMEOUT_SECONDS", "2.5"))
CHAT_FOLLOWUP_MAX_TURNS = int(os.getenv("CHAT_FOLLOWUP_MAX_TURNS", "3"))
VOICE_SMART_FOLLOWUP_ENABLED = os.getenv("VOICE_SMART_FOLLOWUP_ENABLED", "true").lower() == "true"
VOICE_SMART_FOLLOWUP_LISTEN_SECONDS = float(
    os.getenv("VOICE_SMART_FOLLOWUP_LISTEN_SECONDS", "3.0")
)
VOICE_SMART_FOLLOWUP_RETRIES = int(
    os.getenv("VOICE_SMART_FOLLOWUP_RETRIES", "1")
)
VOICE_AUTO_INTERRUPT_TTS_ENABLED = os.getenv(
    "VOICE_AUTO_INTERRUPT_TTS_ENABLED",
    "true",
).lower() == "true"
VOICE_AUTO_INTERRUPT_SAMPLE_SECONDS = float(
    os.getenv("VOICE_AUTO_INTERRUPT_SAMPLE_SECONDS", "1.0")
)
VOICE_AUTO_INTERRUPT_ADAPTIVE_ENABLED = os.getenv(
    "VOICE_AUTO_INTERRUPT_ADAPTIVE_ENABLED",
    "true",
).lower() == "true"
VOICE_AUTO_INTERRUPT_QUIET_RMS_THRESHOLD = float(
    os.getenv("VOICE_AUTO_INTERRUPT_QUIET_RMS_THRESHOLD", "140.0")
)
VOICE_AUTO_INTERRUPT_NOISY_RMS_THRESHOLD = float(
    os.getenv("VOICE_AUTO_INTERRUPT_NOISY_RMS_THRESHOLD", "260.0")
)
VOICE_AUTO_INTERRUPT_HITS_QUIET = int(
    os.getenv("VOICE_AUTO_INTERRUPT_HITS_QUIET", "1")
)
VOICE_AUTO_INTERRUPT_HITS_NORMAL = int(
    os.getenv("VOICE_AUTO_INTERRUPT_HITS_NORMAL", "2")
)
VOICE_AUTO_INTERRUPT_HITS_NOISY = int(
    os.getenv("VOICE_AUTO_INTERRUPT_HITS_NOISY", "3")
)
INTERRUPT_LISTEN_DELAY_SECONDS = float(
    os.getenv("INTERRUPT_LISTEN_DELAY_SECONDS", "0.45")
)
STT_BACKEND = os.getenv("STT_BACKEND", "tinyasr").strip().lower()
if STT_BACKEND not in {"tinyasr", "whisper"}:
    raise ValueError("STT_BACKEND must be tinyasr or whisper")
WHISPER_MODEL = os.getenv("WHISPER_MODEL", "base")
STT_QUALITY_PROFILE = os.getenv("STT_QUALITY_PROFILE", "balanced").strip().lower()
_STT_PROFILE_DEFAULTS = {
    "fast": {
        "partial_model": "base",
        "final_model": "small",
        "partial_beam": 1,
        "final_beam": 3,
    },
    "balanced": {
        "partial_model": "base",
        "final_model": "large-v3-turbo",
        "partial_beam": 1,
        "final_beam": 5,
    },
    "accurate": {
        "partial_model": "small",
        "final_model": "large-v3-turbo",
        "partial_beam": 2,
        "final_beam": 5,
    },
}
_ACTIVE_STT_PROFILE = _STT_PROFILE_DEFAULTS.get(
    STT_QUALITY_PROFILE,
    _STT_PROFILE_DEFAULTS["balanced"],
)
WHISPER_PARTIAL_MODEL = os.getenv(
    "WHISPER_PARTIAL_MODEL",
    os.getenv("WHISPER_MODEL", _ACTIVE_STT_PROFILE["partial_model"]),
)
WHISPER_FINAL_MODEL = os.getenv(
    "WHISPER_FINAL_MODEL",
    os.getenv("WHISPER_MODEL", _ACTIVE_STT_PROFILE["final_model"]),
)
MAX_VOICE_RETRIES = int(os.getenv("MAX_VOICE_RETRIES", "2"))
MIN_AUDIO_RMS = float(os.getenv("MIN_AUDIO_RMS", "150.0"))
VOICE_SILENCE_RMS = float(os.getenv("VOICE_SILENCE_RMS", "110.0"))
VOICE_SILENCE_DURATION_SECONDS = float(
    os.getenv("VOICE_SILENCE_DURATION_SECONDS", "1.0")
)
VOICE_MIN_SPEECH_SECONDS = float(os.getenv("VOICE_MIN_SPEECH_SECONDS", "0.35"))
VOICE_PARTIAL_STT_ENABLED = os.getenv("VOICE_PARTIAL_STT_ENABLED", "true").lower() == "true"
VOICE_PARTIAL_STT_INTERVAL_SECONDS = float(
    os.getenv("VOICE_PARTIAL_STT_INTERVAL_SECONDS", "0.9")
)
VOICE_EARLY_FAST_INTENT_ENABLED = (
    os.getenv("VOICE_EARLY_FAST_INTENT_ENABLED", "true").lower() == "true"
)
VOICE_EARLY_FAST_INTENT_MIN_REPEATS = int(
    os.getenv("VOICE_EARLY_FAST_INTENT_MIN_REPEATS", "2")
)
STT_BEAM_SIZE = int(os.getenv("STT_BEAM_SIZE", "5"))
STT_PARTIAL_BEAM_SIZE = int(
    os.getenv("STT_PARTIAL_BEAM_SIZE", str(_ACTIVE_STT_PROFILE["partial_beam"]))
)
STT_FINAL_BEAM_SIZE = int(
    os.getenv("STT_FINAL_BEAM_SIZE", str(_ACTIVE_STT_PROFILE["final_beam"]))
)
STT_LANGUAGE = os.getenv("STT_LANGUAGE", "ru")
STT_PARTIAL_MAX_WORDS = int(os.getenv("STT_PARTIAL_MAX_WORDS", "6"))
STT_CONFIRMATION_LOGPROB_THRESHOLD = float(
    os.getenv("STT_CONFIRMATION_LOGPROB_THRESHOLD", "-0.9")
)
STT_CONFIRMATION_NO_SPEECH_THRESHOLD = float(
    os.getenv("STT_CONFIRMATION_NO_SPEECH_THRESHOLD", "0.45")
)
VOICE_LOG_FILE = _runtime_path(
    "VOICE_LOG_FILE", APP_PATHS.log_file("voice.log"), legacy_default="storage/voice.log"
)
INTERACTION_LOG_FILE = _runtime_path(
    "INTERACTION_LOG_FILE",
    APP_PATHS.log_file("interactions.log"),
    legacy_default="storage/interactions.log",
)
LOG_REDACT_SENSITIVE = os.getenv("LOG_REDACT_SENSITIVE", "true").lower() == "true"
LOG_INCLUDE_TEXT_CONTENT = os.getenv("LOG_INCLUDE_TEXT_CONTENT", "false").lower() == "true"
LOG_MAX_FIELD_LENGTH = int(os.getenv("LOG_MAX_FIELD_LENGTH", "240"))
TTS_BACKEND = os.getenv("TTS_BACKEND", "auto")
VOICE_INPUT_BACKEND = os.getenv("VOICE_INPUT_BACKEND", "auto")
_HOTKEY_PREFIX = "<ctrl>+<alt>" if sys.platform == "win32" else "<cmd>+<option>"
HOTKEY_COMBINATION = os.getenv("HOTKEY_COMBINATION", f"{_HOTKEY_PREFIX}+<space>")
HOTKEY_TEXT_COMBINATION = os.getenv("HOTKEY_TEXT_COMBINATION", f"{_HOTKEY_PREFIX}+k")
HOTKEY_EXIT_COMBINATION = os.getenv("HOTKEY_EXIT_COMBINATION", f"{_HOTKEY_PREFIX}+q")
AVATAR_IMAGE_PATH = os.getenv("AVATAR_IMAGE_PATH", "").strip()
AVATAR_SKIN = os.getenv("AVATAR_SKIN", "classic").strip()
AVATAR_SIZE = int(os.getenv("AVATAR_SIZE", "210"))
AVATAR_STATE_FILE = _runtime_path(
    "AVATAR_STATE_FILE",
    APP_PATHS.state_file("avatar_widget.json"),
    legacy_default="storage/avatar_widget.json",
)
AVATAR_CUSTOM_SKIN_FILE = _runtime_path(
    "AVATAR_CUSTOM_SKIN_FILE",
    APP_PATHS.state_file("avatar_custom_skin.json"),
    legacy_default="storage/avatar_custom_skin.json",
)
TTS_VOICE = os.getenv("TTS_VOICE", "Milena")
TTS_RATE = int(os.getenv("TTS_RATE", "185"))
TTS_PROFILE = os.getenv("TTS_PROFILE", "silero_aidar")
TTS_STATE_FILE = _runtime_path(
    "TTS_STATE_FILE",
    APP_PATHS.state_file("tts_settings.json"),
    legacy_default="storage/tts_settings.json",
)
COSYVOICE_REPO_DIR = os.getenv("COSYVOICE_REPO_DIR", "").strip()
COSYVOICE_MODEL_DIR = os.getenv("COSYVOICE_MODEL_DIR", "").strip()
COSYVOICE_SPEAKER = os.getenv("COSYVOICE_SPEAKER", "").strip()
COSYVOICE_PROMPT_WAV = os.getenv("COSYVOICE_PROMPT_WAV", "").strip()
COSYVOICE_PROMPT_TEXT = os.getenv(
    "COSYVOICE_PROMPT_TEXT",
    "Привет, это голосовой ассистент Вася.<|endofprompt|>",
).strip()
TTS_CACHE_DIR = _runtime_path(
    "TTS_CACHE_DIR", APP_PATHS.cache_path("tts"), legacy_default="storage/cache"
)
COSYVOICE_PYTHON = os.getenv("COSYVOICE_PYTHON", "").strip()
CHILD_MODE_STATE_FILE = _runtime_path(
    "CHILD_MODE_STATE_FILE",
    APP_PATHS.state_file("child_mode.json"),
    legacy_default="storage/child_mode.json",
)
DICTATION_MODE_STATE_FILE = _runtime_path(
    "DICTATION_MODE_STATE_FILE",
    APP_PATHS.state_file("dictation_mode.json"),
    legacy_default="storage/dictation_mode.json",
)
USER_PROFILE_STATE_FILE = _runtime_path(
    "USER_PROFILE_STATE_FILE",
    APP_PATHS.state_file("user_profile.json"),
    legacy_default="storage/user_profile.json",
)
OBSIDIAN_VAULT_PATH = os.getenv("OBSIDIAN_VAULT_PATH", "").strip()
OBSIDIAN_EXPORT_NOTES_DIR = os.getenv(
    "OBSIDIAN_EXPORT_NOTES_DIR",
    "Vasya Inbox",
).strip()
OBSIDIAN_EDIT_NOTES_DIR = os.getenv(
    "OBSIDIAN_EDIT_NOTES_DIR",
    OBSIDIAN_EXPORT_NOTES_DIR or "Vasya Inbox",
).strip()
OBSIDIAN_PROJECTS_DIR = os.getenv(
    "OBSIDIAN_PROJECTS_DIR",
    "01_Projects",
).strip()
OBSIDIAN_DAILY_NOTES_DIR = os.getenv(
    "OBSIDIAN_DAILY_NOTES_DIR",
    "04_Tasks/Ежедневные",
).strip()
OBSIDIAN_DAILY_NOTES_DIRS = [
    item.strip()
    for item in os.getenv(
        "OBSIDIAN_DAILY_NOTES_DIRS",
        "04_Tasks/Ежедневные,04_Tasks/Еженедельные,Daily,Ежедневные,Еженедельные",
    ).split(",")
    if item.strip()
]
TASKS_BACKEND = os.getenv(
    "TASKS_BACKEND",
    "obsidian_daily",
).strip().lower()
NOTION_API_TOKEN = os.getenv("NOTION_API_TOKEN", "").strip()
NOTION_API_BASE_URL = os.getenv("NOTION_API_BASE_URL", "https://api.notion.com/v1").strip()
NOTION_API_VERSION = os.getenv("NOTION_API_VERSION", "2022-06-28").strip()
NOTION_UPDATES_PAGE_ID = os.getenv("NOTION_UPDATES_PAGE_ID", "").strip()
GITHUB_API_TOKEN = os.getenv("GITHUB_API_TOKEN", "").strip()
GITHUB_API_BASE_URL = os.getenv("GITHUB_API_BASE_URL", "https://api.github.com").strip()
GITHUB_DEFAULT_REPO = os.getenv("GITHUB_DEFAULT_REPO", "").strip()
GITHUB_SYNC_STATE_FILE = _runtime_path(
    "GITHUB_SYNC_STATE_FILE",
    APP_PATHS.state_file("github_notion_sync_state.json"),
    legacy_default="storage/github_notion_sync_state.json",
)
GITHUB_SYNC_DEFAULT_HOURS = int(os.getenv("GITHUB_SYNC_DEFAULT_HOURS", "24"))
OS_ACTIONS_ENABLED = os.getenv("OS_ACTIONS_ENABLED", "true").lower() == "true"
OS_ALLOWED_URL_DOMAINS = os.getenv(
    "OS_ALLOWED_URL_DOMAINS",
    "github.com,notion.so,obsidian.md,google.com,yandex.ru,openweathermap.org",
).strip()
OS_ALLOWED_APPS = os.getenv(
    "OS_ALLOWED_APPS",
    "Safari,Google Chrome,Firefox,Notion,Obsidian,Calendar,Notes,TextEdit,Terminal",
).strip()
OS_REQUIRE_CONFIRM_FOR_INPUT = os.getenv(
    "OS_REQUIRE_CONFIRM_FOR_INPUT",
    "true",
).lower() == "true"
OS_REQUIRE_CONFIRM_FOR_OPEN_EXTERNAL = os.getenv(
    "OS_REQUIRE_CONFIRM_FOR_OPEN_EXTERNAL",
    "false",
).lower() == "true"
VASYA_API_AUTH_TOKEN = os.getenv("VASYA_API_AUTH_TOKEN", "").strip()
VASYA_API_REQUIRE_AUTH = os.getenv("VASYA_API_REQUIRE_AUTH", "true").lower() == "true"
VASYA_API_ALLOW_QUERY_TOKEN = os.getenv(
    "VASYA_API_ALLOW_QUERY_TOKEN",
    "false",
).lower() == "true"
API_RATE_LIMIT_ENABLED = os.getenv("API_RATE_LIMIT_ENABLED", "true").lower() == "true"
API_RATE_LIMIT_WINDOW_SECONDS = int(os.getenv("API_RATE_LIMIT_WINDOW_SECONDS", "60"))
API_RATE_LIMIT_CHAT_MAX = int(os.getenv("API_RATE_LIMIT_CHAT_MAX", "30"))
API_RATE_LIMIT_PIPELINE_MAX = int(os.getenv("API_RATE_LIMIT_PIPELINE_MAX", "20"))
API_RATE_LIMIT_MORNING_BRIEF_MAX = int(os.getenv("API_RATE_LIMIT_MORNING_BRIEF_MAX", "10"))
API_RATE_LIMIT_VOICE_MAX = int(os.getenv("API_RATE_LIMIT_VOICE_MAX", "6"))
API_RATE_LIMIT_VIDEO_MAX = int(os.getenv("API_RATE_LIMIT_VIDEO_MAX", "3"))
API_MEDIA_VOICE_CONCURRENCY_MAX = int(os.getenv("API_MEDIA_VOICE_CONCURRENCY_MAX", "2"))
API_MEDIA_VIDEO_CONCURRENCY_MAX = int(os.getenv("API_MEDIA_VIDEO_CONCURRENCY_MAX", "1"))
API_RATE_LIMIT_WS_MESSAGES_MAX = int(os.getenv("API_RATE_LIMIT_WS_MESSAGES_MAX", "40"))
API_RATE_LIMIT_WS_CONNECTIONS_MAX = int(os.getenv("API_RATE_LIMIT_WS_CONNECTIONS_MAX", "3"))
INTEGRATIONS_STATE_FILE = _runtime_path(
    "INTEGRATIONS_STATE_FILE",
    APP_PATHS.state_file("integrations.json"),
    legacy_default="storage/integrations.json",
)
MEMORY_WIKI_DIR = _runtime_path(
    "MEMORY_WIKI_DIR",
    APP_PATHS.memory_dir,
    legacy_default="storage/memory_wiki",
)
MEMORY_BACKGROUND_SYNC_ENABLED = os.getenv(
    "MEMORY_BACKGROUND_SYNC_ENABLED",
    "true",
).lower() == "true"
MEMORY_BACKGROUND_SYNC_TICK_SECONDS = int(
    os.getenv("MEMORY_BACKGROUND_SYNC_TICK_SECONDS", "1200")
)
MEMORY_SYNC_INTERVAL_SECONDS = int(os.getenv("MEMORY_SYNC_INTERVAL_SECONDS", "1200"))
INTEGRATIONS_SECRETS_FILE = _runtime_path(
    "INTEGRATIONS_SECRETS_FILE",
    APP_PATHS.state_file("integration_secrets.json"),
    legacy_default="storage/integration_secrets.json",
)
DICTATION_API_ALLOWED_HOSTS = os.getenv(
    "DICTATION_API_ALLOWED_HOSTS",
    "127.0.0.1,localhost",
).strip()
PIPER_COMMAND = os.getenv("PIPER_COMMAND", "piper")
PIPER_MODEL_PATH = _runtime_path(
    "PIPER_MODEL_PATH",
    APP_PATHS.data_dir / "voices" / "ru_RU-ruslan-medium.onnx",
    legacy_default="storage/voices/ru_RU-ruslan-medium.onnx",
)
PIPER_SPEAKER = os.getenv("PIPER_SPEAKER", "")
PIPER_LENGTH_SCALE = os.getenv("PIPER_LENGTH_SCALE", "1.0")
SILERO_MODEL_PATH = _runtime_path(
    "SILERO_MODEL_PATH",
    APP_PATHS.data_dir / "voices" / "v5_5_ru.pt",
)
SILERO_PYTHON = os.getenv("SILERO_PYTHON", "").strip() or sys.executable
SILERO_SPEED = 1.25
XTTS_COMMAND = os.getenv("XTTS_COMMAND", "tts")
XTTS_MODEL_NAME = os.getenv(
    "XTTS_MODEL_NAME",
    "tts_models/multilingual/multi-dataset/xtts_v2",
).strip()
XTTS_LANGUAGE = os.getenv("XTTS_LANGUAGE", "ru").strip()
XTTS_SPEAKER_WAV = os.getenv("XTTS_SPEAKER_WAV", "").strip()
XTTS_SPEED = float(os.getenv("XTTS_SPEED", "1.0"))
XTTS_TIMEOUT_SECONDS = int(os.getenv("XTTS_TIMEOUT_SECONDS", "600"))
XTTS_CACHE_DIR = _runtime_path(
    "XTTS_CACHE_DIR", APP_PATHS.cache_path("xtts"), legacy_default="storage/xtts_cache"
)
XTTS_MPLCONFIGDIR = _runtime_path(
    "XTTS_MPLCONFIGDIR",
    APP_PATHS.cache_path("matplotlib"),
    legacy_default="storage/mpl_cache",
)
XTTS_TRUST_LOCAL_CHECKPOINT = os.getenv("XTTS_TRUST_LOCAL_CHECKPOINT", "true").lower() == "true"
TTS_HYBRID_SHORT_TEXT_MAX_WORDS = int(os.getenv("TTS_HYBRID_SHORT_TEXT_MAX_WORDS", "6"))

STORAGE_DB_FILE = _runtime_path(
    "STORAGE_DB_FILE", APP_PATHS.state_file("vasya.db"), legacy_default="storage/vasya.db"
)
CALENDAR_STORAGE_FILE = _runtime_path(
    "CALENDAR_STORAGE_FILE",
    APP_PATHS.state_file("calendar.json"),
    legacy_default="storage/calendar.json",
)
TASK_STORAGE_FILE = _runtime_path(
    "TASK_STORAGE_FILE", APP_PATHS.state_file("tasks.json"), legacy_default="storage/tasks.json"
)
PROJECT_REGISTRY_FILE = _runtime_path(
    "PROJECT_REGISTRY_FILE",
    APP_PATHS.state_file("project_registry.json"),
    legacy_default="storage/project_registry.json",
)

GOOGLE_CALENDAR_ENABLED = os.getenv("GOOGLE_CALENDAR_ENABLED", "false").lower() == "true"
GOOGLE_CALENDAR_CREDENTIALS_FILE = _runtime_path(
    "GOOGLE_CALENDAR_CREDENTIALS_FILE",
    APP_PATHS.config_file("credentials.json"),
    legacy_default="credentials.json",
)
GOOGLE_CALENDAR_TOKEN_FILE = _runtime_path(
    "GOOGLE_CALENDAR_TOKEN_FILE",
    APP_PATHS.state_file("google_token.json"),
    legacy_default="storage/google_token.json",
)
GOOGLE_CALENDAR_ID = os.getenv("GOOGLE_CALENDAR_ID", "primary")
GOOGLE_CALENDAR_TIMEZONE = os.getenv("GOOGLE_CALENDAR_TIMEZONE", "Europe/Moscow")
GOOGLE_CALENDAR_DEFAULT_EVENT_DURATION_MINUTES = int(
    os.getenv("GOOGLE_CALENDAR_DEFAULT_EVENT_DURATION_MINUTES", "60")
)
GOOGLE_CALENDAR_SYNC_ON_READ = os.getenv(
    "GOOGLE_CALENDAR_SYNC_ON_READ",
    "true",
).lower() == "true"
GOOGLE_CALENDAR_READ_MAX_RESULTS = int(
    os.getenv("GOOGLE_CALENDAR_READ_MAX_RESULTS", "20")
)
