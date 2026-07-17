"""
AI SubHunter 主窗口 — 三栏布局 + 底部导出栏 + 顶部工具栏
"""
import json
import os
from typing import Optional, List

from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QSplitter, QStackedWidget,
    QApplication, QMessageBox
)
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QDragEnterEvent, QDropEvent, QFontDatabase, QIcon, QResizeEvent

# UI components — 开发阶段可能尚未实现
try:
    from ui.toolbar import Toolbar
except ImportError:
    Toolbar = None

try:
    from ui.task_panel import TaskPanel
except ImportError:
    TaskPanel = None

try:
    from ui.dropzone import DropZone
except ImportError:
    DropZone = None

try:
    from ui.player import VideoPlayer
except ImportError:
    VideoPlayer = None

try:
    from ui.editor import EditorPanel
except ImportError:
    EditorPanel = None

try:
    from ui.export_bar import ExportBar
except ImportError:
    ExportBar = None

# Core 模块
try:
    from core.task_engine import TaskEngine
except ImportError:
    TaskEngine = None

try:
    from core.loader import FileLoader
except ImportError:
    FileLoader = None

try:
    from core.exporter import Exporter
except ImportError:
    Exporter = None

try:
    from core.subtitle_embed import SubtitleEmbedder, AudioExporter
except ImportError:
    SubtitleEmbedder = None
    AudioExporter = None

try:
    from core.term_lib import TerminologyLibrary
except ImportError:
    TerminologyLibrary = None

# 已存在的模块
from ui.styles import get_theme, generate_qss, get_theme_names, is_theme_allowed
from ui.dialogs import (
    SettingsDialog, AboutDialog, FirstRunDialog, UpgradeDialog,
    LicenseActivationDialog, CacheCleanupDialog, ExportHistoryDialog,
)
from ui.cloud_config_panel import CloudConfigPanel

from core.animation_manager import AnimationManager

from core.auth_control import AuthManager

from config.constants import (
    APP_DISPLAY_NAME, TASK_STATUS_DONE, TASK_STATUS_FAILED,
    TASK_STATUS_EXTRACTING, TASK_STATUS_TRANSCRIBING,
    WHISPER_MODELS, DEFAULT_MODEL,
    DEFAULT_LANGUAGE, SUPPORTED_VIDEO_EXTENSIONS_SET, CACHE_DIR, TEMP_DIR,
    ASSETS_DIR, EXPORT_FORMATS, FONTS_DIR,
)
from config.models import Task, TaskConfig, MediaInfo, ExportConfig
from config.defaults import AppDefaults

import database.repo as repo
import database.schema as schema
import utils.helpers as helpers


