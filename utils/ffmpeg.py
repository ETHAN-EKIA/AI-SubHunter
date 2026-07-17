"""
FFmpeg 检测 + 子进程封装
零成本策略：启动时检测系统FFmpeg，不存在则引导安装
"""
import os
import shutil
import subprocess
import sys
from typing import Optional, List, Tuple
from config.constants import IS_WINDOWS, AUDIO_SAMPLE_RATE, AUDIO_CHANNELS


def find_ffmpeg() -> Optional[str]:
    """查找系统中可用的FFmpeg路径"""
    # 1. 检查内置目录（打包的FFmpeg优先）
    from config.constants import FFMPEG_DIR
    exe_name = 'ffmpeg.exe' if IS_WINDOWS else 'ffmpeg'

    # 1a. PyInstaller 打包环境: assets 在 _MEIPASS 下, 不在 sys.executable 同级
    if getattr(sys, 'frozen', False):
        mei_dir = getattr(sys, '_MEIPASS', None)
        if mei_dir:
            mei_ffmpeg = os.path.join(mei_dir, 'assets', 'ffmpeg', exe_name)
            if os.path.isfile(mei_ffmpeg):
                return mei_ffmpeg

    # 1b. 常规 FFMPEG_DIR
    builtin = FFMPEG_DIR / exe_name
    if builtin.exists():
        return str(builtin)

    # 2. 检查系统PATH
    ffmpeg_path = shutil.which(exe_name)
    if ffmpeg_path:
        return ffmpeg_path
    return None


def find_ffprobe() -> Optional[str]:
    """查找ffprobe"""
    # 1. 检查内置目录（打包的FFprobe优先）
    from config.constants import FFMPEG_DIR
    exe_name = 'ffprobe.exe' if IS_WINDOWS else 'ffprobe'

    # 1a. PyInstaller 打包环境
    if getattr(sys, 'frozen', False):
        mei_dir = getattr(sys, '_MEIPASS', None)
        if mei_dir:
            mei_ffprobe = os.path.join(mei_dir, 'assets', 'ffmpeg', exe_name)
            if os.path.isfile(mei_ffprobe):
                return mei_ffprobe

    # 1b. 常规 FFMPEG_DIR
    builtin = FFMPEG_DIR / exe_name
    if builtin.exists():
        return str(builtin)

    # 2. 检查系统PATH
    ffprobe_path = shutil.which(exe_name)
    if ffprobe_path:
        return ffprobe_path
    return None


def is_ffmpeg_available() -> bool:
    return find_ffmpeg() is not None


