"""
全局常量定义 — 零成本、跨平台、模块间唯一通信契约
"""

import os
import sys
import platform
from pathlib import Path

# ======================== 应用信息 ========================
APP_NAME = "AI SubHunter"
APP_VERSION = "1.0.0"
APP_DISPLAY_NAME = "AI SubHunter"
ORG_NAME = "AI SubHunter"

# ======================== 路径常量 ========================
def _get_base_dir() -> Path:
    """应用根目录（兼容开发模式和打包后模式）

    PyInstaller 将 assets 释放到 sys._MEIPASS 临时目录，
    不在 sys.executable 同级。
    """
    if getattr(sys, 'frozen', False):
        mei = getattr(sys, '_MEIPASS', None)
        if mei:
            return Path(mei)
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent

BASE_DIR = _get_base_dir()
ASSETS_DIR = BASE_DIR / "assets"
FONTS_DIR = ASSETS_DIR / "fonts"
FFMPEG_DIR = ASSETS_DIR / "ffmpeg"
CACHE_DIR = Path.home() / ".cache" / "aisubhunter"
MODEL_CACHE_DIR = Path.home() / ".cache" / "whisper"
TEMP_DIR = CACHE_DIR / "temp"


def ensure_dirs():
    """Ensure required directories exist (call once at startup)"""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    TEMP_DIR.mkdir(parents=True, exist_ok=True)

# ======================== 支持的视频格式 ========================
SUPPORTED_VIDEO_EXTENSIONS = [
    '.mp4', '.mov', '.mkv', '.avi', '.flv', '.webm',
    '.m4v', '.wmv', '.rmvb', '.vob', '.ts', '.mts',
    '.3gp', '.mpeg', '.mpg', '.m2ts', '.divx', '.asf',
]

SUPPORTED_VIDEO_EXTENSIONS_SET = set(SUPPORTED_VIDEO_EXTENSIONS)

# ======================== 导出格式定义 ========================
EXPORT_FORMATS = {
    'txt':  {'label': 'TXT 纯文本',     'group': 'office',  'ext': '.txt'},
    'md':   {'label': 'Markdown',       'group': 'office',  'ext': '.md'},
    'docx': {'label': 'Word DOCX',      'group': 'office',  'ext': '.docx'},
    'pdf':  {'label': 'PDF 文档',       'group': 'office',  'ext': '.pdf'},
    'xlsx': {'label': 'Excel 表格',     'group': 'office',  'ext': '.xlsx'},
    'csv':  {'label': 'CSV 表格',       'group': 'office',  'ext': '.csv'},
    'srt':  {'label': 'SRT 字幕',       'group': 'subtitle','ext': '.srt'},
    'vtt':  {'label': 'VTT 字幕',       'group': 'subtitle','ext': '.vtt'},
    'lrc':  {'label': 'LRC 歌词',       'group': 'subtitle','ext': '.lrc'},
    'json': {'label': 'JSON 结构化数据','group': 'data',    'ext': '.json'},
}

EXPORT_FORMAT_GROUPS = {
    'office':   '办公文档',
    'subtitle': '字幕文件',
    'data':     '结构化数据',
}

# ======================== Whisper 模型配置 ========================
WHISPER_MODELS = {
    'tiny':  {'label': 'Tiny (最快)',   'ram_gb': 1.0,  'speed': '极快', 'accuracy': '一般'},
    'base':  {'label': 'Base (均衡)',   'ram_gb': 1.0,  'speed': '快',   'accuracy': '较好'},
    'small': {'label': 'Small (推荐)',  'ram_gb': 2.0,  'speed': '中等', 'accuracy': '好'},
    'medium':{'label': 'Medium (高精度)','ram_gb': 5.0,  'speed': '慢',   'accuracy': '很好'},
    'large': {'label': 'Large (最佳)',  'ram_gb': 10.0, 'speed': '最慢',  'accuracy': '最佳'},
}

DEFAULT_MODEL = 'tiny'
DEFAULT_LANGUAGE = 'auto'

# ======================== FFmpeg 配置 ========================
MAX_AUDIO_CHUNK_SECONDS = 1800  # 30分钟分片
MAX_PARALLEL_CHUNKS = 4         # 最大并行分片数
AUDIO_SAMPLE_RATE = 16000       # Whisper 最优采样率
AUDIO_CHANNELS = 1              # 单声道

# ======================== 任务队列 ========================
MAX_CONCURRENT_TASKS = 2

TASK_STATUS_QUEUED = 'queued'
TASK_STATUS_EXTRACTING = 'extracting'
TASK_STATUS_TRANSCRIBING = 'transcribing'
TASK_STATUS_EDITING = 'editing'
TASK_STATUS_EXPORTING = 'exporting'
TASK_STATUS_DONE = 'done'
TASK_STATUS_FAILED = 'failed'

TASK_STATUS_LABELS = {
    TASK_STATUS_QUEUED: '等待处理',
    TASK_STATUS_EXTRACTING: '音频提取中',
    TASK_STATUS_TRANSCRIBING: '语音识别中',
    TASK_STATUS_EDITING: '编辑中',
    TASK_STATUS_EXPORTING: '导出中',
    TASK_STATUS_DONE: '已完成',
    TASK_STATUS_FAILED: '失败',
}

TASK_STATUS_COLORS = {
    TASK_STATUS_QUEUED: '#9E9E9E',
    TASK_STATUS_EXTRACTING: '#42A5F5',
    TASK_STATUS_TRANSCRIBING: '#AB47BC',
    TASK_STATUS_EDITING: '#FFA726',
    TASK_STATUS_EXPORTING: '#26A69A',
    TASK_STATUS_DONE: '#66BB6A',
    TASK_STATUS_FAILED: '#EF5350',
}

# ======================== 平台检测 ========================
IS_WINDOWS = platform.system() == 'Windows'
IS_MAC = platform.system() == 'Darwin'
IS_LINUX = platform.system() == 'Linux'

# ======================== 数据库 ========================
DB_PATH = CACHE_DIR / "aisubhunter.db"

# ======================== 音频导出 ========================
AUDIO_EXPORT_FORMATS = ['mp3', 'wav', 'flac', 'ogg']

# ======================== 行业术语库 ========================
TERMINOLOGY_FILE = CACHE_DIR / "terminology.json"