class MainWindow(QMainWindow):
    """应用主窗口 — 三栏布局 + 底部导出栏 + 顶部工具栏"""

    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_DISPLAY_NAME)
        self.setWindowIcon(QIcon(str(ASSETS_DIR / "logo.ico")))
        self.setAcceptDrops(True)

        self._current_task: Optional[Task] = None
        self._edit_mode: str = "剪辑模式"

        # 初始化数据库
        self._init_database()

        # 初始化授权管理器
        self.auth_manager = AuthManager()
        self.auth_manager.load_auth()
        self.auth_manager.license_changed.connect(self._apply_feature_gating)
        if hasattr(self.auth_manager, 'online_verify_failed'):
            self.auth_manager.online_verify_failed.connect(self._on_verify_failed)

        # 构建 UI
        self._load_custom_fonts()
        self._build_ui()

        # 连接信号
        self._wire_signals()

        # 加载设置（先恢复保存的工具栏状态，再让 gating 覆盖）
        self._load_settings()
        self._apply_feature_gating()

        # 首次运行引导
        self._show_first_run()

    def center_and_resize(self):
        """窗口取屏幕一半大小并居中"""
        # 清除布局强制的最小尺寸约束
        self.setMinimumSize(0, 0)
        screen = QApplication.primaryScreen()
        if screen:
            geom = screen.size()
            w = geom.width() // 2
            h = geom.height() // 2
            x = (geom.width() - w) // 2
            y = (geom.height() - h) // 2
            self.setGeometry(x, y, w, h)

    def _load_custom_fonts(self):
        """加载自定义字体（思源黑体、JetBrains Mono）。"""
        font_files = [
            FONTS_DIR / "SourceHanSansSC-Regular.otf",
            FONTS_DIR / "JetBrainsMono-Regular.ttf",
        ]
        for path in font_files:
            if not path.exists():
                continue
            try:
                font_id = QFontDatabase.addApplicationFont(str(path))
                if font_id < 0:
                    print(f"  字体加载失败: {path.name}")
            except Exception as exc:
                print(f"  字体加载异常: {path.name} - {exc}")

    # ------------------------------------------------------------------
    # UI 构建
    # ------------------------------------------------------------------

    def _build_ui(self):
        """构建完整的 UI 布局"""
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # 工具栏
        self.toolbar = Toolbar() if Toolbar is not None else None
        if self.toolbar:
            layout.addWidget(self.toolbar)

        # 中间三栏 — 固定宽度布局，禁止拖动
        from PyQt6.QtWidgets import QHBoxLayout
        center_hbox = QHBoxLayout()
        center_hbox.setContentsMargins(0, 0, 0, 0)
        center_hbox.setSpacing(0)

        # 左侧：任务面板
        self.task_panel = TaskPanel() if TaskPanel is not None else None
        if self.task_panel:
            self.task_panel.setObjectName("taskPanel")
            self.task_panel.setFixedWidth(345)
            center_hbox.addWidget(self.task_panel)

        # 中央：使用 QStackedWidget 在拖拽区和播放器之间切换
        center_widget = QWidget()
        center_widget.setObjectName("centerPanel")
        center_layout = QVBoxLayout(center_widget)
        center_layout.setContentsMargins(0, 0, 0, 0)
        center_layout.setSpacing(0)

        self.center_stack = QStackedWidget()

        self.dropzone = DropZone() if DropZone is not None else None
        if self.dropzone:
            self.center_stack.addWidget(self.dropzone)  # index 0

        self.player = VideoPlayer() if VideoPlayer is not None else None
        if self.player:
            self.center_stack.addWidget(self.player)  # index 1

        self.center_stack.setCurrentIndex(0)  # 初始显示拖拽区
        center_layout.addWidget(self.center_stack, stretch=1)

        center_hbox.addWidget(center_widget, stretch=1)

        # 右侧：编辑器面板
        self.editor = EditorPanel() if EditorPanel is not None else None
        if self.editor:
            self.editor.setObjectName("editorPanel")
            self.editor.setMinimumWidth(280)
            self.editor.setFixedWidth(1350)
            center_hbox.addWidget(self.editor)

        layout.addLayout(center_hbox, stretch=1)

        # 底部：导出栏
        self.export_bar = ExportBar() if ExportBar is not None else None
        if self.export_bar:
            self.export_bar.setFixedHeight(280)
            layout.addWidget(self.export_bar)

        # 引擎
        self.task_engine = TaskEngine() if TaskEngine is not None else None
        # 注册到 QApplication 以便 clean_cache 查找正在运行的任务
        app = QApplication.instance()
        if app is not None:
            app._task_engine = self.task_engine
        self.loader = FileLoader() if FileLoader is not None else None
        self.exporter = Exporter() if Exporter is not None else None

        # 用授权限制更新引擎参数
        if self.task_engine and hasattr(self.auth_manager, 'get_current_tier'):
            tier = self.auth_manager.get_current_tier()
            self.task_engine.max_concurrent = tier.max_concurrent
            self.task_engine.max_file_size = tier.max_file_size

        # 更新 Loader 的文件大小限制
        if self.loader and hasattr(self.auth_manager, 'get_current_tier'):
            tier = self.auth_manager.get_current_tier()
            self.loader._max_file_size = tier.max_file_size

        # 媒体后处理
        self.subtitle_embedder = (
            SubtitleEmbedder() if SubtitleEmbedder is not None else None
        )
        self.audio_exporter = (
            AudioExporter() if AudioExporter is not None else None
        )

        # 行业术语库
        self.term_lib = (
            TerminologyLibrary() if TerminologyLibrary is not None else None
        )

        # 授权：更新工具栏显示
        if self.toolbar and hasattr(self.toolbar, 'set_pro_status'):
            self.toolbar.set_pro_status(self.auth_manager.get_license_info()["is_pro"])

    # ------------------------------------------------------------------
    # 信号连接
    # ------------------------------------------------------------------

    def _wire_signals(self):
        """连接所有模块信号"""
        # --- toolbar → config ---
        if self.toolbar:
            if hasattr(self.toolbar, 'model_changed'):
                self.toolbar.model_changed.connect(self._on_model_changed)
            if hasattr(self.toolbar, 'gpu_toggled'):
                self.toolbar.gpu_toggled.connect(self._on_gpu_toggled)
            if hasattr(self.toolbar, 'language_changed'):
                self.toolbar.language_changed.connect(self._on_language_changed)
            if hasattr(self.toolbar, 'noise_level_changed'):
                self.toolbar.noise_level_changed.connect(self._on_noise_level_changed)
            if hasattr(self.toolbar, 'bgm_toggled'):
                self.toolbar.bgm_toggled.connect(self._on_bgm_toggled)
            if hasattr(self.toolbar, 'filler_filter_toggled'):
                self.toolbar.filler_filter_toggled.connect(self._on_filler_filter_toggled)
            if hasattr(self.toolbar, 'diarize_toggled'):
                self.toolbar.diarize_toggled.connect(self._on_diarize_toggled)
            if hasattr(self.toolbar, 'max_speakers_changed'):
                self.toolbar.max_speakers_changed.connect(self._on_max_speakers_changed)
            if hasattr(self.toolbar, 'cache_clean_requested'):
                self.toolbar.cache_clean_requested.connect(self._on_cache_clean_requested)
            if hasattr(self.toolbar, 'export_history_requested'):
                self.toolbar.export_history_requested.connect(
                    self._on_export_history_requested
                )
            if hasattr(self.toolbar, 'upgrade_requested'):
                self.toolbar.upgrade_requested.connect(
                    self._on_upgrade_requested
                )
            if hasattr(self.toolbar, 'settings_requested'):
                self.toolbar.settings_requested.connect(
                    self._on_settings_requested
                )
            if hasattr(self.toolbar, 'cloud_config_requested'):
                self.toolbar.cloud_config_requested.connect(
                    self._on_cloud_config_requested
                )
            if hasattr(self.toolbar, 'edit_mode_changed'):
                self.toolbar.edit_mode_changed.connect(
                    self._on_edit_mode_changed
                )
            if hasattr(self.toolbar, 'mode_changed'):
                self.toolbar.mode_changed.connect(self._on_mode_changed)
        if self.dropzone:
            if hasattr(self.dropzone, 'files_dropped'):
                self.dropzone.files_dropped.connect(self._on_files_dropped)
            if hasattr(self.dropzone, 'url_submitted'):
                self.dropzone.url_submitted.connect(self._on_url_submitted)

        # --- task_engine → UI ---
        if self.task_engine:
            if hasattr(self.task_engine, 'task_status_changed'):
                self.task_engine.task_status_changed.connect(
                    self._on_task_status_changed
                )
            if hasattr(self.task_engine, 'task_progress'):
                self.task_engine.task_progress.connect(
                    self._on_task_progress
                )
            if hasattr(self.task_engine, 'task_rejected'):
                self.task_engine.task_rejected.connect(
                    self._on_task_rejected
                )
            if hasattr(self.task_engine, 'task_added'):
                self.task_engine.task_added.connect(self._on_task_added)
            if hasattr(self.task_engine, 'all_completed'):
                self.task_engine.all_completed.connect(self._on_all_completed)
            if hasattr(self.task_engine, 'task_warning'):
                self.task_engine.task_warning.connect(self._on_task_warning)

        # --- editor → DB/player ---
        if self.editor:
            if hasattr(self.editor, 'segment_edited'):
                self.editor.segment_edited.connect(self._on_segment_edited)
            if hasattr(self.editor, 'segment_clicked'):
                self.editor.segment_clicked.connect(self._on_segment_clicked)
            if hasattr(self.editor, 'audio_track_changed'):
                self.editor.audio_track_changed.connect(self._on_audio_track_changed)

        # --- task_panel → task_engine ---
        if self.task_panel:
            if hasattr(self.task_panel, 'batch_export_requested'):
                self.task_panel.batch_export_requested.connect(
                    self._on_batch_export
                )
            if hasattr(self.task_panel, 'clear_all_requested'):
                self.task_panel.clear_all_requested.connect(
                    self._on_clear_all
                )
            if hasattr(self.task_panel, 'retry_all_failed'):
                self.task_panel.retry_all_failed.connect(
                    self._on_retry_all_failed
                )
            if hasattr(self.task_panel, 'retry_requested'):
                self.task_panel.retry_requested.connect(self._on_task_retry)
            if hasattr(self.task_panel, 'delete_requested'):
                self.task_panel.delete_requested.connect(self._on_task_delete)
            if hasattr(self.task_panel, 'all_cleared'):
                self.task_panel.all_cleared.connect(self._on_all_cleared)
            if hasattr(self.task_panel, 'export_requested'):
                self.task_panel.export_requested.connect(self._on_task_export)
            if hasattr(self.task_panel, 'history_task_selected'):
                self.task_panel.history_task_selected.connect(self._on_history_task_selected)
            if hasattr(self.task_panel, 'card_activated'):
                self.task_panel.card_activated.connect(self._on_card_activated)
            if hasattr(self.task_panel, 'resume_requested'):
                self.task_panel.resume_requested.connect(self._on_task_resume)
            if hasattr(self.task_panel, 'pause_requested'):
                self.task_panel.pause_requested.connect(self._on_task_pause)
            if hasattr(self.task_panel, 'transcribe_requested'):
                self.task_panel.transcribe_requested.connect(self._on_task_start)

        # --- player → editor ---
        if self.player:
            if hasattr(self.player, 'position_changed'):
                self.player.position_changed.connect(
                    self._on_player_position_changed
                )

        # --- export_bar → exporter ---
        if self.export_bar:
            if hasattr(self.export_bar, 'export_requested'):
                self.export_bar.export_requested.connect(
                    self._on_export_requested
                )

    # ------------------------------------------------------------------
    # 拖放处理 — MainWindow 接收拖放，转发到 DropZone
    # ------------------------------------------------------------------

    def dragEnterEvent(self, event: QDragEnterEvent):
        """转发拖入事件到 DropZone"""
        if self.dropzone and hasattr(self.dropzone, 'dragEnterEvent'):
            self.dropzone.dragEnterEvent(event)
        else:
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent):
        """转发放下事件到 DropZone"""
        if self.dropzone and hasattr(self.dropzone, 'dropEvent'):
            self.dropzone.dropEvent(event)
        else:
            event.ignore()

    # ------------------------------------------------------------------
    # 信号处理槽
    # ------------------------------------------------------------------

    def _on_model_changed(self, model: str):
        repo.set_config('model_size', model)
        self._save_toolbar_defaults()

    def _on_gpu_toggled(self, enabled: bool):
        repo.set_config('enable_gpu', str(enabled))
        self._save_toolbar_defaults()

    def _on_language_changed(self, lang: str):
        repo.set_config('language', lang)
        self._save_toolbar_defaults()

    def _on_noise_level_changed(self, level: str):
        repo.set_config('noise_level', level)
        self._save_toolbar_defaults()

    def _on_bgm_toggled(self, enabled: bool):
        repo.set_config('reduce_bgm', str(enabled))
        self._save_toolbar_defaults()

    def _on_filler_filter_toggled(self, enabled: bool):
        repo.set_config('enable_filler_filter', str(enabled))
        self._save_toolbar_defaults()

    def _on_diarize_toggled(self, enabled: bool):
        repo.set_config('enable_diarize', str(enabled))
        self._save_toolbar_defaults()

    def _on_max_speakers_changed(self, value: int):
        repo.set_config('max_speakers', str(value))
        self._save_toolbar_defaults()

    def _on_edit_mode_changed(self, mode: str):
        """切换剪辑模式/办公文稿模式"""
        self._edit_mode = mode
        repo.set_config('edit_mode', mode)

        # QSplitter 已替换为 QHBoxLayout，宽度固定，不做比例调整
        # 仅更新 export_bar 格式组显示

        # 更新 export_bar 格式组显示
        if self.export_bar and hasattr(self.export_bar, 'set_mode'):
            self.export_bar.set_mode(mode)

    def _on_files_dropped(self, paths: List[str]):
        """处理拖入的文件列表"""
        # 检查 torch 可用性，如果离线不可用且未切换到云端，给出提示
        try:
            from core.torch_check import check_torch_available
            torch_check = check_torch_available()
            _torch_ok = torch_check.get("ok", False)
        except ImportError:
            _torch_ok = True

        if not _torch_ok:
            transcribe_mode = repo.get_config('transcribe_mode', 'offline')
            if transcribe_mode != 'cloud':
                reply = QMessageBox.warning(
                    self, "转写引擎不可用",
                    "离线语音识别引擎(torch)加载失败，无法执行转写。\n\n"
                    "请选择以下方式之一继续:\n"
                    "1. 在工具栏切换到「云端加速」模式并配置 API Key\n"
                    "2. 忽略此警告继续（但离线转写会失败）\n\n"
                    "是否继续添加任务？",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )
                if reply != QMessageBox.StandardButton.Yes:
                    return

        # 展开目录：递归收集其中的视频文件
        expanded: List[str] = []
        for path in paths:
            if os.path.isdir(path):
                for root, _dirs, files in os.walk(path):
                    for f in files:
                        ext = os.path.splitext(f)[1].lower()
                        if ext in SUPPORTED_VIDEO_EXTENSIONS_SET:
                            expanded.append(os.path.join(root, f))
            else:
                expanded.append(path)

        first_path = None
        for path in expanded:
            media = None
            if self.loader and hasattr(self.loader, 'validate_file'):
                try:
                    media = self.loader.validate_file(path)
                except Exception:
                    pass
            if media is None or media.error:
                media = MediaInfo(
                    file_path=path,
                    file_name=os.path.basename(path),
                )

            config = self._get_default_config()
            task = Task(media=media, config=config)
            if self.task_engine:
                self.task_engine.add_task(task)

            if first_path is None:
                first_path = path

        # 加载第一个视频到播放器并切换到播放器视图
        if first_path and self.player and hasattr(self.player, 'load_video'):
            self.player.load_video(first_path)

        if self.center_stack is not None:
            self.center_stack.setCurrentIndex(1)

    def _on_url_submitted(self, url: str):
        """处理提交的在线视频 URL"""
        if self.dropzone and hasattr(self.dropzone, 'set_loading'):
            self.dropzone.set_loading("正在下载...", 0)

        from utils.async_task import WorkerThread

        class DownloadWorker(WorkerThread):
            def __init__(self, url):
                super().__init__()
                self.url = url

            def work(self):
                from utils.ytdlp import download_video
                return download_video(self.url)

        self._download_worker = DownloadWorker(url)
        self._download_worker.finished.connect(self._on_download_finished)
        self._download_worker.error.connect(self._on_download_error)
        self._download_worker.start()

    def _on_download_finished(self, file_path: str):
        """下载完成回调"""
        if self.dropzone and hasattr(self.dropzone, 'set_idle'):
            self.dropzone.set_idle()

        if not file_path or not os.path.exists(file_path):
            return

        media = None
        if self.loader and hasattr(self.loader, 'validate_file'):
            try:
                media = self.loader.validate_file(file_path)
            except Exception:
                pass
        if media is None or media.error:
            media = MediaInfo(
                file_path=file_path,
                file_name=os.path.basename(file_path),
            )

        config = self._get_default_config()
        task = Task(media=media, config=config)
        if self.task_engine:
            self.task_engine.add_task(task)
        if self.task_panel:
            self.task_panel.add_task_card(task)

        # 设置当前任务，确保删除能复位中间区域
        self._current_task = task
        if self.player and hasattr(self.player, 'load_video'):
            self.player.load_video(file_path)
        if self.center_stack is not None:
            self.center_stack.setCurrentIndex(1)

    def _on_download_error(self, error_msg: str):
        """下载失败回调"""
        if self.dropzone and hasattr(self.dropzone, 'set_idle'):
            self.dropzone.set_idle()
        QMessageBox.warning(self, "下载失败", str(error_msg))

    def _on_task_rejected(self, task_id: str, reason: str):
        """任务被拒绝（如文件过大）"""
        QMessageBox.warning(self, "任务被拒绝", reason)

    def _on_task_warning(self, task_id: str, message: str):
        """非致命任务警告（如云端降级到离线）"""
        QMessageBox.warning(self, "任务警告", message)

    def _on_verify_failed(self, message: str):
        """授权在线验证失败提示"""
        QMessageBox.critical(self, "授权验证失败", message)

    def _on_card_activated(self, task_id: str):
        """点击任务卡片切换显示"""
        self._on_history_task_selected(task_id)

    def _on_batch_export(self):
        """批量导出所有已完成任务"""
        from PyQt6.QtCore import QTimer
        QTimer.singleShot(50, self._do_batch_export)

    def _do_batch_export(self):
        """批量导出对话框 + 执行"""
        from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout,
            QDialogButtonBox, QCheckBox, QComboBox, QLabel, QPushButton,
            QFileDialog, QGroupBox, QListWidget, QMessageBox)
        from PyQt6.QtCore import Qt
        from config.constants import EXPORT_FORMATS, EXPORT_FORMAT_GROUPS

        if self.exporter is None:
            QMessageBox.information(self, "提示", "导出模块未加载"); return
        if self.task_panel is None or not hasattr(self.task_panel, 'get_active_tasks'):
            QMessageBox.information(self, "提示", "任务面板未加载"); return
        done = [t for t in self.task_panel.get_active_tasks() if t.status == "done"]
        if not done:
            QMessageBox.information(self, "提示", "没有已完成的任务"); return

        # ── 弹窗选任务/格式/范围/目录 ──
        dlg = QDialog(self)
        dlg.setWindowTitle("批量导出")
        dlg.setMinimumWidth(640)
        vl = QVBoxLayout(dlg)

        # 任务选择列表
        vl.addWidget(QLabel("选择要导出的任务（勾选）："))
        task_list = QListWidget()
        task_list.setMinimumHeight(min(len(done) * 36 + 8, 300))
        task_checks = {}
        for t in done:
            fname = t.media.file_name if t.media and t.media.file_name else t.task_id[:12]
            item_cls = type('', (), {})()
            item_cls.text = fname
            from PyQt6.QtWidgets import QListWidgetItem
            lwi = QListWidgetItem(f"☐ {fname}")
            lwi.setFlags(lwi.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            lwi.setCheckState(Qt.CheckState.Checked)
            task_list.addItem(lwi)
            task_checks[t.task_id] = (lwi, t)
        # 全选/取消按钮
        sel_row = QHBoxLayout()
        def check_all(cs):
            for lwi, _ in task_checks.values():
                lwi.setCheckState(Qt.CheckState.Checked if cs else Qt.CheckState.Unchecked)
        sel_row.addWidget(QPushButton("全选", clicked=lambda: check_all(True)))
        sel_row.addWidget(QPushButton("取消全选", clicked=lambda: check_all(False)))
        sel_row.addStretch()
        vl.addWidget(task_list)
        vl.addLayout(sel_row)

        # 格式选择
        groups = {}
        for k, m in EXPORT_FORMATS.items():
            groups.setdefault(m["group"], []).append(k)
        checks = {}
        for gkey, fmts in groups.items():
            gb = QGroupBox(EXPORT_FORMAT_GROUPS.get(gkey, gkey))
            gl = QHBoxLayout(gb)
            for f in fmts:
                cb = QCheckBox(EXPORT_FORMATS[f]["label"])
                cb.setChecked(True); checks[f] = cb; gl.addWidget(cb)
            vl.addWidget(gb)

        hr = QHBoxLayout()
        hr.addWidget(QLabel("导出范围："))
        rc = QComboBox()
        rc.addItems(["全文", "选中片段", "仅字幕"])
        hr.addWidget(rc); hr.addStretch()
        vl.addLayout(hr)

        hr2 = QHBoxLayout()
        hr2.addWidget(QLabel("输出目录："))
        dir_lbl = QLabel("(未选择)")
        def pick():
            d = QFileDialog.getExistingDirectory(dlg, "选择导出文件夹")
            if d: dir_lbl.setText(d)
        pb = QPushButton("选择文件夹"); pb.clicked.connect(pick)
        hr2.addWidget(dir_lbl, 1); hr2.addWidget(pb)
        vl.addLayout(hr2)

        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(dlg.accept); btns.rejected.connect(dlg.reject)
        vl.addWidget(btns)

        if dlg.exec() != QDialog.DialogCode.Accepted:
            return

        # 收集勾选的任务
        sel_tasks = [t for tid, (lwi, t) in task_checks.items()
                     if lwi.checkState() == Qt.CheckState.Checked]
        if not sel_tasks:
            QMessageBox.information(self, "提示", "请选择至少一个任务"); return

        sel = [k for k, cb in checks.items() if cb.isChecked()]
        if not sel:
            QMessageBox.information(self, "提示", "请选择至少一种格式"); return
        od = dir_lbl.text()
        if not od or od == "(未选择)":
            QMessageBox.information(self, "提示", "请选择输出目录"); return

        allowed = self.auth_manager.get_current_tier().allowed_formats
        if allowed is not None:
            sel = [f for f in sel if f in allowed]
        range_map = {"全文": "all", "选中片段": "selected", "仅字幕": "subtitle"}

        # ── 收集数据（每任务独立目录避免覆盖）──
        items = []
        for t in sel_tasks:
            segs = repo.get_segments(t.task_id)
            if not segs: continue
            if self.term_lib and sel:
                segs = self.term_lib.apply_to_segments(list(segs))
            fname = t.media.file_name if t.media and t.media.file_name else t.task_id[:12]
            safe_name = helpers.sanitize_filename(fname)[:60]
            task_dir = os.path.join(od, f"{safe_name}_{t.task_id[:8]}")
            task_cfg = ExportConfig(
                formats=list(sel), output_dir=task_dir,
                naming_rule="{video_name}_{date}",
                export_range=range_map.get(rc.currentText(), "all"),
                include_timestamp=True, include_speaker=True,
            )
            items.append((t.task_id, segs, task_cfg, fname))
        if not items:
            QMessageBox.information(self, "提示", "所有任务均无段落数据"); return

        # ── 串行导出（单任务失败继续下一个）──
        from utils.async_task import WorkerThread
        class BWorker(WorkerThread):
            def __init__(self, exporter, items, allowed):
                super().__init__()
                self.exporter = exporter; self.items = items; self.allowed = allowed
            def work(self):
                count = 0
                for tid, segs, cfg, _ in self.items:
                    try:
                        self.exporter.export_all(tid, segs, cfg, allowed_formats=self.allowed)
                        count += 1
                    except Exception:
                        import traceback
                        self.exporter.export_error.emit(tid, traceback.format_exc()[:500])
                return count

        self._bw = BWorker(self.exporter, items, allowed)
        self._bw.finished.connect(lambda cnt: QMessageBox.information(self, "批量导出", f"完成，共处理 {cnt}/{len(items)} 个任务"))
        self._bw.error.connect(lambda e: QMessageBox.critical(self, "导出错误", str(e)[:500]))
        self._bw.start()

    def _on_clear_all(self):
        """清空所有任务"""
        if self.task_panel:
            self.task_panel.clear_all()
        self._current_task = None
        if self.player and hasattr(self.player, 'clear_video'):
            self.player.clear_video()
        if self.editor and hasattr(self.editor, 'load_segments'):
            self.editor.load_segments([], "")
        if self.dropzone and hasattr(self.dropzone, 'set_idle'):
            self.dropzone.set_idle()
        if self.center_stack is not None:
            self.center_stack.setCurrentIndex(0)

    def _on_retry_all_failed(self):
        """重试所有失败任务"""
        if self.task_engine and hasattr(self.task_engine, 'retry_all_failed'):
            self.task_engine.retry_all_failed()

    def _on_task_retry(self, task_id: str):
        """重试单个任务"""
        if self.task_engine and hasattr(self.task_engine, 'retry_task'):
            self.task_engine.retry_task(task_id)

    def _on_task_delete(self, task_id: str):
        """删除单个任务"""
        if self.task_engine and hasattr(self.task_engine, 'remove_task'):
            self.task_engine.remove_task(task_id)
        if self.task_panel and hasattr(self.task_panel, 'remove_task_card'):
            self.task_panel.remove_task_card(task_id)

        # 如果删除的是当前显示的任务，清理播放器和编辑器
        if self._current_task and self._current_task.task_id == task_id:
            self._current_task = None
            if self.player and hasattr(self.player, 'clear_video'):
                self.player.clear_video()
            if self.editor and hasattr(self.editor, 'load_segments'):
                self.editor.load_segments([], "")

    def _on_all_cleared(self):
        """所有任务卡片被移除时复位中间区域"""
        self._current_task = None
        if self.player and hasattr(self.player, 'clear_video'):
            self.player.clear_video()
        if self.editor and hasattr(self.editor, 'load_segments'):
            self.editor.load_segments([], "")
        if self.dropzone and hasattr(self.dropzone, 'set_idle'):
            self.dropzone.set_idle()
        if self.center_stack is not None:
            self.center_stack.setCurrentIndex(0)

    def _on_task_export(self, task_id: str):
        """导出单个任务（从历史任务卡片点击导出按钮时触发）"""
        task = repo.get_task(task_id)
        if task and self.export_bar:
            segments = repo.get_segments(task_id)
            task.segments = segments
            self._current_task = task
            if segments:
                self.export_bar.set_preview_segments(segments)

    def _on_history_task_selected(self, task_id: str):
        """加载历史任务到编辑器"""
        task = repo.get_task(task_id)
        if task:
            segments = repo.get_segments(task_id)
            task.segments = segments
            self._current_task = task
            if self.editor and hasattr(self.editor, 'load_segments'):
                self.editor.load_segments(segments, task_id)
            if task.media and task.media.file_path and self.player and hasattr(self.player, 'load_video'):
                self.player.load_video(task.media.file_path)

    def _on_task_added(self, task_id: str):
        """新任务加入队列"""
        task = repo.get_task(task_id)
        if task and self.task_panel and hasattr(self.task_panel, 'add_task_card'):
            self.task_panel.add_task_card(task)

    def _on_all_completed(self):
        """全部任务完成"""
        if self.toolbar and hasattr(self.toolbar, 'set_model'):
            settings = getattr(self.toolbar, 'get_settings', None)
            model = "small"
            if callable(settings):
                model = settings().get("model", "small")
            self.toolbar.set_model(model)
        # Brief UI feedback that all tasks completed
        if self.toolbar:
            AnimationManager.instance().scale_tap(self.toolbar)

    def _on_mode_changed(self, mode: str):
        """模式切换 — 保存到数据库"""
        if self.export_bar and hasattr(self.export_bar, 'set_mode'):
            self.export_bar.set_mode(mode)
        repo.set_config('transcribe_mode', mode)

    def _on_task_status_changed(self, task_id: str, status: str):
        """任务状态变化 — 更新面板 + 加载完成的任务到编辑器"""
        try:
            from utils.debug_log import debug
        except ImportError:
            pass
        else:
            debug(f"_on_task_status_changed: task={task_id}, status={status}")
        if self.task_panel:
            task = repo.get_task(task_id)
            if task:
                self.task_panel.update_task_card(task)

        # 显示/隐藏模型加载状态
        if self.toolbar and hasattr(self.toolbar, 'show_model_status'):
            if status == TASK_STATUS_TRANSCRIBING:
                self.toolbar.show_model_status(True, "正在加载模型...")
            elif status in (TASK_STATUS_DONE, TASK_STATUS_FAILED):
                self.toolbar.show_model_status(False)

        if status == TASK_STATUS_DONE and self.editor:
            # 优先从内存读取（避免 WAL 跨线程可见性问题）
            task = self.task_engine.completed.get(task_id) if self.task_engine else None
            if task is None:
                task = repo.get_task(task_id)
            if task:
                if not task.segments:
                    task.segments = repo.get_segments(task_id)
                try:
                    from utils.debug_log import debug
                except ImportError:
                    pass
                else:
                    debug(f"DONE handler: segments from memory={len(task.segments)}, editor.has_load_segments={hasattr(self.editor, 'load_segments')}")
                self._current_task = task
                if hasattr(self.editor, 'load_segments'):
                    self.editor.load_segments(task.segments, task_id)
                # 传递音频轨道信息（多音轨视频）
                if hasattr(self.editor, 'set_audio_tracks'):
                    audio_streams = getattr(task.media, 'audio_streams', [])
                    if audio_streams:
                        self.editor.set_audio_tracks(task_id, audio_streams)
                # 传递段落标记到播放器进度条
                if self.player and hasattr(self.player, 'set_segment_marks'):
                    self.player.set_segment_marks(task.segments)
                # 传递段落到导出栏预览
                if self.export_bar and hasattr(self.export_bar, 'set_preview_segments'):
                    self.export_bar.set_preview_segments(task.segments)
                if self.export_bar and hasattr(self.export_bar, 'set_source_file'):
                    self.export_bar.set_source_file(task.media.file_path if task.media else "")

        # 进度条显示：开始提取或转写时显示，完成/失败时自动隐藏
        if self.player and hasattr(self.player, 'set_transcribe_progress'):
            if status in (TASK_STATUS_EXTRACTING, TASK_STATUS_TRANSCRIBING):
                self.player.set_transcribe_progress(1)  # 1% to make bar visible immediately
            elif status in (TASK_STATUS_DONE, TASK_STATUS_FAILED):
                self.player.set_transcribe_progress(100)

    def _on_task_progress(self, task_id: str, progress: float):
        """更新任务进度"""
        if int(progress) % 10 == 0 or progress >= 100:
            print(f"DEBUG progress: task={task_id}, progress={progress:.1f}")
        if self.task_panel:
            self.task_panel.update_task_progress(task_id, progress)
        if self.player:
            self.player.set_transcribe_progress(progress)

    def _on_segment_edited(self, task_id: str, segment_index: int):
        """段落编辑 — 保存到数据库"""
        if self._current_task and self._current_task.task_id == task_id:
            repo.save_segments(task_id, self._current_task.segments)

    def _on_player_position_changed(self, position: float):
        """播放器位置变化 — 同步编辑器高亮"""
        if self.editor and hasattr(self.editor, 'highlight_segment'):
            self.editor.highlight_segment(position)

    def _on_segment_clicked(self, task_id: str, segment_index: int):
        """点击段落 -> 播放器跳转"""
        if self._current_task and self._current_task.task_id == task_id:
            segments = self._current_task.segments
            if 0 <= segment_index < len(segments):
                seg = segments[segment_index]
                if self.player and hasattr(self.player, 'seek'):
                    self.player.seek(seg.start)

    def _on_audio_track_changed(self, task_id: str, stream_index: int):
        """用户切换音轨 — 重新提取音频"""
        repo.set_config(f"stream_index_{task_id}", str(stream_index))
        self.task_engine.retry_task(task_id)

    def _on_task_resume(self, task_id: str):
        """恢复暂停的任务"""
        if self.task_engine and hasattr(self.task_engine, 'resume_task'):
            self.task_engine.resume_task(task_id)

    def _on_task_pause(self, task_id: str):
        """暂停正在执行的任务"""
        if self.task_engine and hasattr(self.task_engine, 'pause_task'):
            self.task_engine.pause_task(task_id)

    def _on_task_start(self, task_id: str):
        """手动开始一个排队中的任务"""
        print(f"DEBUG _on_task_start: task_id={task_id}, engine={self.task_engine is not None}")
        if self.task_engine and hasattr(self.task_engine, 'start_task'):
            self.task_engine.start_task(task_id)

    def _on_export_requested(self, export_config):
        """导出请求 — 在后台线程执行导出，完成后执行媒体后处理"""
        try:
            from utils.debug_log import debug as dlog
        except ImportError:
            dlog = None
        if dlog:
            dlog(f"_on_export_requested: _current_task={self._current_task.task_id if self._current_task else 'None'}")

        if not self._current_task:
            QMessageBox.warning(self, "提示", "请先完成一个转写任务")
            return

        if self.exporter is None:
            QMessageBox.warning(self, "提示", "导出模块未加载")
            return

        segments = self._current_task.segments
        task = self._current_task
        video_path = task.media.file_path if task.media else ""

        # 应用术语库替换
        if self.term_lib and export_config.formats:
            segments = self.term_lib.apply_to_segments(list(segments))

        from utils.async_task import WorkerThread

        class ExportWorker(WorkerThread):
            def __init__(self, exporter, task_id, segments, config, allowed_formats):
                super().__init__()
                self.exporter = exporter
                self.task_id = task_id
                self.segments = segments
                self.config = config
                self.allowed_formats = allowed_formats

            def work(self):
                print(f"DEBUG ExportWorker.work: formats={self.config.formats}, allowed={self.allowed_formats}, segments={len(self.segments)}, outdir={self.config.output_dir}", flush=True)
                self.exporter.export_progress.connect(lambda tid, pct: self.progress.emit(pct))
                self.exporter.export_all(
                    self.task_id, self.segments, self.config,
                    allowed_formats=self.allowed_formats,
                )
                return True

        # 获取当前 tier 允许的导出格式做二次验证
        allowed_formats = self.auth_manager.get_current_tier().allowed_formats
        print(f"DEBUG _on_export_requested: formats={export_config.formats}, allowed={allowed_formats}, outdir={export_config.output_dir}, segments={len(segments)}", flush=True)
        self._export_worker = ExportWorker(self.exporter, task.task_id, segments, export_config,
                                           allowed_formats)
        if self.export_bar:
            self._export_worker.progress.connect(
                lambda p: self.export_bar.set_progress(p)
            )
            self._export_worker.finished.connect(
                lambda: self._on_export_done(export_config, video_path)
            )
            self._export_worker.error.connect(
                lambda err: self._on_export_error(err)
            )
        self._export_worker.start()

    def _on_export_done(self, export_config, video_path):
        """导出完成后 — 执行媒体后处理（字幕回嵌 + 音频导出）"""
        if self.export_bar:
            self.export_bar.set_progress(100, "导出完成，正在后处理...")

        pending = []
        if export_config.embed_subtitles and self.subtitle_embedder:
            pending.append(("embed",))
        if export_config.export_audio and self.audio_exporter:
            pending.append(("audio", export_config.audio_format))

        if not pending:
            if self.export_bar:
                file_count = len(export_config.formats)
                self.export_bar.export_completed(
                    file_count=file_count,
                    output_dir=export_config.output_dir,
                )
            self._show_export_completed(export_config.output_dir)
            return

        self._run_post_processing(export_config, video_path, pending)

    def _run_post_processing(self, export_config, video_path, pending):
        """串行执行后处理任务（字幕回嵌 / 音频导出）"""
        task_id = self._current_task.task_id if self._current_task else "export"
        segments = self._current_task.segments if self._current_task else []

        from utils.async_task import WorkerThread

        class PostProcessWorker(WorkerThread):
            def __init__(self, export_config, video_path, segments, pending,
                         subtitle_embedder, audio_exporter):
                super().__init__()
                self.export_config = export_config
                self.video_path = video_path
                self.segments = segments
                self.pending = pending
                self.subtitle_embedder = subtitle_embedder
                self.audio_exporter = audio_exporter
                self.results = []

            def work(self):
                output_dir = self.export_config.output_dir
                for item in self.pending:
                    if item[0] == "embed":
                        self.progress.emit(50.0)
                        path = self.subtitle_embedder.embed_subtitles(
                            task_id, self.video_path,
                            self.segments, self.export_config,
                        )
                        self.results.append(("字幕回嵌", path))
                    elif item[0] == "audio":
                        self.progress.emit(50.0)
                        fmt = item[1]
                        path = self.audio_exporter.export_audio(
                            task_id, self.video_path, output_dir, fmt,
                        )
                        self.results.append(("音频导出", path))
                self.progress.emit(100.0)
                return self.results

        self._post_process_worker = PostProcessWorker(
            export_config, video_path, segments, pending,
            self.subtitle_embedder, self.audio_exporter,
        )

        if self.export_bar:
            self._post_process_worker.progress.connect(
                lambda p: self.export_bar.set_progress(p, "后处理中...")
            )
            self._post_process_worker.finished.connect(
                lambda results: self._on_post_process_done(results, export_config.output_dir)
            )
            self._post_process_worker.error.connect(
                lambda err: self._on_export_error(err)
            )
        self._post_process_worker.start()

    def _on_post_process_done(self, results, output_dir):
        """后处理完成"""
        if self.export_bar:
            file_count = len(results)
            self.export_bar.export_completed(file_count=file_count, output_dir=output_dir)
        self._show_export_completed(output_dir)

    def _show_export_completed(self, output_dir):
        """显示导出完成消息 + 打开文件夹按钮（保留 _open_dir_btn 行为以兼容现有代码）"""
        if self.export_bar and hasattr(self.export_bar, '_open_dir_btn'):
            def open_dir():
                try:
                    if sys.platform == 'win32':
                        os.startfile(output_dir)
                    elif sys.platform == 'darwin':
                        subprocess.run(['open', output_dir])
                    else:
                        subprocess.run(['xdg-open', output_dir])
                except Exception:
                    pass
            try:
                self.export_bar._open_dir_btn.clicked.disconnect()
            except TypeError:
                pass
            self.export_bar._open_dir_btn.clicked.connect(lambda: open_dir())

    def _on_export_error(self, error_msg: str):
        """导出失败处理"""
        if self.export_bar:
            self.export_bar.reset()
        QMessageBox.warning(self, "导出失败", f"导出过程出错:\n{error_msg}")

    # ------------------------------------------------------------------
    # 自适应布局
    # ------------------------------------------------------------------

    def resizeEvent(self, event: QResizeEvent):
        """窗口大小变化时自适应布局"""
        super().resizeEvent(event)

        width = self.width()

        if not self.editor:
            return

        # 窄窗口 (< 900px): 折叠 AI 面板
        if width < 900:
            if hasattr(self.editor, '_ai_panel'):
                self.editor._ai_panel.setVisible(False)
        else:
            if hasattr(self.editor, '_ai_panel'):
                self.editor._ai_panel.setVisible(
                    getattr(self.editor, '_ai_expanded', False)
                )

        # 极窄 (< 540px): 隐藏任务面板
        if self.task_panel:
            if width < 540:
                self.task_panel.setVisible(False)
            else:
                self.task_panel.setVisible(True)

        # 宽屏 (> 1400px): 全部展开
        if width > 1400:
            if hasattr(self.editor, '_ai_panel'):
                if getattr(self.editor, '_ai_expanded', False):
                    self.editor._ai_panel.setVisible(True)
        else:
            if hasattr(self.editor, '_ai_panel'):
                # 只有在手动展开过时才恢复
                if getattr(self.editor, '_ai_expanded', False) and width >= 900:
                    self.editor._ai_panel.setVisible(True)

    # ------------------------------------------------------------------
    # 缓存清理
    # ------------------------------------------------------------------


    def _on_cache_clean_requested(self):
        """工具栏清理缓存按钮 — 弹出 CacheCleanupDialog"""
        dlg = CacheCleanupDialog(self)
        dlg.exec()

    def _on_export_history_requested(self):
        """工具栏导出历史按钮 — 弹出 ExportHistoryDialog"""
        dlg = ExportHistoryDialog(self)
        dlg.exec()

    # ------------------------------------------------------------------
    # 授权管理
    # ------------------------------------------------------------------

    def _on_settings_requested(self):
        """打开设置对话框"""
        dlg = SettingsDialog(self)
        dlg.set_auth_manager(self.auth_manager)
        if dlg.exec():
            settings = dlg.get_settings()
            # 应用主题
            theme = settings.get('theme', AppDefaults.theme)
            if is_theme_allowed(theme, self.auth_manager.get_license_info()["is_pro"]):
                self._apply_theme(theme)
                repo.set_config('theme', theme)
            # 保存其他设置
            repo.set_config('model_size', settings.get('model_size', DEFAULT_MODEL))
            repo.set_config('language', settings.get('language', DEFAULT_LANGUAGE))
            repo.set_config('enable_gpu', str(settings.get('enable_gpu', False)))
            repo.set_config('max_concurrent', str(settings.get('max_concurrent', 2)))

    def _on_upgrade_requested(self):
        """打开付费订阅弹窗（买断 + 云端时长）"""
        from ui.pay_popup import PayPopup
        dlg = PayPopup(self)
        dlg.exec()
        # 对话框关闭后重新应用门控
        self._apply_feature_gating()

    # ------------------------------------------------------------------
    # 云端ASR配置
    # ------------------------------------------------------------------

    def _on_cloud_config_requested(self):
        """打开云端ASR配置面板（浮动抽屉）"""
        if hasattr(self, '_cloud_panel') and self._cloud_panel is not None:
            self._cloud_panel.deleteLater()
        self._cloud_panel = CloudConfigPanel(self)
        self._cloud_panel.show()

    def _apply_feature_gating(self):
        """根据当前授权状态启用/禁用受限功能"""
        auth = self.auth_manager
        is_pro = auth.get_license_info()["is_pro"]
        tier = auth.get_current_tier()

        # 0. 更新引擎限制
        if self.task_engine:
            self.task_engine.max_concurrent = tier.max_concurrent
            self.task_engine.max_file_size = tier.max_file_size

        # 0b. Loader 文件大小限制
        if self.loader:
            self.loader._max_file_size = tier.max_file_size

        # 1. 工具栏 — pro 状态显示
        if self.toolbar and hasattr(self.toolbar, 'set_pro_status'):
            self.toolbar.set_pro_status(is_pro)

        # 2. GPU 开关 — 免费版禁用
        if self.toolbar and hasattr(self.toolbar, 'set_gpu_allowed'):
            self.toolbar.set_gpu_allowed(is_pro)
            # paidFeature 金色边框
            if hasattr(self.toolbar, 'gpu_check'):
                self._set_paid_feature(self.toolbar.gpu_check, not is_pro)

        # 3. 模型选择 — 免费版只能 tiny/base
        if self.toolbar and hasattr(self.toolbar, 'model_combo'):
            combo = self.toolbar.model_combo
            if is_pro:
                combo.setEnabled(True)
                combo.setToolTip("")
            else:
                combo.setEnabled(True)  # 仍然可切换，但只限于允许的模型
                for i in range(combo.count()):
                    model_key = combo.itemData(i)
                    if model_key not in ("tiny", "base"):
                        combo.setItemData(i, "在专业版中可用", Qt.ItemDataRole.ToolTipRole)
                    else:
                        combo.setItemData(i, "", Qt.ItemDataRole.ToolTipRole)

        # 4. 云端模式 — 付费功能
        if self.toolbar and hasattr(self.toolbar, 'mode_combo'):
            self._set_paid_feature(self.toolbar.mode_combo, not is_pro)
            if not is_pro:
                self.toolbar.mode_combo.setToolTip("🔒 云端模式需要升级专业版")

        # 4b. 说话人分离 — 免费版禁用
        if self.toolbar and hasattr(self.toolbar, '_diarize_cb'):
            is_diarize_allowed = auth.is_feature_allowed("diarize")
            self.toolbar._diarize_cb.setEnabled(is_diarize_allowed)
            self.toolbar._diarize_cb.setToolTip(
                "" if is_diarize_allowed else "🔒 升级专业版解锁说话人分离"
            )
            if not is_diarize_allowed:
                self.toolbar._diarize_cb.setChecked(False)
            # 说话人数量 spin — 免费版固定2且禁用
            if hasattr(self.toolbar, '_max_speakers_spin'):
                self.toolbar._max_speakers_spin.setEnabled(
                    is_diarize_allowed and self.toolbar._diarize_cb.isChecked()
                )

        # 5. 编辑器 AI 工具 + paidFeature 边框
        if self.editor:
            self._gate_editor_ai(is_pro)
            # 传递授权状态给编辑器（用于发言人管理/拆分合并门控）
            if hasattr(self.editor, 'set_is_pro'):
                self.editor.set_is_pro(is_pro)
            # 编辑器 speaker rename, split/merge 按钮
            if hasattr(self.editor, 'ai_toggle'):
                self._set_paid_feature(self.editor.ai_toggle, not is_pro)
            for btn_attr in ('summary_btn', 'keywords_btn', 'outline_btn'):
                btn = getattr(self.editor, btn_attr, None)
                if btn:
                    self._set_paid_feature(btn, not is_pro)

        # 6. 导出栏格式过滤 + paidFeature 边框
        if self.export_bar:
            self._gate_export_formats(is_pro)

        # 7. URL 下载 — 免费版禁用
        if self.dropzone and hasattr(self.dropzone, 'url_input'):
            self.dropzone.url_input.setEnabled(is_pro)
            self.dropzone.url_button.setEnabled(is_pro)
            if not is_pro:
                self.dropzone.url_input.setToolTip("🔒 升级专业版以使用在线视频下载")
                self.dropzone.url_button.setToolTip("🔒 升级专业版以使用在线视频下载")
            else:
                self.dropzone.url_input.setToolTip("")
                self.dropzone.url_button.setToolTip("")

        # 8. Loader 批量导入 — 免费版禁用
        if self.loader and hasattr(self.loader, 'set_allow_batch'):
            self.loader.set_allow_batch(is_pro)

        # 9. 暗色主题降级：如果免费用户使用了 dark，强制回退
        current_theme = repo.get_config('theme', AppDefaults.theme)
        if not is_theme_allowed(current_theme, is_pro):
            self._apply_theme('light')
            repo.set_config('theme', 'light')

    def _set_paid_feature(self, widget, is_paid):
        """在 widget 上设置或移除金色边框以提示付费功能
        注：不使用 QWidget[paidFeature] 属性选择器，因为 border-radius
        在全局 QSS 存在时会破坏 QCheckBox 的文字渲染路径。"""
        if is_paid:
            if not hasattr(widget, '_original_stylesheet'):
                widget._original_stylesheet = widget.styleSheet() or ""
            old = widget._original_stylesheet
            border_css = "border: 1px solid #D4A017; border-radius: 4px;"
            if old and border_css not in old:
                widget.setStyleSheet(old + "\n" + border_css)
            elif not old:
                widget.setStyleSheet(border_css)
        else:
            orig = getattr(widget, '_original_stylesheet', "")
            widget.setStyleSheet(orig)

    def _gate_editor_ai(self, is_pro: bool):
        """根据授权启用/禁用 AI 工具按钮"""
        if not hasattr(self.editor, 'ai_toggle'):
            return
        if is_pro:
            self.editor.ai_toggle.setEnabled(True)
            self.editor.ai_toggle.setToolTip("")
        else:
            self.editor.ai_toggle.setEnabled(False)
            self.editor.ai_toggle.setToolTip("升级专业版以使用AI功能")

        # 子按钮 — 在 AI 面板展开后同样受控
        for btn_attr in ('summary_btn', 'keywords_btn', 'outline_btn'):
            btn = getattr(self.editor, btn_attr, None)
            if btn:
                btn.setEnabled(is_pro)

    def _gate_export_formats(self, is_pro: bool):
        """根据授权过滤导出格式 — 免费版只显示 txt/srt
        同时控制媒体后处理（字幕回嵌/音频导出）的可见性"""
        if not hasattr(self.export_bar, 'set_allowed_formats'):
            return
        if is_pro:
            allowed = [k for k in self.export_bar._format_checks]
        else:
            allowed = ["txt", "srt"]
        self.export_bar.set_allowed_formats(allowed)

        # 付费格式复选框 — 仅免费用户禁用 + 工具提示，不设金色边框（border-radius 破坏 QCheckBox 文字渲染）
        if hasattr(self.export_bar, '_format_checks'):
            for fmt_key, cb in self.export_bar._format_checks.items():
                is_paid_only = fmt_key not in ("txt", "srt")
                if is_paid_only and not is_pro:
                    cb.setToolTip(f"🔒 {EXPORT_FORMATS.get(fmt_key, {}).get('label', fmt_key)} 需要升级专业版")

        # "全选" 按钮 — 付费功能
        if hasattr(self.export_bar, '_select_all_btn'):
            self._set_paid_feature(self.export_bar._select_all_btn, not is_pro)
            if not is_pro:
                self.export_bar._select_all_btn.setToolTip("🔒 全选所有格式需要升级专业版")

        # "导出" 按钮 — 付费功能
        if hasattr(self.export_bar, '_export_btn'):
            self._set_paid_feature(self.export_bar._export_btn, not is_pro)
            if not is_pro:
                self.export_bar._export_btn.setToolTip("🔒 导出需要升级专业版")

        # 媒体后处理（字幕回嵌 + 音频导出）— 免费版隐藏
        if hasattr(self.export_bar, '_embed_cb'):
            for attr in ('_embed_cb', '_audio_cb', '_audio_format_combo'):
                widget = getattr(self.export_bar, attr, None)
                if widget:
                    widget.setVisible(is_pro)
                    if not is_pro:
                        widget.setToolTip("升级专业版以使用此功能")

    # ------------------------------------------------------------------
    # 辅助方法
    # ------------------------------------------------------------------

    def _get_default_config(self) -> TaskConfig:
        """从数据库读取默认配置"""
        return TaskConfig(
            model_size=repo.get_config('model_size', DEFAULT_MODEL),
            language=repo.get_config('language', DEFAULT_LANGUAGE),
            enable_gpu=repo.get_config('enable_gpu', 'True') == 'True',
            noise_level=repo.get_config('noise_level', 'medium'),
            reduce_bgm=repo.get_config('reduce_bgm', 'False') == 'True',
            enable_diarize=repo.get_config('enable_diarize', 'False') == 'True',
            max_speakers=int(repo.get_config('max_speakers', '2')),
            enable_filler_filter=repo.get_config('enable_filler_filter', 'True') == 'True',
            transcribe_mode=repo.get_config('transcribe_mode', 'offline'),
        )

    def _apply_theme(self, theme_name: str):
        """加载并应用主题样式，同时检查授权限制"""
        # 如果是免费用户尝试使用 dark 主题，强制回退到 light
        if not is_theme_allowed(theme_name, self.auth_manager.get_license_info()["is_pro"]):
            theme_name = "light"
            repo.set_config("theme", "light")
        theme = get_theme(theme_name)
        qss = generate_qss(theme)
        self.setStyleSheet(qss)

    def _init_database(self):
        """初始化数据库"""
        schema.init_database()

    def _save_toolbar_defaults(self):
        """保存当前工具栏设置为默认值"""
        if not hasattr(self.toolbar, 'get_settings'):
            return
        settings = self.toolbar.get_settings()
        for key, value in settings.items():
            repo.set_config(key, str(value) if not isinstance(value, bool) else ('1' if value else '0'))

    def _restore_toolbar_defaults(self):
        """从数据库恢复工具栏设置"""
        if not hasattr(self.toolbar, 'set_from_config'):
            return
        config = {}
        keys = ['model_size', 'language', 'enable_gpu', 'enable_diarize',
                'max_speakers', 'noise_level', 'reduce_bgm', 'enable_filler_filter']
        for key in keys:
            val = repo.get_config(key, None)
            if val is not None:
                if key in ('enable_gpu', 'enable_diarize', 'reduce_bgm', 'enable_filler_filter'):
                    config[key] = val == '1'
                elif key in ('max_speakers',):
                    config[key] = int(val)
                else:
                    config[key] = val
        if config:
            self.toolbar.set_from_config(config)

    def _load_settings(self):
        """从数据库加载持久化设置"""
        config = repo.get_all_config()
        theme = config.get('theme', AppDefaults.theme)
        self._apply_theme(theme)

        # 恢复工具栏默认设置
        self._restore_toolbar_defaults()

        # 恢复窗口几何
        geom_file = CACHE_DIR / "window_geometry.json"
        if geom_file.exists():
            try:
                data = json.loads(geom_file.read_text(encoding='utf-8'))
                geom = data.get('geometry', '')
                state = data.get('state', '')
                if geom:
                    self.restoreGeometry(bytes.fromhex(geom))
                if state:
                    self.restoreState(bytes.fromhex(state))
            except Exception:
                pass

    def _show_first_run(self):
        """检查 onboarding 状态，首次运行则显示引导对话框"""
        onboarding_done = repo.get_config('onboarding_done', 'false')
        if onboarding_done != 'true':
            dlg = FirstRunDialog(self)
            dlg.exec()
            # 保存"不再显示"状态
            if dlg.skip_check.isChecked():
                repo.set_config('onboarding_done', 'true')

    def closeEvent(self, event):
        """关闭时保存窗口几何 + 设置 + 清理临时文件"""
        # 保存窗口几何（QByteArray.hex() 在 PyQt6 6.8+ 已移除）
        geom = self.saveGeometry().toBase64().data().decode('ascii')
        state = self.saveState().toBase64().data().decode('ascii')
        data = {'geometry': geom, 'state': state}
        geom_file = CACHE_DIR / "window_geometry.json"
        geom_file.write_text(json.dumps(data), encoding='utf-8')

        # 自动清理临时文件（过期文件）
        helpers.cleanup_on_exit(force=False)

        # 清理下载缓存（过期临时文件）
        helpers.clean_temp_files()

        super().closeEvent(event)
