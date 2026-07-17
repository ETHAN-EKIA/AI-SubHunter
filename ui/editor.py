"""
转写文本编辑器 — 右侧面板
显示带时间戳和发言人的文本段落气泡
支持编辑、搜索、复制等功能
"""
from __future__ import annotations

from typing import List, Optional

from PyQt6.QtCore import Qt, pyqtSignal, QTimer, QSize
from PyQt6.QtGui import QTextCursor, QIcon
from PyQt6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QFormLayout, QFrame,
    QHBoxLayout, QInputDialog, QLabel, QLineEdit,
    QPushButton, QScrollArea, QSizePolicy, QTextEdit, QToolButton, QVBoxLayout, QWidget,
)

from config.models import Segment, AudioStreamInfo
from core.ai_features import AIFeatures
from core.animation_manager import AnimationManager
from core.term_lib import TerminologyLibrary
from ui.dialogs import TerminologyDialog
from ui.styles import get_theme, THEME_REGISTRY
from utils.helpers import format_time
from utils.async_task import WorkerThread

import database.repo as repo


# ======================== 可编辑文本组件 ========================

class _SegmentTextEdit(QTextEdit):
    """自定义 QTextEdit，失焦时自动完成编辑"""

    def __init__(self, bubble: "SegmentBubble"):
        super().__init__()
        self._bubble = bubble

    def focusOutEvent(self, event):
        if self._bubble._editing:
            self._bubble._finish_editing()
        super().focusOutEvent(event)


# ======================== 段落气泡 ========================

class SegmentBubble(QFrame):
    """单个段落气泡 — 显示时间戳、发言人标签和可编辑文本"""

    edited = pyqtSignal(int, str)  # segment_index, new_text
    clicked = pyqtSignal(int)      # segment_index

    def __init__(self, segment: Segment, speaker_color: str, parent=None):
        super().__init__(parent)
        self.segment = segment
        self.speaker_color = speaker_color
        self._editing = False
        self._spk_label = None
        self._allow_spk_edit = True
        self._setup_ui()

    def _setup_ui(self):
        self.setObjectName("segmentBubble")
        self.setFrameShape(QFrame.Shape.StyledPanel)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(4)

        # ---- 顶行：时间戳 + 发言人标签 ----
        top_row = QHBoxLayout()
        top_row.setSpacing(8)

        ts_label = QLabel(self._format_time_range(self.segment.start, self.segment.end))
        ts_label.setObjectName("timestamp")
        top_row.addWidget(ts_label)

        if self.segment.speaker:
            self._spk_label = QLabel(f"  ●{self.segment.speaker}●  ")
            self._spk_label.setStyleSheet(
                f"color: {self.speaker_color}; font-weight: bold; font-size: 15px;"
            )
            self._spk_label.mouseDoubleClickEvent = self._on_spk_rename_double_click
            top_row.addWidget(self._spk_label)

        top_row.addStretch()

        if self.segment.is_edited:
            edited_lbl = QLabel("已编辑")
            edited_lbl.setObjectName("editedBadge")
            top_row.addWidget(edited_lbl)

        layout.addLayout(top_row)

        # ---- 文本编辑区 ----
        self.text_edit = _SegmentTextEdit(self)
        self.text_edit.setPlainText(self.segment.text)
        self.text_edit.setReadOnly(True)
        self.text_edit.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.text_edit.setFixedHeight(self._calc_text_height(self.segment.text))
        self.text_edit.setObjectName("segmentText")
        self.text_edit.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum,
        )
        # 双击启用编辑
        self.text_edit.mouseDoubleClickEvent = self._on_double_click
        # 单击转发以选定气泡
        _old_press = self.text_edit.mousePressEvent
        def _text_press(event, _orig=_old_press):
            self.clicked.emit(self.segment.segment_index)
            _orig(event)
        self.text_edit.mousePressEvent = _text_press
        layout.addWidget(self.text_edit)

    # ---- 工具方法 ----

    @staticmethod
    def _format_time_range(start: float, end: float) -> str:
        """格式化为气泡显示格式 [MM:SS.s - MM:SS.s]"""
        def _fmt(sec: float) -> str:
            m, s = divmod(int(sec), 60)
            t = int((sec % 1) * 10)
            return f"{m:02d}:{s:02d}.{t}"
        return f"[{_fmt(start)} - {_fmt(end)}]"

    @staticmethod
    def _calc_text_height(text: str) -> int:
        lines = max(1, text.count("\n") + 1)
        return max(40, lines * 20 + 10)

    # ---- 气泡点击 ----

    def mousePressEvent(self, event):
        """点击气泡区域选定段落"""
        self.clicked.emit(self.segment.segment_index)
        super().mousePressEvent(event)

    # ---- 编辑行为 ----

    def _on_double_click(self, event):
        if not self._editing:
            self._editing = True
            self.text_edit.setReadOnly(False)
            self.text_edit.setFocus()
            # 全选以便直接开始输入
            cursor = self.text_edit.textCursor()
            cursor.select(QTextCursor.SelectionType.Document)
            self.text_edit.setTextCursor(cursor)

    def _finish_editing(self):
        if not self._editing:
            return
        self._editing = False
        self.text_edit.setReadOnly(True)
        new_text = self.text_edit.toPlainText().strip()
        if new_text and new_text != self.segment.text:
            self.segment.text = new_text
            self.segment.is_edited = True
            self.edited.emit(self.segment.segment_index, new_text)
            # 更新高度
            self.text_edit.setFixedHeight(self._calc_text_height(new_text))

    # ---- 发言人标签双击重命名 ----

    def _on_spk_rename_double_click(self, event):
        """双击发言人标签重命名（付费功能）"""
        if not self._allow_spk_edit:
            return
        new_name, ok = QInputDialog.getText(
            self, "修改发言人", "输入新名称:",
            text=self.segment.speaker
        )
        if ok and new_name:
            new_name = new_name.strip()
            if new_name:
                self.segment.speaker = new_name
                if self._spk_label:
                    self._spk_label.setText(f"  ●{new_name}●  ")
                self.edited.emit(self.segment.segment_index, self.segment.text)

    def set_speaker_edit_allowed(self, allowed: bool):
        """设置是否允许双击编辑发言人标签"""
        self._allow_spk_edit = allowed

    def update_speaker_label(self, display_name: str):
        """更新发言人标签显示"""
        if self._spk_label:
            self._spk_label.setText(f"  ●{display_name}●  ")

    # ---- 外部接口 ----

    def highlight(self, on: bool):
        """切换高亮状态"""
        self.setProperty("highlighted", on)
        # 强制样式刷新
        self.style().unpolish(self)
        self.style().polish(self)
        if on:
            AnimationManager.instance().scale_tap(self)

    def scroll_to_me(self, scroll_area: QScrollArea):
        """让滚动区域滚动到当前气泡可见"""
        scroll_area.ensureWidgetVisible(self, 0, 0)

    def update_text(self, text: str):
        """外部更新文本（如替换操作后）"""
        self.text_edit.setPlainText(text)
        self.text_edit.setFixedHeight(self._calc_text_height(text))

    def update_edited_badge(self, edited: bool):
        """更新已编辑标记"""
        self.segment.is_edited = edited