def run_ffmpeg(args: List[str], timeout: Optional[int] = None,
               progress_callback: callable = None, duration_sec: float = 0) -> Tuple[bool, str, str]:
    """运行FFmpeg命令，返回 (success, stdout, stderr)

    支持实时进度回调：传入 progress_callback(percent_float)，
    配合 duration_sec 可解析 ffmpeg 的 time= 输出计算百分比。
    """
    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        return False, "", (
            "FFmpeg 未安装，请访问 https://ffmpeg.org/download.html 下载安装后重试。"
        )
    try:
        if progress_callback and duration_sec > 0:
            # 实时模式：读取 stderr 逐行解析 time=
            proc = subprocess.Popen(
                [ffmpeg] + args,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            stdout_lines = []
            stderr_lines = []
            import re, time as _time
            time_re = re.compile(r"time=(\d+):(\d+):(\d+\.\d+)")
            start = _time.time()
            for line in proc.stderr:
                stderr_lines.append(line)
                m = time_re.search(line)
                if m:
                    h, m_, s = float(m.group(1)), float(m.group(2)), float(m.group(3))
                    elapsed = h * 3600 + m_ * 60 + s
                    pct = min(elapsed / duration_sec * 100, 99.9)
                    progress_callback(pct)
                if timeout and (_time.time() - start) > timeout:
                    proc.kill()
                    return False, "", "处理超时"
            proc.wait()
            stdout_data = "".join(stdout_lines)
            stderr_data = "".join(stderr_lines)
            return proc.returncode == 0, stdout_data, stderr_data
        else:
            result = subprocess.run(
                [ffmpeg] + args,
                capture_output=True, text=True,
                timeout=timeout
            )
            return result.returncode == 0, result.stdout, result.stderr
    except subprocess.TimeoutExpired:
        return False, "", (
            "处理超时，视频文件过大或系统资源不足，请尝试分片处理。"
        )
    except FileNotFoundError:
        return False, "", (
            "FFmpeg 组件缺失，请重新安装或手动配置环境变量。"
        )


def run_ffprobe(args: List[str], timeout: int = 30) -> Tuple[bool, str, str]:
    """运行ffprobe命令"""
    ffprobe = find_ffprobe()
    if not ffprobe:
        return False, "", "FFprobe 未安装"
    try:
        result = subprocess.run(
            [ffprobe] + args,
            capture_output=True, text=True,
            timeout=timeout
        )
        return result.returncode == 0, result.stdout, result.stderr
    except Exception as e:
        return False, "", str(e)


def get_media_info(video_path: str) -> dict:
    """使用ffprobe获取媒体元信息"""
    ok, out, err = run_ffprobe([
        '-v', 'quiet', '-print_format', 'json',
        '-show_format', '-show_streams',
        video_path
    ])
    if not ok:
        return {"error": err}
    import json as json_mod
    try:
        return json_mod.loads(out)
    except Exception:
        return {"error": "解析媒体信息失败"}


def check_video_has_audio(video_path: str) -> bool:
    """检测视频是否包含音频流"""
    ok, out, err = run_ffprobe([
        '-v', 'error', '-select_streams', 'a:0',
        '-show_entries', 'stream=codec_type',
        '-of', 'csv=p=0', video_path
    ])
    return ok and out.strip() == 'audio'


def extract_audio(
    video_path: str,
    output_path: str,
    stream_index: int = 0,
    sample_rate: int = AUDIO_SAMPLE_RATE,
    channels: int = AUDIO_CHANNELS,
    duration_sec: float = 0,
    progress_callback: callable = None,
) -> Tuple[bool, str]:
    """提取视频中的音频为WAV格式

    Args:
        video_path: 视频文件路径
        output_path: 输出WAV路径
        stream_index: 音轨索引
        sample_rate: 采样率(Whisper最优16000)
        channels: 声道数(1=单声道)
        duration_sec: 视频时长（秒），传值后开启实时进度回调
        progress_callback: 进度回调函数(percent 0-100)

    Returns:
        (success, error_message)
    """
    ok, _, err = run_ffmpeg([
        '-i', video_path,
        '-vn',
        '-acodec', 'pcm_s16le',
        '-ar', str(sample_rate),
        '-ac', str(channels),
        '-map', f'0:a:{stream_index}',
        output_path,
        '-y'
    ], timeout=3600, duration_sec=duration_sec, progress_callback=progress_callback)
    if not ok:
        return False, err
    return True, ""


def split_audio(
    input_path: str,
    output_dir: str,
    segment_seconds: int = 1800
) -> List[str]:
    """将长音频分片

    Returns:
        分片文件路径列表
    """
    os.makedirs(output_dir, exist_ok=True)
    pattern = os.path.join(output_dir, "chunk_%03d.wav")
    ok, _, err = run_ffmpeg([
        '-i', input_path,
        '-f', 'segment',
        '-segment_time', str(segment_seconds),
        '-c', 'copy',
        pattern,
        '-y'
    ], timeout=3600)
    if not ok:
        return [input_path]  # 分片失败，返回原文件
    # 收集分片文件
    import glob
    chunks = sorted(glob.glob(os.path.join(output_dir, "chunk_*.wav")))
    return chunks if chunks else [input_path]


def denoise_audio(input_path: str, output_path: str, level: str = "medium") -> Tuple[bool, str]:
    """音频降噪预处理

    Args:
        level: "light" / "medium" / "strong"
    """
    filters = {
        "light": "afftdn=nf=-25",
        "medium": "anlmdn=s=7:p=0.5:o=2:r=0.003",
        "strong": "afftdn=nf=-35,anlmdn=s=7:p=0.5:o=2:r=0.003",
    }
    af = filters.get(level, filters["medium"])
    ok, _, err = run_ffmpeg([
        '-i', input_path,
        '-af', af,
        output_path,
        '-y'
    ], timeout=600)
    return ok, err


def normalize_audio(
    input_path: str, output_path: str,
    strength: str = "medium"
) -> Tuple[bool, str]:
    """动态音量均衡 — 使用dynaudnorm和loudnorm

    使音频音量保持平稳，避免忽大忽小。

    Args:
        strength: "light" / "medium" / "strong"
    """
    filters = {
        "light": "dynaudnorm=p=0.9:m=100",
        "medium": "dynaudnorm=p=0.95:m=100,alimiter=limit=0.9",
        "strong": "dynaudnorm=p=0.99:m=100:r=0.9,alimiter=limit=0.85",
    }
    af = filters.get(strength, filters["medium"])
    ok, _, err = run_ffmpeg([
        '-i', input_path,
        '-af', af,
        output_path,
        '-y'
    ], timeout=600)
    return ok, err


def reduce_background_music(
    input_path: str, output_path: str,
    strength: str = "medium"
) -> Tuple[bool, str]:
    """压低背景音乐 / 突出人声

    使用FFmpeg的afftdn降噪 + equalizer人声增强

    Args:
        strength: "light" / "medium" / "strong"
    """
    filters = {
        "light": "afftdn=nf=-20,equalizer=f=300:t=q:w=1:g=3",
        "medium": "afftdn=nf=-30,equalizer=f=300:t=q:w=1:g=5",
        "strong": "afftdn=nf=-40,equalizer=f=300:t=q:w=1:g=8",
    }
    af = filters.get(strength, filters["medium"])
    ok, _, err = run_ffmpeg([
        '-i', input_path,
        '-af', af,
        output_path,
        '-y'
    ], timeout=600)
    return ok, err


def get_audio_streams(video_path: str) -> list:
    """获取视频文件的音轨列表"""
    ok, out, err = run_ffprobe([
        '-v', 'error', '-select_streams', 'a',
        '-show_entries', 'stream=index:stream_tags=language',
        '-of', 'json',
        video_path
    ])
    if not ok:
        return []
    import json as json_mod
    try:
        data = json_mod.loads(out)
        return data.get('streams', [])
    except Exception:
        return []


def burn_subtitles(video_path: str, subtitle_path: str, output_path: str) -> Tuple[bool, str]:
    """将字幕文件嵌入视频（烧录 hardcode）

    Args:
        video_path: 源视频路径
        subtitle_path: SRT/VTT/ASS 字幕文件路径
        output_path: 输出视频路径

    Returns:
        (success, error_message)
    """
    # 判断字幕格式以选择适合的 filter
    ext = os.path.splitext(subtitle_path)[1].lower()
    # 用 fspath 避免路径中特殊字符破坏 filter 语法
    safe_path = subtitle_path.replace("'", r"'\''")
    if ext == '.ass':
        filter_str = f"ass={safe_path}"
    else:
        filter_str = f"subtitles={safe_path}"

    ok, _, err = run_ffmpeg([
        '-i', video_path,
        '-vf', filter_str,
        '-c:a', 'copy',
        output_path,
        '-y'
    ], timeout=7200)
    if not ok:
        return False, err
    return True, ""


def extract_audio_only(video_path: str, output_path: str, format: str = "mp3") -> Tuple[bool, str]:
    """从视频中提取纯音频文件（不保留视频）

    Args:
        video_path: 源视频路径
        output_path: 输出音频路径
        format: 音频格式 — mp3 / wav / flac / ogg

    Returns:
        (success, error_message)
    """
    codec_map = {
        "mp3": "libmp3lame",
        "wav": "pcm_s16le",
        "flac": "flac",
        "ogg": "libvorbis",
    }
    acodec = codec_map.get(format, "libmp3lame")
    ok, _, err = run_ffmpeg([
        '-i', video_path,
        '-vn',
        '-acodec', acodec,
        output_path,
        '-y'
    ], timeout=3600)
    if not ok:
        return False, err
    return True, ""
