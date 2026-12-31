from __future__ import annotations

import math
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from assistant.child_mode import child_mode_store
from assistant.control import AssistantControlAction, assistant_control
from assistant.state import AssistantState, AssistantStateName, assistant_state
from services.focus_radio_bridge import take_commands, write_status
from config.settings import (
    AGENT_ROUTING_PROFILE,
    APP_PATHS,
    AUDIO_FILENAME,
    AVATAR_SKIN,
    AVATAR_SIZE,
    AVATAR_STATE_FILE,
    CHAT_PROMPT_PACK_PROFILE,
    HOTKEY_COMBINATION,
    HOTKEY_EXIT_COMBINATION,
    HOTKEY_TEXT_COMBINATION,
    MORNING_SHOW_CITY,
    MORNING_SHOW_ENABLED,
    MORNING_SHOW_HOUR_LIMIT,
    MIN_AUDIO_RMS,
    VOICE_SMART_FOLLOWUP_ENABLED,
    VOICE_SMART_FOLLOWUP_LISTEN_SECONDS,
    VOICE_SMART_FOLLOWUP_RETRIES,
    VOICE_AUTO_INTERRUPT_TTS_ENABLED,
    VOICE_AUTO_INTERRUPT_SAMPLE_SECONDS,
    VOICE_AUTO_INTERRUPT_ADAPTIVE_ENABLED,
    VOICE_AUTO_INTERRUPT_QUIET_RMS_THRESHOLD,
    VOICE_AUTO_INTERRUPT_NOISY_RMS_THRESHOLD,
    VOICE_AUTO_INTERRUPT_HITS_QUIET,
    VOICE_AUTO_INTERRUPT_HITS_NORMAL,
    VOICE_AUTO_INTERRUPT_HITS_NOISY,
    VOICE_RUNTIME_PREWARM_ON_WIDGET_START,
)
from utils.hotkeys import display_hotkey, normalize_hotkey_combination
from utils.logger import log, log_voice_event
from utils.platform_runtime import get_platform_name
from services.user_profile_service import clear_user_profile
from services.integration_settings_service import (
    get_integration_setting,
    save_integration_settings,
)
from services.speed_report_service import (
    build_voice_auto_tune_plan,
    build_voice_health_snapshot,
    build_voice_speed_report,
    build_voice_tuning_hints,
)
from services.github_service import GitHubServiceError, fetch_recent_commits
from services.memory_center_service import (
    build_memory_daily_digest,
    build_memory_center_summary,
    build_memory_digest_history_summary,
    build_memory_recent_summary,
    build_memory_search_summary,
    get_memory_center_status,
    list_memory_daily_digests,
    list_recent_memory_center,
    search_memory_center,
)
from services.memory_scheduler_service import start_memory_background_scheduler
from services.memory_sync_service import sync_memory_source
from services.notion_service import NotionServiceError, read_page_text
from services.morning_show_service import get_morning_show_message, reset_morning_show_today
from services.runtime_prewarm_service import start_runtime_prewarm_async
from voice.profiles import get_active_voice_profile, list_voice_profiles
from voice.pipeline import run_text_pipeline
from voice.recorder import record_audio
from voice.session import run_voice_interaction
from voice.tts import set_voice_profile, speak, stop_speaking


def _run_mic_health_check(duration_seconds: float = 2.0) -> tuple[bool, str]:
    try:
        recording = record_audio(AUDIO_FILENAME, duration_seconds)
        if recording.rms < MIN_AUDIO_RMS:
            return False, "Слышу очень тихо. Попробуй говорить громче или поднести микрофон ближе."
        return True, "Микрофон работает. Слышу тебя."
    except Exception:
        return False, "Не получилось проверить микрофон."


