"""
全局配置参数 — 动画、付费、云端API等
"""
from config.constants import BASE_DIR

# ======================== 动画控制 ========================
ANIMATION_SWITCH = True  # True=启用动画, False=低配电脑一键关闭

# ======================== 付费权限掩码 ========================
# 二进制位标记功能权限 (bit index)
# bit0=全格式导出, bit1=pyannote声纹, bit2=GPU加速, bit3=Large Whisper
# bit4=文件夹批量, bit5=在线视频下载, bit6=AI摘要/关键词, bit7=多音轨选择
PAY_MASK_FREE = 0          # 免费版: 无权限
PAY_MASK_FULL = 0xFF       # 买断完整版: 全部解锁

# ======================== 云端ASR配置 ========================
CLOUD_ASR_API_CONFIG = {
    "aliyun": {
        "appkey": "",
        "endpoint": "http://nls-gateway.cn-shanghai.aliyuncs.com",
    },
    "tencent": {
        "secret_id": "",
        "secret_key": "",
        "endpoint": "asr.tencentcloudapi.com",
    },
    "timeout_seconds": 30,
    "max_retries": 3,
    "chunk_duration_seconds": 60,
}

# ======================== pyannote声纹配置 ========================
DIARIZATION_HF_TOKEN = ""  # HuggingFace token for pyannote model download
DIARIZATION_MODEL_DIR = BASE_DIR / "assets" / "diarization_models"
