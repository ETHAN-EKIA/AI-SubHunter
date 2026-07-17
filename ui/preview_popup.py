"""
导出格式预览弹窗 — 悬停 500ms 后展示格式样例
"""
from __future__ import annotations

import json
from typing import List, Optional

from PyQt6.QtCore import QPoint, QTimer, Qt
from PyQt6.QtGui import QEnterEvent
from PyQt6.QtWidgets import (
    QApplication, QFrame, QHBoxLayout, QHeaderView, QLabel, QScrollArea,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from config.models import Segment
from utils.helpers import format_time


# ── 占位样例文本 ─────────────────────────────────────────────────

_PLACEHOLDER_SEGMENTS: List[Segment] = [
    Segment(start=0.0, end=2.5, text="大家好，欢迎观看今天的视频。", speaker="SPK0", segment_index=0),
    Segment(start=2.5, end=5.8, text="今天我们来讨论一下人工智能的最新发展。", speaker="SPK0", segment_index=1),
    Segment(start=5.8, end=9.2, text="首先，让我们看看什么是深度学习。", speaker="SPK1", segment_index=2),
    Segment(start=9.2, end=12.0, text="深度学习是机器学习的一个分支。", speaker="SPK1", segment_index=3),
    Segment(start=12.0, end=15.5, text="它使用多层神经网络来模拟人脑的工作方式。", speaker="SPK0", segment_index=4),
]


def _pick_sample(segments: Optional[List[Segment]]) -> List[Segment]:
    """取前 4 段用作预览，不足时使用占位段落"""
    if segments and len(segments) >= 2:
        return segments[:4]
    return _PLACEHOLDER_SEGMENTS[:4]


# ── 各格式预览内容生成 ──────────────────────────────────────────


def _build_txt_preview(segs: List[Segment]) -> str:
    lines = []
    for seg in segs:
        ts = format_time(seg.start, "plain")
        speaker = f"[{seg.speaker}] " if seg.speaker else ""
        lines.append(f"{ts} {speaker}{seg.text}")
    return "\n".join(lines)


def _build_md_preview(segs: List[Segment]) -> str:
    lines = ["# Transcription\n"]
    for seg in segs:
        ts = format_time(seg.start, "plain")
        speaker = f"**{seg.speaker}** " if seg.speaker else ""
        lines.append(f"`{ts}` {speaker}{seg.text}\n")
    return "\n".join(lines)


def _build_srt_preview(segs: List[Segment]) -> str:
    lines = []
    for idx, seg in enumerate(segs[:2], 1):
        start = format_time(seg.start, "srt")
        end = format_time(seg.end, "srt")
        text = seg.text
        if seg.speaker:
            text = f"[{seg.speaker}] {text}"
        lines.append(f"{idx}\n{start} --> {end}\n{text}\n")
    return "\n".join(lines)


def _build_vtt_preview(segs: List[Segment]) -> str:
    lines = ["WEBVTT\n"]
    for seg in segs[:2]:
        start = format_time(seg.start, "vtt")
        end = format_time(seg.end, "vtt")
        text = seg.text
        if seg.speaker:
            text = f"[{seg.speaker}] {text}"
        lines.append(f"{start} --> {end}\n{text}\n")
    return "\n".join(lines)


def _build_lrc_preview(segs: List[Segment]) -> str:
    lines = []
    for seg in segs[:2]:
        ts = format_time(seg.start, "lrc")
        text = seg.text
        if seg.speaker:
            text = f"({seg.speaker}) {text}"
        lines.append(f"{ts}{text}")
    return "\n".join(lines)


def _build_json_preview(segs: List[Segment]) -> str:
    data = []
    for seg in segs:
        entry = {
            "start": seg.start,
            "end": seg.end,
            "start_str": format_time(seg.start, "srt"),
            "text": seg.text,
        }
        if seg.speaker:
            entry["speaker"] = seg.speaker
        data.append(entry)
    return json.dumps(data, ensure_ascii=False, indent=2)


# ── 预览弹窗 ─────────────────────────────────────────────────────


_PREVIEW_DATA: dict = {}

for _key, _label in [
    ("txt", "TXT 纯文本预览"),
    ("md", "Markdown 预览"),
    ("docx", "Word DOCX 预览"),
    ("pdf", "PDF 预览"),
    ("srt", "SRT 字幕预览"),
    ("vtt", "VTT 字幕预览"),
    ("lrc", "LRC 歌词预览"),
    ("json", "JSON 预览"),
    ("xlsx", "Excel 表格预览"),
    ("csv", "CSV 表格预览"),
]:
    _PREVIEW_DATA[_key] = _label


class PreviewPopup(QFrame):
    """Mini 预览窗口，悬停在格式标签上 >500ms 后显示"""

    def __init__(self, format_key: str, sample_text: str, parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.WindowType.ToolTip | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setObjectName("previewPopup")

        self._format_key = format_key
        self._sample_text = sample_text

        self._setup_ui()

    def _setup_ui(self):
        # Outer shadow frame
        outer = QFrame(self)
        outer.setObjectName("previewOuter")
        outer.setStyleSheet("""
            QFrame#previewOuter {
                background: #FFFFFF;
                border: 1px solid #E0E0E0;
                border-radius: 10px;
            }
        """)

        layout = QVBoxLayout(outer)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # ── 阴影 ──
        self.setStyleSheet("""
            QFrame#previewPopup {
                background: transparent;
            }
        """)

        # ── 标题栏 ──
        title_bar = QFrame()
        title_bar.setStyleSheet("""
            QFrame {
                background: #F5F5F5;
                border-top-left-radius: 10px;
                border-top-right-radius: 10px;
                border-bottom: 1px solid #E0E0E0;
            }
        """)
        title_layout = QHBoxLayout(title_bar)
        title_layout.setContentsMargins(12, 6, 12, 6)

        icon_label = QLabel("📄")
        icon_label.setStyleSheet("font-size: 17px;")
        title_layout.addWidget(icon_label)

        title = QLabel(_PREVIEW_DATA.get(self._format_key, f"{self._format_key.upper()} 预览"))
        title.setStyleSheet("font-size: 15px; font-weight: bold; color: #424242;")
        title_layout.addWidget(title)
        title_layout.addStretch()

        layout.addWidget(title_bar)

        # ── 内容区 ──
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("""
            QScrollArea { background: #FFFFFF; border: none; }
            QScrollBar:vertical {
                background: transparent; width: 4px; margin: 0;
            }
            QScrollBar::handle:vertical {
                background: #E0E0E0; border-radius: 2px; min-height: 20px;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
        """)

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(12, 8, 12, 8)

        if self._format_key in ("xlsx", "csv"):
            # 表格预览
            table = self._build_table_preview()
            content_layout.addWidget(table)
        else:
            label = QLabel(self._sample_text)
            label.setWordWrap(True)
            label.setStyleSheet("""
                font-size: 14px; color: #424242; line-height: 1.5;
                font-family: "Microsoft YaHei", "Segoe UI", sans-serif;
            """)
            if self._format_key == "json":
                label.setStyleSheet(label.styleSheet() + """
                    font-family: "Consolas", "Courier New", monospace;
                    font-size: 13px;
                """)
            elif self._format_key == "md":
                # Markdown: show styled text, simple bold rendering
                text = self._sample_text
                text = text.replace("**", "")  # strip bold markers for clean display
                label.setText(text)
            content_layout.addWidget(label)

        scroll.setWidget(content)
        layout.addWidget(scroll, 1)

        # Container layout
        container_layout = QVBoxLayout(self)
        container_layout.setContentsMargins(6, 6, 6, 6)
        container_layout.addWidget(outer)

        self.setFixedSize(300, 200)

    def _build_table_preview(self) -> QTableWidget:
        """为 xlsx/csv 创建 3 列表格预览"""
        table = QTableWidget()
        table.setColumnCount(3)
        table.setHorizontalHeaderLabels(["时间", "发言人", "文本"])
        table.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.ResizeMode.Stretch,
        )
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)

        try:
            segs = json.loads(self._sample_text)
        except (json.JSONDecodeError, TypeError):
            segs = _PLACEHOLDER_SEGMENTS[:3]

        table.setRowCount(len(segs))
        for i, seg in enumerate(segs):
            if isinstance(seg, dict):
                ts = seg.get("start_str", seg.get("start", ""))
                spk = seg.get("speaker", "")
                txt = seg.get("text", "")
            else:
                ts = format_time(seg.start, "srt")
                spk = seg.speaker or ""
                txt = seg.text
            table.setItem(i, 0, QTableWidgetItem(str(ts)))
            table.setItem(i, 1, QTableWidgetItem(str(spk)))
            table.setItem(i, 2, QTableWidgetItem(str(txt)))

        table.setMaximumHeight(140)
        return table

    def show_at(self, global_pos: QPoint):
        """在指定全局坐标处显示弹窗，自动调整边界"""
        margin = 10
        x = global_pos.x()
        y = global_pos.y()

        # 获取屏幕几何
        screen_geom = QApplication.primaryScreen().availableGeometry()
        if x + self.width() + margin > screen_geom.width():
            x = screen_geom.width() - self.width() - margin
        if y + self.height() + margin > screen_geom.height():
            y = screen_geom.height() - self.height() - margin

        self.move(x, y)
        self.show()

    def enterEvent(self, event: QEnterEvent):
        """鼠标进入弹窗时不关闭"""
        super().enterEvent(event)

    def leaveEvent(self, event):
        """鼠标离开弹窗时自动关闭"""
        self.close()
        super().leaveEvent(event)


# ── 工具：根据格式生成预览文本 ──────────────────────────────────


def build_preview_text(format_key: str, segments: Optional[List[Segment]] = None) -> str:
    """根据格式类型和段落生成预览文本"""
    segs = _pick_sample(segments) if segments else _PLACEHOLDER_SEGMENTS[:4]

    builders = {
        "txt": _build_txt_preview,
        "md": _build_md_preview,
        "srt": _build_srt_preview,
        "vtt": _build_vtt_preview,
        "lrc": _build_lrc_preview,
        "json": _build_json_preview,
        "docx": lambda s: _build_txt_preview(s),
        "pdf": lambda s: _build_txt_preview(s),
        "xlsx": lambda s: _build_json_preview(s),
        "csv": lambda s: _build_json_preview(s),
    }

    builder = builders.get(format_key, _build_txt_preview)
    return builder(segs)
