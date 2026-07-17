"""
通用工具函数 — 包含临时文件清理、onboarding 检查等
"""
import re
import os
import shutil
from datetime import datetime


def format_time(seconds: float, fmt: str = "srt") -> str:
    """将秒数格式化为时间字符串

    fmt:
        "srt"  → 00:00:03,500
        "vtt"  → 00:00:03.500
        "lrc"  → [00:03.50]
        "plain" → 00:00:03
    """
    h, r = divmod(int(seconds), 3600)
    m, s = divmod(r, 60)
    ms = int((seconds % 1) * 1000)

    if fmt == "srt":
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"
    elif fmt == "vtt":
        return f"{h:02d}:{m:02d}:{s:02d}.{ms:03d}"
    elif fmt == "lrc":
        return f"[{m:02d}:{s:02d}.{ms//10:02d}]"
    else:  # plain
        return f"{h:02d}:{m:02d}:{s:02d}"


def parse_time(time_str: str) -> float:
    """解析时间字符串为秒数

    支持格式: "00:03:05,500" / "00:03:05.500" / "03:05" / "185.5"
    """
    # SRT格式: 00:03:05,500
    m = re.match(r'(\d+):(\d+):(\d+)[,.](\d+)', time_str)
    if m:
        return int(m.group(1))*3600 + int(m.group(2))*60 + int(m.group(3)) + int(m.group(4))/1000
    # MM:SS
    m = re.match(r'(\d+):(\d+)', time_str)
    if m:
        return int(m.group(1))*60 + int(m.group(2))
    # 纯秒
    try:
        return float(time_str)
    except ValueError:
        return 0.0


def format_file_size(size_bytes: int) -> str:
    """格式化文件大小"""
    for unit in ['B', 'KB', 'MB', 'GB']:
        if size_bytes < 1024:
            return f"{size_bytes:.1f}{unit}"
        size_bytes /= 1024
    return f"{size_bytes:.1f}TB"


def sanitize_filename(name: str) -> str:
    """清理文件名中的非法字符"""
    # Windows非法字符: \ / : * ? " < > |
    name = re.sub(r'[\\/:*?"<>|]', '_', name)
    name = re.sub(r'\s+', ' ', name).strip()
    if len(name) > 200:
        name = name[:200]
    return name or "untitled"


def apply_naming_rule(rule: str, video_name: str, **kwargs) -> str:
    """应用命名规则模板

    支持变量: {video_name}, {date}, {time}, {model}, {language}
    """
    now = datetime.now()
    replacements = {
        '{video_name}': sanitize_filename(video_name),
        '{date}': now.strftime('%Y%m%d'),
        '{time}': now.strftime('%H%M%S'),
        '{model}': kwargs.get('model', 'whisper'),
        '{language}': kwargs.get('language', 'auto'),
    }
    result = rule
    for key, val in replacements.items():
        result = result.replace(key, val)
    return sanitize_filename(result)


def clean_temp_files(directory: str = None, older_than_days: int = 7):
    """清理临时文件"""
    import time
    from config.constants import TEMP_DIR

    directory = directory or str(TEMP_DIR)
    if not os.path.exists(directory):
        return

    now = time.time()
    cutoff = now - older_than_days * 86400
    for fname in os.listdir(directory):
        fpath = os.path.join(directory, fname)
        try:
            if os.path.isfile(fpath) and os.path.getmtime(fpath) < cutoff:
                os.remove(fpath)
        except OSError:
            pass


def get_temp_size(directory: str = None) -> int:
    """获取临时目录总大小(bytes)"""
    directory = directory or str(TEMP_DIR)
    if not os.path.exists(directory):
        return 0
    total = 0
    for dirpath, _, filenames in os.walk(directory):
        for f in filenames:
            try:
                total += os.path.getsize(os.path.join(dirpath, f))
            except OSError:
                pass
    return total


