"""
用户可修改的默认配置 — 首次启动从数据库加载，覆盖这些默认值
"""
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class AppDefaults:
    # === 识别 ===
    model_size: str = "small"           # tiny/base/small/medium/large
    language: str = "auto"              # auto / zh / en / ja / ...
    enable_gpu: bool = True             # NVIDIA CUDA 加速
    enable_diarize: bool = False        # 说话人分离（M2启用）
    noise_reduction: bool = False        # 音频降噪
    noise_level: str = "medium"         # light / medium / strong
    reduce_bgm: bool = False            # 背景音乐压低（付费）
    split_long_audio: bool = True       # >30min 自动分片
    max_chunk_seconds: int = 1800       # 分片秒数

    # === 导出 ===
    output_dir: str = ""                # 默认导出目录（空=用户选择）
    naming_rule: str = "{video_name}_{date}"
    last_export_formats: List[str] = field(default_factory=lambda: ['txt', 'srt'])
    export_range: str = "all"           # all / selected / subtitle_only
    include_timestamp: bool = True
    include_speaker: bool = True

    # === UI ===
    theme: str = "light"                # light / dark / blue / green / purple
    window_width: int = 1300
    window_height: int = 800
    sidebar_visible: bool = True
    language_ui: str = "zh_CN"

    # === 批量 ===
    max_concurrent: int = 2

    # === 缓存 ===
    auto_clean_temp_days: int = 7       # 自动清理临时文件天数

    # === 付费 ===
    is_pro: bool = False                # 完整版解锁

    # === 隐私 ===
    enable_offline_mode: bool = True    # 默认离线
