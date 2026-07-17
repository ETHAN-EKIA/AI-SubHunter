"""
yt-dlp 在线视频下载封装
"""
import os
import re
import subprocess
import shutil
from typing import Optional, Callable
from config.constants import TEMP_DIR

# Python 3.14 对 IPv6 URL 校验更严格，yt-dlp 内部 urllib.parse 可能触发
try:
    import urllib.parse
    urllib.parse._check_bracketed_netloc = lambda netloc: None
except Exception:
    pass


def find_ytdlp() -> Optional[str]:
    return shutil.which('yt-dlp')


def is_available() -> bool:
    return find_ytdlp() is not None


def install_ytdlp() -> bool:
    try:
        subprocess.run(
            ["pip", "install", "yt-dlp"],
            capture_output=True, text=True,
            timeout=120
        )
        return find_ytdlp() is not None
    except Exception:
        return False


def download_video(url: str, output_dir: str = None, progress_callback: Callable[[float], None] = None) -> str:
    """下载在线视频，返回文件路径，失败抛异常"""
    url = url.strip()
    if not url:
        raise ValueError("URL 为空")
    if url.startswith("-"):
        raise ValueError("URL 不能以连字符开头")
    # 补全协议
    if not url.startswith(('http://', 'https://')):
        url = 'https://' + url

    if not is_available():
        if not install_ytdlp():
            raise RuntimeError("yt-dlp 不可用，自动安装失败")

    output_dir = output_dir or str(TEMP_DIR)
    os.makedirs(output_dir, exist_ok=True)

    ytdlp = find_ytdlp()
    before = set(os.listdir(output_dir))

    cmd = [
        str(ytdlp),
        '-o', os.path.join(output_dir, '%(title)s.%(ext)s'),
        '--newline', '--no-playlist',
        '--compat-options', '2022',
        '--remote-components', 'ejs:github',
        '--extractor-retries', '3',
        '--ignore-errors',
        url,
    ]
    process = subprocess.Popen(
        cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, 'CREATE_NO_WINDOW') else 0,
        env={**os.environ, 'PYTHONUTF8': '1'},
    )

    # 实时读 stdout 获取进度（bytes → str）
    stderr_lines = []
    download_re = re.compile(r'\[download\]\s+(\d+\.?\d*)%')
    while True:
        raw = process.stdout.readline()
        if not raw and process.poll() is not None:
            break
        if raw:
            line = raw.decode('utf-8', errors='replace').strip()
            m = download_re.search(line)
            if m and progress_callback:
                progress_callback(float(m.group(1)))

    # 把剩下的 stderr 读完（bytes 解码防 cp1252 崩溃）
    for raw in process.stderr:
        stderr_lines.append(raw.decode('utf-8', errors='replace').strip())
    process.wait()

    if process.returncode != 0:
        err_tail = '\n'.join(stderr_lines[-10:]) if stderr_lines else '(无错误输出)'
        raise RuntimeError(f"yt-dlp 下载失败 (exit={process.returncode})\n{err_tail}")

    after = set(os.listdir(output_dir))
    new_files = after - before
    video_exts = {'.mp4', '.mkv', '.webm', '.avi', '.mov', '.flv'}
    for f in sorted(new_files, key=lambda x: os.path.getmtime(os.path.join(output_dir, x)), reverse=True):
        if os.path.splitext(f)[1].lower() in video_exts:
            return os.path.join(output_dir, f)
    raise RuntimeError("下载完成但未找到新增视频文件")
