"""
本地视频播放器控件 — 基于 QMediaPlayer
若 QtMultimedia 不可用，回退至占位标签
"""
from typing import List

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QSlider, QPushButton, QSizePolicy, QProgressBar,
)
from PyQt6.QtCore import Qt, pyqtSignal, QUrl
from PyQt6.QtGui import QPainter, QColor, QPen

# ── 尝试导入多媒体模块 ──────────────────────────────────────
try:
    from PyQt6.QtMultimedia import QMediaPlayer, QAudioOutput
    from PyQt6.QtMultimediaWidgets import QVideoWidget
    HAS_MULTIMEDIA = True
except ImportError:
    HAS_MULTIMEDIA = False
    QMediaPlayer = None
    QAudioOutput = None
    QVideoWidget = None


def _format_time(ms: int) -> str:
    """毫秒 -> mm:ss"""
    total_sec = ms // 1000
    m, s = divmod(total_sec, 60)
    return f"{m:02d}:{s:02d}"


class MarkedSlider(QSlider):
    """QSlider 子类，支持在进度条上绘制段落标记刻度"""

    def __init__(self, orientation, parent=None):
        super().__init__(orientation, parent)
        self._marks: List[float] = []  # 标记位置列表（毫秒）
        self._duration: int = 0

    def set_segment_marks(self, segments: List):
        """从 Segment 列表提取开始时间作为标记位置"""
        self._marks = [int(seg.start * 1000) for seg in segments]
        self.update()

    def set_duration(self, duration: int):
        self._duration = duration

    def paintEvent(self, event):
        super().paintEvent(event)
        if not self._marks or self._duration <= 0:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        pen = QPen(QColor("#BDBDBD"))
        pen.setWidth(2)
        painter.setPen(pen)

        slider_height = self.height()
        tick_height = 8
        y_start = slider_height - tick_height
        groove_left = 3  # 留一点边距
        groove_width = self.width() - 6

        for mark_ms in self._marks:
            ratio = mark_ms / self._duration
            x = int(groove_left + ratio * groove_width)
            x = max(groove_left, min(groove_width + groove_left - 1, x))
            painter.drawLine(x, y_start, x, slider_height)

        painter.end()


