"""
AI SubHunter 应用入口
"""
import sys
import os

# Windows cp1252 编码兼容 — 子进程/print 含中文不崩溃
os.environ.setdefault('PYTHONUTF8', '1')

# 确保项目根目录在 Python 路径中
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# ---- 打包环境子进程模式：跳过 GUI，直接执行转录 ----
# 必须在任何 GUI 导入之前检查 --transcribe-worker，否则 PyQt6 加载的 Qt DLL
# 会导致 torch 的 c10.dll 初始化失败 (WinError 1114)。
if "--transcribe-worker" in sys.argv:
    # PyInstaller --windowed 模式下 sys.std* 为 None，但底层 OS 句柄仍有效
    # 必须用 TextIOWrapper 包装，否则 sys.stdin.buffer 不存在且 print() 不能输出 str
    import io
    if sys.stdin is None:
        sys.stdin = io.TextIOWrapper(io.BufferedReader(io.FileIO(0, "rb")), encoding="utf-8", line_buffering=True)
    if sys.stdout is None:
        sys.stdout = io.TextIOWrapper(io.FileIO(1, "wb"), encoding="utf-8", line_buffering=True)
    from core.subproc_transcribe import _run
    sys.exit(_run())

# ---- DPI 非感知模式：强制 96 DPI 基准渲染，禁用 Qt 自动缩放 ----
os.environ["QT_ENABLE_HIGHDPI_SCALING"] = "0"
os.environ["QT_SCALE_FACTOR"] = "1"
os.environ["QT_AUTO_SCREEN_SCALE_FACTOR"] = "0"
os.environ["QT_FONT_DPI"] = "96"

# ---- 预加载 torch 以避免 c10.dll 与 Qt DLL 冲突 (WinError 1114) ----
try:
    import torch  # noqa: F401
except Exception:
    pass

from PyQt6.QtWidgets import QApplication, QMessageBox
from PyQt6.QtGui import QFont, QIcon


def main():
    """应用主入口"""
    # 确保缓存目录存在
    from config.constants import ensure_dirs, ASSETS_DIR
    ensure_dirs()

    app = QApplication(sys.argv)
    app.setApplicationName("AI SubHunter")
    app.setOrganizationName("AI SubHunter")
    app.setWindowIcon(QIcon(str(ASSETS_DIR / "logo.ico")))

    # 全局字体（不使用 QSS 设置字体以避免破坏 QVideoWidget HWND 渲染）
    _font = QFont("Microsoft YaHei", 13)
    _font.setFamilies([
        "Source Han Sans SC", "Noto Sans CJK SC",
        "Microsoft YaHei", "PingFang SC",
        "Helvetica Neue", "Arial", "sans-serif",
    ])
    app.setFont(_font)

    # 初始化数据库
    try:
        from database.schema import init_database
        init_database()
    except ImportError as e:
        QMessageBox.critical(None, "错误", f"数据库模块加载失败: {e}")
        sys.exit(1)

    # 加载持久化设置
    try:
        from database.repo import get_all_config
        config = get_all_config()
    except ImportError:
        config = {}

    # QtMultimedia 可用性检测
    try:
        from PyQt6.QtMultimedia import QMediaPlayer  # noqa: F401
    except ImportError:
        QMessageBox.warning(
            None, "提示",
            "Qt Multimedia 模块未安装，视频播放功能不可用。\n"
            "运行: pip install PyQt6.QtMultimedia"
        )

    # 创建并显示主窗口
    try:
        from ui.app import MainWindow
        window = MainWindow()
        window._apply_theme(config.get('theme', 'light'))
        window.show()
        # 下一事件循环迭代立即居中，用户看不到跳转过程
        from PyQt6.QtCore import QTimer
        QTimer.singleShot(0, window.center_and_resize)

        # torch 健康检查（延迟执行，不阻塞启动）
        def _check_torch():
            try:
                from core.torch_check import check_torch_available, get_torch_status_summary
                result = check_torch_available()
                if not result.get("ok"):
                    error = result.get("error", "")
                    msg = (
                        "⚠ 离线语音识别引擎加载失败\n\n"
                        "原因: torch (PyTorch) 加载失败，视频上传后将无法执行离线转写。\n\n"
                    )
                    if "1114" in error or "c10" in error or "DLL" in error:
                        msg += (
                            "这是由于 Python 3.14 与当前 torch 版本存在 DLL 兼容性问题。\n\n"
                            "解决方法:\n"
                            "1. 重新安装 torch（推荐）:\n"
                            "   pip install --force-reinstall torch\n\n"
                            "2. 或使用 CPU 版本:\n"
                            "   pip install --force-reinstall torch --index-url https://download.pytorch.org/whl/cpu\n\n"
                            "3. 你也可以使用「云端加速」模式:\n"
                            "   在工具栏切换到云端模式并配置 API Key\n\n"
                            f"详细错误: {error[:300]}"
                        )
                    else:
                        msg += (
                            f"错误详情:\n{error[:300]}\n\n"
                            "解决方法:\n"
                            "1. 重新安装 torch: pip install --force-reinstall torch\n"
                            "2. 使用云端加速模式\n"
                        )
                    QMessageBox.warning(None, "转写引擎不可用", msg)
            except ImportError:
                pass

        t2 = QTimer()
        t2.setSingleShot(True)
        t2.timeout.connect(_check_torch)
        t2.start(500)  # 窗口显示后再检查
        window._check_timer = t2
    except ImportError as e:
        QMessageBox.critical(None, "错误", f"UI 模块加载失败: {e}")
        sys.exit(1)

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
