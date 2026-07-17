"""
核心数据结构体 — 所有模块间的数据通信契约
每个字段都是强类型，模块间不得直接传递dict
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional, Dict


def _new_id() -> str:
    return uuid.uuid4().hex[:12]


def _now() -> str:
    return datetime.now().isoformat()


# ======================== 媒体信息 ========================
@dataclass
class AudioStreamInfo:
    """单个音轨信息"""
    index: int
    language: str = ""
    codec: str = ""
    channels: int = 0


@dataclass
class MediaInfo:
    """视频/媒体文件解析结果"""
    file_path: str
    file_name: str
    file_size: int = 0              # bytes
    duration: float = 0.0           # seconds
    format: str = ""                # mp4/mkv/avi
    has_audio: bool = False
    audio_streams: List[AudioStreamInfo] = field(default_factory=list)
    video_codec: str = ""
    width: int = 0
    height: int = 0
    thumbnail_path: str = ""
    error: Optional[str] = None

    @property
    def duration_str(self) -> str:
        """返回 HH:MM:SS 格式时长"""
        h, r = divmod(int(self.duration), 3600)
        m, s = divmod(r, 60)
        if h:
            return f"{h}:{m:02d}:{s:02d}"
        return f"{m:02d}:{s:02d}"

    @property
    def size_str(self) -> str:
        """返回人类可读大小"""
        b = self.file_size
        for unit in ['B', 'KB', 'MB', 'GB']:
            if b < 1024:
                return f"{b:.1f}{unit}"
            b /= 1024
        return f"{b:.1f}TB"


# ======================== 识别结果段落 ========================
@dataclass
class Segment:
    """单段识别文本，含时间戳和发言人"""
    start: float                    # seconds
    end: float
    text: str
    speaker: str = ""               # "" / "SPK0" / "SPK1" / custom name
    is_edited: bool = False         # 用户手动修改标记
    segment_index: int = 0
    translated_text: str = ""

    @property
    def start_str(self) -> str:
        m, s = divmod(int(self.start), 60)
        h, m = divmod(m, 60)
        return f"{h:02d}:{m:02d}:{s:02d},{int((self.start % 1) * 1000):03d}"

    @property
    def end_str(self) -> str:
        m, s = divmod(int(self.end), 60)
        h, m = divmod(m, 60)
        return f"{h:02d}:{m:02d}:{s:02d},{int((self.end % 1) * 1000):03d}"


# ======================== 任务配置 ========================
@dataclass
class TaskConfig:
    """单个任务的转写配置"""
    model_size: str = "small"
    language: str = "auto"
    enable_gpu: bool = True
    enable_diarize: bool = False
    max_speakers: int = 2  # 说话人数量 (2-8, 免费版固定2)
    noise_reduction: bool = False
    reduce_bgm: bool = False            # 背景音乐压低（付费）
    noise_level: str = "medium"         # light / medium / strong
    split_long_audio: bool = True
    max_chunk_seconds: int = 1800
    parallel_chunks: int = 2
    enable_volume_normalize: bool = True
    enable_highpass_filter: bool = True
    enable_filler_filter: bool = True
    audio_stream_index: int = 0  # 选择的音轨索引
    transcribe_mode: str = "offline"  # "offline" | "cloud"


# ======================== 任务 ========================
@dataclass
class Task:
    """统一任务对象，贯穿全流程"""
    task_id: str = field(default_factory=_new_id)
    media: Optional[MediaInfo] = None
    config: TaskConfig = field(default_factory=TaskConfig)
    status: str = "queued"
    progress: float = 0.0
    segments: List[Segment] = field(default_factory=list)
    error_msg: str = ""
    created_at: str = field(default_factory=_now)
    updated_at: str = field(default_factory=_now)
    # 内部字段
    _audio_paths: List[str] = field(default_factory=list)

    @property
    def status_label(self) -> str:
        from config.constants import TASK_STATUS_LABELS
        return TASK_STATUS_LABELS.get(self.status, self.status)

    def set_status(self, new_status: str):
        self.status = new_status
        self.updated_at = _now()

    def set_error(self, msg: str):
        self.status = "failed"
        self.error_msg = msg
        self.updated_at = _now()


# ======================== 导出配置 ========================
@dataclass
class ExportConfig:
    formats: List[str] = field(default_factory=lambda: ['txt', 'srt'])
    output_dir: str = ""
    naming_rule: str = "{video_name}_{date}"
    export_range: str = "all"
    include_timestamp: bool = True
    include_speaker: bool = True
    embed_subtitles: bool = False
    export_audio: bool = False
    audio_format: str = "mp3"
    target_language: str = ""           # "" = no translation, "zh"/"en" etc.
    preserve_folder_structure: bool = False  # 保持原文件夹层级
    source_file_path: str = ""          # 源文件路径，用于提取文件夹结构
    template_name: str = ""              # 导出模板名称，空表示手动选择