class VideoPlayer(QWidget):
    """视频播放控件 — 支持本地文件播放"""

    position_changed = pyqtSignal(float)  # 当前播放位置（秒）

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(320, 200)
        self._transcribe_progress = 0.0

        if HAS_MULTIMEDIA:
            self._build_with_player()
        else:
            self._build_fallback()

    # ── 完整播放器 ──────────────────────────────────────────

    def _build_with_player(self):
        self.media_player = QMediaPlayer()
        self.audio_output = QAudioOutput()
        self.media_player.setAudioOutput(self.audio_output)
        self.video_widget = QVideoWidget()
        self.media_player.setVideoOutput(self.video_widget)
        self.video_widget.setStyleSheet("background: transparent; border: none;")
        # QVideoWidget 创建自己的 HWND，不拦截 MainWindow 的拖放事件
        self.video_widget.setAcceptDrops(False)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # 视频画面
        layout.addWidget(self.video_widget, stretch=1)

        # 转写进度条（默认隐藏）
        self.transcribe_progress_bar = QProgressBar()
        self.transcribe_progress_bar.setFixedHeight(4)
        self.transcribe_progress_bar.setTextVisible(False)
        self.transcribe_progress_bar.setRange(0, 100)
        self.transcribe_progress_bar.setValue(0)
        self.transcribe_progress_bar.setVisible(False)
        self.transcribe_progress_bar.setStyleSheet(
            "QProgressBar { background: #E0E0E0; border: none; }"
            "QProgressBar::chunk { background: qlineargradient("
            "x1:0, y1:0, x2:1, y2:0,"
            "stop:0 #42A5F5, stop:1 #AB47BC); border-radius: 2px; }"
        )
        layout.addWidget(self.transcribe_progress_bar)

        # 控制栏
        controls = QHBoxLayout()
        controls.setContentsMargins(8, 4, 8, 4)
        controls.setSpacing(8)

        # 播放/暂停
        self.play_btn = QPushButton("▶")
        self.play_btn.setFixedWidth(40)
        self.play_btn.setObjectName("ghost")
        self.play_btn.clicked.connect(self._toggle_play)
        controls.addWidget(self.play_btn)

        # 进度条
        self.position_slider = MarkedSlider(Qt.Orientation.Horizontal)
        self.position_slider.setRange(0, 0)
        self.position_slider.sliderMoved.connect(self._on_seek)
        controls.addWidget(self.position_slider, stretch=1)

        # 时间标签
        self.time_label = QLabel("00:00 / 00:00")
        self.time_label.setObjectName("secondary")
        controls.addWidget(self.time_label)

        # 音量按钮
        self.vol_btn = QPushButton("🔊")
        self.vol_btn.setFixedWidth(36)
        self.vol_btn.setObjectName("ghost")
        self.vol_btn.clicked.connect(self._toggle_mute)
        controls.addWidget(self.vol_btn)

        # 音量滑块
        self.vol_slider = QSlider(Qt.Orientation.Horizontal)
        self.vol_slider.setRange(0, 100)
        self.vol_slider.setValue(70)
        self.vol_slider.setFixedWidth(100)
        self.vol_slider.valueChanged.connect(self._on_volume_changed)
        controls.addWidget(self.vol_slider)

        layout.addLayout(controls)

        # 初始音量
        self.audio_output.setVolume(0.7)

        # 信号连接
        self.media_player.positionChanged.connect(self._on_position_changed)
        self.media_player.durationChanged.connect(self._on_duration_changed)
        self.media_player.playbackStateChanged.connect(self._on_state_changed)

        self.media_player.errorOccurred.connect(self._on_player_error)
        self.media_player.mediaStatusChanged.connect(self._on_media_status)
    # ── 回退：纯标签 ────────────────────────────────────────

    def _build_fallback(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.fallback_label = QLabel("视频预览区域")
        self.fallback_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter | Qt.AlignmentFlag.AlignVCenter
        )
        self.fallback_label.setStyleSheet(
            "background: #2D2D2D; color: #9E9E9E; font-size: 21px;"
        )
        self.fallback_label.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        layout.addWidget(self.fallback_label)

    def set_segment_marks(self, segments):
        """将段落标记传递给进度条"""
        if HAS_MULTIMEDIA and hasattr(self, 'position_slider'):
            self.position_slider.set_segment_marks(segments)

    # ── 公开方法 ──────────────────────────────────────────────

    def load_video(self, path: str):
        """加载本地视频文件"""
        if HAS_MULTIMEDIA:
            self.media_player.setSource(QUrl.fromLocalFile(path))
            # 延迟播放，给 QVideoWidget 完成布局的时间
            from PyQt6.QtCore import QTimer
            QTimer.singleShot(500, self.media_player.play)
        else:
            self.fallback_label.setText(f"视频预览区域\n(未安装 Qt Multimedia)\n{path}")

    def clear_video(self):
        """清除视频画面"""
        if HAS_MULTIMEDIA:
            self.media_player.stop()
            self.media_player.setSource(QUrl())

    def set_transcribe_progress(self, percent: float):
        """更新转写进度进度条（0-100），完成后自动隐藏"""
        if not HAS_MULTIMEDIA:
            return
        self._transcribe_progress = percent
        self.transcribe_progress_bar.setValue(int(percent))
        self.transcribe_progress_bar.setVisible(percent > 0 and percent < 100)
        if percent >= 100:
            # 短暂显示 100% 后隐藏
            from PyQt6.QtCore import QTimer
            QTimer.singleShot(1500, lambda: self.transcribe_progress_bar.setVisible(False))

    def play(self):
        if HAS_MULTIMEDIA:
            self.media_player.play()

    def pause(self):
        if HAS_MULTIMEDIA:
            self.media_player.pause()

    def stop(self):
        if HAS_MULTIMEDIA:
            self.media_player.stop()

    def seek(self, time_sec: float):
        """跳转到指定秒数"""
        if HAS_MULTIMEDIA:
            self.media_player.setPosition(int(time_sec * 1000))

    def get_position(self) -> float:
        """获取当前播放位置（秒）"""
        if HAS_MULTIMEDIA:
            return self.media_player.position() / 1000.0
        return 0.0

    def set_volume(self, v: int):
        """设置音量 0-100"""
        v = max(0, min(100, v))
        if HAS_MULTIMEDIA:
            self.vol_slider.setValue(v)
            self.audio_output.setVolume(v / 100.0)

    # ── 内部槽 ────────────────────────────────────────────────

    def _toggle_play(self):
        if self.media_player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.media_player.pause()
        else:
            self.media_player.play()

    def _toggle_mute(self):
        muted = self.audio_output.isMuted()
        self.audio_output.setMuted(not muted)

    def _on_seek(self, pos: int):
        self.media_player.setPosition(pos)

    def _on_position_changed(self, pos: int):
        if not self.position_slider.isSliderDown():
            self.position_slider.setValue(pos)
        total = self.media_player.duration()
        self.time_label.setText(
            f"{_format_time(pos)} / {_format_time(total)}"
        )
        self.position_changed.emit(pos / 1000.0)

    def _on_duration_changed(self, duration: int):
        self.position_slider.setRange(0, duration)
        self.position_slider.set_duration(duration)
        self.time_label.setText(
            f"{_format_time(0)} / {_format_time(duration)}"
        )

    def _on_state_changed(self, state: QMediaPlayer.PlaybackState):
        if state == QMediaPlayer.PlaybackState.PlayingState:
            self.play_btn.setText("⏸")
        else:
            self.play_btn.setText("▶")

    def _on_volume_changed(self, v: int):
        if HAS_MULTIMEDIA:
            self.audio_output.setVolume(v / 100.0)

    # ── 错误处理 & 媒体状态 ─────────────────────────────────

    def _on_player_error(self, error, error_string):
        """QMediaPlayer 错误回调"""
        self._show_overlay(f"播放错误: {error_string}")

    def _on_media_status(self, status):
        """媒体加载状态变化"""
        if status == QMediaPlayer.MediaStatus.InvalidMedia:
            self._show_overlay("无法播放此文件（格式不支持或文件已损坏）")

    def _show_overlay(self, text: str):
        """在视频区域上方显示覆盖提示文字"""
        if not HAS_MULTIMEDIA:
            return
        from PyQt6.QtWidgets import QLabel as _QL
        overlay = _QL(text, self.video_widget)
        overlay.setAlignment(Qt.AlignmentFlag.AlignCenter | Qt.AlignmentFlag.AlignVCenter)
        overlay.setStyleSheet(
            "background: rgba(0,0,0,180); color: #FFCDD2; "
            "font-size: 17px; padding: 16px; border-radius: 8px;"
        )
        overlay.setWordWrap(True)
        overlay.setGeometry(self.video_widget.rect())
        overlay.show()
        QTimer.singleShot(4000, overlay.deleteLater)

    def resizeEvent(self, event):
        """窗口调整大小时同步覆盖标签尺寸"""
        super().resizeEvent(event)
        if HAS_MULTIMEDIA:
            for child in self.video_widget.children():
                if isinstance(child, QLabel) and child.parent() == self.video_widget:
                    child.setGeometry(self.video_widget.rect())
