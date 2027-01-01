"""One approved desktop setup, resumed from the last completed component."""
from dataclasses import asdict, dataclass, replace
from http.client import IncompleteRead
import json
import os
import platform
import shutil
import subprocess
from tempfile import NamedTemporaryFile
import threading
from urllib.error import HTTPError, URLError

from filelock import FileLock, Timeout
import psutil
import requests

from config.desktop_model import MODELS, choose_model, load_choice
from config.settings import APP_PATHS, OLLAMA_URL, STT_BACKEND
from services import ollama_install as install
from services.desktop_setup import InterruptedPull, has_model, local_api, prepare_model
from voice import tinyasr

LIGHT, STANDARD, LEGACY = MODELS
MODEL_BYTES = {LIGHT: 986061405, STANDARD: 1929911945, LEGACY: 4661224191}
SPEECH_BYTES = {"tinyasr.wasm": 885977, "en-ru-uk.tzf": 33400935, "silero_vad.onnx": 1936861}
SCHEMA = f"1:{install.VERSION}:{tinyasr.REVISION}"


@dataclass(frozen=True)
class Plan:
    system: str
    installer: bool
    primary: str
    models: tuple[str, ...]
    speech: tuple[str, ...]
    schema: str = SCHEMA
    activate: bool = False

    @property
    def size(self):
        package = install.PACKAGES[self.system].size if self.installer else 0
        return package + sum(MODEL_BYTES[m] for m in self.models) + sum(SPEECH_BYTES[s] for s in self.speech)

    def describe(self):
        parts = [f"Ollama {install.VERSION}" if self.installer else "Ollama уже есть"]
        parts += list(self.models)
        if self.speech:
            parts.append("TinyASR")
        parts.append("системный голос")
        size = f"{self.size / 1e9:.2f} ГБ" if self.size >= 100_000_000 else f"{self.size / 1e6:.1f} МБ"
        return " · ".join(parts) + f"\nДля чата — {self.primary}. Загрузка ≈ {size}."


def installed():
    try:
        api = local_api(OLLAMA_URL)
    except ValueError as exc:
        raise install.SetupError("Мастер работает только с локальной Ollama.") from exc
    if api not in {"http://localhost:11434/api", "http://127.0.0.1:11434/api", "http://[::1]:11434/api"}:
        raise install.SetupError("Для нестандартного адреса Ollama используй ручную настройку.")
    with requests.Session() as session:
        session.trust_env = False
        try:
            result = session.get(api + "/tags", timeout=2, allow_redirects=False)
        except requests.ConnectionError:
            return None
        if result.status_code != 200:
            raise install.SetupError("Проверь локальную Ollama на порту 11434.")
        return [item["name"] for item in result.json()["models"]]


def preview(ram_gib=None, *, selected=None):
    names = installed()
    system = platform.system()
    installer = names is None and not install.existing()
    if installer and system not in install.PACKAGES:
        raise install.SetupError("Установи Ollama вручную, затем повтори проверку.")
    names = names or []
    saved = load_choice(APP_PATHS.config_dir)
    configured = saved or os.getenv("OLLAMA_MODEL", LEGACY)
    if ram_gib is None:
        ram_gib = psutil.virtual_memory().total / 1024**3
    if selected in MODELS:
        primary = selected
    elif has_model(configured, names) and configured in MODELS:
        primary = configured
    elif saved or configured in (LIGHT, STANDARD) or (APP_PATHS.source_compat and configured == LEGACY):
        primary = configured
    else:
        primary = LIGHT if ram_gib <= 8 else STANDARD
    wanted = (LIGHT,) if primary == LIGHT else (LIGHT, primary)
    models = tuple(m for m in wanted if not has_model(m, names))
    speech = []
    if STT_BACKEND == "tinyasr":
        for name in SPEECH_BYTES:
            try:
                tinyasr.verified(tinyasr.CACHE / name)
            except (OSError, ValueError):
                speech.append(name)
    activate = (not APP_PATHS.source_compat and not saved and configured == LEGACY
                and selected is None and primary != LEGACY)
    return Plan(system, installer, primary, models, tuple(speech), activate=activate)


def state_path():
    return APP_PATHS.state_file("approved-setup.json")


def save(plan):
    path = state_path()
    with NamedTemporaryFile("w", dir=path.parent, delete=False, encoding="utf-8") as file:
        json.dump(asdict(plan), file)
    os.replace(file.name, path)


def pending():
    try:
        raw = json.loads(state_path().read_text(encoding="utf-8"))
        if raw["schema"] != SCHEMA or raw["system"] != platform.system():
            return None
        if type(raw.get("activate")) is not bool or type(raw["installer"]) is not bool or raw["primary"] not in MODELS:
            return None
        for key, allowed in (("models", MODEL_BYTES), ("speech", SPEECH_BYTES)):
            if (not isinstance(raw[key], list) or len(raw[key]) != len(set(raw[key]))
                    or not set(raw[key]) <= allowed.keys()):
                return None
            raw[key] = tuple(raw[key])
        plan = Plan(**raw)
        if plan.installer and plan.system not in install.PACKAGES:
            return None
        if not set(plan.models) <= {LIGHT, plan.primary}:
            return None
        return plan
    except (OSError, KeyError, ValueError, TypeError):
        return None


