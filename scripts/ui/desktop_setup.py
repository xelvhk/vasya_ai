"""Non-blocking checks for the welcome dialog."""
import os
import platform
import shutil
import threading

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from config.desktop_model import MODELS, choose_model, load_choice
from config.settings import APP_PATHS, APP_VERSION, OLLAMA_URL
from services.desktop_setup import RELEASES, check_update, prepare_model


class DesktopSetup(QWidget):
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
        self.apply_model.clicked.connect(self._choose)
        selection.addWidget(self.apply_model)
        if not APP_PATHS.source_compat:
            layout.addLayout(selection)
        else:
            self.models.hide()
            self.apply_model.hide()
        self.message = QLabel()
        self.message.setWordWrap(True)
        self.message.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.message)
        self.status.connect(self.message.setText)
        self.finished.connect(self._finish)
        row = QHBoxLayout()
        layout.addLayout(row)
        self.actions = []
        for label, action in (("Проверить ИИ", "check"), ("Скачать модель", "pull"),
                              ("Обновления", "update"), ("Послушать", "voice")):
            button = QPushButton(label)
            button.setAutoDefault(False)
            button.clicked.connect(lambda checked=False, task=action: self.start(task))
            self.actions.append(button)
            row.addWidget(button)
        self.link = QPushButton()
        self.link.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(self.url)))
        layout.addWidget(self.link)
        self.start("check")

    def _choose(self):
        try:
            choose_model(APP_PATHS.config_dir, self.models.currentData())
            self.message.setText("Модель выбрана. Перезапусти Васю для применения.")
        except OSError:
            self.message.setText("Не удалось сохранить выбор. Проверь доступ к папке настроек.")

    def start(self, action):
        self.link.hide()
        for button in self.actions:
            button.setEnabled(False)
        self.message.setText({"pull": "Загружаю модель…", "update": "Проверяю GitHub…",
                              "voice": "Проверяю голос…"}.get(action, "Проверяю локальный ИИ…"))
        self.models.setEnabled(False)
        self.apply_model.setEnabled(False)
        model = self.models.currentData() or os.getenv("OLLAMA_MODEL", "llama3")
        threading.Thread(target=self._work, args=(action, model), daemon=True).start()

    def _work(self, action, model):
        url = ""
        try:
            if action == "update":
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
        self.models.setEnabled(True)
        self.apply_model.setEnabled(True)
        self.message.setText(message)
        for button in self.actions:
            button.setEnabled(True)
        if url:
            self.url = url
            self.link.setText("Открыть релиз" if url == RELEASES else "Установить Ollama с официального сайта")
            self.link.show()
