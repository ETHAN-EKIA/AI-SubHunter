# AI SubHunter

AI SubHunter 是一款基于 PyQt6 + Whisper 的 Windows 桌面视频转文字工具，完全本地离线运行，保护数据隐私。

## 功能简介

- **视频导入** — 拖拽/选择文件/YouTube 链接三种方式
- **离线语音识别** — Whisper 模型（Tiny → Large 5 档），99 种语言
- **云端加速** — 支持阿里云 / 腾讯云 / 百度 / 讯飞 / OpenAI / Groq ASR API
- **文本编辑** — 逐段字幕展示、在线校对、合并拆分
- **批量导出** — 10 种格式（TXT / MD / DOCX / PDF / XLSX / CSV / SRT / VTT / LRC / JSON）
- **任务队列** — 多视频排队处理、状态追踪
- **CMS 授权管理** — 内置 FastAPI 后台，授权码生成与验证

## 运行环境

- Windows 10/11
- Python 3.10–3.14
- FFmpeg（需要手动安装并加入 PATH）

## 快速启动

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 启动应用
python main.py

# 3. （可选）启动授权管理后台
python -m cms.start
```

## 依赖清单

| 库 | 用途 |
|------|------|
| PyQt6 | 桌面 GUI |
| openai-whisper | 离线语音识别 |
| ffmpeg-python | FFmpeg 封装调用 |
| yt-dlp | YouTube 视频下载 |
| FastAPI + Uvicorn | CMS 授权后台 |
| python-docx / fpdf2 / openpyxl | 文档导出 |
| bcrypt / PyJWT | CMS 认证 |

## 目录结构

```
AI-SubHunter/
├── config/          # 配置与常量
├── database/        # SQLite 数据层
├── ui/              # PyQt6 界面组件
├── utils/           # 工具库（FFmpeg、yt-dlp、加密）
├── cms/             # FastAPI 授权后台
├── tests/           # 单元测试
├── main.py          # 入口
├── requirements.txt
└── setup.py
```

## 技术特点

- 全 Python 实现，~18,500 行源码
- 数据全程本地处理，不上传云端
- 双引擎（离线 Whisper + 云端 ASR）可热切换
- 参数化 SQL 查询，防止注入攻击

## License

See [LICENSE](LICENSE).
