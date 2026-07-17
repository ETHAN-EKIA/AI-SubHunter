"""
任务列表面板 — 左侧边栏，展示任务队列卡片
"""
import os
import subprocess
import sys
import threading
import time

from PyQt6.QtCore import Qt, pyqtSignal, QTimer
from PyQt6.QtGui import QAction, QPixmap

from core.animation_manager import AnimationManager
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QFrame, QProgressBar, QMenu,
)

from config.models import Task
from config.constants import (
    TASK_STATUS_COLORS, TASK_STATUS_LABELS, CACHE_DIR,
)
from database.repo import get_all_tasks, get_segments, delete_task


class TaskCard(QFrame):
    """单个任务卡片"""

    activated = pyqtSignal(str)            # task_id — 点击卡片切换显示
    retry_requested = pyqtSignal(str)       # task_id
    delete_requested = pyqtSignal(str)      # task_id
    export_requested = pyqtSignal(str)      # task_id
    open_location_requested = pyqtSignal(str)  # task_id
    retranscribe_requested = pyqtSignal(str)   # task_id
    settings_requested = pyqtSignal(str)       # task_id
    resume_requested = pyqtSignal(str)         # task_id
    pause_requested = pyqtSignal(str)          # task_id
    transcribe_requested = pyqtSignal(str)     # task_id

    def __init__(self, task: Task, parent=None):
        super().__init__(parent)
        self.task = task
        self.setObjectName("taskCard")
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._setup_ui()
        self._apply_styles()
        # 进度速度推算
        self._last_progress = 0.0
        self._last_time = 0.0
        self._speed = 0.0
        self.update_status(task.status, task.progress, task.error_msg)
        # 点击整张卡片切换当前查看的任务
        self.mousePressEvent = lambda e: self.activated.emit(self.task.task_id)

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        # ===== Row 1: color bar + thumbnail + info =====
        row1 = QHBoxLayout()
        row1.setContentsMargins(8, 8, 8, 4)
        row1.setSpacing(8)

        # Color bar (left border indicator)
        self.color_bar = QFrame()
        self.color_bar.setFixedWidth(4)
        self.color_bar.setFixedHeight(64)
        self.color_bar.setObjectName("colorBar")

        # Thumbnail placeholder (real image or letter fallback)
        self.thumbnail = QLabel()
        self.thumbnail.setFixedSize(64, 64)
        self.thumbnail.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.thumbnail.setObjectName("thumbnail")
        self._thumbnail_loaded = False
        self._load_thumbnail()

        # Info column
        info_col = QVBoxLayout()
        info_col.setSpacing(2)

        self.filename_label = QLabel()
        self.filename_label.setObjectName("filename")
        fname = self.task.media.file_name if self.task.media and self.task.media.file_name else "未知文件"
        metrics = self.filename_label.fontMetrics()
        elided = metrics.elidedText(fname, Qt.TextElideMode.ElideRight, 200)
        self.filename_label.setText(elided)
        font_bold = self.filename_label.font()
        font_bold.setBold(True)
        self.filename_label.setFont(font_bold)

        self.meta_label = QLabel()
        self.meta_label.setObjectName("meta")
        duration = self.task.media.duration_str if self.task.media else ""
        size = self.task.media.size_str if self.task.media else ""
        meta_parts = [p for p in [duration, size] if p]
        self.meta_label.setText(" · ".join(meta_parts) if meta_parts else "")
        self.meta_label.setStyleSheet("color: #757575; font-size: 14px;")

        self.status_label = QLabel()
        self.status_label.setObjectName("statusText")
        self.status_label.setStyleSheet("font-size: 14px; font-weight: 500;")

        info_col.addWidget(self.filename_label)
        info_col.addWidget(self.meta_label)
        info_col.addWidget(self.status_label)

        row1.addWidget(self.color_bar)
        row1.addWidget(self.thumbnail)
        row1.addLayout(info_col)
        row1.addStretch()

        # ===== Row 2: Progress bar =====
        row2 = QVBoxLayout()
        row2.setContentsMargins(8, 0, 8, 2)
        row2.setSpacing(2)

        # Progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setObjectName("cardProgress")
        self.progress_bar.setFixedHeight(16)
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setFormat("%p%")
        row2.addWidget(self.progress_bar)

        # Speed + ETC
        self.speed_label = QLabel()
        self.speed_label.setObjectName("speedLabel")
        self.speed_label.setStyleSheet("color: #757575; font-size: 12px;")
        self.speed_label.setVisible(False)
        row2.addWidget(self.speed_label)

        # ===== Row 3: Error + actions =====
        row3 = QHBoxLayout()
        row3.setContentsMargins(8, 0, 8, 6)
        row3.setSpacing(6)

        self.error_label = QLabel()
        self.error_label.setObjectName("errorText")
        self.error_label.setStyleSheet("color: #EF5350; font-size: 14px;")
        self.error_label.setWordWrap(True)

        self.retry_btn = QPushButton("重试")
        self.retry_btn.setObjectName("ghost")
        self.retry_btn.setFixedHeight(24)
        self.retry_btn.setStyleSheet(
            "QPushButton { background: transparent; color: #EF5350; "
            "border: 1px solid #EF5350; border-radius: 4px; padding: 2px 10px; "
            "font-size: 14px; }"
            "QPushButton:hover { background: #FFEBEE; }"
        )
        self.retry_btn.clicked.connect(lambda: self.retry_requested.emit(self.task.task_id))

        self.pause_btn = QPushButton("暂停")
        self.pause_btn.setObjectName("ghost")
        self.pause_btn.setFixedHeight(24)
        self.pause_btn.setStyleSheet(
            "QPushButton { background: transparent; color: #FFA726; "
            "border: 1px solid #FFA726; border-radius: 4px; padding: 2px 10px; "
            "font-size: 14px; }"
            "QPushButton:hover { background: #FFF3E0; }"
        )
        self.pause_btn.clicked.connect(self._on_pause_clicked)

        self.start_btn = QPushButton("开始转写")
        self.start_btn.setObjectName("ghost")
        self.start_btn.setFixedHeight(24)
        self.start_btn.setStyleSheet(
            "QPushButton { background: #1565C0; color: white; "
            "border: none; border-radius: 4px; padding: 2px 10px; "
            "font-size: 14px; font-weight: bold; }"
            "QPushButton:hover { background: #0D47A1; }"
        )
        self.start_btn.clicked.connect(lambda: self.transcribe_requested.emit(self.task.task_id))

        self.delete_btn = QPushButton("删除")
        self.delete_btn.setObjectName("ghost")
        self.delete_btn.setFixedHeight(24)
        self.delete_btn.setStyleSheet(
            "QPushButton { background: transparent; color: #757575; "
            "border: 1px solid #BDBDBD; border-radius: 4px; padding: 2px 10px; "
            "font-size: 14px; }"
            "QPushButton:hover { background: #F5F5F5; color: #EF5350; border-color: #EF5350; }"
        )
        self.delete_btn.clicked.connect(lambda: self.delete_requested.emit(self.task.task_id))

        row3.addWidget(self.error_label, 1)
        row3.addWidget(self.pause_btn)
        row3.addWidget(self.retry_btn)
        row3.addWidget(self.start_btn)
        row3.addWidget(self.delete_btn)

        layout.addLayout(row1)
        layout.addLayout(row2)
        layout.addLayout(row3)

    def _apply_styles(self):
        self.setStyleSheet("""
            QFrame#taskCard {
                background: #FFFFFF;
                border: 1px solid #E0E0E0;
                border-radius: 8px;
                margin: 2px 4px;
            }
            QFrame#taskCard:hover {
                border: 1px solid #1565C0;
                background: #FAFAFA;
            }
            QFrame#colorBar {
                border-radius: 2px;
            }
            QLabel#thumbnail {
                background: #EEEEEE;
                border-radius: 8px;
                color: #616161;
            }
            QLabel#filename {
                font-size: 15px;
                color: #212121;
            }
            QProgressBar#cardProgress {
                background: #E0E0E0;
                border: none;
                border-radius: 8px;
                text-align: center;
                font-size: 11px;
                font-weight: 600;
                color: #FFFFFF;
            }
            QProgressBar#cardProgress::chunk {
                border-radius: 8px;
            }
        """)

    def update_status(self, status: str, progress: float, error: str = ""):
        """更新卡片状态显示"""
        color = TASK_STATUS_COLORS.get(status, "#9E9E9E")
        label = TASK_STATUS_LABELS.get(status, status)


        # Update color bar
        self.color_bar.setStyleSheet(
            f"QFrame#colorBar {{ background: {color}; border-radius: 2px; }}"
        )

        # Update progress bar chunk color
        if status in ("extracting", "transcribing"):
            # 彩色渐变进度条
            self.progress_bar.setStyleSheet(
                f"QProgressBar#cardProgress {{ background: #E0E0E0; border: none; border-radius: 8px; text-align: center; font-size: 11px; font-weight: 600; color: #FFFFFF; }}"
                f"QProgressBar#cardProgress::chunk {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #4CAF50, stop:0.5 #2196F3, stop:1 #9C27B0); border-radius: 8px; }}"
            )
        else:
            self.progress_bar.setStyleSheet(
                f"QProgressBar#cardProgress {{ background: #E0E0E0; border: none; border-radius: 8px; text-align: center; font-size: 11px; font-weight: 600; color: #FFFFFF; }}"
                f"QProgressBar#cardProgress::chunk {{ background: {color}; border-radius: 8px; }}"
            )

        # Update progress — 用 int 传给 QProgressBar
        pct = int(progress)
        self.progress_bar.setValue(pct)
        # 强制刷新百分比文字（QProgressBar 只会在 value 变化时重绘）
        if pct == 99 or pct == 100:
            self.progress_bar.setFormat("100%")

        # 速度推算（限 running 状态）
        now = time.time()
        if status in ("extracting", "transcribing") and progress > self._last_progress:
            dt = now - self._last_time
            dp = progress - self._last_progress
            if dt > 1.0 and dp > 0:
                self._speed = dp / dt  # %/s
                remain = (100 - progress) / self._speed if self._speed > 0 else 0
                speed_str = f"{self._speed:.1f}%/s"
                if remain > 0:
                    rm, rs = divmod(int(remain), 60)
                    self.speed_label.setText(
                        f"速度: {speed_str}  ·  剩余: {rm:02d}:{rs:02d}"
                    )
                else:
                    self.speed_label.setText(f"速度: {speed_str}")
                self.speed_label.setVisible(True)
            self._last_progress = progress
            self._last_time = now
        elif status in ("extracting", "transcribing"):
            self._last_time = now
        elif pct >= 100 or status in ("done", "failed", "cancelled"):
            self.progress_bar.setValue(100)
            self.progress_bar.setFormat("100%")
            self.speed_label.setVisible(False)

        # Update status text
        self.status_label.setText(label)
        self.status_label.setStyleSheet(f"color: {color}; font-size: 14px; font-weight: 500;")

        # 任务完成时查询发言人数量，更新 meta_label
        if status == "done":
            self.progress_bar.setValue(100)
            self._update_speaker_count()

        # Show/hide error
        if status == "failed" and error:
            self.error_label.setText(error)
            self.error_label.setVisible(True)
            self.retry_btn.setVisible(True)
        else:
            self.error_label.setVisible(False)
            self.retry_btn.setVisible(False)

        # 排队中 → 显示"开始转写"按钮
        self.start_btn.setVisible(status == "queued")

        # 暂停/恢复按钮：执行中显示"暂停"，暂停中显示"恢复"，其他状态隐藏
        self._update_pause_btn(status)

    def _update_pause_btn(self, status: str):
        self.pause_btn.setVisible(status in {"extracting", "transcribing", "paused"})
        if status == "paused":
            self.pause_btn.setText("恢复")
            self.pause_btn.setStyleSheet(
                "QPushButton { background: transparent; color: #66BB6A; "
                "border: 1px solid #66BB6A; border-radius: 4px; padding: 2px 10px; "
                "font-size: 14px; }"
                "QPushButton:hover { background: #E8F5E9; }"
            )
        else:
            self.pause_btn.setText("暂停")
            self.pause_btn.setStyleSheet(
                "QPushButton { background: transparent; color: #FFA726; "
                "border: 1px solid #FFA726; border-radius: 4px; padding: 2px 10px; "
                "font-size: 14px; }"
                "QPushButton:hover { background: #FFF3E0; }"
            )

    def _on_pause_clicked(self):
        if self.task.status == "paused":
            self.resume_requested.emit(self.task.task_id)
        else:
            self.pause_requested.emit(self.task.task_id)

        AnimationManager.instance().scale_tap(self)

    def _update_speaker_count(self):
        """从数据库查询发言人数量并更新 meta_label"""
        try:
            segments = get_segments(self.task.task_id)
            speakers = set(s.speaker for s in segments if s.speaker)
            if speakers:
                duration = self.task.media.duration_str if self.task.media else ""
                size = self.task.media.size_str if self.task.media else ""
                meta_parts = [p for p in [duration, size] if p]
                base = " · ".join(meta_parts) if meta_parts else ""
                self.meta_label.setText(f"{base} · {len(speakers)}人")
        except Exception:
            pass

    def _load_thumbnail(self):
        """从视频提取缩略图或从缓存加载，异步加载"""
        font = self.thumbnail.font()
        font.setPointSize(18)
        font.setBold(True)
        self.thumbnail.setFont(font)
        letter = (
            self.task.media.file_name[0].upper()
            if self.task.media and self.task.media.file_name
            else "?"
        )
        self.thumbnail.setText(letter)

        video_path = self.task.media.file_path if self.task.media else ""
        task_id = self.task.task_id
        if not video_path or not task_id:
            return

        thumb_path = self._get_thumb_path(task_id)
        if os.path.exists(thumb_path):
            self._set_thumbnail_pixmap(thumb_path)
            return

        thread = threading.Thread(
            target=self._extract_thumbnail_thread,
            args=(video_path, task_id),
            daemon=True,
        )
        thread.start()

    @staticmethod
    def _get_thumb_path(task_id: str) -> str:
        thumb_dir = CACHE_DIR / "thumbnails"
        return str(thumb_dir / f"{task_id}.jpg")

    def _extract_thumbnail_thread(self, video_path: str, task_id: str):
        """后台线程提取缩略图"""
        from utils.ffmpeg import find_ffmpeg
        ffmpeg = find_ffmpeg()
        if not ffmpeg:
            return
        thumb_path = self._get_thumb_path(task_id)
        thumb_dir = os.path.dirname(thumb_path)
        os.makedirs(thumb_dir, exist_ok=True)
        try:
            result = subprocess.run(
                [ffmpeg, '-i', video_path, '-ss', '00:00:05',
                 '-vframes', '1', '-s', '160x90', thumb_path, '-y'],
                capture_output=True, timeout=30,
            )
            if result.returncode == 0 and os.path.exists(thumb_path):
                QTimer.singleShot(0, lambda: self._set_thumbnail_pixmap(thumb_path))
        except Exception:
            pass

    def _set_thumbnail_pixmap(self, thumb_path: str):
        """主线程设置缩略图"""
        if not os.path.exists(thumb_path):
            return
        pixmap = QPixmap(thumb_path)
        if not pixmap.isNull():
            scaled = pixmap.scaled(
                64, 64, Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            self.thumbnail.setPixmap(scaled)
            self.thumbnail.setText("")

    def contextMenuEvent(self, event):
        """右键上下文菜单"""
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background: #FFFFFF;
                border: 1px solid #E0E0E0;
                border-radius: 6px;
                padding: 4px;
            }
            QMenu::item {
                padding: 6px 24px;
                border-radius: 4px;
                font-size: 15px;
            }
            QMenu::item:selected {
                background: #E3F2FD;
                color: #1565C0;
            }
            QMenu::separator {
                height: 1px;
                background: #E0E0E0;
                margin: 4px 8px;
            }
        """)

        act_open_location = QAction("打开文件位置", self)
        act_open_location.triggered.connect(
            lambda: self.open_location_requested.emit(self.task.task_id)
        )
        menu.addAction(act_open_location)

        act_preview = QAction("预览视频", self)
        act_preview.triggered.connect(
            lambda: self.open_location_requested.emit(self.task.task_id)
        )
        menu.addAction(act_preview)

        act_retranscribe = QAction("重新转写", self)
        act_retranscribe.triggered.connect(
            lambda: self.retranscribe_requested.emit(self.task.task_id)
        )
        menu.addAction(act_retranscribe)

        menu.addSeparator()

        act_settings = QAction("转写参数配置", self)
        act_settings.triggered.connect(
            lambda: self.settings_requested.emit(self.task.task_id)
        )
        menu.addAction(act_settings)

        menu.addSeparator()

        act_delete = QAction("删除任务", self)
        act_delete.triggered.connect(
            lambda: self.delete_requested.emit(self.task.task_id)
        )
        menu.addAction(act_delete)

        if self.task.status == "paused":
            act_resume = QAction("恢复", self)
            act_resume.triggered.connect(
                lambda: self.resume_requested.emit(self.task.task_id)
            )
            menu.addAction(act_resume)

        if self.task.status == "done":
            menu.addSeparator()
            act_export = QAction("单独导出", self)
            act_export.triggered.connect(
                lambda: self.export_requested.emit(self.task.task_id)
            )
            menu.addAction(act_export)

        menu.exec(event.globalPos())


class TaskPanel(QWidget):
    """左侧任务列表面板"""

    retry_requested = pyqtSignal(str)
    delete_requested = pyqtSignal(str)
    export_requested = pyqtSignal(str)
    card_activated = pyqtSignal(str)          # 点击卡片切换
    history_task_selected = pyqtSignal(str)   # task_id loaded from history
    batch_export_requested = pyqtSignal()
    clear_all_requested = pyqtSignal()
    retry_all_failed = pyqtSignal()
    settings_requested = pyqtSignal(str)       # task_id
    resume_requested = pyqtSignal(str)         # task_id
    pause_requested = pyqtSignal(str)          # task_id
    transcribe_requested = pyqtSignal(str)     # task_id
    all_cleared = pyqtSignal()                  # all task cards removed

    def __init__(self, parent=None):
        super().__init__(parent)
        self._cards: dict[str, TaskCard] = {}
        self._history_expanded = False
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # ===== Header =====
        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(12, 12, 12, 4)

        title_label = QLabel("任务队列")
        title_label.setStyleSheet("font-size: 18px; font-weight: bold; color: #212121;")

        self.badge = QLabel("0")
        self.badge.setFixedSize(20, 20)
        self.badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.badge.setStyleSheet(
            "background: #1565C0; color: white; border-radius: 10px; "
            "font-size: 13px; font-weight: bold;"
        )

        header_layout.addWidget(title_label)
        header_layout.addWidget(self.badge)
        header_layout.addStretch()

        # ===== Quick actions =====
        actions_layout = QHBoxLayout()
        actions_layout.setContentsMargins(12, 4, 12, 4)
        actions_layout.setSpacing(6)

        self.batch_export_btn = QPushButton("批量导出")
        self.batch_export_btn.setObjectName("ghost")
        self.batch_export_btn.setFixedHeight(26)
        self.batch_export_btn.setStyleSheet(
            "QPushButton { background: transparent; color: #1565C0; "
            "border: 1px solid #1565C0; border-radius: 4px; padding: 2px 10px; "
            "font-size: 14px; }"
            "QPushButton:hover { background: #E3F2FD; }"
        )
        self.batch_export_btn.clicked.connect(self.batch_export_requested.emit)

        self.retry_failed_btn = QPushButton("重试失败任务")
        self.retry_failed_btn.setObjectName("ghost")
        self.retry_failed_btn.setFixedHeight(26)
        self.retry_failed_btn.setStyleSheet(
            "QPushButton { background: transparent; color: #FFA726; "
            "border: 1px solid #FFA726; border-radius: 4px; padding: 2px 10px; "
            "font-size: 14px; }"
            "QPushButton:hover { background: #FFF3E0; }"
        )
        self.retry_failed_btn.clicked.connect(self.retry_all_failed.emit)

        self.clear_all_btn = QPushButton("清空全部")
        self.clear_all_btn.setObjectName("ghost")
        self.clear_all_btn.setFixedHeight(26)
        self.clear_all_btn.setStyleSheet(
            "QPushButton { background: transparent; color: #757575; "
            "border: 1px solid #BDBDBD; border-radius: 4px; padding: 2px 6px; "
            "font-size: 14px; }"
            "QPushButton:hover { background: #F5F5F5; color: #EF5350; border-color: #EF5350; }"
        )
        self.clear_all_btn.clicked.connect(self.clear_all_requested.emit)

        actions_layout.addWidget(self.batch_export_btn)
        actions_layout.addWidget(self.retry_failed_btn)
        actions_layout.addWidget(self.clear_all_btn)
        actions_layout.addStretch()

        # ===== Scroll area for task cards =====
        self.scroll_content = QWidget()
        self.scroll_layout = QVBoxLayout(self.scroll_content)
        self.scroll_layout.setContentsMargins(4, 4, 4, 4)
        self.scroll_layout.setSpacing(6)
        self.scroll_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidget(self.scroll_content)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll_area.setStyleSheet("""
            QScrollArea { background: transparent; border: none; }
            QScrollBar:vertical {
                background: transparent; width: 6px; margin: 0;
            }
            QScrollBar::handle:vertical {
                background: #BDBDBD; border-radius: 3px; min-height: 30px;
            }
            QScrollBar::handle:vertical:hover { background: #9E9E9E; }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
        """)

        # ===== History section =====
        self.history_frame = QFrame()
        self.history_frame.setObjectName("historyFrame")
        self.history_frame.setStyleSheet(
            "QFrame#historyFrame { border: none; border-top: 1px solid #E0E0E0; }"
        )
        self.history_frame.setMaximumHeight(300)
        history_layout = QVBoxLayout(self.history_frame)
        history_layout.setContentsMargins(12, 4, 12, 8)
        history_layout.setSpacing(2)

        self.history_header = QLabel("▶ 历史记录")
        self.history_header.setCursor(Qt.CursorShape.PointingHandCursor)
        self.history_header.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.history_header.setStyleSheet(
            "font-size: 15px; color: #757575; padding: 6px 0;"
        )
        self.history_header.mousePressEvent = lambda e: self._toggle_history()
        self.history_header.keyPressEvent = lambda e: (
            self._toggle_history()
            if e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Space)
            else QLabel.keyPressEvent(self.history_header, e)
        )

        self.history_content = QVBoxLayout()
        self.history_content.setSpacing(1)

        history_layout.addWidget(self.history_header)
        history_layout.addLayout(self.history_content)

        # ===== Assemble layout =====
        layout.addLayout(header_layout)
        layout.addLayout(actions_layout)
        layout.addWidget(self.scroll_area, 1)
        layout.addWidget(self.history_frame)

    def _toggle_history(self):
        """展开/收起历史记录"""
        self._history_expanded = not self._history_expanded
        if self._history_expanded:
            self.history_header.setText("▼ 历史记录")
            self._load_history()
        else:
            self.history_header.setText("▶ 历史记录")
            self._clear_history_items()

    def _load_history(self):
        """从数据库加载历史记录"""
        self._clear_history_items()
        try:
            tasks = get_all_tasks(limit=50)
        except Exception:
            return
        for t in tasks:
            item = self._create_history_item(t)
            self.history_content.addWidget(item)

    def _clear_history_items(self):
        """清除历史记录列表中的项目"""
        while self.history_content.count():
            item = self.history_content.takeAt(0)
            if item and item.widget():
                item.widget().deleteLater()

    def _create_history_item(self, task: Task) -> QFrame:
        """创建单条历史记录行"""
        frame = QFrame()
        frame.setCursor(Qt.CursorShape.PointingHandCursor)
        frame.setStyleSheet(
            "QFrame:hover { background: #F5F5F5; border-radius: 4px; }"
        )
        layout = QHBoxLayout(frame)
        layout.setContentsMargins(4, 3, 4, 3)
        layout.setSpacing(6)

        # Status dot
        dot = QLabel("●")
        color = TASK_STATUS_COLORS.get(task.status, "#9E9E9E")
        dot.setStyleSheet(f"color: {color}; font-size: 11px;")

        # Filename
        fname = task.media.file_name if task.media and task.media.file_name else "未知文件"
        name_label = QLabel(fname)
        name_label.setStyleSheet("font-size: 14px; color: #424242;")
        metrics = name_label.fontMetrics()
        name_label.setText(metrics.elidedText(fname, Qt.TextElideMode.ElideRight, 160))

        # Date
        date_label = QLabel(task.created_at[:10] if task.created_at else "")
        date_label.setStyleSheet("font-size: 13px; color: #9E9E9E;")

        layout.addWidget(dot)
        layout.addWidget(name_label, 1)
        layout.addWidget(date_label)

        frame.mousePressEvent = lambda e, tid=task.task_id: self._on_history_click(tid)
        return frame

    def _on_history_click(self, task_id: str):
        """点击历史记录项目"""
        self.history_task_selected.emit(task_id)

    # ===== Public API =====

    def add_task_card(self, task: Task):
        """添加新任务卡片"""
        if task.task_id in self._cards:
            return
        card = TaskCard(task)
        card.activated.connect(self.card_activated.emit)
        card.retry_requested.connect(self.retry_requested.emit)
        card.delete_requested.connect(self._on_card_delete)
        card.export_requested.connect(self.export_requested.emit)
        card.open_location_requested.connect(self._open_file_location)
        card.retranscribe_requested.connect(self.retry_requested.emit)
        card.settings_requested.connect(self.settings_requested.emit)
        card.resume_requested.connect(self.resume_requested.emit)
        card.pause_requested.connect(self.pause_requested.emit)
        card.transcribe_requested.connect(self.transcribe_requested.emit)
        self._cards[task.task_id] = card
        self.scroll_layout.insertWidget(0, card)
        self._update_badge()
        card.setVisible(True)
        card.update()

    def update_task_card(self, task: Task):
        """更新已有任务卡片的状态"""
        card = self._cards.get(task.task_id)
        if card:
            card.task = task
            card.update_status(task.status, task.progress, task.error_msg)
            self._update_badge()

    def update_task_progress(self, task_id: str, progress: float):
        """仅更新任务卡片的进度值"""
        card = self._cards.get(task_id)
        if card:
            card.progress_bar.setValue(int(progress))

    def remove_task_card(self, task_id: str):
        """移除任务卡片"""
        card = self._cards.pop(task_id, None)
        if card:
            self.scroll_layout.removeWidget(card)
            card.deleteLater()
            self._update_badge()
        if not self._cards:
            self.all_cleared.emit()

    def clear_all(self):
        """清空所有任务卡片"""
        for task_id in list(self._cards.keys()):
            self.remove_task_card(task_id)
        self._update_badge()

    def _on_card_delete(self, task_id: str):
        """卡片删除处理"""
        self.remove_task_card(task_id)
        self.delete_requested.emit(task_id)

    def _open_file_location(self, task_id: str):
        """打开文件所在位置（系统文件管理器）"""
        card = self._cards.get(task_id)
        if not card or not card.task.media:
            return
        file_path = card.task.media.file_path
        if not file_path:
            return
        try:
            if os.name == 'nt':  # Windows
                subprocess.run(['explorer', '/select,', os.path.normpath(file_path)])
            elif sys.platform == 'darwin':  # macOS
                subprocess.run(['open', '-R', file_path])
            else:  # Linux
                subprocess.run(['xdg-open', os.path.dirname(file_path)])
        except Exception:
            pass

    def get_active_tasks(self) -> list:
        """返回当前队列中所有 Task 对象（不含历史）"""
        return [card.task for card in self._cards.values()]

    def _update_badge(self):
        """更新任务数量徽章 + 重试失败按钮可见性"""
        count = len(self._cards)
        self.badge.setText(str(count))
        self.badge.setVisible(count > 0)

        # 检查是否有失败任务
        has_failed = any(
            card.task.status == "failed" for card in self._cards.values()
        )
        self.retry_failed_btn.setVisible(has_failed)
