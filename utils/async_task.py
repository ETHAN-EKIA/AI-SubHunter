"""
异步线程工具封装 — 防止UI卡顿的QThread基类
"""
from PyQt6.QtCore import QThread, pyqtSignal


class WorkerThread(QThread):
    """通用工作线程基类

    用法:
        class MyWorker(WorkerThread):
            def work(self):
                # 耗时操作
                self.progress.emit(50)
                return result

        worker = MyWorker()
        worker.finished.connect(on_finished)
        worker.error.connect(on_error)
        worker.start()
    """

    progress = pyqtSignal(float)      # 0-100
    message = pyqtSignal(str)         # 状态消息
    finished = pyqtSignal(object)     # 返回结果
    error = pyqtSignal(str)          # 错误消息

    def __init__(self, parent=None):
        super().__init__(parent)
        self._is_cancelled = False
        self._result = None

    def run(self):
        try:
            self._result = self.work()
            if not self._is_cancelled:
                self.finished.emit(self._result)
        except Exception as e:
            if not self._is_cancelled:
                self.error.emit(str(e))

    def work(self):
        """子类重写此方法执行耗时操作"""
        raise NotImplementedError

    def cancel(self):
        """取消任务（线程安全）"""
        self._is_cancelled = True

    @property
    def is_cancelled(self) -> bool:
        return self._is_cancelled

    @property
    def result(self):
        return self._result