def cleanup_on_exit(force: bool = False) -> int:
    """应用退出时清理临时文件和缓存

    Args:
        force: 若为 True，删除所有临时文件；否则仅删除过期文件

    Returns:
        释放的磁盘空间字节数
    """
    from config.constants import TEMP_DIR, CACHE_DIR
    import time
    import logging

    logging.getLogger(__name__).info("开始退出清理...")

    freed = 0

    # 1. 清理 TEMP_DIR 中的临时文件
    if TEMP_DIR.exists():
        now = time.time()
        cutoff = now - (0 if force else 7 * 86400)
        for fname in os.listdir(str(TEMP_DIR)):
            fpath = os.path.join(str(TEMP_DIR), fname)
            try:
                if os.path.isfile(fpath):
                    mtime = os.path.getmtime(fpath)
                    if force or mtime < cutoff:
                        file_size = os.path.getsize(fpath)
                        os.remove(fpath)
                        freed += file_size
                        logging.getLogger(__name__).debug(f"已删除临时文件: {fpath}")
                elif os.path.isdir(fpath):
                    # 递归清理子目录
                    for dirpath, _, filenames in os.walk(fpath, topdown=False):
                        for fn in filenames:
                            fp = os.path.join(dirpath, fn)
                            try:
                                mtime = os.path.getmtime(fp)
                                if force or mtime < cutoff:
                                    file_size = os.path.getsize(fp)
                                    os.remove(fp)
                                    freed += file_size
                            except OSError:
                                pass
                        try:
                            os.rmdir(dirpath)
                        except OSError:
                            pass
            except OSError:
                pass

    # 2. 清理下载缓存 (CACHE_DIR 下的临时文件, 保留 .db)
    if CACHE_DIR.exists():
        cache_files = [
            os.path.join(str(CACHE_DIR), f)
            for f in os.listdir(str(CACHE_DIR))
            if f.endswith(('.tmp', '.temp', '.part', '.download'))
        ]
        for fpath in cache_files:
            try:
                if os.path.isfile(fpath):
                    freed += os.path.getsize(fpath)
                    os.remove(fpath)
                    logging.getLogger(__name__).debug(f"已删除缓存文件: {fpath}")
            except OSError:
                pass

    # 3. 删除空的临时子目录
    if TEMP_DIR.exists():
        for fname in os.listdir(str(TEMP_DIR)):
            fpath = os.path.join(str(TEMP_DIR), fname)
            try:
                if os.path.isdir(fpath):
                    try:
                        os.rmdir(fpath)
                    except OSError:
                        pass
            except OSError:
                pass

    logging.getLogger(__name__).info(
        f"退出清理完成，释放空间: {format_file_size(freed)}"
    )
    return freed


def get_cache_size() -> int:
    """获取缓存总大小（临时目录 + 缓存目录下的临时文件）

    Returns:
        总字节数
    """
    from config.constants import TEMP_DIR, CACHE_DIR

    total = get_temp_size(str(TEMP_DIR))

    # 加上 CACHE_DIR 中的临时文件（排除 .db 和 whisper 模型缓存）
    if CACHE_DIR.exists():
        for fname in os.listdir(str(CACHE_DIR)):
            fpath = os.path.join(str(CACHE_DIR), fname)
            if fname.endswith(('.tmp', '.temp', '.part', '.download')):
                try:
                    total += os.path.getsize(fpath)
                except OSError:
                    pass

    return total


# ── 缓存管理 (Cache Cleanup Panel support) ──────────────────────────────


def get_model_cache_size() -> int:
    """获取 Whisper 模型缓存目录大小 (bytes)"""
    from config.constants import MODEL_CACHE_DIR

    if not MODEL_CACHE_DIR.exists():
        return 0
    total = 0
    for dirpath, _, filenames in os.walk(str(MODEL_CACHE_DIR)):
        for f in filenames:
            try:
                total += os.path.getsize(os.path.join(dirpath, f))
            except OSError:
                pass
    return total


def get_cache_sizes() -> dict:
    """返回各类缓存大小的字典

    Returns:
        dict with keys: temp_size, model_size, total_size
    """
    from config.constants import TEMP_DIR

    temp_size = get_temp_size(str(TEMP_DIR))
    model_size = get_model_cache_size()
    total_size = temp_size + model_size
    return {
        "temp_size": temp_size,
        "model_size": model_size,
        "total_size": total_size,
    }


