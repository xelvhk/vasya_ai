"""Non-blocking checks for the welcome dialog."""
import os
import platform
import shutil
import threading

from PySide6.QtCore import Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from config.desktop_model import MODELS, choose_model, load_choice
from config.settings import APP_PATHS, APP_VERSION, OLLAMA_URL
from services import smart_setup as setup
from services.desktop_setup import RELEASES, check_update, prepare_model


class DesktopSetup(QWidget):
    planned = Signal(object)
    status = Signal(str)
    finished = Signal(str, str)

    def __init__(self, parent):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        free = shutil.disk_usage(APP_PATHS.root).free // (1024 ** 3)
        system = "macOS" if platform.system() == "Darwin" else platform.system()
        info = QLabel(f"{system} · {platform.machine()} · свободно {free} ГБ · Вася {APP_VERSION}")
        layout.addWidget(info)
        self.models = QComboBox()
        self.models.setAccessibleName("Модель для локального ИИ")
        self.models.addItem("Из настроек · " + os.getenv("OLLAMA_MODEL", "llama3"), None)
        for model in MODELS:
            self.models.addItem(model, model)
        self.models.setCurrentIndex(max(0, self.models.findData(load_choice(APP_PATHS.config_dir))))
        self.models.activated.connect(lambda: self.start("check"))
        selection = QHBoxLayout()
        selection.addWidget(self.models)
        self.apply_model = QPushButton("Использовать после перезапуска")
        self.apply_model.setAutoDefault(False)
        self.apply_model.clicked.connect(self._choose)
        selection.addWidget(self.apply_model)
        if not APP_PATHS.source_compat:
            layout.addLayout(selection)
        else:
            self.models.hide()
            self.apply_model.hide()
        self.plan = None
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        self.summary.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.summary)
        self.planned.connect(self._show_plan)
        self.timer = QTimer(self)
        self.timer.setInterval(300)
        self.timer.timeout.connect(self._refresh)
        self.message = QLabel()
        self.message.setWordWrap(True)
        self.message.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.message)
        self.status.connect(self.message.setText)
        self.finished.connect(self._finish)
        row = QHBoxLayout()
        layout.addLayout(row)
        self.install = QPushButton("Установить")
        self.install.setAutoDefault(False)
        self.install.clicked.connect(self._install)
        row.addWidget(self.install)
        self.cancel = QPushButton("Отменить")
        self.cancel.setAutoDefault(False)
        self.cancel.clicked.connect(self._cancel)
        row.addWidget(self.cancel)
        self.cancel.hide()
        self.actions = []
        for label, action in (("Проверить ИИ", "check"), ("Скачать модель", "pull"),
                              ("Обновления", "update"), ("Послушать", "voice")):
            if action == "pull" and os.getenv("OLLAMA_MODEL", "llama3") in MODELS:
                continue
            button = QPushButton(label)
            button.setAutoDefault(False)
            button.clicked.connect(lambda checked=False, task=action: self.start(task))
            self.actions.append(button)
            row.addWidget(button)
        self.link = QPushButton()
        self.link.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(self.url)))
        layout.addWidget(self.link)
        self.link.hide()
        if setup.runner.running or setup.pending():
            self._refresh()
        else:
            self.start("check")

    def _show_plan(self, plan):
        self.plan = plan
        self.summary.setText(plan.describe() if plan else "")
        self.install.setVisible(plan is not None and (bool(plan.size) or plan.activate))
        self.install.setEnabled(plan is not None)
        self.install.setText("Применить" if plan and not plan.size else "Установить")

    def _busy(self, busy):
        for button in self.actions:
            button.setEnabled(not busy)
        self.models.setEnabled(not busy)
        self.apply_model.setEnabled(not busy)

    def _install(self):
        if self.plan:
            setup.runner.start(self.plan)
            self._refresh()

    def _cancel(self):
        setup.runner.cancel()
        self.cancel.setEnabled(False)
        self._refresh()

    def _refresh(self):
        runner = setup.runner
        active = runner.running
        saved = setup.pending()
        self._busy(active or saved is not None)
        self.message.setText(runner.message + (" Можно закрыть окно." if active else ""))
        self.summary.setText(saved.describe() if saved else "")
        self.plan = saved
        self.install.setVisible(not active and saved is not None)
        self.install.setEnabled(not active)
        self.install.setText("Продолжить")
        self.cancel.setVisible(active or saved is not None)
        if active:
            self.timer.start()
        else:
            self.timer.stop()
            self.cancel.setEnabled(True)
            if not saved and not self.models.currentData():
                self.models.setCurrentIndex(max(0, self.models.findData(load_choice(APP_PATHS.config_dir))))

    def _choose(self):
        try:
            choose_model(APP_PATHS.config_dir, self.models.currentData())
            self.message.setText("Модель выбрана. Перезапусти Васю для применения.")
        except OSError:
            self.message.setText("Не удалось сохранить выбор. Проверь доступ к папке настроек.")

    def start(self, action):
        self.link.hide()
        self._busy(True)
        self.install.setEnabled(False)
        if action == "check":
            self._show_plan(None)
        self.message.setText({"pull": "Загружаю модель…", "update": "Проверяю GitHub…",
                              "voice": "Проверяю голос…"}.get(action, "Проверяю локальный ИИ…"))
        model = self.models.currentData() or os.getenv("OLLAMA_MODEL", "llama3")
        threading.Thread(target=self._work, args=(action, model, self.models.currentData()), daemon=True).start()

    def _work(self, action, model, selected):
        url = ""
        try:
            if action == "check":
                plan = setup.preview(selected=selected)
                self.planned.emit(plan)
                message = ("Нажми «Установить» или продолжай без загрузки." if plan.size
                           else "Все компоненты уже на компьютере.")
                if selected:
                    message += " Для смены модели нажми «Использовать после перезапуска»."
            elif action == "update":
                available = check_update(APP_VERSION)
                url = RELEASES if available else ""
                message = "Есть новая версия." if available else "Новых стабильных версий нет."
            elif action == "voice":
                from voice.backends import get_tts_backend
                backend = get_tts_backend()
                if backend.name == "print":
                    raise RuntimeError("No audio backend")
                backend.speak("Привет! Я Вася. Слышишь меня?")
                message = "Для смены голоса нажми «Голос»."
            else:
                ready = prepare_model(OLLAMA_URL, model, action == "pull",
                                      lambda n: self.status.emit(f"Загружаю слой модели · {n}%"))
                message = (f"Модель {model} установлена." if ready else
                           f"Для чата скачай {model}. Может потребоваться несколько ГБ.")
        except setup.install.SetupError as exc:
            message = str(exc)
            url = "https://ollama.com/download"
        except Exception:
            message = {
                "voice": "Не удалось озвучить пример. Проверь системный голос и настройки.",
                "update": "GitHub недоступен. Проверь подключение и повтори.",
                "check": "Запусти локальную Ollama и нажми «Проверить ИИ». Можно продолжить без неё.",
                "pull": "Проверь Ollama, интернет и место на диске. Повтори загрузку.",
            }[action]
            if action in ("check", "pull"):
                url = "https://ollama.com/download"
        try:
            self.finished.emit(message, url)
        except RuntimeError:
            pass  # The user closed the dialog during a request.

    def _finish(self, message, url):
        self._busy(False)
        self.install.setEnabled(self.plan is not None)
        self.message.setText(message)
        if url:
            self.url = url
            self.link.setText("Открыть релиз" if url == RELEASES else "Установить Ollama с официального сайта")
            self.link.show()
