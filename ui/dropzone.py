"""
拖拽上传组件 DropZone — 支持拖拽/粘贴 URL 两种输入方式
状态: idle / hover / loading / filled
"""
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QProgressBar, QSizePolicy, QFileDialog,
)
from PyQt6.QtCore import Qt, pyqtSignal, QUrl
from PyQt6.QtGui import QDragEnterEvent, QDragMoveEvent, QDragLeaveEvent, QDropEvent, QFont

from ui.styles import THEME_REGISTRY, get_theme

from core.animation_manager import AnimationManager


_SUPPORTED_FORMATS = ["MP4", "MKV", "AVI", "RMVB", "TS", "VOB", "FLV", "WebM", "MOV"]


class DropZone(QWidget):
    """可拖拽上传区域，支持文件拖放和 URL 粘贴"""

    files_dropped = pyqtSignal(list)  # list[str] — 本地文件路径
    url_submitted = pyqtSignal(str)   # str — 用户输入的 URL

    def __init__(self, parent=None):
        super().__init__(parent)
        self.state = "idle"               # idle | hover | loading | filled
        self._previous_state = None
        self._theme_name = "light"
        self._loading_status_texts = [
            "正在校验媒体文件...",
            "正在读取视频时长...",
            "正在解析音轨...",
        ]
        self._setup_ui()
        self.setAcceptDrops(True)
        self.setMinimumHeight(200)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    # ── UI 搭建 ──────────────────────────────────────────────

    def _setup_ui(self):
        self.setObjectName("dropZone")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(8)

        # 弹性顶部
        layout.addStretch(2)

        # ── 图标 ──
        self.icon_label = QLabel("📁")
        self.icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.icon_label.setStyleSheet("font-size: 51px;")
        layout.addWidget(self.icon_label)

        # ── 主文字 ──
        self.main_label = QLabel("拖拽视频/文件夹到此处")
        self.main_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.main_label.setObjectName("title")
        layout.addWidget(self.main_label)

        # ── 副文字 ──
        self.sub_label = QLabel("支持 MP4/MKV/AVI/RMVB/TS/VOB/FLV/WebM 等全格式")
        self.sub_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.sub_label.setObjectName("secondary")
        layout.addWidget(self.sub_label)

        # ── 进度条 (loading 时显示) ──
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setVisible(False)
        self.progress_bar.setFixedHeight(8)
        layout.addWidget(self.progress_bar)

        # ── 文件名 (loading 时显示) ──
        self.file_label = QLabel("")
        self.file_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.file_label.setObjectName("secondary")
        self.file_label.setVisible(False)
        layout.addWidget(self.file_label)

        # 弹性中部
        layout.addStretch(1)

        # ── URL 输入行 ──
        url_layout = QHBoxLayout()
        url_layout.setSpacing(8)
        url_layout.addStretch(1)

        self.file_browse_btn = QPushButton("选择视频文件")
        self.file_browse_btn.clicked.connect(self._on_browse_files)
        url_layout.addWidget(self.file_browse_btn)

        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("粘贴B站/YouTube视频链接自动下载转写")
        self.url_input.setMinimumWidth(360)
        url_layout.addWidget(self.url_input)

        self.url_button = QPushButton("下载")
        self.url_button.clicked.connect(self._on_url_submit)
        url_layout.addWidget(self.url_button)

        url_layout.addStretch(1)
        layout.addLayout(url_layout)

        # ── 格式图标标签行 (idle 时显示) ──
        self._format_row = QHBoxLayout()
        self._format_row.setSpacing(6)
        self._format_row.setAlignment(Qt.AlignmentFlag.AlignCenter)
        for fmt in _SUPPORTED_FORMATS:
            lbl = QLabel(fmt)
            lbl.setObjectName("formatTag")
            lbl.setStyleSheet("""
                QLabel#formatTag {
                    background: #E0E0E0;
                    color: #616161;
                    font-size: 13px;
                    padding: 2px 8px;
                    border-radius: 8px;
                }
            """)
            self._format_row.addWidget(lbl)
        layout.addLayout(self._format_row)

        # 弹性底部
        layout.addStretch(2)

        self._update_style()

    # ── 状态切换 ──────────────────────────────────────────────

    def set_idle(self):
        """灰色背景 + 引导文字"""
        self.state = "idle"
        self.icon_label.setVisible(True)
        self.main_label.setVisible(True)
        self.sub_label.setVisible(True)
        self.progress_bar.setVisible(False)
        self.file_label.setVisible(False)
        self.url_input.setVisible(True)
        self.url_button.setVisible(True)
        self._set_format_row_visible(True)
        self.main_label.setText("拖拽视频/文件夹到此处")
        self.sub_label.setText("支持 MP4/MKV/AVI/RMVB/TS/VOB/FLV/WebM 等全格式")
        self._update_style()

    def set_hover(self):
        """蓝色高亮边框 + 提示文字"""
        self.state = "hover"
        self.main_label.setText("松开即可导入")
        self._set_format_row_visible(False)
        self._update_style()

    def set_loading(self, file_name: str, progress: float, status_text: str = ""):
        """显示进度条和文件名，status_text 显示当前处理阶段"""
        self.state = "loading"
        self.icon_label.setVisible(True)
        self.main_label.setVisible(True)
        self.sub_label.setVisible(False)
        self.progress_bar.setVisible(True)
        self.file_label.setVisible(True)
        self.url_input.setVisible(False)
        self.url_button.setVisible(False)
        self._set_format_row_visible(False)
        self.main_label.setText(status_text if status_text else "正在处理...")
        self.file_label.setText(file_name)
        self.progress_bar.setValue(int(progress))
        self._update_style()

    def set_filled(self):
        """已有任务时收缩为顶部条，仍接受新拖拽"""
        self.state = "filled"
        self.icon_label.setVisible(False)
        self.main_label.setVisible(True)
        self.sub_label.setVisible(False)
        self.progress_bar.setVisible(False)
        self.file_label.setVisible(False)
        self.url_input.setVisible(False)
        self.url_button.setVisible(False)
        self._set_format_row_visible(False)
        self.main_label.setText("拖拽新文件")
        self.main_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumHeight(60)
        self._update_style()

    # ── 拖放事件 ──────────────────────────────────────────────

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            self._previous_state = self.state
            self.set_hover()
            AnimationManager.instance().fade_in(self, 150)
        else:
            event.ignore()

    def dragMoveEvent(self, event: QDragMoveEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            self._previous_state = self.state
            self.set_hover()
        else:
            event.ignore()

    def dragLeaveEvent(self, event: QDragLeaveEvent):
        # 回到之前的状态（如果已有任务则回到 filled）
        if self.state == "hover":
            if hasattr(self, "_previous_state") and self._previous_state == "filled":
                self.set_filled()
            else:
                self.set_idle()
        AnimationManager.instance().fade_out(self, 150)

    def dropEvent(self, event: QDropEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            paths = []
            for url in event.mimeData().urls():
                if url.isLocalFile():
                    paths.append(url.toLocalFile())
            if paths:
                self.set_filled()
                self.files_dropped.emit(paths)
        else:
            event.ignore()

    # ── URL 提交 ──────────────────────────────────────────────

    def _on_url_submit(self):
        text = self.url_input.text().strip()
        if text:
            self.url_submitted.emit(text)
            self.url_input.clear()

    def _on_browse_files(self):
        """打开文件对话框选择视频文件"""
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "选择视频文件",
            "",
            "Video files (*.mp4 *.mov *.mkv *.avi *.flv *.webm *.m4v *.wmv *.rmvb *.vob *.ts *.mts *.3gp *.mpeg *.mpg);;All Files (*)"
        )
        if files:
            self.files_dropped.emit(files)

    # ── 样式更新 ──────────────────────────────────────────────

    def _set_format_row_visible(self, visible: bool):
        """显示/隐藏格式标签行"""
        for i in range(self._format_row.count()):
            item = self._format_row.itemAt(i)
            if item and item.widget():
                item.widget().setVisible(visible)

    def _update_style(self):
        theme = get_theme(self._theme_name)

        if self.state == "idle":
            self.setStyleSheet(f"""
                #{self.objectName()} {{
                    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                        stop:0 {theme.bg_dropzone}, stop:1 #F5F5F5);
                    border: 2px dashed {theme.border};
                    border-radius: 16px;
                }}
                #{self.objectName()}:hover {{
                    border-color: {theme.border_focus};
                }}
            """)
        elif self.state == "hover":
            self.setStyleSheet(f"""
                #{self.objectName()} {{
                    background-color: {theme.bg_dropzone_hover};
                    border: 2px dashed {theme.border_focus};
                    border-radius: 16px;
                }}
            """)
        elif self.state == "loading":
            self.setStyleSheet(f"""
                #{self.objectName()} {{
                    background-color: {theme.bg_dropzone_hover};
                    border: 2px dashed {theme.border_focus};
                    border-radius: 16px;
                }}
            """)
        elif self.state == "filled":
            self.setStyleSheet(f"""
                #{self.objectName()} {{
                    background-color: {theme.bg_dropzone};
                    border: 2px dashed {theme.border};
                    border-radius: 16px;
                }}
            """)

    def set_theme(self, theme_name: str):
        """外部调用以切换主题"""
        self._theme_name = theme_name
        self._update_style()
