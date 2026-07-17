"""
导出工具栏 — 底部固定面板
格式选择、导出选项、进度控制一站式操作
"""
from __future__ import annotations

import os
import subprocess
import sys
from typing import Dict, List, Optional

from PyQt6.QtCore import QEvent, QPoint, QTimer, Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QCheckBox, QComboBox, QFileDialog, QFrame, QGridLayout, QGroupBox,
    QHBoxLayout, QLabel, QLineEdit, QProgressBar, QPushButton,
    QSizePolicy, QVBoxLayout, QWidget,
)

from config.models import ExportConfig, Segment
from config.constants import EXPORT_FORMATS, EXPORT_FORMAT_GROUPS

from core.animation_manager import AnimationManager
from ui.preview_popup import PreviewPopup, build_preview_text
from utils.helpers import format_file_size


_HOVER_DELAY_MS = 500


class ExportBar(QWidget):
    """底部导出面板 — 格式选择 + 导出选项 + 进度"""

    export_requested = pyqtSignal(ExportConfig)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._output_dir: str = ""
        self._source_file_path: str = ""
        self._format_checks: Dict[str, QCheckBox] = {}
        self._format_group_boxes: Dict[str, QGroupBox] = {}
        self._preview_segments: Optional[List[Segment]] = None
        self._hover_timers: Dict[str, QTimer] = {}
        self._preview_popup: Optional[PreviewPopup] = None
        self._templates: List = []
        self._setup_ui()
        self._load_templates()

    def _setup_ui(self):
        self.setObjectName("exportBar")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(6)

        # ======================== 模板选择 ========================
        layout.addLayout(self._build_template_section())

        # ======================== 格式选择区域 ========================
        layout.addLayout(self._build_format_section())

        # ======================== 媒体后处理（字幕回嵌 + 音频导出） ========================
        layout.addLayout(self._build_media_section())

        # ======================== 进度 + 打开文件夹按钮 ========================
        layout.addLayout(self._build_action_row())

    # ---- 模板选择 ----

    def _build_template_section(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(8)

        row.addWidget(QLabel("导出模板:"))
        self._template_combo = QComboBox()
        self._template_combo.addItem("自定义")
        self._template_combo.setFixedWidth(160)
        self._template_combo.setToolTip("选择预设模板可自动勾选对应格式")
        self._template_combo.currentIndexChanged.connect(self._on_template_changed)
        row.addWidget(self._template_combo)
        row.addStretch()

        return row

    # ---- 格式选择 ----

    def _build_format_section(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(14)

        groups: Dict[str, List[str]] = {}
        for key, meta in EXPORT_FORMATS.items():
            groups.setdefault(meta["group"], []).append(key)

        for group_key, fmt_keys in groups.items():
            group_label = EXPORT_FORMAT_GROUPS.get(group_key, group_key)
            gbox = QGroupBox(group_label)
            self._format_group_boxes[group_key] = gbox
            grid = QGridLayout(gbox)
            grid.setContentsMargins(8, 16, 8, 8)
            grid.setHorizontalSpacing(12)
            if group_key == "office":
                grid.setVerticalSpacing(12)
            else:
                grid.setVerticalSpacing(8)

            # 1) 办公文档: 2行×3列  2) 字幕文件: 3列  3) 结构化数据: 1列
            cols_map = {"office": 3, "subtitle": 3, "data": 1}
            cols = cols_map.get(group_key, 3)
            for idx, fmt_key in enumerate(fmt_keys):
                meta = EXPORT_FORMATS[fmt_key]
                cb = QCheckBox(meta["label"])
                cb._fmt_key = fmt_key
                self._format_checks[fmt_key] = cb
                cb.installEventFilter(self)
                grid.addWidget(cb, idx // cols, idx % cols)

            row.addWidget(gbox)

        # 固定栏目框宽度（确保所有文字完整显示）
        for gkey, w in [("office", 400), ("subtitle", 360), ("data", 230)]:
            gb = self._format_group_boxes.get(gkey)
            if gb:
                gb.setFixedWidth(w)

        # 三个 group box 高度统一减 24px（布局完成后执行）
        QTimer.singleShot(0, self._shrink_groupbox_height)

        # 全选/清空
        ctrl_layout = QVBoxLayout()
        ctrl_layout.setSpacing(6)

        select_all_btn = QPushButton("全选")
        select_all_btn.setObjectName("ghost")
        select_all_btn.setFixedWidth(48)
        select_all_btn.clicked.connect(self._on_select_all)
        ctrl_layout.addWidget(select_all_btn)
        self._select_all_btn = select_all_btn

        select_none_btn = QPushButton("清空")
        select_none_btn.setObjectName("ghost")
        select_none_btn.setFixedWidth(48)
        select_none_btn.clicked.connect(self._on_select_none)
        ctrl_layout.addWidget(select_none_btn)

        ctrl_layout.addStretch()

        # 灰色竖线 + 导出选项（结构化数据右侧）
        row.addSpacing(12)
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.VLine)
        sep.setFrameShadow(QFrame.Shadow.Sunken)
        self._export_sep = sep
        row.addWidget(sep)
        row.addSpacing(12)

        export_wrapper = QVBoxLayout()
        export_wrapper.addStretch()
        export_wrapper.addLayout(self._build_export_options())
        export_wrapper.addStretch()
        row.addLayout(export_wrapper)

        row.addStretch()

        return row

    def _shrink_groupbox_height(self):
        """布局完成后将三个格式 group box 高度统一（取最高 + 14px）"""
        heights = []
        for gkey in ("office", "subtitle", "data"):
            gb = self._format_group_boxes.get(gkey)
            if gb:
                heights.append(gb.sizeHint().height())
        if heights:
            target = max(heights) + 14
            for gkey in ("office", "subtitle", "data"):
                gb = self._format_group_boxes.get(gkey)
                if gb:
                    gb.setFixedHeight(target)
            # 灰色竖线与结构化数据框高度一致
            data_gb = self._format_group_boxes.get("data")
            if data_gb and hasattr(self, '_export_sep'):
                self._export_sep.setFixedHeight(data_gb.height())

    # ---- 媒体后处理（字幕回嵌 + 音频导出） ----

    def _build_media_section(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(12)

        # 分隔线 + 标签
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setFrameShadow(QFrame.Shadow.Sunken)
        row.addWidget(sep)

        # 字幕回嵌
        self._embed_cb = QCheckBox("生成带字幕视频")
        self._embed_cb.setToolTip("将 SRT 字幕嵌入原视频（硬编码字幕）")
        row.addWidget(self._embed_cb)

        row.addSpacing(8)

        # 音频导出
        self._audio_cb = QCheckBox("音频导出")
        self._audio_cb.setToolTip("从视频中提取纯音频文件")
        row.addWidget(self._audio_cb)

        self._audio_format_combo = QComboBox()
        self._audio_format_combo.addItems(["MP3", "WAV", "FLAC", "OGG"])
        self._audio_format_combo.setFixedWidth(100)
        self._audio_format_combo.setEnabled(False)
        self._audio_cb.toggled.connect(
            lambda checked: self._audio_format_combo.setEnabled(checked)
        )
        row.addWidget(self._audio_format_combo)

        row.addStretch()

        return row

    # ---- 导出选项行 ----

    def _build_export_options(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(12)

        # 导出范围 + 命名规则 + 保持文件夹结构 + 选择文件夹（同一水平线）
        # + 导出按钮在导出范围正下方
        range_col = QVBoxLayout()
        range_col.setSpacing(4)

        # === 第 1 行：导出范围 | 命名规则 | 保持文件夹结构 | 选择文件夹 ===
        range_row = QHBoxLayout()
        range_row.setSpacing(4)
        range_row.addWidget(QLabel("导出范围:"))
        self._range_combo = QComboBox()
        self._range_combo.addItems(["全文", "选中片段", "仅字幕"])
        self._range_combo.setFixedWidth(120)
        range_row.addWidget(self._range_combo)

        range_row.addSpacing(16)

        range_row.addWidget(QLabel("命名规则:"))
        self._naming_input = QLineEdit("{video_name}_{date}")
        self._naming_input.setFixedWidth(200)
        range_row.addWidget(self._naming_input)

        range_row.addSpacing(8)

        self._preserve_structure_cb = QCheckBox("保持文件夹结构")
        self._preserve_structure_cb.setChecked(True)
        self._preserve_structure_cb.setToolTip("按原视频所在文件夹结构分层存储导出文件")
        range_row.addWidget(self._preserve_structure_cb)

        range_row.addSpacing(8)

        self._dir_label = QLabel("(未选择)")
        self._dir_label.setObjectName("secondary")
        self._dir_label.setWordWrap(True)
        self._dir_label.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred,
        )

        dir_btn = QPushButton("选择文件夹")
        dir_btn.setObjectName("ghost")
        dir_btn.clicked.connect(self._on_choose_dir)
        range_row.addWidget(dir_btn)
        range_row.addWidget(self._dir_label, 1)

        range_col.addLayout(range_row)

        # === 第 2 行：导出按钮（在导出范围正下方） ===
        btn_row = QHBoxLayout()
        btn_row.setSpacing(4)
        self._export_btn = QPushButton("导出")
        self._export_btn.setObjectName("primary")
        self._export_btn.setFixedWidth(80)
        self._export_btn.clicked.connect(self._on_export)
        btn_row.addWidget(self._export_btn)
        btn_row.addStretch()
        range_col.addLayout(btn_row)

        row.addLayout(range_col)

        return row

    # ---- 操作按钮行 ----

    def _build_action_row(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(8)

        self._progress_bar = QProgressBar()
        self._progress_bar.setVisible(False)
        self._progress_bar.setFixedHeight(20)
        self._progress_bar.setTextVisible(True)
        row.addWidget(self._progress_bar, 1)

        self._open_dir_btn = QPushButton("打开导出文件夹")
        self._open_dir_btn.setObjectName("secondary")
        self._open_dir_btn.setVisible(False)
        row.addWidget(self._open_dir_btn)

        # 导出完成通知栏
        self._export_done_bar = QFrame()
        self._export_done_bar.setVisible(False)
        self._export_done_bar.setObjectName("exportDoneBar")
        self._export_done_bar.setStyleSheet("""
            QFrame#exportDoneBar {
                background: #E8F5E9;
                border: 1px solid #A5D6A7;
                border-radius: 6px;
                padding: 4px 8px;
            }
        """)
        done_layout = QHBoxLayout(self._export_done_bar)
        done_layout.setContentsMargins(8, 4, 8, 4)
        done_layout.setSpacing(8)

        self._done_icon = QLabel("✓")
        self._done_icon.setStyleSheet("color: #43A047; font-weight: bold; font-size: 17px;")
        done_layout.addWidget(self._done_icon)

        self._done_label = QLabel("导出完成!")
        self._done_label.setStyleSheet("color: #2E7D32; font-size: 15px; font-weight: bold;")
        done_layout.addWidget(self._done_label)

        done_layout.addStretch()

        self._open_folder_btn = QPushButton("打开文件夹")
        self._open_folder_btn.setObjectName("ghost")
        self._open_folder_btn.setStyleSheet("""
            QPushButton {
                background: transparent;
                color: #1565C0;
                border: 1px solid #1565C0;
                border-radius: 4px;
                padding: 2px 12px;
                font-size: 14px;
            }
            QPushButton:hover { background: #E3F2FD; }
        """)
        self._open_folder_btn.setFixedHeight(24)
        done_layout.addWidget(self._open_folder_btn)

        self._re_export_btn = QPushButton("重新导出")
        self._re_export_btn.setObjectName("ghost")
        self._re_export_btn.setStyleSheet("""
            QPushButton {
                background: transparent;
                color: #757575;
                border: 1px solid #BDBDBD;
                border-radius: 4px;
                padding: 2px 12px;
                font-size: 14px;
            }
            QPushButton:hover { background: #F5F5F5; }
        """)
        self._re_export_btn.setFixedHeight(24)
        self._re_export_btn.clicked.connect(self._on_re_export)
        done_layout.addWidget(self._re_export_btn)

        row.addWidget(self._export_done_bar)

        return row

    # ==================== 公开方法 ====================

    def set_allowed_formats(self, allowed: List[str]):
        """设置允许的导出格式列表，不在列表中的格式复选框将被禁用"""
        for fmt_key, cb in self._format_checks.items():
            if fmt_key in allowed:
                cb.setEnabled(True)
                cb.setVisible(True)
            else:
                cb.setEnabled(False)
                cb.setVisible(True)

    def set_preview_segments(self, segments: Optional[List[Segment]]):
        """设置用于格式预览的段落数据"""
        self._preview_segments = segments

    def set_mode(self, mode: str):
        """根据模式调整导出格式组的显示优先级"""
        if not self._format_group_boxes:
            return

        if mode == "剪辑模式":
            # 字幕组突出，办公组缩小，数据组隐藏
            sub_box = self._format_group_boxes.get("subtitle")
            office_box = self._format_group_boxes.get("office")
            data_box = self._format_group_boxes.get("data")
            if sub_box:
                sub_box.setStyleSheet("""
                    QGroupBox { font-weight: bold; border: 2px solid #1565C0;
                                 border-radius: 8px; margin-top: 12px; padding-top: 16px; }
                    QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 6px; }
                """)
            if office_box:
                office_box.setStyleSheet("")
            if data_box:
                data_box.setVisible(False)
        elif mode == "办公文稿模式":
            # 办公组突出，字幕组缩小
            sub_box = self._format_group_boxes.get("subtitle")
            office_box = self._format_group_boxes.get("office")
            data_box = self._format_group_boxes.get("data")
            if sub_box:
                sub_box.setStyleSheet("")
            if office_box:
                office_box.setStyleSheet("""
                    QGroupBox { font-weight: bold; border: 2px solid #1565C0;
                                 border-radius: 8px; margin-top: 12px; padding-top: 16px; }
                    QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 6px; }
                """)
            if data_box:
                data_box.setVisible(True)

    def get_export_config(self) -> ExportConfig:
        """读取当前 UI 状态并构造 ExportConfig"""
        selected = [
            key for key, cb in self._format_checks.items()
            if cb.isChecked()
        ]
        range_map = {"全文": "all", "选中片段": "selected", "仅字幕": "subtitle"}
        export_range = range_map.get(self._range_combo.currentText(), "all")

        audio_fmt = self._audio_format_combo.currentText().lower()

        return ExportConfig(
            formats=selected,
            output_dir=self._output_dir,
            naming_rule=self._naming_input.text().strip() or "{video_name}_{date}",
            export_range=export_range,
            include_timestamp=True,
            include_speaker=True,
            embed_subtitles=self._embed_cb.isChecked(),
            export_audio=self._audio_cb.isChecked(),
            audio_format=audio_fmt,
            preserve_folder_structure=self._preserve_structure_cb.isChecked(),
            source_file_path=self._source_file_path,
            template_name=self._template_combo.currentText() if self._template_combo.currentIndex() > 0 else "",
        )

    def set_source_file(self, file_path: str):
        """设置源文件路径（用于文件夹结构保留）"""
        self._source_file_path = file_path

    def set_progress(self, percent: float, status_text: str = ""):
        """设置进度条数值与文本"""
        was_hidden = not self._progress_bar.isVisible()
        self._progress_bar.setVisible(True)
        if was_hidden:
            AnimationManager.instance().fade_in(self._progress_bar, 200)
        self._export_done_bar.setVisible(False)
        self._progress_bar.setValue(int(percent))
        if status_text:
            self._progress_bar.setFormat(status_text)

    def export_completed(self, file_count: int = 0, output_dir: str = ""):
        """导出完成后的 UI 状态更新 — 显示绿色完成栏

        Args:
            file_count: 生成的文件数
            output_dir: 输出目录，用于打开文件夹
        """
        self._progress_bar.setVisible(False)
        self._export_done_bar.setVisible(True)
        AnimationManager.instance().fade_in(self._export_done_bar, 300)
        self._done_label.setText(f"导出完成! 共生成 {file_count} 个文件")

        # 打开文件夹按钮
        try:
            self._open_folder_btn.clicked.disconnect()
        except TypeError:
            pass

        if output_dir:
            self._open_folder_btn.clicked.connect(
                lambda: self._open_output_dir(output_dir)
            )
            self._open_folder_btn.setVisible(True)
        else:
            self._open_folder_btn.setVisible(False)

    def reset(self):
        """重置 UI 状态"""
        self._progress_bar.setVisible(False)
        self._progress_bar.setValue(0)
        self._open_dir_btn.setVisible(False)
        self._export_done_bar.setVisible(False)

    # ==================== Hover Preview (Event Filter) ====================

    def eventFilter(self, obj, event):
        """在格式 checkbox 上安装 hover 预览"""
        if not isinstance(obj, QCheckBox):
            return super().eventFilter(obj, event)

        fmt_key = getattr(obj, "_fmt_key", None)
        if not fmt_key:
            return super().eventFilter(obj, event)

        if event.type() == QEvent.Type.Enter:
            # 启动延迟定时器
            self._start_hover_timer(fmt_key, obj)
        elif event.type() == QEvent.Type.Leave:
            self._cancel_hover_timer(fmt_key)
            self._close_preview()

        return super().eventFilter(obj, event)

    def _start_hover_timer(self, fmt_key: str, checkbox: QCheckBox):
        """启动悬停定时器，500ms 后显示预览"""
        self._cancel_hover_timer(fmt_key)

        timer = QTimer(self)
        timer.setSingleShot(True)
        timer.timeout.connect(lambda: self._show_preview(fmt_key, checkbox))
        timer.start(_HOVER_DELAY_MS)
        self._hover_timers[fmt_key] = timer

    def _cancel_hover_timer(self, fmt_key: str):
        """取消指定格式的悬停定时器"""
        timer = self._hover_timers.pop(fmt_key, None)
        if timer:
            timer.stop()
            timer.deleteLater()

    def _show_preview(self, fmt_key: str, checkbox: QCheckBox):
        """创建并显示预览弹窗"""
        self._close_preview()

        preview_text = build_preview_text(fmt_key, self._preview_segments)
        popup = PreviewPopup(fmt_key, preview_text, self)
        pos = checkbox.mapToGlobal(QPoint(checkbox.width() + 4, 0))
        popup.show_at(pos)
        self._preview_popup = popup

    def _close_preview(self):
        """关闭当前预览弹窗"""
        if self._preview_popup:
            self._preview_popup.close()
            self._preview_popup.deleteLater()
            self._preview_popup = None

    # ==================== 内部槽 ====================

    def _on_select_all(self):
        for cb in self._format_checks.values():
            cb.setChecked(True)

    def _on_select_none(self):
        for cb in self._format_checks.values():
            cb.setChecked(False)

    def _load_templates(self):
        """加载模板到下拉框"""
        from core.template_manager import load_templates
        self._template_combo.blockSignals(True)
        # Keep "自定义" as first item
        while self._template_combo.count() > 1:
            self._template_combo.removeItem(1)
        self._templates = load_templates()
        for t in self._templates:
            self._template_combo.addItem(t.name)
        self._template_combo.blockSignals(False)

    def _on_template_changed(self, index: int):
        """模板选择变更 — 自动勾选对应格式"""
        from core.template_manager import apply_template
        if index <= 0:
            return  # "自定义" or invalid
        template = self._templates[index - 1]
        # Uncheck all first
        for cb in self._format_checks.values():
            cb.setChecked(False)
        # Check template formats
        for fmt in template.formats:
            if fmt in self._format_checks:
                self._format_checks[fmt].setChecked(True)

    def _on_choose_dir(self):
        """选择输出文件夹"""
        directory = QFileDialog.getExistingDirectory(
            self, "选择导出文件夹", self._output_dir or "",
        )
        if directory:
            self._output_dir = directory
            self._dir_label.setText(directory)

    def _on_export(self):
        """触发导出信号"""
        config = self.get_export_config()
        if not config.formats:
            from PyQt6.QtWidgets import QMessageBox
            QMessageBox.information(self, "提示", "请至少选择一种导出格式")
            return
        if not config.output_dir:
            # 未选择路径时主动弹窗选择
            self._on_choose_dir()
            config = self.get_export_config()
            if not config.output_dir:
                return
        self.export_requested.emit(config)

    def _on_re_export(self):
        """重新导出 — 重置并打开导出面板"""
        self.reset()
        self._on_export()

    @staticmethod
    def _open_output_dir(output_dir: str):
        """在文件管理器中打开输出目录"""
        if not os.path.isdir(output_dir):
            return
        try:
            if sys.platform == 'win32':
                os.startfile(output_dir)
            elif sys.platform == 'darwin':
                subprocess.run(['open', output_dir])
            else:
                subprocess.run(['xdg-open', output_dir])
        except Exception:
            pass