def _get_active_task_ids() -> set:
    """获取当前正在运行的任务ID集合，跳过这些临时文件夹"""
    try:
        from PyQt6.QtWidgets import QApplication
        app = QApplication.instance()
        if app is None:
            return set()
        engine = getattr(app, '_task_engine', None)
        if engine is not None and hasattr(engine, 'active'):
            return set(engine.active.keys())
    except Exception:
        pass
    return set()


def clean_cache(cache_type: str = "all") -> int:
    """清理指定的缓存类型

    Args:
        cache_type: "temp" / "model" / "download" / "all"

    Returns:
        释放的字节数
    """
    from config.constants import TEMP_DIR, MODEL_CACHE_DIR

    freed = 0

    # 获取正在运行的任务ID，跳过其 temp 子目录
    _active_ids = _get_active_task_ids()

    def _rmtree_ignore_inuse(d: str):
        """删除目录树，跳过被占用的文件"""
        nonlocal freed
        for dirpath, _, filenames in os.walk(d, topdown=False):
            for fn in filenames:
                fp = os.path.join(dirpath, fn)
                try:
                    fsize = os.path.getsize(fp)
                    os.remove(fp)
                    freed += fsize
                except OSError:
                    pass
            try:
                os.rmdir(dirpath)
            except OSError:
                pass

    if cache_type in ("temp", "all"):
        if TEMP_DIR.exists():
            for fname in os.listdir(str(TEMP_DIR)):
                # 跳过正在运行任务的临时目录
                if fname in _active_ids:
                    continue
                fpath = os.path.join(str(TEMP_DIR), fname)
                try:
                    if os.path.isfile(fpath):
                        freed += os.path.getsize(fpath)
                        os.remove(fpath)
                    elif os.path.isdir(fpath):
                        _rmtree_ignore_inuse(fpath)
                except OSError:
                    pass

    if cache_type in ("model", "all"):
        if MODEL_CACHE_DIR.exists():
            for fname in os.listdir(str(MODEL_CACHE_DIR)):
                fpath = os.path.join(str(MODEL_CACHE_DIR), fname)
                try:
                    if os.path.isfile(fpath):
                        freed += os.path.getsize(fpath)
                        os.remove(fpath)
                    elif os.path.isdir(fpath):
                        shutil.rmtree(fpath, ignore_errors=True)
                except OSError:
                    pass

    if cache_type in ("download", "all"):
        # Downloads also live in TEMP_DIR, already cleaned above in "all" mode
        if cache_type == "download":
            if TEMP_DIR.exists():
                for fname in os.listdir(str(TEMP_DIR)):
                    if fname in _active_ids:
                        continue
                    fpath = os.path.join(str(TEMP_DIR), fname)
                    try:
                        if os.path.isfile(fpath):
                            freed += os.path.getsize(fpath)
                            os.remove(fpath)
                        elif os.path.isdir(fpath):
                            _rmtree_ignore_inuse(fpath)
                    except OSError:
                        pass

    # Save last clean timestamp to app config
    _save_last_clean_time()

    return freed


_CLEAN_TIME_FILE = None


def _get_clean_time_path() -> str:
    global _CLEAN_TIME_FILE
    if _CLEAN_TIME_FILE is None:
        from config.constants import CACHE_DIR
        _CLEAN_TIME_FILE = os.path.join(str(CACHE_DIR), "last_clean.json")
    return _CLEAN_TIME_FILE


def _save_last_clean_time():
    """将上次清理时间写入缓存目录"""
    path = _get_clean_time_path()
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"last_clean": datetime.now().isoformat()}, f)
    except OSError:
        pass


def get_last_clean_time() -> str:
    """读取上次清理时间的 ISO 字符串，无可信历史时返回空串"""
    path = _get_clean_time_path()
    if not os.path.exists(path):
        return ""
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data.get("last_clean", "")
    except (OSError, json.JSONDecodeError):
        return ""