def main() -> None:
    try:
        from PySide6.QtCore import QObject, QPoint, QRectF, Qt, QTimer, Signal, QUrl
        from PySide6.QtGui import (
            QAction,
            QActionGroup,
            QColor,
            QDesktopServices,
            QFont,
            QGuiApplication,
            QImage,
            QIcon,
            QLinearGradient,
            QMouseEvent,
            QPainter,
            QPainterPath,
            QPen,
            QPixmap,
            QRadialGradient,
            QTransform,
        )
        from PySide6.QtWidgets import (
            QApplication,
            QDialog,
            QHBoxLayout,
            QInputDialog,
            QLabel,
            QLineEdit,
            QMenu,
            QMessageBox,
            QPushButton,
            QProgressBar,
            QSystemTrayIcon,
            QVBoxLayout,
            QWidget,
        )
        from PySide6.QtSvg import QSvgRenderer
        try:
            from scripts.ui.avatar_state import (
                load_saved_position as load_avatar_saved_position,
                load_widget_state as load_avatar_widget_state,
                save_widget_state as save_avatar_widget_state,
                widget_visible_on_start as avatar_visible_on_start,
            )
            from scripts.ui.avatar_geometry import (
                clamp_to_visible_area as clamp_avatar_to_visible_area,
                snap_to_nearest_edge as snap_avatar_to_nearest_edge,
            )
            from scripts.ui.avatar_ambient import (
                AmbientWalker,
                bottom_walk_lane,
                prefers_reduced_motion,
                visible_pack_state,
            )
            from scripts.ui.companion_bubble import ResponseBubble
            from scripts.ui.avatar_rendering import (
                animated_glow as _animated_glow,
                animation_speed as _animation_speed,
                avatar_bob_offset as _avatar_bob_offset,
                character_body_rect as _character_body_rect,
                character_eye_layout as _character_eye_layout,
                character_face_rect as _character_face_rect,
                character_mouth_rect as _character_mouth_rect,
                character_shadow_metrics as _character_shadow_metrics,
                glow_color as _glow_color,
                highlight_color as _highlight_color,
                image_avatar_draw_position as _image_avatar_draw_position,
                image_avatar_highlight_rect as _image_avatar_highlight_rect,
                image_avatar_shadow_metrics as _image_avatar_shadow_metrics,
                listening_face_lift as _listening_face_lift,
                mouth_expression as _mouth_expression,
            )
            from scripts.ui.avatar_assets import (
                avatar_pack_cache_payload as _avatar_pack_cache_payload,
                avatar_state_key as _avatar_state_key,
                cached_avatar_pack_result as _cached_avatar_pack_result,
                load_avatar_pack_manifest as _load_avatar_pack_manifest,
                pack_frames_for_state as _pack_frames_for_state,
                prepare_avatar_pixmap as _prepare_avatar_pixmap,
                render_lottie_avatar as _render_lottie_avatar,
                render_pack_avatar as _render_pack_avatar,
                render_svg_avatar as _render_svg_avatar,
            )
            from scripts.ui.avatar_skins import (
                available_pack_skin_ids as _available_pack_skin_ids,
                avatar_skin_ids as _avatar_skin_ids,
                avatar_skin_spec as _avatar_skin_spec,
                delete_custom_skin_spec as _delete_custom_skin_spec,
                exportable_skin_spec as _exportable_skin_spec,
                pack_manifest_path as _pack_manifest_path,
                pack_skin_combo_value as _pack_skin_combo_value,
                active_avatar_path as _active_avatar_path,
                pack_skin_from_combo_value as _pack_skin_from_combo_value,
                save_custom_skin_spec as _save_custom_skin_spec,
            )
            from scripts.ui.avatar_text import (
                bubble_text as _bubble_text,
                hover_hint_text as _hover_hint_text,
                tray_tooltip_text as _tray_tooltip_text,
            )
            from scripts.ui.avatar_memory_actions import (
                memory_search_actions as _memory_search_actions,
                selected_memory_search_action as _selected_memory_search_action,
            )
            from scripts.ui.avatar_actions import (
                text_command_decision as _text_command_decision,
                tray_icon_command as _tray_icon_command,
                voice_activation_decision as _voice_activation_decision,
            )
            from scripts.ui.settings_dialog import SettingsDialog
            from scripts.ui.tray_menu import build_tray_menu
            from scripts.ui.focus_radio import FocusRadio
        except ImportError:
            from ui.avatar_state import (
                load_saved_position as load_avatar_saved_position,
                load_widget_state as load_avatar_widget_state,
                save_widget_state as save_avatar_widget_state,
                widget_visible_on_start as avatar_visible_on_start,
            )
            from ui.avatar_geometry import (
                clamp_to_visible_area as clamp_avatar_to_visible_area,
                snap_to_nearest_edge as snap_avatar_to_nearest_edge,
            )
            from ui.avatar_ambient import (
                AmbientWalker, bottom_walk_lane, prefers_reduced_motion,
                visible_pack_state,
            )
            from ui.companion_bubble import ResponseBubble
            from ui.avatar_rendering import (
                animated_glow as _animated_glow,
                animation_speed as _animation_speed,
                avatar_bob_offset as _avatar_bob_offset,
                character_body_rect as _character_body_rect,
                character_eye_layout as _character_eye_layout,
                character_face_rect as _character_face_rect,
                character_mouth_rect as _character_mouth_rect,
                character_shadow_metrics as _character_shadow_metrics,
                glow_color as _glow_color,
                highlight_color as _highlight_color,
                image_avatar_draw_position as _image_avatar_draw_position,
                image_avatar_highlight_rect as _image_avatar_highlight_rect,
                image_avatar_shadow_metrics as _image_avatar_shadow_metrics,
                listening_face_lift as _listening_face_lift,
                mouth_expression as _mouth_expression,
            )
            from ui.avatar_assets import (
                avatar_pack_cache_payload as _avatar_pack_cache_payload,
                avatar_state_key as _avatar_state_key,
                cached_avatar_pack_result as _cached_avatar_pack_result,
                load_avatar_pack_manifest as _load_avatar_pack_manifest,
                pack_frames_for_state as _pack_frames_for_state,
                prepare_avatar_pixmap as _prepare_avatar_pixmap,
                render_lottie_avatar as _render_lottie_avatar,
                render_pack_avatar as _render_pack_avatar,
                render_svg_avatar as _render_svg_avatar,
            )
            from ui.avatar_skins import (
                available_pack_skin_ids as _available_pack_skin_ids,
                avatar_skin_ids as _avatar_skin_ids,
                avatar_skin_spec as _avatar_skin_spec,
                delete_custom_skin_spec as _delete_custom_skin_spec,
                exportable_skin_spec as _exportable_skin_spec,
                pack_manifest_path as _pack_manifest_path,
                pack_skin_combo_value as _pack_skin_combo_value,
                active_avatar_path as _active_avatar_path,
                pack_skin_from_combo_value as _pack_skin_from_combo_value,
                save_custom_skin_spec as _save_custom_skin_spec,
            )
            from ui.avatar_text import (
                bubble_text as _bubble_text,
                hover_hint_text as _hover_hint_text,
                tray_tooltip_text as _tray_tooltip_text,
            )
            from ui.avatar_memory_actions import (
                memory_search_actions as _memory_search_actions,
                selected_memory_search_action as _selected_memory_search_action,
            )
            from ui.avatar_actions import (
                text_command_decision as _text_command_decision,
                tray_icon_command as _tray_icon_command,
                voice_activation_decision as _voice_activation_decision,
            )
            from ui.settings_dialog import SettingsDialog
            from ui.tray_menu import build_tray_menu
            from ui.focus_radio import FocusRadio
    except ImportError:
        print("PySide6 is not installed. Run: pip install -r requirements.txt")
        raise SystemExit(1)

    try:
        from rlottie_python import LottieAnimation
    except ImportError:
        LottieAnimation = None

    BRAND_BG = "#070b1f"
    BRAND_PANEL = "#0c1333"
    BRAND_PANEL_ALT = "#121c47"
    BRAND_BORDER = "#2b4699"
    BRAND_TEXT = "#e9f2ff"
    BRAND_MUTED = "#9fb8ec"
    BRAND_ACCENT = "#22b8ff"
    BRAND_ACCENT_ALT = "#7b3dff"

    def _dialog_brand_stylesheet(extra: str = "") -> str:
        return f"""
            QDialog {{
                background-color: {BRAND_BG};
                border: 1px solid {BRAND_BORDER};
                border-radius: 18px;
            }}
            QLabel {{
                color: {BRAND_TEXT};
                font-size: 13px;
            }}
            QPushButton {{
                background: {BRAND_PANEL_ALT};
                color: #f7faff;
                border: 1px solid #3f5fc7;
                border-radius: 10px;
                padding: 8px 14px;
                min-width: 120px;
            }}
            QPushButton:hover {{
                background: #1a2a66;
                border: 1px solid {BRAND_ACCENT};
            }}
            {extra}
        """

    if get_platform_name() == "macos":
        from scripts.autostart_macos import install_autostart, is_autostart_enabled, uninstall_autostart
    elif get_platform_name() == "windows":
        from scripts.autostart_windows import install_autostart, is_autostart_enabled, uninstall_autostart
    else:
        def is_autostart_enabled() -> bool:
            return False

        def install_autostart() -> None:
            raise RuntimeError("Autostart is currently available only on macOS.")

        def uninstall_autostart() -> None:
            return None

    class StateBridge(QObject):
        state_changed = Signal(object)
        exit_requested = Signal()
        text_command_requested = Signal()

    class HoverBubble(QWidget):
        def __init__(self) -> None:
            super().__init__()
            self.setWindowFlags(
                Qt.WindowType.FramelessWindowHint
                | Qt.WindowType.WindowStaysOnTopHint
                | Qt.WindowType.Tool
            )
            self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
            self._text = ""
            self.resize(220, 50)

        def set_text(self, text: str) -> None:
            self._text = text
            self.update()

        def paintEvent(self, event) -> None:
            _ = event
            painter = QPainter(self)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            bubble_rect = self.rect().adjusted(2, 2, -2, -2)
            gradient = QLinearGradient(bubble_rect.topLeft(), bubble_rect.bottomRight())
            gradient.setColorAt(0.0, QColor("#10122f"))
            gradient.setColorAt(1.0, QColor("#2a1c4c"))
            painter.setBrush(gradient)
            painter.setPen(QPen(QColor("#ab7ddb"), 1))
            painter.drawRoundedRect(self.rect().adjusted(2, 2, -2, -2), 14, 14)

            painter.setPen(QColor("#ffffff"))
            painter.setFont(QFont("Helvetica", 9))
            painter.drawText(
                self.rect().adjusted(12, 8, -12, -8),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextWordWrap,
                self._text,
            )

    class QuickCommandsDialog(QDialog):
        def __init__(self, widget: "AvatarWidget") -> None:
            super().__init__(widget)
            self._widget = widget
            self.setWindowTitle("Быстрые команды")
            self.setModal(True)
            self.setMinimumWidth(420)
            self.setStyleSheet(_dialog_brand_stylesheet())

            layout = QVBoxLayout(self)
            layout.setContentsMargins(20, 20, 20, 18)
            layout.setSpacing(12)

            title = QLabel("Быстрые команды", self)
            title.setStyleSheet(f"font-size: 18px; font-weight: 700; color: {BRAND_ACCENT_ALT};")
            layout.addWidget(title)

            subtitle = QLabel("Примеры фраз, которые Вася понимает сразу.", self)
            subtitle.setStyleSheet(f"color: {BRAND_MUTED}; font-size: 12px;")
            subtitle.setWordWrap(True)
            layout.addWidget(subtitle)

            hotkey_hint = widget._activation_hotkey or HOTKEY_COMBINATION
            text_hotkey_hint = widget._text_hotkey or HOTKEY_TEXT_COMBINATION
            click_hint = (
                "Клик — открыть вопрос (текст или голос)\n"
                if widget._avatar_pack_pixel_art else "Клик — начать говорить\n"
            )
            commands = (
                f"Горячая клавиша: {hotkey_hint}\n"
                f"Текстовая клавиша: {text_hotkey_hint}\n"
                f"{click_hint}"
                "«пока» — закрыть помощника\n"
                "«замолчи» — остановить речь\n"
                "«какие у меня задачи» — список задач\n"
                "«какие у меня дела» — события\n"
                "«запомни …» — сохранить заметку\n"
                "«запомни, что мне нравится …» — личная память\n"
                "«что ты обо мне помнишь» — показать личную память\n"
                "«очисти личную память» — сбросить личную память (с подтверждением)\n"
                "«синхронизируй github в notion» — обновить страницу проекта\n"
                "«отчет скорости» — показать задержки голосового контура\n"
                "«диагностика скорости» — дать быстрые рекомендации по ускорению\n"
                "«проверь микрофон» — быстрый тест микрофона\n"
                "«подбери настройки голоса» — авто-тюнинг по последним метрикам\n"
                "«выгрузи заметки в обсидиан»\n"
                "«давай играть в слова» — детские игры"
            )
            body = QLabel(commands, self)
            body.setStyleSheet(f"color: {BRAND_TEXT}; font-size: 12px;")
            body.setWordWrap(True)
            layout.addWidget(body)

            buttons_row = QHBoxLayout()
            diagnose_button = QPushButton("Диагностика скорости", self)
            diagnose_button.clicked.connect(self._open_speed_diagnostics)
            buttons_row.addWidget(diagnose_button)
            buttons_row.addStretch(1)
            close_button = QPushButton("Понятно", self)
            close_button.clicked.connect(self.accept)
            buttons_row.addWidget(close_button)
            layout.addLayout(buttons_row)

        def _open_speed_diagnostics(self) -> None:
            self._widget._show_speed_diagnostics()

    class TextCommandDialog(QDialog):
        def __init__(self, widget: "AvatarWidget") -> None:
            super().__init__(widget)
            self.setWindowTitle("Текстовая команда")
            self.setModal(True)
            self.setMinimumWidth(460)
            self._text = ""
            self.setStyleSheet(
                _dialog_brand_stylesheet(
                    f"""
                    QLineEdit {{
                        background: {BRAND_PANEL};
                        color: {BRAND_TEXT};
                        border: 1px solid #3e63c9;
                        border-radius: 10px;
                        padding: 8px 10px;
                        min-height: 20px;
                    }}
                    """
                )
            )

            layout = QVBoxLayout(self)
            layout.setContentsMargins(20, 20, 20, 18)
            layout.setSpacing(12)

            title = QLabel("Текстовая команда", self)
            title.setStyleSheet(f"font-size: 18px; font-weight: 700; color: {BRAND_ACCENT};")
            layout.addWidget(title)

            subtitle = QLabel(
                "Удобно для точных команд в Notion/GitHub и длинного текста.",
                self,
            )
            subtitle.setStyleSheet(f"color: {BRAND_MUTED}; font-size: 12px;")
            subtitle.setWordWrap(True)
            layout.addWidget(subtitle)

            self._input = QLineEdit(self)
            self._input.setPlaceholderText("Например: синхронизируй github xelvhk/vasya_ai в notion")
            self._input.returnPressed.connect(self._submit)
            layout.addWidget(self._input)

            buttons_row = QHBoxLayout()
            buttons_row.setSpacing(10)
            submit_button = QPushButton("Отправить", self)
            submit_button.clicked.connect(self._submit)
            cancel_button = QPushButton("Отмена", self)
            cancel_button.clicked.connect(self.reject)
            buttons_row.addStretch(1)
            buttons_row.addWidget(cancel_button)
            buttons_row.addWidget(submit_button)
            layout.addLayout(buttons_row)

            self._input.setFocus()

        @property
        def command_text(self) -> str:
            return self._text

        def _submit(self) -> None:
            text = " ".join(self._input.text().strip().split())
            if not text:
                self._input.setFocus()
                return
            self._text = text
            self.accept()

    class OnboardingDialog(QDialog):
        mic_finished = Signal(bool, str)

        def __init__(self, widget: "AvatarWidget") -> None:
            super().__init__(widget)
            self.setWindowTitle("Приветствие")
            self.setModal(True)
            self.setMinimumWidth(570)
            self._widget = widget
            self._mic_testing = False
            self._check_state = {
                "settings": False,
                "voice": False,
                "mic": False,
            }
            self.setStyleSheet(_dialog_brand_stylesheet("""
                QPushButton { min-width: 0; padding: 6px 9px; font-size: 12px; }
                QPushButton:disabled { color: #97a6c9; }
                QPushButton:focus, QLineEdit:focus, QComboBox:focus { border: 1px solid #22b8ff; }
                QLineEdit, QComboBox {
                    color: #e9f2ff; background: #10193a; padding: 6px;
                    border: 1px solid #38559e; border-radius: 6px;
                }
                QComboBox QAbstractItemView { background: #10193a; color: #e9f2ff; }
            """))

            layout = QVBoxLayout(self)
            layout.setContentsMargins(20, 20, 20, 18)
            layout.setSpacing(8)

            title = QLabel("Добро пожаловать, я Вася", self)
            title.setStyleSheet(f"font-size: 18px; font-weight: 800; color: {BRAND_ACCENT};")
            layout.addWidget(title)

            hotkey_hint = widget._activation_hotkey or HOTKEY_COMBINATION
            text_hotkey_hint = widget._text_hotkey or HOTKEY_TEXT_COMBINATION
            click_hint = (
                "Клик по мне — задать вопрос текстом или голосом, правый клик — меню."
                if widget._avatar_pack_pixel_art else
                "Клик по мне — начать говорить, правый клик — меню."
            )
            body = QLabel(
                "Я рядом и готов помочь.\n"
                f"Голос: {display_hotkey(hotkey_hint)}\n"
                f"Текст: {display_hotkey(text_hotkey_hint)}\n"
                f"{click_hint}",
                self,
            )
            body.setWordWrap(True)
            body.setStyleSheet(f"color: {BRAND_MUTED};")
            layout.addWidget(body)
            from scripts.ui.desktop_setup import DesktopSetup
            self._name = QLineEdit(self)
            self._name.setPlaceholderText("Как тебя называть? Имя можно пропустить")
            self._name.setMaxLength(24)
            layout.addWidget(self._name)
            layout.addWidget(DesktopSetup(self))
            self.mic_finished.connect(self._finish_mic)

            self._mic_status = QLabel(
                "Разреши доступ к микрофону в настройках конфиденциальности. "
                + ("Для горячих клавиш включи «Универсальный доступ»." if sys.platform == "darwin" else ""),
                self,
            )
            self._mic_status.setWordWrap(True)
            self._mic_status.setStyleSheet(f"color: {BRAND_MUTED}; font-size: 12px;")
            layout.addWidget(self._mic_status)

            checklist_title = QLabel("Проверь звук и настройки", self)
            checklist_title.setStyleSheet(f"font-size: 12px; color: {BRAND_MUTED}; font-weight: 600;")
            layout.addWidget(checklist_title)

            self._check_settings = QLabel(self._format_check_text("pending", "Открыть настройки"), self)
            self._check_voice = QLabel(self._format_check_text("pending", "Выбрать голос"), self)
            self._check_mic = QLabel(self._format_check_text("pending", "Проверить микрофон"), self)
            for item in (self._check_settings, self._check_voice, self._check_mic):
                item.setStyleSheet(f"color: {BRAND_TEXT}; font-size: 12px;")
                layout.addWidget(item)

            self._progress_label = QLabel("Готовность: 0/3", self)
            self._progress_label.setStyleSheet(f"color: {BRAND_MUTED}; font-size: 12px;")
            layout.addWidget(self._progress_label)
            self._progress_bar = QProgressBar(self)
            self._progress_bar.setRange(0, 3)
            self._progress_bar.setValue(0)
            self._progress_bar.setTextVisible(False)
            self._progress_bar.setFixedHeight(6)
            self._progress_bar.setStyleSheet(
                """
                QProgressBar {
                    background: #121c47;
                    border: 1px solid #3d61c9;
                    border-radius: 4px;
                }
                QProgressBar::chunk {
                    background: #22b8ff;
                    border-radius: 4px;
                }
                """
            )
            layout.addWidget(self._progress_bar)

            button_row = QHBoxLayout()
            button_row.setSpacing(10)
            settings_button = QPushButton("Настройки", self)
            settings_button.clicked.connect(self._open_settings)
            voice_button = QPushButton("Голос", self)
            voice_button.clicked.connect(self._open_voice_settings)
            mic_button = QPushButton("Тест микрофона", self)
            mic_button.clicked.connect(self._run_mic_test)
            close_button = QPushButton("Готово", self)
            close_button.setDefault(True)
            close_button.clicked.connect(self.accept)

            button_row.addWidget(settings_button)
            button_row.addWidget(voice_button)
            button_row.addWidget(mic_button)
            button_row.addStretch(1)
            button_row.addWidget(close_button)
            layout.addLayout(button_row)

        def _open_settings(self) -> None:
            self._widget._open_settings_dialog()
            self._mark_check("settings", True)

        def _open_voice_settings(self) -> None:
            self._widget._open_settings_dialog(focus="voice")
            self._mark_check("voice", True)

        def _run_mic_test(self) -> None:
            if self._mic_testing:
                return
            self._mic_testing = True
            self._mic_status.setText("Слушаю 2 секунды…")

            def worker():
                ok, message = _run_mic_health_check(2.0)

                try:
                    self.mic_finished.emit(ok, message)
                except RuntimeError:
                    pass  # Dialog already closed.

            threading.Thread(target=worker, daemon=True).start()

        def _finish_mic(self, ok, message):
            self._mic_status.setText(message)
            self._mic_testing = False
            self._mark_check("mic", ok)

        def accept(self):
            import re
            from assistant.user_profile import user_profile_memory
            name = self._name.text().strip()
            if name:
                if not re.fullmatch(r"[а-яёa-z-]{2,24}", name, re.I):
                    self._mic_status.setText("Введи имя буквами, от 2 до 24 символов.")
                    return
                user_profile_memory.observe_user_text(f"Меня зовут {name}")
            super().accept()

        def _mark_check(self, key: str, ok: bool) -> None:
            self._check_state[key] = ok
            state = "done" if ok else "warn"
            if key == "settings":
                self._check_settings.setText(self._format_check_text(state, "Открыть настройки"))
            elif key == "voice":
                self._check_voice.setText(self._format_check_text(state, "Выбрать голос"))
            elif key == "mic":
                self._check_mic.setText(self._format_check_text(state, "Проверить микрофон"))
            self._update_progress()

        def _update_progress(self) -> None:
            done = sum(1 for value in self._check_state.values() if value)
            self._progress_label.setText(f"Готовность: {done}/3")
            self._progress_bar.setValue(done)

        @staticmethod
        def _format_check_text(state: str, label: str) -> str:
            colors = {
                "done": "#6ee7a8",
                "warn": "#ffb347",
                "pending": "#7a8bb8",
            }
            color = colors.get(state, "#7a8bb8")
            dot = f"<span style='color:{color}'>●</span>"
            return f"{dot} {label}"

    class AvatarWidget(QWidget):
        def __init__(self) -> None:
            super().__init__()
            self.setWindowFlags(
                Qt.WindowType.FramelessWindowHint
                | Qt.WindowType.WindowStaysOnTopHint
                | Qt.WindowType.Tool
            )
            self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
            self._widget_state = _load_widget_state()
            self._radio_bridge_started_at = time.time()
            self._radio = FocusRadio(
                self,
                mode=str(self._widget_state.get("focus_radio_mode", "warm")),
                volume=self._widget_state.get("focus_radio_volume", 0.32),
                on_change=self._on_radio_change,
            )
            self._last_radio_prefs = (self._radio.mode, self._radio.volume)
            self._avatar_size = int(self._widget_state.get("size", AVATAR_SIZE))
            self._avatar_skin = str(self._widget_state.get("avatar_skin", AVATAR_SKIN))
            if self._avatar_skin not in _avatar_skin_ids():
                self._avatar_skin = AVATAR_SKIN if AVATAR_SKIN in _avatar_skin_ids() else "classic"
            self._auto_child_skin = bool(self._widget_state.get("auto_child_skin", True))
            self._tray_click_action = _tray_icon_command(
                str(self._widget_state.get("tray_click_action", "show"))
            )
            self._show_response_bubble = bool(
                self._widget_state.get("show_response_bubble", True)
            )
            self._idle_motion_enabled = bool(
                self._widget_state.get("idle_motion_enabled", True)
            )
            self._ambient_roam_enabled = bool(
                self._widget_state.get("ambient_roam_enabled", True)
            )
            self._ambient_reduced_motion = prefers_reduced_motion()
            self._ambient_walker = AmbientWalker()
            self._ambient_walk_state: str | None = None
            self._ambient_menu_open = False
            self._snap_to_edge_enabled = bool(
                self._widget_state.get("snap_to_edge_enabled", True)
            )
            self._avatar_opacity = float(self._widget_state.get("avatar_opacity", 1.0))
            self._start_hidden = bool(self._widget_state.get("start_hidden", False))
            self._first_run_done = bool(self._widget_state.get("first_run_done", False))
            self._first_run_pending = bool(self._widget_state.get("first_run_pending", False))
            self._morning_show_enabled = bool(
                self._widget_state.get("morning_show_enabled", MORNING_SHOW_ENABLED)
            )
            self._morning_show_city = str(
                self._widget_state.get("morning_show_city", MORNING_SHOW_CITY)
            ).strip() or MORNING_SHOW_CITY
            raw_hour_limit = self._widget_state.get(
                "morning_show_hour_limit",
                MORNING_SHOW_HOUR_LIMIT,
            )
            try:
                self._morning_show_hour_limit = int(raw_hour_limit)
            except (TypeError, ValueError):
                self._morning_show_hour_limit = int(MORNING_SHOW_HOUR_LIMIT)
            self._morning_show_hour_limit = min(23, max(0, self._morning_show_hour_limit))
            self._smart_followup_enabled = bool(
                self._widget_state.get(
                    "smart_followup_enabled",
                    VOICE_SMART_FOLLOWUP_ENABLED,
                )
            )
            raw_followup_seconds = self._widget_state.get(
                "smart_followup_listen_seconds",
                VOICE_SMART_FOLLOWUP_LISTEN_SECONDS,
            )
            try:
                self._smart_followup_listen_seconds = float(raw_followup_seconds)
            except (TypeError, ValueError):
                self._smart_followup_listen_seconds = float(VOICE_SMART_FOLLOWUP_LISTEN_SECONDS)
            self._smart_followup_listen_seconds = min(8.0, max(1.0, self._smart_followup_listen_seconds))
            raw_followup_retries = self._widget_state.get(
                "smart_followup_retries",
                VOICE_SMART_FOLLOWUP_RETRIES,
            )
            try:
                self._smart_followup_retries = int(raw_followup_retries)
            except (TypeError, ValueError):
                self._smart_followup_retries = int(VOICE_SMART_FOLLOWUP_RETRIES)
            self._smart_followup_retries = min(3, max(1, self._smart_followup_retries))
            self._auto_interrupt_tts_enabled = bool(
                self._widget_state.get(
                    "auto_interrupt_tts_enabled",
                    VOICE_AUTO_INTERRUPT_TTS_ENABLED,
                )
            )
            raw_auto_interrupt_sample = self._widget_state.get(
                "auto_interrupt_sample_seconds",
                VOICE_AUTO_INTERRUPT_SAMPLE_SECONDS,
            )
            try:
                self._auto_interrupt_sample_seconds = float(raw_auto_interrupt_sample)
            except (TypeError, ValueError):
                self._auto_interrupt_sample_seconds = float(VOICE_AUTO_INTERRUPT_SAMPLE_SECONDS)
            self._auto_interrupt_sample_seconds = min(3.0, max(0.5, self._auto_interrupt_sample_seconds))
            self._auto_interrupt_adaptive_enabled = bool(
                self._widget_state.get(
                    "auto_interrupt_adaptive_enabled",
                    VOICE_AUTO_INTERRUPT_ADAPTIVE_ENABLED,
                )
            )
            raw_auto_interrupt_quiet_rms = self._widget_state.get(
                "auto_interrupt_quiet_rms_threshold",
                VOICE_AUTO_INTERRUPT_QUIET_RMS_THRESHOLD,
            )
            raw_auto_interrupt_noisy_rms = self._widget_state.get(
                "auto_interrupt_noisy_rms_threshold",
                VOICE_AUTO_INTERRUPT_NOISY_RMS_THRESHOLD,
            )
            try:
                self._auto_interrupt_quiet_rms_threshold = float(raw_auto_interrupt_quiet_rms)
            except (TypeError, ValueError):
                self._auto_interrupt_quiet_rms_threshold = float(VOICE_AUTO_INTERRUPT_QUIET_RMS_THRESHOLD)
            try:
                self._auto_interrupt_noisy_rms_threshold = float(raw_auto_interrupt_noisy_rms)
            except (TypeError, ValueError):
                self._auto_interrupt_noisy_rms_threshold = float(VOICE_AUTO_INTERRUPT_NOISY_RMS_THRESHOLD)
            self._auto_interrupt_quiet_rms_threshold = max(50.0, self._auto_interrupt_quiet_rms_threshold)
            self._auto_interrupt_noisy_rms_threshold = max(
                self._auto_interrupt_quiet_rms_threshold + 20.0,
                self._auto_interrupt_noisy_rms_threshold,
            )
            raw_auto_interrupt_hits_quiet = self._widget_state.get(
                "auto_interrupt_hits_quiet",
                VOICE_AUTO_INTERRUPT_HITS_QUIET,
            )
            raw_auto_interrupt_hits_normal = self._widget_state.get(
                "auto_interrupt_hits_normal",
                VOICE_AUTO_INTERRUPT_HITS_NORMAL,
            )
            raw_auto_interrupt_hits_noisy = self._widget_state.get(
                "auto_interrupt_hits_noisy",
                VOICE_AUTO_INTERRUPT_HITS_NOISY,
            )
            try:
                self._auto_interrupt_hits_quiet = int(raw_auto_interrupt_hits_quiet)
            except (TypeError, ValueError):
                self._auto_interrupt_hits_quiet = int(VOICE_AUTO_INTERRUPT_HITS_QUIET)
            try:
                self._auto_interrupt_hits_normal = int(raw_auto_interrupt_hits_normal)
            except (TypeError, ValueError):
                self._auto_interrupt_hits_normal = int(VOICE_AUTO_INTERRUPT_HITS_NORMAL)
            try:
                self._auto_interrupt_hits_noisy = int(raw_auto_interrupt_hits_noisy)
            except (TypeError, ValueError):
                self._auto_interrupt_hits_noisy = int(VOICE_AUTO_INTERRUPT_HITS_NOISY)
            self._auto_interrupt_hits_quiet = min(6, max(1, self._auto_interrupt_hits_quiet))
            self._auto_interrupt_hits_normal = min(6, max(1, self._auto_interrupt_hits_normal))
            self._auto_interrupt_hits_noisy = min(6, max(1, self._auto_interrupt_hits_noisy))
            self._agent_routing_profile = str(
                self._widget_state.get("agent_routing_profile", AGENT_ROUTING_PROFILE)
            ).strip() or AGENT_ROUTING_PROFILE
            self._chat_prompt_pack_profile = str(
                self._widget_state.get("chat_prompt_pack_profile", CHAT_PROMPT_PACK_PROFILE)
            ).strip() or CHAT_PROMPT_PACK_PROFILE
            self._dictation_target = str(
                self._widget_state.get("dictation_target", "active_field")
            ).strip() or "active_field"
            if self._dictation_target not in {"active_field", "api"}:
                self._dictation_target = "active_field"
            self._launch_at_login_enabled = is_autostart_enabled()
            self._activation_hotkey = str(
                self._widget_state.get("hotkey_combination", HOTKEY_COMBINATION)
            )
            self._text_hotkey = str(
                self._widget_state.get("text_hotkey_combination", HOTKEY_TEXT_COMBINATION)
            )
            self.setFixedSize(self._avatar_size, self._avatar_size)

            self._drag_pos: QPoint | None = None
            self._press_pos: QPoint | None = None
            self._interaction_lock = threading.Lock()
            self._interaction_control_lock = threading.Lock()
            self._queued_voice_activation = False
            self._text_command_control_lock = threading.Lock()
            self._text_command_cancel_event: threading.Event | None = None
            self._queued_text_command: str | None = None
            self._state = assistant_state.get()
            self._pending_speaking_state: AssistantState | None = None
            self._pulse = 0.0
            self._bob = 0.0
            self._smile_bounce = 0.0
            self._avatar_path = self._resolve_avatar_path()
            self._avatar_is_pack = False
            self._avatar_pack_pixel_art = False
            self._avatar_pack_frames: dict[str, list[QPixmap]] = {}
            self._avatar_pack_timing_ms: dict[str, int] = {}
            self._avatar_pack_frame_index: dict[str, int] = {}
            self._avatar_pack_elapsed_ms = 0.0
            self._avatar_pack_preloaded_cache: dict[str, dict[str, object]] = {}
            self._avatar_lottie = None
            self._avatar_lottie_total_frames = 0
            self._avatar_lottie_frame = 0.0
            self._avatar_lottie_fps = 30.0
            self._avatar = self._load_avatar()
            self._avatar_is_svg = (
                self._avatar_path is not None and self._avatar_path.suffix.lower() == ".svg"
            )
            self._avatar_is_lottie = (
                self._avatar_path is not None
                and self._avatar_path.suffix.lower() in {".json", ".lottie"}
                and not self._avatar_is_pack
            )
            self._tray_icon_pixmap = self._build_tray_pixmap()
            self._bridge = StateBridge()
            self._bubble = ResponseBubble()
            self._bubble_manual_open = False
            self._bubble.question_submitted.connect(self._start_text_command_thread)
            self._bubble.voice_requested.connect(self._activate_interaction)
            self._bubble.dismissed.connect(self._on_bubble_dismissed)
            self._hover_bubble = HoverBubble()
            self._hotkey_listener = None
            self._tray = None
            self._allow_close = False
            self._last_effective_skin = self._effective_avatar_skin()
            self._settings_focus: str | None = None
            self._hover_hint_active = False
            self._state_since = time.monotonic()
            self._voice_health_cached_text = "Скорость: пока нет данных"
            self._voice_health_cached_at = 0.0

            self._bridge.state_changed.connect(self._apply_state)
            self._bridge.exit_requested.connect(self.quit_application)
            self._bridge.text_command_requested.connect(self._open_text_command_dialog)
            assistant_state.subscribe(self._on_state_changed)

            self._timer = QTimer(self)
            self._timer.timeout.connect(self._tick)
            self._timer.start(60)

            self._radio_commands_timer = QTimer(self)
            self._radio_commands_timer.timeout.connect(self._poll_radio_commands)
            self._radio_commands_timer.start(300)
            self._radio_status_timer = QTimer(self)
            self._radio_status_timer.timeout.connect(self._publish_radio_status)
            self._radio_status_timer.start(2000)
            self._publish_radio_status()

            self._restore_position()
            self._update_bubble()
            self._start_hotkey_listener()
            self._setup_tray()
            from services.smart_setup import runner as setup_runner
            setup_runner.start()  # No-op without an approved, unfinished plan.
            returning_user = self._first_run_done
            self._maybe_run_onboarding()
            self._preload_avatar_packs()
            if returning_user and VOICE_RUNTIME_PREWARM_ON_WIDGET_START and not setup_runner.running:
                start_runtime_prewarm_async()
            start_memory_background_scheduler()

        def _resolve_avatar_path(self) -> Path | None:
            return _active_avatar_path(self._widget_state)

        def _load_avatar(self):
            path = self._avatar_path
            if path is None:
                return None
            suffix = path.suffix.lower()
            if suffix == ".svg":
                return self._render_svg_avatar(512)
            if suffix in {".json", ".lottie"}:
                if suffix == ".json" and self._load_avatar_pack(path):
                    return self._render_pack_avatar(512, state_key="idle")
                return self._load_lottie_avatar(path)
            pixmap = QPixmap(str(path))
            return pixmap if not pixmap.isNull() else None

        def _load_avatar_pack(self, manifest_path: Path) -> bool:
            self._avatar_is_pack = False
            self._avatar_pack_pixel_art = False
            self._avatar_pack_frames = {}
            self._avatar_pack_timing_ms = {}
            self._avatar_pack_frame_index = {}
            self._avatar_pack_elapsed_ms = 0.0
            manifest_key = str(manifest_path.resolve())
            result = _cached_avatar_pack_result(
                self._avatar_pack_preloaded_cache.get(manifest_key)
            )
            if result is None:
                result = _load_avatar_pack_manifest(manifest_path, QPixmap)
            if not result.loaded:
                return False

            self._avatar_pack_frames = result.frames
            self._avatar_pack_pixel_art = result.pixel_art
            self._avatar_pack_timing_ms = result.timing_ms
            self._avatar_pack_frame_index = result.frame_index
            self._avatar_pack_preloaded_cache[manifest_key] = _avatar_pack_cache_payload(result)
            self._avatar_is_pack = True
            return True

        def _preload_avatar_packs(self) -> None:
            for pack_id in _available_pack_skin_ids():
                manifest_path = _pack_manifest_path(pack_id)
                if not manifest_path.exists():
                    continue
                manifest_key = str(manifest_path.resolve())
                if manifest_key in self._avatar_pack_preloaded_cache:
                    continue
                snapshot = (
                    self._avatar_is_pack,
                    self._avatar_pack_pixel_art,
                    self._avatar_pack_frames,
                    self._avatar_pack_timing_ms,
                    self._avatar_pack_frame_index,
                    self._avatar_pack_elapsed_ms,
                )
                try:
                    _ = self._load_avatar_pack(manifest_path)
                except Exception as exc:
                    log(f"Failed to preload avatar pack {pack_id}: {exc}")
                finally:
                    (
                        self._avatar_is_pack,
                        self._avatar_pack_pixel_art,
                        self._avatar_pack_frames,
                        self._avatar_pack_timing_ms,
                        self._avatar_pack_frame_index,
                        self._avatar_pack_elapsed_ms,
                    ) = snapshot

        def _load_lottie_avatar(self, path: Path):
            if LottieAnimation is None:
                log(
                    "Lottie avatar selected, but rlottie-python is not installed. "
                    "Run: .venv/bin/pip install rlottie-python"
                )
                return None
            try:
                animation = LottieAnimation.from_file(str(path))
            except Exception as exc:
                log(f"Failed to load lottie avatar {path}: {exc}")
                return None
            if not animation:
                return None
            try:
                total_frames = int(animation.lottie_animation_get_totalframe())
            except Exception:
                total_frames = 1
            try:
                duration = float(animation.lottie_animation_get_duration())
                fps = (total_frames / duration) if duration > 0 else 30.0
            except Exception:
                fps = 30.0
            self._avatar_lottie = animation
            self._avatar_lottie_total_frames = max(1, total_frames)
            self._avatar_lottie_frame = 0.0
            self._avatar_lottie_fps = min(90.0, max(8.0, fps))
            return self._render_lottie_avatar(512)

        def _build_tray_pixmap(self) -> QPixmap:
            if self._avatar:
                return self._prepare_avatar_pixmap(32, 32)

            skin = _avatar_skin_spec(self._effective_avatar_skin())
            pixmap = QPixmap(32, 32)
            pixmap.fill(Qt.GlobalColor.transparent)
            painter = QPainter(pixmap)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setBrush(QColor(skin["body_mid"]))
            painter.setPen(QPen(QColor(skin["rim"]), 2))
            painter.drawEllipse(QRectF(3, 3, 26, 26))
            painter.setBrush(QColor(skin["face_center"]))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(QRectF(8, 8, 16, 16))
            painter.end()
            return pixmap

        def _on_state_changed(self, state: AssistantState) -> None:
            self._bridge.state_changed.emit(state)

        def _apply_state(self, state: AssistantState) -> None:
            self._radio.set_assistant_state(state.name.value)
            previous_state = self._state.name
            if (
                self._pending_speaking_state is not None
                and previous_state == AssistantStateName.IDLE
                and state.name == AssistantStateName.SPEAKING
            ):
                self._pending_speaking_state = state
                return
            if (
                previous_state == AssistantStateName.THINKING
                and state.name == AssistantStateName.SPEAKING
                and self._pending_speaking_state is None
            ):
                self._pending_speaking_state = state
                self._state = AssistantState(AssistantStateName.IDLE, state.text)
                self._update_bubble()
                self._update_tray_tooltip()
                self.update()
                QTimer.singleShot(180, self._flush_pending_speaking_state)
                return
            state_changed = previous_state != state.name
            self._state = state
            self._pending_speaking_state = None
            if state_changed:
                self._state_since = time.monotonic()
            if previous_state == AssistantStateName.SPEAKING and state.name == AssistantStateName.IDLE:
                self._smile_bounce = 1.0
            self._update_bubble()
            self._update_tray_tooltip()
            self.update()
            if self._hover_hint_active:
                self._refresh_hover_hint()

        def _flush_pending_speaking_state(self) -> None:
            pending_state = self._pending_speaking_state
            if pending_state is None:
                return
            self._pending_speaking_state = None
            # Не переигрываем speaking, если за это время ассистент уже ушел в другой state.
            if assistant_state.get().name != AssistantStateName.SPEAKING:
                return
            self._apply_state(pending_state)

        def _tick(self) -> None:
            self._tick_ambient_walk()
            if self._state.name == AssistantStateName.IDLE and not self._idle_motion_enabled:
                self._pulse = 0.0
                self._bob = 0.0
            else:
                speed = _animation_speed(self._state.name, self._effective_avatar_skin())
                self._pulse = (self._pulse + speed) % 6.28
                self._bob = (self._bob + speed * 0.7) % 6.28
            self._smile_bounce = max(0.0, self._smile_bounce - 0.07)
            effective_skin = self._effective_avatar_skin()
            if effective_skin != self._last_effective_skin:
                self._last_effective_skin = effective_skin
                self._tray_icon_pixmap = self._build_tray_pixmap()
                if self._tray is not None:
                    self._tray.setIcon(QIcon(self._tray_icon_pixmap))
            if self._avatar_is_pack and self._avatar_pack_frames:
                self._avatar_pack_elapsed_ms += 60.0
                state_key = self._visible_pack_state_key()
                state_frames = _pack_frames_for_state(self._avatar_pack_frames, state_key)
                frame_count = len(state_frames)
                interval_ms = int(self._avatar_pack_timing_ms.get(state_key, 220))
                if frame_count > 1 and self._avatar_pack_elapsed_ms >= interval_ms:
                    self._avatar_pack_elapsed_ms = 0.0
                    current_index = self._avatar_pack_frame_index.get(state_key, 0)
                    self._avatar_pack_frame_index[state_key] = (current_index + 1) % frame_count
            if self._avatar_is_lottie and self._avatar_lottie is not None and self._avatar_lottie_total_frames > 1:
                frame_step = max(0.1, self._avatar_lottie_fps * 0.06)
                self._avatar_lottie_frame = (
                    self._avatar_lottie_frame + frame_step
                ) % self._avatar_lottie_total_frames
            self.update()
            if self._bubble.isVisible():
                self._update_bubble_position()
            self._update_hover_bubble_position()

        def _visible_pack_state_key(self) -> str:
            return visible_pack_state(
                self._state.name, self._ambient_walk_state,
                _avatar_state_key(self._state.name),
                activity=self._state.activity,
                work_available=bool(self._avatar_pack_frames.get("work")),
            )

        def _tick_ambient_walk(self) -> None:
            now = time.monotonic()
            screen = QGuiApplication.screenAt(self.frameGeometry().center()) or self.screen()
            if screen is None:
                self._ambient_walk_state = None
                self._ambient_walker.advance(now, self.x(), 0, 0, allowed=False)
                return
            left, right, floor_y = bottom_walk_lane(
                screen.availableGeometry(), self.width(), self.height()
            )
            allowed = (
                self._avatar_is_pack
                and self._avatar_pack_pixel_art
                and self._ambient_roam_enabled
                and self._idle_motion_enabled
                and not self._ambient_reduced_motion
                and self._state.name == AssistantStateName.IDLE
                and self._drag_pos is None
                and not self._ambient_menu_open
                and self.isVisible()
                and abs(self.y() - floor_y) <= 6
            )
            x, self._ambient_walk_state = self._ambient_walker.advance(
                now, self.x(), left, right, allowed=allowed,
            )
            if allowed and x != self.x():
                self.move(x, self.y())

        def mousePressEvent(self, event: QMouseEvent) -> None:
            if event.button() == Qt.MouseButton.LeftButton:
                self._ambient_walker.stop(time.monotonic())
                self._ambient_walk_state = None
                self._press_pos = event.globalPosition().toPoint()
                self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

        def mouseMoveEvent(self, event: QMouseEvent) -> None:
            if self._drag_pos is not None and event.buttons() & Qt.MouseButton.LeftButton:
                self.move(event.globalPosition().toPoint() - self._drag_pos)
                self._update_bubble_position()

        def mouseReleaseEvent(self, event: QMouseEvent) -> None:
            if event.button() == Qt.MouseButton.LeftButton:
                release_pos = event.globalPosition().toPoint()
                moved_distance = 0
                if self._press_pos is not None:
                    moved_distance = (release_pos - self._press_pos).manhattanLength()
                self._drag_pos = None
                self._press_pos = None
                if moved_distance <= 6:
                    if self._avatar_pack_pixel_art:
                        self._show_question_bubble()
                    else:
                        self._activate_interaction()
                else:
                    if self._snap_to_edge_enabled:
                        self.move(_snap_to_nearest_edge(self.pos(), self.width(), self.height()))
                        self._update_bubble_position()
                    self._save_position()

        def enterEvent(self, event) -> None:
            _ = event
            self._show_hover_hint()
            super().enterEvent(event)

        def leaveEvent(self, event) -> None:
            _ = event
            self._hide_hover_hint()
            super().leaveEvent(event)

        def contextMenuEvent(self, event) -> None:
            self._ambient_menu_open = True
            try:
                menu = QMenu(self)

                toggle_action = menu.addAction(
                    "Скрыть Васю" if self.isVisible() else "Показать Васю"
                )
                menu.addSeparator()
                interaction_menu = menu.addMenu("Общение")
                listen_action = interaction_menu.addAction("Начать слушать")
                text_action = interaction_menu.addAction("Текстовая команда...")
                quick_action = interaction_menu.addAction("Быстрые команды")
                mic_test_action = interaction_menu.addAction("Тест микрофона")

                radio_menu = menu.addMenu("Радио")
                radio_toggle_action = radio_menu.addAction("Включить / пауза")
                radio_mode_actions = {
                    radio_menu.addAction(label): mode
                    for mode, label in (("warm", "Тёплый"), ("rain", "Дождь"),
                                        ("night", "Ночь"), ("pulse", "Ритм"), ("mix", "Микс"))
                }

                memory_menu = menu.addMenu("Memory Center")
                memory_status_action = memory_menu.addAction("Статус памяти...")
                memory_recent_action = memory_menu.addAction("Последнее в памяти...")
                memory_search_action = memory_menu.addAction("Поиск в памяти...")
                memory_sync_action = memory_menu.addAction("Синхронизировать память")

                settings_menu = menu.addMenu("Настройки")
                settings_action = settings_menu.addAction("Открыть настройки...")
                setup_action = settings_menu.addAction("Первый запуск и обновления…")
                roam_action = settings_menu.addAction("Прогулка по экрану")
                roam_action.setCheckable(True)
                roam_action.setChecked(self._ambient_roam_enabled)
                roam_action.setEnabled(
                    self._avatar_pack_pixel_art and not self._ambient_reduced_motion
                )
                walk_now_action = settings_menu.addAction("Погулять сейчас")
                walk_now_action.setEnabled(
                    self._avatar_pack_pixel_art and self._ambient_roam_enabled
                    and self._idle_motion_enabled and not self._ambient_reduced_motion
                    and self._state.name == AssistantStateName.IDLE
                )
                clear_memory_action = settings_menu.addAction("Очистить личную память...")
                menu.addSeparator()
                quit_action = menu.addAction("Закрыть Васю")

                chosen_action = menu.exec(event.globalPos())
                if chosen_action is None:
                    return

                handlers = {
                    toggle_action: self.toggle_avatar_visibility,
                    listen_action: self._activate_interaction,
                    text_action: self._open_text_command_dialog,
                    quick_action: self._open_quick_commands,
                    mic_test_action: self._run_quick_mic_test,
                    radio_toggle_action: self._radio.toggle,
                    memory_status_action: self._show_memory_center_status,
                    memory_recent_action: self._show_memory_center_recent,
                    memory_search_action: self._search_memory_center,
                    memory_sync_action: self._sync_memory_center_now,
                    settings_action: self._open_settings_dialog,
                    setup_action: self._open_onboarding_dialog,
                    roam_action: self._toggle_ambient_roam,
                    walk_now_action: lambda: QTimer.singleShot(0, self._start_ambient_walk_now),
                    clear_memory_action: self._clear_personal_memory,
                    quit_action: self.quit_application,
                }
                handler = handlers.get(chosen_action)
                if handler is not None:
                    handler()
                elif chosen_action in radio_mode_actions:
                    self._radio.set_mode(radio_mode_actions[chosen_action])
                    self._radio.play()
            except Exception as exc:
                log(f"Context menu error: {exc}")
            finally:
                self._ambient_menu_open = False

        def _toggle_ambient_roam(self) -> None:
            self._ambient_roam_enabled = not self._ambient_roam_enabled
            self._ambient_walker.stop(time.monotonic())
            self._ambient_walk_state = None
            if self._ambient_roam_enabled and self._avatar_pack_pixel_art:
                self._place_on_bottom_lane()
            self._save_position()

        def _place_on_bottom_lane(self) -> None:
            screen = QGuiApplication.screenAt(self.frameGeometry().center()) or self.screen()
            if screen is None:
                return
            left, right, floor_y = bottom_walk_lane(
                screen.availableGeometry(), self.width(), self.height()
            )
            self.move(min(max(self.x(), left), right), floor_y)
            self._update_bubble_position()

        def _start_ambient_walk_now(self) -> None:
            if not (
                self._avatar_pack_pixel_art and self._ambient_roam_enabled
                and self._idle_motion_enabled and not self._ambient_reduced_motion
                and self._state.name == AssistantStateName.IDLE
            ):
                return
            self._place_on_bottom_lane()
            self._ambient_walker.request_walk(time.monotonic())

        def _activate_interaction(self) -> None:
            decision = _voice_activation_decision(
                interaction_locked=self._interaction_lock.locked(),
                current_state_name=assistant_state.get().name,
            )
            if decision.action == "start":
                self._start_interaction_thread(decision.log_event)
                return

            if decision.queue_activation:
                with self._interaction_control_lock:
                    self._queued_voice_activation = True
            log_voice_event(decision.log_event)
            if decision.stop_speaking:
                stop_speaking()
            if decision.state_name is not None:
                assistant_state.set(decision.state_name, decision.state_message)

        def _start_interaction_thread(self, log_event: str) -> None:
            def worker() -> None:
                with self._interaction_lock:
                    try:
                        log_voice_event(log_event)
                        action = run_voice_interaction()
                    except Exception as exc:
                        log(f"Voice interaction failed: {exc}")
                        assistant_state.set(
                            AssistantStateName.ERROR,
                            f"Ошибка голосового контура: {type(exc).__name__}",
                        )
                        return
                    if action == AssistantControlAction.EXIT:
                        self._bridge.exit_requested.emit()
                    elif action == AssistantControlAction.OPEN_TEXT_COMMAND:
                        self._bridge.text_command_requested.emit()
                with self._interaction_control_lock:
                    queued_activation = self._queued_voice_activation
                    self._queued_voice_activation = False
                if queued_activation and action != AssistantControlAction.EXIT:
                    QTimer.singleShot(
                        0,
                        lambda: self._start_interaction_thread("widget_activation_auto_queued"),
                    )

            threading.Thread(target=worker, daemon=True).start()

        def closeEvent(self, event) -> None:
            if not self._allow_close:
                event.ignore()
                self.hide_avatar()
                return

            self._save_position()
            self._bubble.close()
            self._hover_bubble.close()
            if self._hotkey_listener is not None:
                self._hotkey_listener.stop()
            if self._tray is not None:
                self._tray.hide()
            super().closeEvent(event)

        def paintEvent(self, event) -> None:
            _ = event
            painter = QPainter(self)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setOpacity(max(0.45, min(1.0, self._avatar_opacity)))

            if self._avatar is not None or self._avatar_is_lottie or self._avatar_is_pack:
                if not self._avatar_pack_pixel_art:
                    self._paint_ambient_glow(painter)
                self._paint_avatar(painter)
            else:
                self._paint_character(painter)
            self._paint_status_indicator(painter)

        def _paint_status_indicator(self, painter: QPainter) -> None:
            if self._state.name == AssistantStateName.IDLE or self._avatar_pack_pixel_art:
                return
            painter.save()
            color = _animated_glow(
                self._state.name,
                self._pulse,
                self._effective_avatar_skin(),
            )
            color.setAlpha(220)
            painter.setPen(QPen(QColor(0, 0, 0, 80), 1))
            painter.setBrush(color)
            radius = 6
            x = self.width() - 16
            y = 10
            painter.drawEllipse(QRectF(x, y, radius * 2, radius * 2))
            painter.restore()

        def _paint_ambient_glow(self, painter: QPainter) -> None:
            glow = _animated_glow(
                self._state.name,
                self._pulse,
                self._effective_avatar_skin(),
            )
            painter.save()
            painter.setPen(Qt.PenStyle.NoPen)

            outer_glow = QRadialGradient(self.width() * 0.5, self.height() * 0.48, self.width() * 0.48)
            outer_glow.setColorAt(0.0, glow)
            fade = QColor(glow)
            fade.setAlpha(max(0, glow.alpha() - 90))
            outer_glow.setColorAt(0.55, fade)
            transparent = QColor(glow)
            transparent.setAlpha(0)
            outer_glow.setColorAt(1.0, transparent)
            painter.setBrush(outer_glow)
            painter.drawEllipse(QRectF(0, 0, self.width(), self.height()))
            painter.restore()

        def _paint_preview_image_avatar(
            self,
            painter: QPainter,
            bounds: QRectF,
            *,
            pulse: float,
            bob: float,
            skin_id: str,
        ) -> None:
            painter.save()
            scale_x = bounds.width() / self.width()
            scale_y = bounds.height() / self.height()
            painter.translate(bounds.left(), bounds.top())
            painter.scale(scale_x, scale_y)

            if self._avatar_pack_pixel_art:
                self._paint_pixel_pack_avatar(painter)
                painter.restore()
                return

            glow = _animated_glow(self._state.name, pulse, skin_id)
            painter.setPen(Qt.PenStyle.NoPen)

            outer_glow = QRadialGradient(
                self.width() * 0.5,
                self.height() * 0.48,
                self.width() * 0.48,
            )
            outer_glow.setColorAt(0.0, glow)
            fade = QColor(glow)
            fade.setAlpha(max(0, glow.alpha() - 90))
            outer_glow.setColorAt(0.55, fade)
            transparent = QColor(glow)
            transparent.setAlpha(0)
            outer_glow.setColorAt(1.0, transparent)
            painter.setBrush(outer_glow)
            painter.drawEllipse(QRectF(0, 0, self.width(), self.height()))

            bob_offset = _avatar_bob_offset(self._state.name, bob, skin_id)
            shadow_x, shadow_y, shadow_width, shadow_height, shadow_alpha = _image_avatar_shadow_metrics(
                self._state.name,
                container_width=self.width(),
                container_height=self.height(),
                pulse=pulse,
                bob=bob,
                skin_id=skin_id,
            )
            painter.setBrush(QColor(11, 23, 66, shadow_alpha))
            painter.drawEllipse(QRectF(shadow_x, shadow_y, shadow_width, shadow_height))

            avatar_pixmap = self._prepare_avatar_pixmap(self.width() + 12, self.height() + 16)
            if not avatar_pixmap.isNull():
                draw_x, draw_y = _image_avatar_draw_position(
                    container_width=self.width(),
                    container_height=self.height(),
                    pixmap_width=avatar_pixmap.width(),
                    pixmap_height=avatar_pixmap.height(),
                    bob_offset=bob_offset,
                )
                painter.drawPixmap(draw_x, draw_y, avatar_pixmap)

            highlight_path = QPainterPath()
            highlight_rect = _image_avatar_highlight_rect(
                container_width=self.width(),
                container_height=self.height(),
                bob_offset=bob_offset,
            )
            highlight_path.addEllipse(QRectF(*highlight_rect))
            painter.setPen(QPen(_highlight_color(self._state.name, pulse, skin_id), 2))
            painter.drawPath(highlight_path)
            painter.restore()

        def _paint_avatar(self, painter: QPainter) -> None:
            if self._avatar_pack_pixel_art:
                self._paint_pixel_pack_avatar(painter)
                return
            bob_offset = _avatar_bob_offset(
                self._state.name,
                self._bob,
                self._effective_avatar_skin(),
            )
            avatar_rect = QRectF(-6, -12 + bob_offset, self.width() + 12, self.height() + 16)
            painter.save()
            painter.setPen(Qt.PenStyle.NoPen)
            shadow_x, shadow_y, shadow_width, shadow_height, shadow_alpha = _image_avatar_shadow_metrics(
                self._state.name,
                container_width=self.width(),
                container_height=self.height(),
                pulse=self._pulse,
                bob=self._bob,
                skin_id=self._effective_avatar_skin(),
            )
            painter.setBrush(QColor(11, 23, 66, shadow_alpha))
            painter.drawEllipse(QRectF(shadow_x, shadow_y, shadow_width, shadow_height))

            avatar_pixmap = self._prepare_avatar_pixmap(
                int(avatar_rect.width()),
                int(avatar_rect.height()),
            )
            if not avatar_pixmap.isNull():
                draw_x, draw_y = _image_avatar_draw_position(
                    container_width=self.width(),
                    container_height=self.height(),
                    pixmap_width=avatar_pixmap.width(),
                    pixmap_height=avatar_pixmap.height(),
                    bob_offset=bob_offset,
                )
                painter.drawPixmap(draw_x, draw_y, avatar_pixmap)

            highlight_path = QPainterPath()
            highlight_rect = _image_avatar_highlight_rect(
                container_width=self.width(),
                container_height=self.height(),
                bob_offset=bob_offset,
            )
            highlight_path.addEllipse(QRectF(*highlight_rect))
            painter.setPen(
                QPen(
                    _highlight_color(
                        self._state.name,
                        self._pulse,
                        self._effective_avatar_skin(),
                    ),
                    2,
                )
            )
            painter.drawPath(highlight_path)
            painter.restore()

        def _paint_pixel_pack_avatar(self, painter: QPainter) -> None:
            pixmap = self._render_pack_avatar(
                max(64, self.height() - 4), state_key=self._visible_pack_state_key(),
            )
            if not pixmap.isNull():
                painter.drawPixmap(
                    (self.width() - pixmap.width()) // 2,
                    self.height() - pixmap.height(),
                    pixmap,
                )

        def _set_avatar_image_path(self, path: Path | None) -> None:
            if path is None:
                self._widget_state.pop("avatar_image_path", None)
                self._avatar_path = self._resolve_avatar_path()
            else:
                resolved = Path(path).expanduser()
                self._widget_state["avatar_image_path"] = str(resolved)
                self._avatar_path = resolved

            self._avatar_lottie = None
            self._avatar_lottie_total_frames = 0
            self._avatar_lottie_frame = 0.0
            self._avatar_lottie_fps = 30.0
            self._avatar_is_pack = False
            self._avatar_pack_pixel_art = False
            self._avatar_pack_frames = {}
            self._avatar_pack_timing_ms = {}
            self._avatar_pack_frame_index = {}
            self._avatar_pack_elapsed_ms = 0.0
            self._avatar = self._load_avatar()
            self._ambient_walker.stop(time.monotonic())
            self._ambient_walk_state = None
            if self._avatar_pack_pixel_art and self._ambient_roam_enabled:
                self._place_on_bottom_lane()
            self._avatar_is_svg = (
                self._avatar_path is not None and self._avatar_path.suffix.lower() == ".svg"
            )
            self._avatar_is_lottie = (
                self._avatar_path is not None
                and self._avatar_path.suffix.lower() in {".json", ".lottie"}
                and not self._avatar_is_pack
            )
            self._tray_icon_pixmap = self._build_tray_pixmap()
            if self._tray is not None:
                self._tray.setIcon(QIcon(self._tray_icon_pixmap))
            self.update()
            self._save_position()

        def _prepare_avatar_pixmap(self, width: int, height: int) -> QPixmap:
            return _prepare_avatar_pixmap(
                avatar_path=self._avatar_path,
                avatar_is_pack=self._avatar_is_pack,
                avatar_is_lottie=self._avatar_is_lottie,
                avatar_is_svg=self._avatar_is_svg,
                avatar=self._avatar,
                state_name=self._state.name,
                width=width,
                height=height,
                pack_renderer=lambda size, _state_key: self._render_pack_avatar(
                    size,
                    state_key=self._visible_pack_state_key(),
                ),
                lottie_renderer=self._render_lottie_avatar,
                svg_renderer=self._render_svg_avatar,
                empty_pixmap_factory=QPixmap,
                aspect_ratio_mode=Qt.AspectRatioMode.KeepAspectRatio,
                transformation_mode=Qt.TransformationMode.SmoothTransformation,
            )

        def _render_pack_avatar(self, size: int, *, state_key: str) -> QPixmap:
            rendered = _render_pack_avatar(
                frames_by_state=self._avatar_pack_frames,
                frame_index=self._avatar_pack_frame_index,
                state_key=state_key,
                size=size,
                empty_pixmap_factory=QPixmap,
                aspect_ratio_mode=Qt.AspectRatioMode.KeepAspectRatio,
                transformation_mode=(
                    Qt.TransformationMode.FastTransformation
                    if self._avatar_pack_pixel_art
                    else Qt.TransformationMode.SmoothTransformation
                ),
            )
            if state_key == "walk_right" and not rendered.isNull():
                return rendered.transformed(
                    QTransform().scale(-1, 1), Qt.TransformationMode.FastTransformation,
                )
            return rendered

        def _render_lottie_avatar(self, size: int) -> QPixmap:
            return _render_lottie_avatar(
                animation=self._avatar_lottie,
                frame=self._avatar_lottie_frame,
                total_frames=self._avatar_lottie_total_frames,
                size=size,
                image_factory=QImage,
                pixmap_cls=QPixmap,
                image_format=QImage.Format.Format_ARGB32,
                empty_pixmap_factory=QPixmap,
                on_error=lambda exc: log(f"Failed to render lottie avatar frame: {exc}"),
            )

        def _render_svg_avatar(self, size: int) -> QPixmap:
            return _render_svg_avatar(
                path=self._avatar_path,
                size=size,
                renderer_cls=QSvgRenderer,
                image_cls=QImage,
                painter_cls=QPainter,
                pixmap_cls=QPixmap,
                image_format=QImage.Format.Format_ARGB32_Premultiplied,
                transparent_color=Qt.GlobalColor.transparent,
                antialiasing_hint=QPainter.RenderHint.Antialiasing,
                smooth_transform_hint=QPainter.RenderHint.SmoothPixmapTransform,
                rect_cls=QRectF,
            )

        def _paint_fallback(self, painter: QPainter) -> None:
            self._paint_character(painter)

        def _paint_character(self, painter: QPainter) -> None:
            self._paint_preview_character(
                painter,
                QRectF(0, 0, self.width(), self.height()),
                pulse=self._pulse,
                bob=self._bob,
                scale=1.0,
                skin_id=self._effective_avatar_skin(),
                smile_bounce=self._smile_bounce,
            )

        def _paint_preview_character(
            self,
            painter: QPainter,
            bounds: QRectF,
            *,
            pulse: float,
            bob: float,
            scale: float,
            skin_id: str | None = None,
            smile_bounce: float = 0.0,
        ) -> None:
            painter.save()
            painter.translate(bounds.left(), bounds.top())
            painter.scale(bounds.width() / self.width(), bounds.height() / self.height())

            original_pulse = self._pulse
            original_bob = self._bob
            self._pulse = pulse
            self._bob = bob

            skin = _avatar_skin_spec(skin_id or self._avatar_skin)
            bob_offset = _avatar_bob_offset(self._state.name, self._bob, skin_id or self._avatar_skin)
            glow = _animated_glow(self._state.name, self._pulse, skin_id or self._avatar_skin)

            painter.setPen(Qt.PenStyle.NoPen)

            ambient = QRadialGradient(self.width() * 0.5, self.height() * 0.46, self.width() * 0.52)
            ambient.setColorAt(0.0, glow)
            ambient_fade = QColor(glow)
            ambient_fade.setAlpha(max(0, glow.alpha() - 110))
            ambient.setColorAt(0.62, ambient_fade)
            ambient_clear = QColor(glow)
            ambient_clear.setAlpha(0)
            ambient.setColorAt(1.0, ambient_clear)
            painter.setBrush(ambient)
            painter.drawEllipse(QRectF(-8, -6, self.width() + 16, self.height() + 12))

            shadow_x, shadow_y, shadow_width, shadow_height, shadow_alpha = _character_shadow_metrics(
                self._state.name,
                container_width=self.width(),
                container_height=self.height(),
                pulse=self._pulse,
                bob=self._bob,
                scale=scale,
                skin_id=skin_id or self._avatar_skin,
            )
            painter.setBrush(QColor(9, 18, 54, shadow_alpha))
            painter.drawEllipse(QRectF(shadow_x, shadow_y, shadow_width, shadow_height))

            body_rect_tuple = _character_body_rect(
                container_width=self.width(),
                container_height=self.height(),
                bob_offset=bob_offset,
            )
            body_rect = QRectF(*body_rect_tuple)
            body_gradient = QLinearGradient(body_rect.left(), body_rect.top(), body_rect.right(), body_rect.bottom())
            body_gradient.setColorAt(0.0, QColor(skin["body_top"]))
            body_gradient.setColorAt(0.32, QColor(skin["body_mid"]))
            body_gradient.setColorAt(0.75, QColor(skin["body_mid"]).darker(145))
            body_gradient.setColorAt(1.0, QColor(skin["body_bottom"]))

            painter.setBrush(body_gradient)
            painter.setPen(QPen(QColor(skin["rim"]), 3))
            painter.drawEllipse(body_rect)

            rim_path = QPainterPath()
            rim_path.addEllipse(body_rect.adjusted(4, 4, -4, -4))
            rim_color = QColor(skin["rim"])
            rim_color.setAlpha(95 + int(30 * abs(math.sin(self._pulse))))
            painter.setPen(QPen(rim_color, 2))
            painter.drawPath(rim_path)

            listening_lift = _listening_face_lift(self._state.name, self._pulse)
            face_rect_tuple = _character_face_rect(
                container_width=self.width(),
                container_height=self.height(),
                bob_offset=bob_offset,
                listening_lift=listening_lift,
            )
            face_rect = QRectF(*face_rect_tuple)
            face_gradient = QRadialGradient(face_rect.center().x(), face_rect.center().y(), face_rect.width() * 0.72)
            face_gradient.setColorAt(0.0, QColor(skin["face_center"]))
            face_gradient.setColorAt(0.72, QColor(skin["face_center"]).darker(104))
            face_gradient.setColorAt(1.0, QColor(skin["face_edge"]))
            painter.setBrush(face_gradient)
            painter.setPen(QPen(QColor("#d9e6ff"), 1))
            painter.drawEllipse(face_rect)

            painter.setBrush(QColor(255, 255, 255, 125))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(QRectF(self.width() * 0.63, self.height() * 0.24 + bob_offset, self.width() * 0.13, self.height() * 0.08))

            eye_layout = _character_eye_layout(
                self._state.name,
                container_width=self.width(),
                container_height=self.height(),
                bob_offset=bob_offset,
                listening_lift=listening_lift,
                pulse=self._pulse,
            )
            left_eye = QRectF(*eye_layout.left_eye)
            right_eye = QRectF(*eye_layout.right_eye)
            blink = eye_layout.blink
            visible_eye_height = eye_layout.visible_height
            eye_vertical_shift = eye_layout.vertical_shift
            gaze_x, gaze_y = eye_layout.gaze

            def draw_eye(rect: QRectF) -> None:
                adjusted_rect = QRectF(
                    rect.left(),
                    rect.top() + eye_vertical_shift,
                    rect.width(),
                    visible_eye_height,
                )
                eye_gradient = QRadialGradient(
                    adjusted_rect.center().x(),
                    adjusted_rect.top() + adjusted_rect.height() * 0.34,
                    adjusted_rect.width() * 0.88,
                )
                eye_gradient.setColorAt(0.0, QColor(skin["eye_top"]))
                eye_gradient.setColorAt(0.35, QColor(skin["eye_mid"]))
                eye_gradient.setColorAt(1.0, QColor(skin["eye_bottom"]))
                painter.setBrush(eye_gradient)
                painter.setPen(QPen(QColor(skin["eye_top"]).lighter(122), 1))
                painter.drawRoundedRect(
                    adjusted_rect,
                    adjusted_rect.width() * 0.48,
                    adjusted_rect.height() * 0.48,
                )

                inner_shadow = QRadialGradient(
                    adjusted_rect.center().x() + adjusted_rect.width() * 0.08,
                    adjusted_rect.center().y() + adjusted_rect.height() * 0.1,
                    adjusted_rect.width() * 0.62,
                )
                inner_shadow.setColorAt(0.0, QColor(255, 255, 255, 22))
                inner_shadow.setColorAt(1.0, QColor(255, 255, 255, 0))
                painter.setBrush(inner_shadow)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.drawRoundedRect(
                    adjusted_rect.adjusted(
                        adjusted_rect.width() * 0.08,
                        adjusted_rect.height() * 0.1,
                        -adjusted_rect.width() * 0.08,
                        -adjusted_rect.height() * 0.12,
                    ),
                    adjusted_rect.width() * 0.36,
                    adjusted_rect.height() * 0.36,
                )

                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor("#eef3ff"))
                top_lid = QPainterPath()
                top_lid.moveTo(rect.left() - 2, rect.top() + rect.height() * 0.08)
                top_lid.cubicTo(
                    rect.left() + rect.width() * 0.18,
                    rect.top() - rect.height() * 0.08,
                    rect.left() + rect.width() * 0.82,
                    rect.top() - rect.height() * 0.08,
                    rect.right() + 2,
                    rect.top() + rect.height() * 0.08,
                )
                top_lid.lineTo(rect.right() + 2, adjusted_rect.top())
                top_lid.lineTo(rect.left() - 2, adjusted_rect.top())
                top_lid.closeSubpath()
                painter.drawPath(top_lid)

                bottom_lid = QPainterPath()
                bottom_lid.moveTo(rect.left() - 2, adjusted_rect.bottom())
                bottom_lid.lineTo(rect.right() + 2, adjusted_rect.bottom())
                bottom_lid.cubicTo(
                    rect.left() + rect.width() * 0.82,
                    rect.bottom() + rect.height() * 0.08,
                    rect.left() + rect.width() * 0.18,
                    rect.bottom() + rect.height() * 0.08,
                    rect.left() - 2,
                    adjusted_rect.bottom(),
                )
                bottom_lid.closeSubpath()
                painter.drawPath(bottom_lid)

                if blink > 0.45:
                    highlight_size = min(adjusted_rect.width(), adjusted_rect.height()) * 0.24
                    painter.setBrush(QColor("#ffffff"))
                    painter.drawEllipse(
                        QRectF(
                            adjusted_rect.left() + adjusted_rect.width() * 0.38,
                            adjusted_rect.top() + adjusted_rect.height() * 0.16,
                            highlight_size,
                            highlight_size,
                        )
                    )
                else:
                    pupil_size = min(adjusted_rect.width(), adjusted_rect.height()) * 0.22
                    pupil_rect = QRectF(
                        adjusted_rect.center().x() - pupil_size * 0.5 + adjusted_rect.width() * gaze_x,
                        adjusted_rect.center().y() - pupil_size * 0.46 + adjusted_rect.height() * gaze_y,
                        pupil_size,
                        pupil_size,
                    )
                    painter.setBrush(QColor(255, 255, 255, 72))
                    painter.drawEllipse(
                        QRectF(
                            pupil_rect.left() + pupil_size * 0.18,
                            pupil_rect.top() + pupil_size * 0.1,
                            pupil_size * 0.42,
                            pupil_size * 0.42,
                        )
                    )

            draw_eye(left_eye)
            draw_eye(right_eye)

            mouth_pen = QPen(QColor(skin["mouth"]), 5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
            painter.setPen(mouth_pen)
            mouth_start, mouth_span, mouth_y_shift, mouth_width_scale = _mouth_expression(
                self._state.name,
                self._pulse,
                smile_bounce,
            )
            mouth_rect_tuple = _character_mouth_rect(
                container_width=self.width(),
                container_height=self.height(),
                bob_offset=bob_offset,
                y_shift=mouth_y_shift,
                width_scale=mouth_width_scale,
            )
            mouth_rect = QRectF(*mouth_rect_tuple)
            painter.drawArc(mouth_rect, mouth_start * 16, mouth_span * 16)

            cheek_glow = QRadialGradient(
                self.width() * 0.72,
                self.height() * 0.58 + bob_offset,
                self.width() * 0.10,
            )
            cheek_core = QColor(skin["cheek"])
            cheek_core.setAlpha(min(120, 58 + int(30 * smile_bounce)))
            cheek_edge = QColor(skin["cheek"])
            cheek_edge.setAlpha(0)
            cheek_glow.setColorAt(0.0, cheek_core)
            cheek_glow.setColorAt(1.0, cheek_edge)
            painter.setBrush(cheek_glow)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(
                QRectF(
                    self.width() * 0.64,
                    self.height() * 0.49 + bob_offset,
                    self.width() * 0.18,
                    self.height() * 0.18,
                )
            )

            tuft_pen = QPen(QColor(skin["tuft"]), 5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
            painter.setPen(tuft_pen)
            tuft_path = QPainterPath()
            tuft_path.moveTo(self.width() * 0.48, self.height() * 0.17 + bob_offset)
            tuft_path.cubicTo(
                self.width() * 0.45,
                self.height() * 0.06 + bob_offset,
                self.width() * 0.57,
                self.height() * 0.02 + bob_offset,
                self.width() * 0.61,
                self.height() * 0.13 + bob_offset,
            )
            tuft_path.moveTo(self.width() * 0.52, self.height() * 0.16 + bob_offset)
            tuft_path.cubicTo(
                self.width() * 0.54,
                self.height() * 0.05 + bob_offset,
                self.width() * 0.66,
                self.height() * 0.04 + bob_offset,
                self.width() * 0.69,
                self.height() * 0.16 + bob_offset,
            )
            painter.drawPath(tuft_path)

            self._pulse = original_pulse
            self._bob = original_bob
            painter.restore()

        def _bubble_text(self) -> str:
            return _bubble_text(self._state)

        def _show_question_bubble(self) -> None:
            self._hide_hover_hint()
            if not self._bubble.isVisible() and self._state.name == AssistantStateName.IDLE:
                self._bubble.set_text("")
            self._bubble_manual_open = True
            self._update_bubble()
            self._bubble.focus_input()

        def _on_bubble_dismissed(self) -> None:
            self._bubble_manual_open = False

        def _update_bubble(self) -> None:
            if not self.isVisible():
                self._bubble.hide()
                return
            active_response = self._state.name != AssistantStateName.IDLE
            if active_response and (self._show_response_bubble or self._bubble_manual_open):
                self._bubble.set_text(self._bubble_text())
            elif not self._bubble_manual_open:
                self._bubble.hide()
                return
            self._update_bubble_position()
            self._bubble.show()
            self._bubble.raise_()

        def _show_hover_hint(self) -> None:
            if not self.isVisible():
                return
            if self._bubble.isVisible():
                return
            self._hover_hint_active = True
            self._hover_bubble.set_text(self._hover_hint_text())
            self._update_hover_bubble_position()
            self._hover_bubble.show()
            self._hover_bubble.raise_()

        def _refresh_hover_hint(self) -> None:
            if not self._hover_hint_active or not self._hover_bubble.isVisible():
                return
            self._hover_bubble.set_text(self._hover_hint_text())
            self._update_hover_bubble_position()

        def _hide_hover_hint(self) -> None:
            if not self._hover_hint_active:
                return
            self._hover_hint_active = False
            self._hover_bubble.hide()

        def _hover_hint_text(self) -> str:
            if self._avatar_pack_pixel_art and self._state.name == AssistantStateName.IDLE:
                return "Клик — спросить • ПКМ — меню"
            return _hover_hint_text(
                self._state,
                thinking_seconds=int(time.monotonic() - self._state_since),
                voice_health_hint=(
                    self._voice_health_hint()
                    if self._state.name == AssistantStateName.IDLE
                    else ""
                ),
            )

        def _voice_health_hint(self) -> str:
            now = time.monotonic()
            if (now - self._voice_health_cached_at) < 12.0 and self._voice_health_cached_text:
                return self._voice_health_cached_text
            try:
                hint = build_voice_health_snapshot(limit=24)
            except Exception:
                hint = "Скорость: нет данных"
            self._voice_health_cached_text = " ".join(str(hint).split())
            self._voice_health_cached_at = now
            return self._voice_health_cached_text

        def _update_bubble_position(self) -> None:
            bubble_x = self.x() + self.width() + 12
            bubble_y = self.y() + self.height() - self._bubble.height()
            screen = QGuiApplication.screenAt(self.frameGeometry().center()) or self.screen()
            if screen is not None:
                available = screen.availableGeometry()
                if bubble_x + self._bubble.width() > available.right() - 8:
                    bubble_x = self.x() - self._bubble.width() - 12
                bubble_x = max(available.left() + 8, min(
                    bubble_x, available.right() - self._bubble.width() - 7,
                ))
                bubble_y = max(available.top() + 8, min(
                    bubble_y, available.bottom() - self._bubble.height() - 7,
                ))
            self._bubble.move(bubble_x, bubble_y)

        def _update_hover_bubble_position(self) -> None:
            if not self._hover_bubble.isVisible():
                return
            bubble_x = self.x() + self.width() + 10
            bubble_y = self.y() + 10
            primary = QGuiApplication.primaryScreen()
            if primary is not None:
                available = primary.availableGeometry()
                if bubble_x + self._hover_bubble.width() > available.right() - 8:
                    bubble_x = self.x() - self._hover_bubble.width() - 10
            self._hover_bubble.move(bubble_x, bubble_y)

        def _restore_position(self) -> None:
            saved_pos = _load_saved_position()
            target_pos = saved_pos or _default_position(self.width(), self.height())
            self.move(_clamp_to_visible_area(target_pos, self.width(), self.height()))
            if saved_pos is None and self._avatar_pack_pixel_art and self._ambient_roam_enabled:
                self._place_on_bottom_lane()

        def _save_position(self) -> None:
            _save_widget_state(
                {
                    **self._widget_state,
                    "x": int(self.pos().x()),
                    "y": int(self.pos().y()),
                    "size": self._avatar_size,
                    "tray_click_action": self._tray_click_action,
                    "hotkey_combination": self._activation_hotkey,
                    "text_hotkey_combination": self._text_hotkey,
                    "show_response_bubble": self._show_response_bubble,
                    "idle_motion_enabled": self._idle_motion_enabled,
                    "ambient_roam_enabled": self._ambient_roam_enabled,
                    "snap_to_edge_enabled": self._snap_to_edge_enabled,
                    "avatar_opacity": self._avatar_opacity,
                    "avatar_skin": self._avatar_skin,
                    "focus_radio_mode": self._radio.mode,
                    "focus_radio_volume": self._radio.volume,
                    "auto_child_skin": self._auto_child_skin,
                    "start_hidden": not self.isVisible(),
                    "morning_show_enabled": self._morning_show_enabled,
                    "morning_show_city": self._morning_show_city,
                    "morning_show_hour_limit": self._morning_show_hour_limit,
                    "smart_followup_enabled": self._smart_followup_enabled,
                    "smart_followup_listen_seconds": self._smart_followup_listen_seconds,
                    "smart_followup_retries": self._smart_followup_retries,
                    "auto_interrupt_tts_enabled": self._auto_interrupt_tts_enabled,
                    "auto_interrupt_sample_seconds": self._auto_interrupt_sample_seconds,
                    "auto_interrupt_adaptive_enabled": self._auto_interrupt_adaptive_enabled,
                    "auto_interrupt_quiet_rms_threshold": self._auto_interrupt_quiet_rms_threshold,
                    "auto_interrupt_noisy_rms_threshold": self._auto_interrupt_noisy_rms_threshold,
                    "auto_interrupt_hits_quiet": self._auto_interrupt_hits_quiet,
                    "auto_interrupt_hits_normal": self._auto_interrupt_hits_normal,
                    "auto_interrupt_hits_noisy": self._auto_interrupt_hits_noisy,
                    "agent_routing_profile": self._agent_routing_profile,
                    "chat_prompt_pack_profile": self._chat_prompt_pack_profile,
                    "dictation_target": self._dictation_target,
                }
            )

        def _effective_avatar_skin(self) -> str:
            if child_mode_store.is_enabled() and self._auto_child_skin:
                return "child"
            return self._avatar_skin

        def _start_hotkey_listener(self) -> None:
            try:
                from pynput import keyboard
            except ImportError:
                log("pynput is not installed. Global hotkey support is disabled.")
                return

            activation_hotkey = normalize_hotkey_combination(self._activation_hotkey)
            text_hotkey = normalize_hotkey_combination(self._text_hotkey)
            exit_hotkey = normalize_hotkey_combination(HOTKEY_EXIT_COMBINATION)
            hotkeys = {
                activation_hotkey: self._activate_interaction,
                text_hotkey: self._request_open_text_command_dialog,
                exit_hotkey: self.close,
            }
            try:
                self._hotkey_listener = keyboard.GlobalHotKeys(hotkeys)
            except ValueError as exc:
                log(f"Invalid hotkey configuration. Global hotkeys disabled: {exc}")
                self._hotkey_listener = None
                return
            self._hotkey_listener.start()
            log(
                f"Avatar widget hotkeys enabled. Activation: {activation_hotkey}. "
                f"Text: {text_hotkey}. Exit: {exit_hotkey}."
            )

        def _setup_tray(self) -> None:
            if not QSystemTrayIcon.isSystemTrayAvailable():
                log("System tray is not available on this platform.")
                return

            self._tray = QSystemTrayIcon(QIcon(self._tray_icon_pixmap), self)
            self._tray.setToolTip("Вася AI")

            menu, tray_actions = build_tray_menu(
                action_cls=QAction,
                menu_cls=QMenu,
                owner=self,
                callbacks={
                    "toggle_avatar": self.toggle_avatar_visibility,
                    "listen": self._activate_interaction,
                    "text_command": self._open_text_command_dialog,
                    "radio_toggle": self._radio.toggle,
                    "radio_warm": lambda: self._select_radio_mode("warm"),
                    "radio_rain": lambda: self._select_radio_mode("rain"),
                    "radio_night": lambda: self._select_radio_mode("night"),
                    "radio_pulse": lambda: self._select_radio_mode("pulse"),
                    "radio_mix": lambda: self._select_radio_mode("mix"),
                    "radio_quieter": lambda: self._radio.set_volume(self._radio.volume - 0.1),
                    "radio_louder": lambda: self._radio.set_volume(self._radio.volume + 0.1),
                    "quick_commands": self._open_quick_commands,
                    "mic_test": self._run_quick_mic_test,
                    "speed_diagnostics": self._show_speed_diagnostics,
                    "memory_status": self._show_memory_center_status,
                    "memory_recent": self._show_memory_center_recent,
                    "memory_search": self._search_memory_center,
                    "memory_digest": self._open_or_build_latest_memory_digest,
                    "memory_digests": self._show_memory_center_digests,
                    "memory_sync": self._sync_memory_center_now,
                    "settings": self._open_settings_dialog,
                    "clear_memory": self._clear_personal_memory,
                    "quit": self.quit_application,
                },
            )
            self._toggle_avatar_action = tray_actions["toggle_avatar"]

            self._tray.setContextMenu(menu)
            self._tray.activated.connect(self._on_tray_activated)
            self._tray.show()
            self._update_tray_tooltip()

        def _select_radio_mode(self, mode: str) -> None:
            self._radio.set_mode(mode)
            self._radio.play()

        def _on_radio_change(self) -> None:
            if hasattr(self, "_radio"):
                self._widget_state["focus_radio_mode"] = self._radio.mode
                self._widget_state["focus_radio_volume"] = self._radio.volume
                if hasattr(self, "_timer"):
                    prefs = (self._radio.mode, self._radio.volume)
                    if prefs != self._last_radio_prefs:
                        self._last_radio_prefs = prefs
                        self._save_position()
                    self._publish_radio_status()

        def _publish_radio_status(self) -> None:
            try:
                write_status(APP_PATHS.data_dir, self._radio.snapshot())
            except OSError as exc:
                log(f"Focus radio status unavailable: {exc}")

        def _poll_radio_commands(self) -> None:
            try:
                commands = take_commands(APP_PATHS.data_dir, since=self._radio_bridge_started_at)
                for command in commands:
                    action = command.get("action")
                    if action == "play":
                        self._radio.play()
                    elif action == "pause":
                        self._radio.pause()
                    elif action == "mode":
                        self._radio.set_mode(command["mode"])
                    elif action == "volume":
                        self._radio.set_volume(command["volume"])
            except (OSError, KeyError, ValueError, TypeError) as exc:
                log(f"Focus radio command failed: {exc}")

        def _clear_personal_memory(self) -> None:
            answer = QMessageBox.question(
                self,
                "Очистить личную память",
                "Удалить все сохраненные личные предпочтения и факты о пользователе?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
            message = clear_user_profile()
            QMessageBox.information(self, "Личная память", message)

        def _on_tray_activated(self, reason) -> None:
            if reason == QSystemTrayIcon.ActivationReason.Trigger:
                if self._tray_click_action == "listen":
                    self._activate_interaction()
                else:
                    self.show_avatar()

        def toggle_avatar_visibility(self) -> None:
            if self.isVisible():
                self.hide_avatar()
            else:
                self.show_avatar()

        def show_avatar(self) -> None:
            self.show()
            self.raise_()
            self.activateWindow()
            self._update_bubble()
            self._update_toggle_action()
            if self._first_run_pending and not self._first_run_done:
                self._first_run_pending = False
                self._widget_state["first_run_pending"] = False
                self._run_onboarding_flow(autostart_settings=True)

        def hide_avatar(self) -> None:
            self._save_position()
            self._bubble_manual_open = False
            self._bubble.hide()
            self.hide()
            self._update_toggle_action()

        def quit_application(self) -> None:
            self._allow_close = True
            self.close()
            QApplication.instance().quit()

        def _update_toggle_action(self) -> None:
            if self._tray is None:
                return
            self._toggle_avatar_action.setText("Скрыть Васю" if self.isVisible() else "Показать Васю")

        def _update_tray_tooltip(self) -> None:
            if self._tray is None:
                return
            self._tray.setToolTip(
                _tray_tooltip_text(
                    self._state,
                    thinking_seconds=int(time.monotonic() - self._state_since),
                    voice_health_hint=(
                        self._voice_health_hint()
                        if self._state.name == AssistantStateName.IDLE
                        else ""
                    ),
                )
            )

        def _open_settings_dialog(self, *, focus: str | None = None) -> None:
            self._settings_focus = focus
            dialog = SettingsDialog(self)
            if dialog.exec() == QDialog.DialogCode.Accepted:
                try:
                    dialog.apply()
                except Exception as exc:
                    log(f"Failed to apply settings: {exc}")
            self._settings_focus = None

        def _open_quick_commands(self) -> None:
            dialog = QuickCommandsDialog(self)
            dialog.exec()

        def _show_speed_diagnostics(self) -> None:
            snapshot = build_voice_health_snapshot(limit=24)
            report = build_voice_speed_report(limit=24)
            hints = build_voice_tuning_hints(limit=24)
            text = (
                f"{snapshot}\n\n"
                f"{report}\n\n"
                f"Рекомендации:\n{hints}"
            )
            QMessageBox.information(self, "Диагностика скорости", text)

        def _show_memory_center_status(self) -> None:
            try:
                status = get_memory_center_status()
                text = build_memory_center_summary(status)
            except Exception as exc:
                text = f"Не удалось прочитать Memory Center: {exc}"
            QMessageBox.information(self, "Memory Center", text)

        def _show_memory_center_recent(self) -> None:
            try:
                result = list_recent_memory_center(limit=8)
                text = build_memory_recent_summary(result)
            except Exception as exc:
                text = f"Не удалось прочитать последние записи: {exc}"
            QMessageBox.information(self, "Последнее в памяти", text)

        def _search_memory_center(self) -> None:
            query, accepted = QInputDialog.getText(
                self,
                "Поиск в памяти",
                "Что найти в Memory Center?",
            )
            normalized_query = " ".join(str(query or "").strip().split())
            if not accepted or not normalized_query:
                return
            try:
                result = search_memory_center(normalized_query, limit=8)
                text = build_memory_search_summary(result)
            except Exception as exc:
                text = f"Не удалось выполнить поиск: {exc}"
                QMessageBox.information(self, "Поиск в памяти", text)
                return
            QMessageBox.information(self, "Поиск в памяти", text)
            self._prompt_open_memory_search_result(result)

        def _prompt_open_memory_search_result(self, result: dict) -> None:
            actions = _memory_search_actions(result)
            if not actions:
                return

            labels = [action.label for action in actions]
            selected_label, accepted = QInputDialog.getItem(
                self,
                "Открыть результат",
                "Быстрое действие:",
                labels,
                0,
                False,
            )
            if not accepted:
                return

            action = _selected_memory_search_action(actions, str(selected_label))
            if action is None:
                return
            if action.kind == "file":
                self._open_memory_search_file(action.target)
            else:
                self._open_memory_search_url(action.target)

        def _open_memory_search_file(self, path: str) -> None:
            opened = QDesktopServices.openUrl(QUrl.fromLocalFile(path))
            if not opened:
                QMessageBox.information(
                    self,
                    "Поиск в памяти",
                    f"Не удалось открыть файл:\n{path}",
                )

        def _open_memory_search_url(self, url: str) -> None:
            opened = QDesktopServices.openUrl(QUrl(url))
            if not opened:
                QMessageBox.information(
                    self,
                    "Поиск в памяти",
                    f"Не удалось открыть URL:\n{url}",
                )

        def _open_or_build_latest_memory_digest(self) -> None:
            try:
                result = list_memory_daily_digests(limit=1)
                items = result.get("items")
                if isinstance(items, list) and items and isinstance(items[0], dict):
                    path = str(items[0].get("path") or "").strip()
                    if path:
                        self._open_memory_digest_path(path)
                        return
                digest_result = build_memory_daily_digest()
                digest_path = str(digest_result.get("path") or "").strip()
                self._open_memory_digest_path(digest_path)
            except Exception as exc:
                QMessageBox.information(
                    self,
                    "Memory digest",
                    f"Не удалось открыть дайджест: {exc}",
                )

        def _show_memory_center_digests(self) -> None:
            try:
                result = list_memory_daily_digests(limit=12)
                text = build_memory_digest_history_summary(result)
            except Exception as exc:
                text = f"Не удалось прочитать историю дайджестов: {exc}"
            QMessageBox.information(self, "История дайджестов", text)

        def _open_memory_digest_path(self, path: str) -> None:
            if not path:
                QMessageBox.information(
                    self,
                    "Memory digest",
                    "Не удалось определить путь к дайджесту.",
                )
                return
            opened = QDesktopServices.openUrl(QUrl.fromLocalFile(path))
            if not opened:
                QMessageBox.information(
                    self,
                    "Memory digest",
                    f"Не удалось открыть файл:\n{path}",
                )

        def _sync_memory_center_now(self) -> None:
            if self._interaction_lock.locked():
                QMessageBox.information(
                    self,
                    "Memory Center",
                    "Сначала дождись завершения текущего запроса.",
                )
                return

            assistant_state.set(AssistantStateName.THINKING, "Синхронизирую Memory Center...")

            def worker() -> None:
                try:
                    result = sync_memory_source("all", force=True)
                    ingested = int(result.get("ingested", 0))
                    ok = bool(result.get("ok"))
                    if ok:
                        successful = ", ".join(result.get("successful_sources", [])) or "нет новых источников"
                        errors = result.get("errors", [])
                        warning = f" Ошибки: {len(errors)}." if errors else ""
                        message = (
                            "Memory Center обновлен. "
                            f"Источники: {successful}. "
                            f"Добавлено/обновлено элементов: {ingested}.{warning}"
                        )
                    else:
                        errors = result.get("errors") or []
                        if errors:
                            details = "; ".join(
                                str(item.get("error") or item.get("source") or "unknown")
                                for item in errors[:3]
                                if isinstance(item, dict)
                            )
                        else:
                            details = str(result.get("error", "unknown error"))
                        message = f"Не удалось обновить Memory Center: {details}"
                except Exception as exc:
                    ok = False
                    message = f"Не удалось обновить Memory Center: {exc}"

                def finish() -> None:
                    assistant_state.set(
                        AssistantStateName.IDLE if ok else AssistantStateName.ERROR,
                        message,
                    )
                    QMessageBox.information(self, "Memory Center", message)

                QTimer.singleShot(0, finish)

            threading.Thread(target=worker, daemon=True).start()

        def _run_quick_mic_test(self) -> None:
            if self._interaction_lock.locked():
                QMessageBox.information(
                    self,
                    "Тест микрофона",
                    "Сначала дождись завершения текущего голосового запроса.",
                )
                return

            assistant_state.set(AssistantStateName.THINKING, "Проверяю микрофон...")

            def worker() -> None:
                ok, message = _run_mic_health_check(2.0)

                def finish() -> None:
                    assistant_state.set(
                        AssistantStateName.IDLE if ok else AssistantStateName.ERROR,
                        message,
                    )
                    QMessageBox.information(self, "Тест микрофона", message)

                QTimer.singleShot(0, finish)

            threading.Thread(target=worker, daemon=True).start()

        def _open_text_command_dialog(self) -> None:
            dialog = TextCommandDialog(self)
            if dialog.exec() != QDialog.DialogCode.Accepted:
                return
            command_text = dialog.command_text
            if not command_text:
                return
            self._start_text_command_thread(command_text)

        def _request_open_text_command_dialog(self) -> None:
            self._bridge.text_command_requested.emit()

        def _start_text_command_thread(self, command_text: str) -> None:
            if self._interaction_lock.locked():
                with self._text_command_control_lock:
                    cancel_event = self._text_command_cancel_event
                    decision = _text_command_decision(
                        interaction_locked=True,
                        has_cancel_event=cancel_event is not None,
                    )
                    if decision.queue_command:
                        self._queued_text_command = command_text
                    if decision.cancel_current and cancel_event is not None:
                        cancel_event.set()
                    if decision.stop_speaking:
                        stop_speaking()
                    if decision.action == "replace_current":
                        assistant_state.set(
                            decision.state_name,
                            decision.state_message,
                        )
                        return
                if decision.state_name is not None:
                    assistant_state.set(decision.state_name, decision.state_message)
                return

            def worker() -> None:
                cancel_event = threading.Event()
                with self._text_command_control_lock:
                    self._text_command_cancel_event = cancel_event
                with self._interaction_lock:
                    try:
                        assistant_state.set(
                            AssistantStateName.THINKING,
                            f"Разбираю текстовую команду: {command_text}",
                        )
                        streamed_response = ""
                        for event in run_text_pipeline(
                            command_text,
                            speak_response=True,
                            tts_backend_name="default",
                            speak_strategy="chunked",
                            should_stop=cancel_event.is_set,
                        ):
                            if event.stage == "intent_resolved":
                                assistant_state.set(
                                    AssistantStateName.THINKING,
                                    "Поняла задачу, формирую ответ...",
                                    activity="work",
                                )
                                continue
                            if event.stage == "pipeline_canceled":
                                break
                            if event.stage != "response_stream":
                                continue
                            chunk = str(event.data.get("text", "")).strip()
                            if not chunk:
                                continue
                            streamed_response = f"{streamed_response} {chunk}".strip()
                            assistant_state.set(AssistantStateName.SPEAKING, streamed_response)
                    except Exception as exc:
                        message = f"Не удалось обработать текстовую команду: {exc}"
                        assistant_state.set(AssistantStateName.ERROR, message)
                        speak("Не удалось обработать текстовую команду.")
                with self._text_command_control_lock:
                    self._text_command_cancel_event = None
                    queued_command = self._queued_text_command
                    self._queued_text_command = None
                assistant_state.set(AssistantStateName.IDLE)
                action = assistant_control.consume_action()
                if action == AssistantControlAction.EXIT:
                    self._bridge.exit_requested.emit()
                elif action == AssistantControlAction.OPEN_TEXT_COMMAND:
                    self._bridge.text_command_requested.emit()
                if queued_command:
                    QTimer.singleShot(0, lambda: self._start_text_command_thread(queued_command))

            threading.Thread(target=worker, daemon=True).start()

        def _maybe_run_onboarding(self) -> None:
            if self._first_run_done:
                return
            if self._start_hidden:
                self._first_run_pending = True
                self._widget_state["first_run_pending"] = True
                self._save_position()
                return
            self._run_onboarding_flow(autostart_settings=True)

        def _run_onboarding_flow(self, *, autostart_settings: bool) -> None:
            if self._first_run_done:
                return
            self._first_run_done = True
            self._widget_state["first_run_done"] = True
            self._widget_state["first_run_pending"] = False
            self._save_position()

            def show_onboarding():
                if not self.isVisible():
                    self.show_avatar()
                hotkey_hint = self._activation_hotkey or HOTKEY_COMBINATION
                text_hotkey_hint = self._text_hotkey or HOTKEY_TEXT_COMBINATION
                click_hint = (
                    "Клик по мне — задать вопрос текстом или голосом, правый клик — меню.\n"
                    if self._avatar_pack_pixel_art else
                    "Клик по мне — начать говорить, правый клик — меню.\n"
                )
                message = (
                    "Привет. Я Вася и я рядом.\n"
                    f"Горячая клавиша: {hotkey_hint}\n"
                    f"Текстовая клавиша: {text_hotkey_hint}\n"
                    f"{click_hint}"
                    "Скажи «пока», чтобы закрыть, или «замолчи», чтобы остановить речь.\n"
                    "Настройки — в меню, если нужно."
                )
                assistant_state.set(AssistantStateName.IDLE, message)
                self._update_bubble()
                def clear_onboarding():
                    current = assistant_state.get()
                    if current.name == AssistantStateName.IDLE and current.message == message:
                        assistant_state.set(AssistantStateName.IDLE)
                        self._update_bubble()
                QTimer.singleShot(8000, clear_onboarding)
                if autostart_settings:
                    QTimer.singleShot(800, self._open_onboarding_dialog)

            QTimer.singleShot(300, show_onboarding)

        def _open_onboarding_dialog(self) -> None:
            dialog = OnboardingDialog(self)
            dialog.exec()

        def _set_avatar_size(self, size: int) -> None:
            self._avatar_size = size
            self.setFixedSize(size, size)
            self._tray_icon_pixmap = self._build_tray_pixmap()
            if self._tray is not None:
                self._tray.setIcon(QIcon(self._tray_icon_pixmap))
            self.move(_clamp_to_visible_area(self.pos(), self.width(), self.height()))
            self._update_bubble_position()
            self._save_position()
            self.update()

        def _prompt_hotkey(self) -> None:
            text, accepted = QInputDialog.getText(
                self,
                "Горячая клавиша",
                "Введи сочетание в формате pynput:",
                text=self._activation_hotkey,
            )
            if not accepted or not text.strip():
                return

            new_hotkey = normalize_hotkey_combination(text)
            old_hotkey = self._activation_hotkey
            self._activation_hotkey = new_hotkey

            if self._hotkey_listener is not None:
                self._hotkey_listener.stop()
                self._hotkey_listener = None

            self._start_hotkey_listener()
            if self._hotkey_listener is None:
                self._activation_hotkey = old_hotkey
                self._start_hotkey_listener()
                return

            self._save_position()

        def _apply_hotkey(self, hotkey_text: str) -> None:
            new_hotkey = normalize_hotkey_combination(hotkey_text)
            old_hotkey = self._activation_hotkey
            self._activation_hotkey = new_hotkey

            if self._hotkey_listener is not None:
                self._hotkey_listener.stop()
                self._hotkey_listener = None

            self._start_hotkey_listener()
            if self._hotkey_listener is None:
                self._activation_hotkey = old_hotkey
                self._start_hotkey_listener()
                raise RuntimeError("Не удалось применить горячую клавишу.")

            self._save_position()

        def _apply_text_hotkey(self, hotkey_text: str) -> None:
            new_hotkey = normalize_hotkey_combination(hotkey_text)
            old_hotkey = self._text_hotkey
            self._text_hotkey = new_hotkey

            if self._hotkey_listener is not None:
                self._hotkey_listener.stop()
                self._hotkey_listener = None

            self._start_hotkey_listener()
            if self._hotkey_listener is None:
                self._text_hotkey = old_hotkey
                self._start_hotkey_listener()
                raise RuntimeError("Не удалось применить текстовую горячую клавишу.")

            self._save_position()

    def _load_widget_state() -> dict:
        return load_avatar_widget_state(AVATAR_STATE_FILE)

    def _load_saved_position() -> QPoint | None:
        saved_position = load_avatar_saved_position(AVATAR_STATE_FILE)
        if saved_position is None:
            return None
        x, y = saved_position
        return QPoint(x, y)

    def _widget_visible_on_start() -> bool:
        return avatar_visible_on_start(AVATAR_STATE_FILE)

    def _default_position(width: int, height: int) -> QPoint:
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return QPoint(100, 100)

        available = screen.availableGeometry()
        default_x = max(24, available.right() - width - 48)
        default_y = max(24, available.bottom() - height - 120)
        return QPoint(default_x, default_y)

    def _clamp_to_visible_area(position: QPoint, width: int, height: int) -> QPoint:
        return clamp_avatar_to_visible_area(
            position,
            width,
            height,
            screen_provider=QGuiApplication,
            point_factory=QPoint,
        )

    def _snap_to_nearest_edge(position: QPoint, width: int, height: int) -> QPoint:
        return snap_avatar_to_nearest_edge(
            position,
            width,
            height,
            screen_provider=QGuiApplication,
            point_factory=QPoint,
        )

    def _save_widget_state(payload: dict) -> None:
        save_avatar_widget_state(
            AVATAR_STATE_FILE,
            payload,
            on_error=lambda exc: log(f"Failed to save avatar widget state: {exc}"),
        )

    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    widget = AvatarWidget()
    if _widget_visible_on_start():
        widget.show()
    else:
        widget.hide()
    log("Avatar widget started")
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
