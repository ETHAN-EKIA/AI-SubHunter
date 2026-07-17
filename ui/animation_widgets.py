"""
带动画的自定义控件 — 包裹原生控件添加动画效果
"""
from PyQt6.QtCore import QPropertyAnimation, QEasingCurve, QTimer
from PyQt6.QtWidgets import (
    QFrame, QGraphicsOpacityEffect, QProgressBar, QPushButton, QVBoxLayout, QWidget,
)

from core.animation_manager import AnimationManager


class AnimatedDropZone(QWidget):
    """带动画的拖拽区包裹器 — 拖入高亮/松开回弹"""

    def __init__(self, dropzone_widget, parent=None):
        super().__init__(parent)
        self._dz = dropzone_widget
        self._anim = AnimationManager.instance()
        # Layout to contain original dropzone
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(dropzone_widget)
        # Connect original signals
        self._setup_animations()

    def _setup_animations(self):
        """Hook into drag events"""
        orig_drag_enter = self._dz.dragEnterEvent
        orig_drag_leave = self._dz.dragLeaveEvent
        orig_drop = self._dz.dropEvent

        def _on_drag_enter(event):
            self._anim.fade_in(self, 150)
            if orig_drag_enter:
                orig_drag_enter(event)
        self._dz.dragEnterEvent = _on_drag_enter

        def _on_drag_leave(event):
            self._anim.fade_out(self, 150)
            if orig_drag_leave:
                orig_drag_leave(event)
        self._dz.dragLeaveEvent = _on_drag_leave

        def _on_drop(event):
            if orig_drop:
                orig_drop(event)
            btn = self._dz.findChild(QPushButton)
            if btn:
                self._anim.scale_tap(btn)
        self._dz.dropEvent = _on_drop


class AnimatedTaskCard(QFrame):
    """带动画的任务卡片 — 状态切换色彩过渡"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._anim = AnimationManager.instance()
        self._status_colors = {
            'queued': '#9E9E9E',
            'extracting': '#42A5F5',
            'transcribing': '#AB47BC',
            'editing': '#FFA726',
            'done': '#66BB6A',
            'failed': '#EF5350',
        }

    def animate_status(self, new_status: str):
        """状态切换时触发颜色过渡（透明度闪烁脉冲）"""
        if not self._anim.is_enabled():
            return
        effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(effect)
        anim = QPropertyAnimation(effect, b"opacity")
        anim.setDuration(200)
        anim.setStartValue(0.6)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)


class AnimatedBubble(QFrame):
    """带动画的文本气泡 — ASR完成时淡入"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._anim = AnimationManager.instance()

    def fade_in_bubble(self, delay_ms: int = 0):
        """气泡淡入（可延迟，用于批量顺序出现）"""
        if not self._anim.is_enabled():
            self.setVisible(True)
            return
        self.setVisible(False)
        QTimer.singleShot(delay_ms, self._do_fade_in)

    def _do_fade_in(self):
        self.setVisible(True)
        self._anim.fade_in(self, 300)


class AnimatedExportBar:
    """导出进度条动画装饰器"""

    @staticmethod
    def animate_progress(progress_bar: QProgressBar, target: int,
                         duration_ms: int = 500):
        """平滑填充进度条"""
        if not AnimationManager.instance().is_enabled():
            progress_bar.setValue(target)
            return
        start_val = progress_bar.value()
        if start_val >= target:
            progress_bar.setValue(target)
            return

        anim = QPropertyAnimation(progress_bar, b"value")
        anim.setDuration(min(duration_ms, abs(target - start_val) * 10))
        anim.setStartValue(start_val)
        anim.setEndValue(target)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)