# ======================== 发言人管理对话框 ========================

class SpeakerDialog(QDialog):
    """发言人管理对话框 — 重命名所有发言人标签"""

    def __init__(self, task_id: str, segments: List[Segment], parent=None):
        super().__init__(parent)
        self._task_id = task_id
        self._names = repo.get_speaker_names(task_id) if task_id else {}
        self._speakers = sorted(set(
            seg.speaker for seg in segments if seg.speaker
        ))
        self._edits: dict = {}
        self._build_ui()

    def _build_ui(self):
        self.setWindowTitle("发言人管理")
        self.setMinimumWidth(350)
        self.setModal(True)
        layout = QVBoxLayout(self)
        layout.setSpacing(8)

        if not self._speakers:
            no_spk = QLabel("当前任务没有检测到发言人信息")
            no_spk.setStyleSheet("color: #757575;")
            layout.addWidget(no_spk)
            close_btn = QPushButton("关闭")
            close_btn.clicked.connect(self.reject)
            layout.addWidget(close_btn, alignment=Qt.AlignmentFlag.AlignCenter)
            return

        info = QLabel("自定义发言人显示名称：")
        info.setStyleSheet("font-size: 15px; color: #757575; margin-bottom: 4px;")
        layout.addWidget(info)

        form = QFormLayout()
        form.setSpacing(6)
        form.setContentsMargins(0, 0, 0, 0)

        for spk in self._speakers:
            display = self._names.get(spk, spk)
            edit = QLineEdit(display)
            edit.setPlaceholderText(spk)
            form.addRow(f"{spk}:", edit)
            self._edits[spk] = edit

        layout.addLayout(form)

        # 按钮
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        apply_btn = QPushButton("应用")
        apply_btn.clicked.connect(self._on_apply)
        btn_layout.addWidget(apply_btn)

        cancel_btn = QPushButton("取消")
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)

        layout.addLayout(btn_layout)

    def _on_apply(self):
        if not self._task_id:
            return
        for spk, edit in self._edits.items():
            name = edit.text().strip()
            if name:
                repo.set_speaker_name(self._task_id, spk, name)
        self.accept()


# ======================== AI 水滴按钮 ========================

# ======================== 编辑器面板 ========================