def available_space():
    return shutil.disk_usage(APP_PATHS.root).free


class Cancelled(Exception):
    pass


class SetupRunner:
    def __init__(self):
        self.message = ""
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self.wait = self._stop.wait
        self.running = False

    def start(self, plan=None):
        with self._lock:
            if self.running or (plan is None and not pending()):
                return
            self._stop.clear()
            self.running = True
            self.message = "Подготовка… Можно закрыть окно."
            threading.Thread(target=self._worker, args=(plan,), daemon=True, name="desktop-setup").start()

    def _worker(self, plan):
        try:
            with FileLock(str(state_path()) + ".lock", timeout=0):
                if plan is not None:
                    self._checkpoint(plan)
                self.run()
        except Timeout:
            self.message = "Установка уже идёт в другом окне Васи."
        except Cancelled:
            self.message = "Установка отменена."
        except OSError:
            self.message = "Не удалось записать состояние установки."
        finally:
            if os.getenv("VASYA_VERIFY_STT_RUNTIME") == "1":
                try:
                    APP_PATHS.log_file("setup-result.txt").write_text(self.message, encoding="utf-8")
                except OSError:
                    pass
            self.running = False

    def cancel(self):
        with self._lock:
            self._stop.set()
            state_path().unlink(missing_ok=True)
            self.message = "Установка отменена. Готовые файлы сохранены."

    def _checkpoint(self, plan):
        with self._lock:
            if self._stop.is_set():
                raise Cancelled
            save(plan)

    def _progress(self, message):
        if self._stop.is_set():
            raise Cancelled
        self.message = message

    def run(self):
        delay = 5
        while not self._stop.is_set() and (plan := pending()):
            try:
                self._apply(plan)
                return
            except Cancelled:
                return
            except install.SetupError as exc:
                self.message = str(exc)
                return
            except (HTTPError, requests.HTTPError) as exc:
                code = exc.code if isinstance(exc, HTTPError) else getattr(exc.response, "status_code", None)
                if code in {400, 401, 403, 404}:
                    self.message = "Файл недоступен. Проверь версию Васи и настройки Ollama."
                    return
            except (requests.RequestException, URLError, TimeoutError, InterruptedPull,
                    ConnectionError, EOFError, IncompleteRead):
                pass
            except subprocess.SubprocessError:
                self.message = "Ollama не установлена. Проверь разрешения системы и нажми «Продолжить»."
                return
            except PermissionError:
                self.message = "Нет доступа на запись. Проверь права на папку установки и кэш."
                return
            except (ValueError, RuntimeError, OSError, KeyError, TypeError):
                self.message = "Шаг не завершён. Проверь доступ к диску и разрешения установки."
                return
            self.message = f"Загрузка прервалась. Повтор через {delay} с. Готовые функции доступны."
            if self.wait(delay):
                return
            delay = min(delay * 2, 300)

    def _apply(self, plan):
        remaining = plan.size
        if plan.installer:
            pkg = install.PACKAGES[plan.system]
            cache = APP_PATHS.cache_dir / "ollama-setup" / install.VERSION
            saved = max((p.stat().st_size for p in (cache / pkg.name, cache / (pkg.name + ".part"))
                         if p.is_file()), default=0)
            remaining -= min(saved, pkg.size)
        workspace = 250_000_000
        if plan.installer:
            workspace = 3_000_000_000 if plan.system == "Windows" else 1_000_000_000
        if plan.size and available_space() < remaining + workspace:
            raise install.SetupError("Недостаточно места на диске. Освободи место и нажми «Продолжить».")
        for name in plan.speech:
            self._progress(f"Распознавание речи · {name}")
            tinyasr.install_asset(name)
            plan = replace(plan, speech=plan.speech[1:])
            self._checkpoint(plan)

        self._progress("Проверяю Ollama…")
        install.ensure_server(plan.installer, APP_PATHS.cache_dir / "ollama-setup",
                              lambda: installed() is not None, self._progress)
        names = installed() or []
        if plan.activate and has_model(LEGACY, names):
            # A stopped server could not advertise the existing model at preview time.
            plan = replace(plan, primary=LEGACY, activate=False,
                           models=tuple(m for m in plan.models if m == LIGHT))
        plan = replace(plan, installer=False)
        self._checkpoint(plan)
        for model in plan.models:
            self._progress(f"Проверяю {model}…")
            prepare_model(OLLAMA_URL, model, True, lambda n: self._progress(f"{model} · слой {n}%"))
            plan = replace(plan, models=plan.models[1:])
            self._checkpoint(plan)

        with self._lock:
            if self._stop.is_set():
                raise Cancelled
            if (plan.activate and not APP_PATHS.source_compat and not load_choice(APP_PATHS.config_dir)
                    and os.getenv("OLLAMA_MODEL", LEGACY) == LEGACY and plan.primary != LEGACY):
                choose_model(APP_PATHS.config_dir, plan.primary)
                self.message = "Готово. Перезапусти Васю, чтобы применить выбор модели."
            else:
                self.message = "Готово. Модели установлены. Текущие настройки сохранены."
            state_path().unlink(missing_ok=True)


runner = SetupRunner()