class EditorPanel(QWidget):
    """右侧文本编辑面板"""

    segment_edited = pyqtSignal(str, int)  # task_id, segment_index
    segment_clicked = pyqtSignal(str, int)  # task_id, segment_index
    audio_track_changed = pyqtSignal(str, int)  # task_id, stream_index

    def __init__(self, theme_name: str = "light", parent=None):
        super().__init__(parent)
        self._segments: List[Segment] = []
        self._task_id: str = ""
        self._bubbles: List[SegmentBubble] = []
        self._highlighted_index: int = -1
        self._selected_index: int = -1
        self._is_pro: bool = False
        self._theme = get_theme(theme_name)
        self._search_matches: List[int] = []
        self._search_index: int = -1
        self._ai_expanded: bool = False
        self._term_expanded: bool = False
        self._ai_features = AIFeatures(self)
        self._term_lib = TerminologyLibrary(self)
        self._setup_ui()

    # ==================== UI 搭建 ====================

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Wrapped header in scroll area to prevent overflow overlap
        header_widget = QWidget()
        header_widget.setObjectName("editorHeader")
        header_widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        header_widget.setLayout(self._build_header())
        header_scroll = QScrollArea()
        header_scroll.setWidgetResizable(True)
        header_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        header_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        header_scroll.setFrameShape(QFrame.Shape.NoFrame)
        header_scroll.setWidget(header_widget)
        # Force header height to fit two rows (title + toolbar)
        header_scroll.setFixedHeight(80)
        header_scroll.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        layout.addWidget(header_scroll)

        # Container for scroll_area + AI drawer side panel
        content_container = QWidget()
        content_container.setObjectName("editorContentContainer")
        content_layout = QHBoxLayout(content_container)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)

        self._scroll_area = QScrollArea()
        self._scroll_area.setWidgetResizable(True)
        self._scroll_area.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self._scroll_area.setFrameShape(QFrame.Shape.NoFrame)

        self._bubble_container = QWidget()
        self._bubble_container.setObjectName("bubbleContainer")
        self._bubble_layout = QVBoxLayout(self._bubble_container)
        self._bubble_layout.setContentsMargins(8, 4, 8, 4)
        self._bubble_layout.setSpacing(6)
        self._bubble_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        self._scroll_area.setWidget(self._bubble_container)
        content_layout.addWidget(self._scroll_area, 1)

        # AI 图标按钮（WD.ico）
        self.ai_toggle = QToolButton()
        self.ai_toggle.setIcon(QIcon(r"C:\Users\EKIA\Desktop\视频转文字项目\VideoTranscribe\icon\WD.ico"))
        self.ai_toggle.setIconSize(QSize(32, 32))
        self.ai_toggle.setFixedSize(48, 48)
        self.ai_toggle.setToolTip("AI 工具箱")
        self.ai_toggle.setAutoRaise(True)
        self.ai_toggle.setStyleSheet("QToolButton { background: transparent; border: none; }")
        self.ai_toggle.clicked.connect(self._toggle_ai_tools)
        content_layout.addWidget(self.ai_toggle)

        # AI drawer (hidden by default)
        self._ai_panel = self._build_ai_panel()
        self._ai_panel.setVisible(False)
        content_layout.addWidget(self._ai_panel)

        layout.addWidget(content_container, 1)

        self._term_panel = self._build_term_panel()
        self._term_panel.setVisible(False)
        layout.addWidget(self._term_panel)

        # 监听术语库变化
        self._term_lib.terms_changed.connect(self._refresh_term_count)

    def _build_header(self) -> QVBoxLayout:
        """标题 + 工具栏按钮行 — 两行结构"""
        header = QVBoxLayout()
        header.setContentsMargins(12, 4, 12, 4)
        header.setSpacing(2)

        # Row 1: 标题独占一行
        title_row = QHBoxLayout()
        title = QLabel("文本编辑")
        title.setObjectName("title")
        title_row.addWidget(title)
        title_row.addStretch()
        header.addLayout(title_row)

        # Row 2: 全部按钮
        btn_row = QHBoxLayout()
        btn_row.setSpacing(6)

        # 搜索
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("查找...")
        self.search_input.returnPressed.connect(self._on_search)
        btn_row.addWidget(self.search_input)

        replace_btn = QPushButton("替换")
        replace_btn.setObjectName("ghost")
        replace_btn.setFixedWidth(52)
        replace_btn.clicked.connect(self._on_replace)
        btn_row.addWidget(replace_btn)

        # 发言人筛选
        self._speaker_filter = QComboBox()
        self._speaker_filter.addItem("全部发言人")
        self._speaker_filter.currentIndexChanged.connect(self._on_speaker_filter)
        btn_row.addWidget(self._speaker_filter)

        # 音轨选择（仅多音轨时显示）
        self._track_combo = QComboBox()
        self._track_combo.setMaximumWidth(120)
        self._track_combo.setVisible(False)  # Hidden by default, shown when multi-track
        self._track_combo.currentIndexChanged.connect(self._on_track_changed)
        self._track_combo.setToolTip("选择音频轨道")
        btn_row.addWidget(self._track_combo)

        # 分割 / 合并
        split_btn = QPushButton("拆分")
        split_btn.setObjectName("ghost")
        split_btn.setFixedWidth(52)
        split_btn.clicked.connect(self._split_segment)
        btn_row.addWidget(split_btn)

        merge_btn = QPushButton("合并")
        merge_btn.setObjectName("ghost")
        merge_btn.setFixedWidth(52)
        merge_btn.clicked.connect(self._merge_segments)
        btn_row.addWidget(merge_btn)

        btn_row.addSpacing(8)

        # 发言人管理
        self._speaker_btn = QPushButton("发言人")
        self._speaker_btn.setObjectName("ghost")
        self._speaker_btn.clicked.connect(self._open_speaker_dialog)
        btn_row.addWidget(self._speaker_btn)

        # 复制按钮组
        copy_plain = QPushButton("纯文本")
        copy_plain.setObjectName("ghost")
        copy_plain.clicked.connect(self.copy_plain_text)
        btn_row.addWidget(copy_plain)

        copy_ts = QPushButton("带时间戳")
        copy_ts.setObjectName("ghost")
        copy_ts.clicked.connect(self.copy_with_timestamp)
        btn_row.addWidget(copy_ts)

        copy_spk = QPushButton("带发言人")
        copy_spk.setObjectName("ghost")
        copy_spk.clicked.connect(self.copy_with_speaker)
        btn_row.addWidget(copy_spk)

        btn_row.addSpacing(8)

        # 术语库按钮
        self.term_toggle = QPushButton("术语库 ▸")
        self.term_toggle.setObjectName("ghost")
        self.term_toggle.clicked.connect(self._toggle_term_panel)
        btn_row.addWidget(self.term_toggle)

        header.addLayout(btn_row)

        return header

    def _build_ai_panel(self) -> QFrame:
        """AI 工具抽屉面板 — 右侧浮动侧栏"""
        panel = QFrame()
        panel.setObjectName("aiPanel")
        panel.setFixedWidth(320)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(8, 6, 8, 8)
        layout.setSpacing(6)

        # Header with title and close button
        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(4, 0, 0, 0)

        title = QLabel("AI 工具箱")
        title.setObjectName("aiDrawerTitle")
        header_layout.addWidget(title)

        header_layout.addStretch()

        close_btn = QPushButton("✕")
        close_btn.setFixedSize(20, 20)
        close_btn.setObjectName("ghost")
        close_btn.setStyleSheet(
            "QPushButton { background: transparent; color: #757575; font-size: 14px; font-weight: bold; border: none; }"
            "QPushButton:hover { color: #EF5350; }"
        )
        close_btn.clicked.connect(self._toggle_ai_tools)
        header_layout.addWidget(close_btn)

        layout.addLayout(header_layout)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(3)

        btn_style = (
            "QPushButton {"
            "  background-color: #1E88E5;"
            "  color: white; border: none; border-radius: 6px;"
            "  padding: 3px 2px; font-size: 10px; font-weight: bold;"
            "  min-width: 0;"
            "}"
            "QPushButton:hover { background-color: #42A5F5; }"
            "QPushButton:pressed { background-color: #0D47A1; }"
        )

        self.summary_btn = QPushButton("AI摘要")
        self.summary_btn.setStyleSheet(btn_style)
        self.summary_btn.clicked.connect(self._generate_summary)
        btn_row.addWidget(self.summary_btn)

        self.keywords_btn = QPushButton("AI关键词")
        self.keywords_btn.setStyleSheet(btn_style)
        self.keywords_btn.clicked.connect(self._generate_keywords)
        btn_row.addWidget(self.keywords_btn)

        self.outline_btn = QPushButton("AI大纲")
        self.outline_btn.setStyleSheet(btn_style)
        self.outline_btn.clicked.connect(self._generate_outline)
        btn_row.addWidget(self.outline_btn)

        layout.addLayout(btn_row)

        self.ai_preview = QTextEdit()
        self.ai_preview.setReadOnly(True)
        self.ai_preview.setPlaceholderText("点击上方按钮生成 AI 分析结果...")
        layout.addWidget(self.ai_preview, 1)

        return panel

    def _build_term_panel(self) -> QWidget:
        """术语库快速访问面板"""
        panel = QWidget()
        panel.setObjectName("termPanel")
        panel.setStyleSheet("""
            QWidget#termPanel {
                background: #FAFAFA;
                border-top: 1px solid #E0E0E0;
            }
        """)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(6)

        # 启用/禁用切换
        top_row = QHBoxLayout()
        self._term_enabled_cb = QCheckBox("启用术语替换")
        self._term_enabled_cb.setChecked(self._term_lib.is_enabled())
        self._term_enabled_cb.toggled.connect(self._term_lib.set_enabled)
        top_row.addWidget(self._term_enabled_cb)

        self._term_count_label = QLabel("已加载 0 个术语")
        self._term_count_label.setStyleSheet("color: #757575; font-size: 14px;")
        top_row.addWidget(self._term_count_label)
        top_row.addStretch()
        layout.addLayout(top_row)

        # 术语列表滚动区域
        self._term_scroll = QScrollArea()
        self._term_scroll.setWidgetResizable(True)
        self._term_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._term_scroll.setMaximumHeight(150)
        self._term_scroll.setStyleSheet("""
            QScrollArea { background: #FFFFFF; border: 1px solid #E0E0E0; border-radius: 4px; }
            QScrollBar:vertical { background: transparent; width: 4px; }
            QScrollBar::handle:vertical { background: #E0E0E0; border-radius: 2px; min-height: 20px; }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
        """)

        self._term_list_widget = QWidget()
        self._term_list_layout = QVBoxLayout(self._term_list_widget)
        self._term_list_layout.setContentsMargins(4, 4, 4, 4)
        self._term_list_layout.setSpacing(2)
        self._term_list_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        self._term_scroll.setWidget(self._term_list_widget)
        layout.addWidget(self._term_scroll)

        # 操作按钮行
        btn_row = QHBoxLayout()
        btn_row.setSpacing(6)

        import_btn = QPushButton("导入 TXT 文件")
        import_btn.setObjectName("ghost")
        import_btn.setFixedHeight(28)
        import_btn.setStyleSheet("font-size: 15px; padding: 4px 6px;")
        import_btn.clicked.connect(self._on_term_import)
        btn_row.addWidget(import_btn)

        manage_btn = QPushButton("管理术语库")
        manage_btn.setObjectName("ghost")
        manage_btn.setFixedHeight(28)
        manage_btn.setStyleSheet("font-size: 15px; padding: 4px 6px;")
        manage_btn.clicked.connect(self._on_term_manage)
        btn_row.addWidget(manage_btn)

        btn_row.addStretch()
        layout.addLayout(btn_row)

        # 初始刷新
        self._refresh_term_list()
        self._refresh_term_count()

        return panel

    # ==================== 术语库面板槽 ====================

    def _toggle_term_panel(self):
        """展开/收起术语库面板"""
        self._term_expanded = not self._term_expanded
        self._term_panel.setVisible(self._term_expanded)
        self.term_toggle.setText(
            "术语库 ▾" if self._term_expanded else "术语库 ▸"
        )

    def _refresh_term_count(self):
        """刷新术语计数显示"""
        terms = self._term_lib.list_terms()
        self._term_count_label.setText(f"已加载 {len(terms)} 个术语")

    def _refresh_term_list(self):
        """刷新术语列表显示"""
        # 清空现有列表
        while self._term_list_layout.count():
            item = self._term_list_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        terms = self._term_lib.list_terms()
        if not terms:
            empty = QLabel("暂无术语，请导入或添加")
            empty.setStyleSheet("color: #9E9E9E; font-size: 14px; padding: 8px;")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._term_list_layout.addWidget(empty)
            return

        for term in terms:
            row = QWidget()
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(4, 2, 4, 2)
            row_layout.setSpacing(6)

            orig = QLabel(term["original"])
            orig.setStyleSheet("color: #1565C0; font-size: 14px; font-weight: bold;")
            orig.setFixedWidth(100)
            row_layout.addWidget(orig)

            arrow = QLabel("→")
            arrow.setStyleSheet("color: #BDBDBD; font-size: 14px;")
            row_layout.addWidget(arrow)

            repl = QLabel(term["replacement"])
            repl.setStyleSheet("color: #43A047; font-size: 14px;")
            repl.setWordWrap(True)
            row_layout.addWidget(repl, 1)

            cat = term.get("category", "")
            if cat:
                cat_label = QLabel(cat)
                cat_label.setStyleSheet(
                    "color: #757575; font-size: 13px; background: #F5F5F5; "
                    "border-radius: 3px; padding: 1px 6px;"
                )
                row_layout.addWidget(cat_label)

            self._term_list_layout.addWidget(row)

        # 底部弹簧
        self._term_list_layout.addStretch()

    def _on_term_import(self):
        """从 TXT 文件导入术语"""
        from PyQt6.QtWidgets import QFileDialog, QMessageBox

        filepath, _ = QFileDialog.getOpenFileName(
            self, "导入术语", "", "文本文件 (*.txt);;所有文件 (*)",
        )
        if not filepath:
            return

        count = self._term_lib.import_from_file(filepath)
        self._refresh_term_list()
        self._refresh_term_count()
        if count > 0:
            QMessageBox.information(self, "导入完成", f"成功导入 {count} 条术语")

    def _on_term_manage(self):
        """打开术语库管理对话框"""
        dlg = TerminologyDialog(self)
        dlg.exec()
        self._refresh_term_list()
        self._refresh_term_count()

    # ==================== 公开接口 ====================

    def load_segments(self, segments: List[Segment], task_id: str):
        """加载新段落列表，清空并重建气泡"""
        self._segments = segments
        self._task_id = task_id
        self._highlighted_index = -1
        self._selected_index = -1
        self._search_matches.clear()
        self._search_index = -1

        # 清空现有气泡
        self._bubbles.clear()
        while self._bubble_layout.count():
            item = self._bubble_layout.takeAt(0)
            if item.widget():
                item.widget().setParent(None)
                item.widget().deleteLater()

        # 重建气泡
        for seg in segments:
            speaker_idx = 0
            if seg.speaker and seg.speaker.startswith("SPK"):
                try:
                    speaker_idx = int(seg.speaker[3:])
                except ValueError:
                    pass
            color = self._theme.speaker_colors[
                speaker_idx % len(self._theme.speaker_colors)
            ]
            bubble = SegmentBubble(seg, color)
            bubble.edited.connect(self._on_segment_edited)
            bubble.clicked.connect(self._on_bubble_clicked)
            self._bubble_layout.addWidget(bubble)
            self._bubbles.append(bubble)

        # 底部弹簧
        self._bubble_layout.addStretch()

        # 直接显示气泡（不用fade_in动画避免QGraphicsOpacityEffect残留导致不渲染）
        for bubble in self._bubbles:
            bubble.setVisible(True)

        # 刷新发言人相关信息
        self._populate_speaker_filter()
        self._refresh_speaker_labels()
        for bubble in self._bubbles:
            bubble.set_speaker_edit_allowed(self._is_pro)

        # 强制滚动区域重新计算布局（deleteLater 延迟删除可能使 viewport 不刷新）
        self._bubble_container.updateGeometry()
        self._scroll_area.viewport().update()

    def highlight_segment(self, time_pos: float):
        """根据时间戳二分查找并高亮对应段落"""
        segments = self._segments
        if not segments:
            return

        lo, hi = 0, len(segments) - 1
        found = -1
        while lo <= hi:
            mid = (lo + hi) // 2
            if segments[mid].start <= time_pos <= segments[mid].end:
                found = mid
                break
            elif time_pos < segments[mid].start:
                hi = mid - 1
            else:
                lo = mid + 1

        # 清除旧高亮
        if 0 <= self._highlighted_index < len(self._bubbles):
            self._bubbles[self._highlighted_index].highlight(False)

        if found >= 0:
            self._bubbles[found].highlight(True)
            self._bubbles[found].scroll_to_me(self._scroll_area)
            self._highlighted_index = found

    def jump_to_time(self, segment_index: int) -> float:
        """跳转到指定段落并返回其开始时间"""
        if not (0 <= segment_index < len(self._segments)):
            return 0.0
        # 高亮此段落
        if 0 <= self._highlighted_index < len(self._bubbles):
            self._bubbles[self._highlighted_index].highlight(False)
        self._bubbles[segment_index].highlight(True)
        self._bubbles[segment_index].scroll_to_me(self._scroll_area)
        self._highlighted_index = segment_index
        return self._segments[segment_index].start

    # ==================== 编辑相关 ====================

    def _on_segment_edited(self, index: int, new_text: str):
        """气泡编辑完成后的回调"""
        for seg in self._segments:
            if seg.segment_index == index:
                seg.text = new_text
                seg.is_edited = True
                break
        self.segment_edited.emit(self._task_id, index)

    # ==================== 发言人管理 ====================

    def set_is_pro(self, is_pro: bool):
        """设置专业版状态（用于付费功能门控）"""
        self._is_pro = is_pro
        for bubble in self._bubbles:
            bubble.set_speaker_edit_allowed(is_pro)
        if not is_pro:
            self._speaker_btn.setToolTip("升级专业版以使用发言人管理")

    def _populate_speaker_filter(self):
        """根据当前段落更新发言人筛选下拉框"""
        speakers = sorted(set(
            seg.speaker for seg in self._segments if seg.speaker
        ))
        current = self._speaker_filter.currentText()
        self._speaker_filter.blockSignals(True)
        self._speaker_filter.clear()
        self._speaker_filter.addItem("全部发言人")
        for spk in speakers:
            self._speaker_filter.addItem(spk)
        # 恢复选中项
        idx = self._speaker_filter.findText(current)
        if idx >= 0:
            self._speaker_filter.setCurrentIndex(idx)
        self._speaker_filter.blockSignals(False)

    def _on_speaker_filter(self, index: int):
        """发言人筛选变更 — 显示/隐藏气泡"""
        if index <= 0:
            # 显示全部
            for bubble in self._bubbles:
                bubble.setVisible(True)
            return
        speaker = self._speaker_filter.currentText()
        for bubble in self._bubbles:
            bubble.setVisible(bubble.segment.speaker == speaker)

    # ==================== 音轨选择 ====================

    def set_audio_tracks(self, task_id: str, tracks: List[AudioStreamInfo]):
        """设置可选音轨列表"""
        self._current_task_id = task_id
        self._track_combo.blockSignals(True)
        self._track_combo.clear()
        for i, t in enumerate(tracks):
            label = f"音轨{i+1}"
            if t.language:
                label += f" ({t.language})"
            if t.codec:
                label += f" [{t.codec}]"
            if t.channels:
                label += f" {t.channels}ch"
            self._track_combo.addItem(label, i)
        self._track_combo.blockSignals(False)
        self._track_combo.setVisible(len(tracks) > 1)

    def _on_track_changed(self, index: int):
        """音轨选择变更"""
        stream_index = self._track_combo.currentData()
        if stream_index is not None and self._task_id:
            self.audio_track_changed.emit(self._task_id, stream_index)

    def _open_speaker_dialog(self):
        """打开发言人管理对话框（付费功能）"""
        if not self._is_pro:
            from PyQt6.QtWidgets import QMessageBox
            QMessageBox.information(
                self, "付费功能",
                "发言人管理需要升级专业版。"
            )
            return
        dlg = SpeakerDialog(self._task_id, self._segments, self)
        if dlg.exec():
            self._refresh_speaker_labels()

    def _refresh_speaker_labels(self):
        """从数据库读取发言人别名并更新所有气泡标签"""
        if not self._task_id:
            return
        names = repo.get_speaker_names(self._task_id)
        for bubble in self._bubbles:
            spk = bubble.segment.speaker
            display = names.get(spk, spk) if spk else spk
            bubble.update_speaker_label(display)

    def _on_bubble_clicked(self, segment_index: int):
        """气泡单击 — 选定段落并通知播放器跳转"""
        # 清除旧高亮
        if 0 <= self._selected_index < len(self._bubbles):
            self._bubbles[self._selected_index].highlight(False)
        self._selected_index = segment_index
        # 高亮选中
        if 0 <= segment_index < len(self._bubbles):
            self._bubbles[segment_index].highlight(True)
        # Emit for player seek
        if self._task_id:
            self.segment_clicked.emit(self._task_id, segment_index)

    # ==================== 拆分 / 合并 ====================

    def _split_segment(self):
        """在句末拆分当前选中段落"""
        if self._selected_index < 0:
            return
        idx = self._selected_index
        if idx >= len(self._segments):
            return
        seg = self._segments[idx]
        text = seg.text
        # 在第一个句号/问号/感叹号/换行处拆分
        import re
        match = re.search(r'[。！？.!?\n]', text)
        if not match:
            return
        split_pos = match.end()
        text1 = text[:split_pos]
        text2 = text[split_pos:].lstrip()
        if not text2:
            return

        # 按文本长度比例分配时间
        ratio = len(text1) / max(len(text), 1)
        mid_time = seg.start + (seg.end - seg.start) * ratio

        seg1 = Segment(
            start=seg.start, end=mid_time,
            text=text1, speaker=seg.speaker,
            segment_index=seg.segment_index, is_edited=True,
        )
        seg2 = Segment(
            start=mid_time, end=seg.end,
            text=text2, speaker=seg.speaker,
            segment_index=seg.segment_index + 1, is_edited=True,
        )

        self._segments[idx:idx + 1] = [seg1, seg2]
        # 重新编号
        for i, s in enumerate(self._segments):
            s.segment_index = i

        self.load_segments(self._segments, self._task_id)
        self.segment_edited.emit(self._task_id, -1)

    def _merge_segments(self):
        """将当前选中段落与下一段落合并"""
        if self._selected_index < 0:
            return
        idx = self._selected_index
        if idx >= len(self._segments) - 1:
            return

        seg1 = self._segments[idx]
        seg2 = self._segments[idx + 1]

        merged = Segment(
            start=seg1.start, end=seg2.end,
            text=seg1.text + " " + seg2.text,
            speaker=seg1.speaker,
            segment_index=seg1.segment_index,
            is_edited=True,
        )
        self._segments[idx:idx + 2] = [merged]
        for i, s in enumerate(self._segments):
            s.segment_index = i

        self.load_segments(self._segments, self._task_id)
        self.segment_edited.emit(self._task_id, -1)

    # ==================== 搜索 / 替换 ====================

    def _on_search(self):
        """搜索文本并高亮匹配段落"""
        query = self.search_input.text().strip().lower()
        if not query:
            # 清除搜索高亮
            for bubble in self._bubbles:
                bubble.highlight(False)
            self._search_matches.clear()
            self._search_index = -1
            return

        self._search_matches = [
            i for i, seg in enumerate(self._segments)
            if query in seg.text.lower()
        ]
        if not self._search_matches:
            return

        self._search_index = 0
        idx = self._search_matches[0]

        # 清除旧高亮，设置新高亮
        if 0 <= self._highlighted_index < len(self._bubbles):
            self._bubbles[self._highlighted_index].highlight(False)

        self._bubbles[idx].highlight(True)
        self._bubbles[idx].scroll_to_me(self._scroll_area)
        self._highlighted_index = idx

    def _on_replace(self):
        """替换搜索文本为指定内容"""
        search_text = self.search_input.text()
        if not search_text:
            return

        replace_text, ok = QInputDialog.getText(self, "替换", "替换为:")
        if not ok:
            return

        changed = False
        for seg in self._segments:
            if search_text in seg.text:
                seg.text = seg.text.replace(search_text, replace_text)
                seg.is_edited = True
                changed = True

        if changed:
            # 刷新所有气泡显示
            for i, seg in enumerate(self._segments):
                if i < len(self._bubbles):
                    self._bubbles[i].update_text(seg.text)
                    self._bubbles[i].update_edited_badge(True)
            # 触发编辑信号
            for i, seg in enumerate(self._segments):
                if seg.is_edited:
                    self.segment_edited.emit(self._task_id, seg.segment_index)

    # ==================== 复制 ====================

    def copy_plain_text(self):
        """复制纯文本 — 仅文本内容"""
        texts = [seg.text for seg in self._segments if seg.text.strip()]
        text = "\n".join(texts)
        self._copy_to_clipboard(text)

    def copy_with_timestamp(self):
        """复制带时间戳 — [MM:SS.s] text"""
        lines = []
        for seg in self._segments:
            if not seg.text.strip():
                continue
            m, s = divmod(int(seg.start), 60)
            t = int((seg.start % 1) * 10)
            ts = f"{m:02d}:{s:02d}.{t}"
            lines.append(f"[{ts}] {seg.text}")
        self._copy_to_clipboard("\n".join(lines))

    def copy_with_speaker(self):
        """复制带发言人 — [SPK0] text"""
        lines = []
        for seg in self._segments:
            if not seg.text.strip():
                continue
            speaker = seg.speaker if seg.speaker else "UNKNOWN"
            lines.append(f"[{speaker}] {seg.text}")
        self._copy_to_clipboard("\n".join(lines))

    @staticmethod
    def _copy_to_clipboard(text: str):
        clipboard = QApplication.clipboard()
        if clipboard:
            clipboard.setText(text)

    # ==================== AI 工具折叠 ====================

    def _toggle_ai_tools(self):
        self._ai_expanded = not self._ai_expanded
        self._ai_panel.setVisible(self._ai_expanded)

    # ==================== AI 功能槽 ====================

    def _check_ai_ready(self) -> bool:
        """检查是否有已加载的段落用于 AI 分析"""
        if not self._segments:
            self.ai_preview.setPlainText("请先完成一个转写任务。")
            return False
        return True

    def _generate_summary(self):
        """后台生成摘要并显示在 ai_preview 中"""
        if not self._check_ai_ready():
            return
        if hasattr(self, '_current_worker') and self._current_worker and self._current_worker.isRunning():
            return

        self.ai_preview.setPlainText("正在生成摘要...")

        class SummaryWorker(WorkerThread):
            def __init__(self, ai_features, task_id, segments):
                super().__init__()
                self.ai = ai_features
                self.task_id = task_id
                self.segments = segments

            def work(self):
                return self.ai.generate_summary(self.task_id, self.segments)

        worker = SummaryWorker(self._ai_features, self._task_id, self._segments)
        worker.finished.connect(self._on_summary_done)
        worker.error.connect(self._on_ai_error)
        worker.start()
        self._current_worker = worker

    def _on_summary_done(self, result):
        if isinstance(result, dict) and "summary" in result:
            summary = result["summary"]
            if summary:
                self.ai_preview.setPlainText(
                    f"【摘要】\n{summary}\n\n"
                    f"（原文共 {result['sentence_count']} 句，"
                    f"提取 {result['selected_count']} 句）"
                )
            else:
                self.ai_preview.setPlainText("未能生成摘要（文本过短或为空）。")
        else:
            self.ai_preview.setPlainText(str(result) if result else "摘要生成完成。")

    def _generate_keywords(self):
        """后台提取关键词并显示在 ai_preview 中"""
        if not self._check_ai_ready():
            return
        if hasattr(self, '_current_worker') and self._current_worker and self._current_worker.isRunning():
            return

        self.ai_preview.setPlainText("正在提取关键词...")

        class KeywordsWorker(WorkerThread):
            def __init__(self, ai_features, task_id, segments):
                super().__init__()
                self.ai = ai_features
                self.task_id = task_id
                self.segments = segments

            def work(self):
                return self.ai.generate_keywords(self.task_id, self.segments)

        worker = KeywordsWorker(self._ai_features, self._task_id, self._segments)
        worker.finished.connect(self._on_keywords_done)
        worker.error.connect(self._on_ai_error)
        worker.start()
        self._current_worker = worker

    def _on_keywords_done(self, result):
        if isinstance(result, list) and result:
            lines = ["【关键词】"]
            score_width = max(len(f"{k['score']:.4f}") for k in result)
            lines.extend(
                f"  {i+1}. {k['word']}  ({k['score']:.4f})"
                for i, k in enumerate(result)
            )
            self.ai_preview.setPlainText("\n".join(lines))
        else:
            self.ai_preview.setPlainText("未能提取关键词。")

    def _generate_outline(self):
        """后台生成大纲并显示在 ai_preview 中"""
        if not self._check_ai_ready():
            return
        if hasattr(self, '_current_worker') and self._current_worker and self._current_worker.isRunning():
            return

        self.ai_preview.setPlainText("正在生成大纲...")

        class OutlineWorker(WorkerThread):
            def __init__(self, ai_features, task_id, segments):
                super().__init__()
                self.ai = ai_features
                self.task_id = task_id
                self.segments = segments

            def work(self):
                return self.ai.generate_outline(self.task_id, self.segments)

        worker = OutlineWorker(self._ai_features, self._task_id, self._segments)
        worker.finished.connect(self._on_outline_done)
        worker.error.connect(self._on_ai_error)
        worker.start()
        self._current_worker = worker

    def _on_outline_done(self, result):
        if isinstance(result, list) and result:
            lines = ["【大纲】"]
            for i, item in enumerate(result):
                ts_start = format_time(item["start"], "plain")
                ts_end = format_time(item["end"], "plain")
                title = item["title"] if item["title"] else "(无标题)"
                lines.append(f"  {i+1}. [{ts_start} - {ts_end}] {title}")
            self.ai_preview.setPlainText("\n".join(lines))
        else:
            self.ai_preview.setPlainText("未能生成大纲。")

    def _on_ai_error(self, error_msg: str):
        self.ai_preview.setPlainText(f"AI 分析出错:\n{error_msg}")
