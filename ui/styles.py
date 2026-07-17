"""
UI 主题系统 — 支持多主题切换 + 深色模式
色彩设计原则:
- 低饱和度，长时间使用不累眼
- 无障碍对比度 WCAG AA 标准
- 每个主题包含完整色彩体系
"""
from dataclasses import dataclass, field
from typing import Dict, Optional


@dataclass
class ThemeColors:
    """完整主题色板"""
    # === 基础 ===
    name: str = "light"
    display_name: str = "浅色"

    # === 背景 ===
    bg_primary: str = ""          # 主背景
    bg_secondary: str = ""        # 次要背景（面板）
    bg_tertiary: str = ""         # 第三背景（卡片）
    bg_dropzone: str = ""         # 拖拽区背景
    bg_dropzone_hover: str = ""   # 拖拽悬浮背景

    # === 文字 ===
    text_primary: str = ""
    text_secondary: str = ""
    text_disabled: str = ""
    text_link: str = ""

    # === 边框 ===
    border: str = ""
    border_light: str = ""
    border_focus: str = ""

    # === 品牌色 ===
    accent: str = ""              # 主色
    accent_hover: str = ""
    accent_light: str = ""

    # === 状态色 ===
    success: str = ""
    warning: str = ""
    error: str = ""
    info: str = ""

    # === 特殊 ===
    scrollbar: str = ""
    scrollbar_hover: str = ""
    shadow: str = ""
    overlay: str = ""

    # === 卡片色条（任务状态）===
    card_queued: str = "#9E9E9E"
    card_extracting: str = "#42A5F5"
    card_transcribing: str = "#AB47BC"
    card_editing: str = "#FFA726"
    card_exporting: str = "#26A69A"
    card_done: str = "#66BB6A"
    card_failed: str = "#EF5350"

    # === 发言人标签色 ===
    speaker_colors: list = field(default_factory=lambda: [
        "#FF7043", "#42A5F5", "#66BB6A", "#AB47BC",
        "#FFA726", "#26C6DA", "#EC407A", "#8D6E63",
    ])


# ======================== 所有主题定义 ========================

THEME_LIGHT = ThemeColors(
    name="light", display_name="浅色",
    bg_primary="#F5F5F5",
    bg_secondary="#FFFFFF",
    bg_tertiary="#FAFAFA",
    bg_dropzone="#EEEEEE",
    bg_dropzone_hover="#E3F2FD",
    text_primary="#212121",
    text_secondary="#757575",
    text_disabled="#BDBDBD",
    text_link="#1565C0",
    border="#E0E0E0",
    border_light="#F0F0F0",
    border_focus="#1976D2",
    accent="#1565C0",
    accent_hover="#0D47A1",
    accent_light="#E3F2FD",
    success="#43A047",
    warning="#FB8C00",
    error="#E53935",
    info="#039BE5",
    scrollbar="#BDBDBD",
    scrollbar_hover="#9E9E9E",
    shadow="rgba(0,0,0,0.08)",
    overlay="rgba(0,0,0,0.4)",
)

THEME_DARK = ThemeColors(
    name="dark", display_name="深色",
    bg_primary="#1E1E1E",
    bg_secondary="#2D2D2D",
    bg_tertiary="#333333",
    bg_dropzone="#2A2A2A",
    bg_dropzone_hover="#1A3A5C",
    text_primary="#E0E0E0",
    text_secondary="#9E9E9E",
    text_disabled="#616161",
    text_link="#64B5F6",
    border="#424242",
    border_light="#383838",
    border_focus="#64B5F6",
    accent="#64B5F6",
    accent_hover="#90CAF9",
    accent_light="#1A3A5C",
    success="#66BB6A",
    warning="#FFA726",
    error="#EF5350",
    info="#29B6F6",
    scrollbar="#555555",
    scrollbar_hover="#777777",
    shadow="rgba(0,0,0,0.3)",
    overlay="rgba(0,0,0,0.6)",
)

THEME_BLUE = ThemeColors(
    name="blue", display_name="蓝色",
    bg_primary="#F0F4F8",
    bg_secondary="#FFFFFF",
    bg_tertiary="#F8FAFC",
    bg_dropzone="#E8EEF4",
    bg_dropzone_hover="#DBEAFE",
    text_primary="#1E293B",
    text_secondary="#64748B",
    text_disabled="#CBD5E1",
    text_link="#2563EB",
    border="#E2E8F0",
    border_light="#F1F5F9",
    border_focus="#3B82F6",
    accent="#2563EB",
    accent_hover="#1D4ED8",
    accent_light="#DBEAFE",
    success="#16A34A",
    warning="#D97706",
    error="#DC2626",
    info="#0284C7",
    scrollbar="#94A3B8",
    scrollbar_hover="#64748B",
    shadow="rgba(30,41,59,0.08)",
    overlay="rgba(30,41,59,0.4)",
)

THEME_GREEN = ThemeColors(
    name="green", display_name="绿色",
    bg_primary="#F0FDF4",
    bg_secondary="#FFFFFF",
    bg_tertiary="#F7FEF9",
    bg_dropzone="#DCFCE7",
    bg_dropzone_hover="#BBF7D0",
    text_primary="#14532D",
    text_secondary="#4B7B5E",
    text_disabled="#A7C9B3",
    text_link="#15803D",
    border="#BBF7D0",
    border_light="#DCFCE7",
    border_focus="#22C55E",
    accent="#16A34A",
    accent_hover="#15803D",
    accent_light="#DCFCE7",
    success="#16A34A",
    warning="#D97706",
    error="#DC2626",
    info="#0284C7",
    scrollbar="#86EFAC",
    scrollbar_hover="#4ADE80",
    shadow="rgba(20,83,45,0.08)",
    overlay="rgba(20,83,45,0.4)",
)

THEME_PURPLE = ThemeColors(
    name="purple", display_name="紫色",
    bg_primary="#FAF5FF",
    bg_secondary="#FFFFFF",
    bg_tertiary="#FBF7FE",
    bg_dropzone="#F3E8FF",
    bg_dropzone_hover="#E9D5FF",
    text_primary="#3B0764",
    text_secondary="#6B21A8",
    text_disabled="#C4A6D4",
    text_link="#7C3AED",
    border="#E9D5FF",
    border_light="#F3E8FF",
    border_focus="#A855F7",
    accent="#7C3AED",
    accent_hover="#6D28D9",
    accent_light="#F3E8FF",
    success="#16A34A",
    warning="#D97706",
    error="#DC2626",
    info="#0284C7",
    scrollbar="#C4A6D4",
    scrollbar_hover="#A855F7",
    shadow="rgba(59,7,100,0.08)",
    overlay="rgba(59,7,100,0.4)",
)


# 主题注册表
THEME_REGISTRY = {
    "light": THEME_LIGHT,
    "dark": THEME_DARK,
    "blue": THEME_BLUE,
    "green": THEME_GREEN,
    "purple": THEME_PURPLE,
}


def get_theme(name: str) -> ThemeColors:
    """获取主题，不存在返回浅色"""
    return THEME_REGISTRY.get(name, THEME_LIGHT)


def get_theme_names() -> Dict[str, str]:
    """获取主题名称映射 {key: display_name}"""
    return {k: v.display_name for k, v in THEME_REGISTRY.items()}


def is_theme_allowed(theme_name: str, is_pro: bool) -> bool:
    """检查指定主题在当前授权下是否允许使用。

    所有主题除 'dark' 外均可免费使用；dark 需要专业版。
    """
    if theme_name == "dark" and not is_pro:
        return False
    return True


def generate_qss(theme: ThemeColors) -> str:
    """根据主题生成全局 QSS 样式表"""
    return f"""
    * {{
        font-family: "Source Han Sans SC", "Noto Sans CJK SC",
                     "Microsoft YaHei", "PingFang SC",
                     "Helvetica Neue", "Arial", "sans-serif";
        font-size: 16px;
    }}

    /* ====== 全局 ====== */
    QLabel#timestamp, QLabel#timeLabel, QLabel[objectName="monospace"] {{
        font-family: "JetBrains Mono", "Fira Code", "Consolas",
                     "Courier New", monospace;
        font-size: 15px;
    }}

    /* ====== 全局 ====== */
    QMainWindow, QDialog {{
        background: qlineargradient(x1:0, y1:0, x2:0.3, y2:1,
            stop:0 #E8EAF6,
            stop:0.5 #F5F5F5,
            stop:1 #E0F7FA);
        color: {theme.text_primary};
    }}
    QWidget {{
        color: {theme.text_primary};
    }}

    /* ====== 玻璃拟态面板 ====== */
    QWidget#taskPanel, QWidget#centerPanel, QWidget#editorPanel {{
        background: rgba(255,255,255,0.35);
        border: none;
    }}
    QWidget#taskPanel QFrame#historyFrame {{
        background: transparent;
        border-top: 1px solid rgba(0,0,0,0.06);
    }}
    QWidget#exportBar {{
        background: rgba(255,255,255,0.4);
        border-top: 1px solid rgba(0,0,0,0.06);
    }}

    /* ====== 标签 ====== */
    QLabel {{
        color: {theme.text_primary};
        background: transparent;
    }}
    QLabel#secondary {{
        color: {theme.text_secondary};
        font-size: 15px;
    }}
    QLabel#title {{
        font-size: 19px;
        font-weight: bold;
        color: {theme.text_primary};
    }}

    /* ====== 按钮 ====== */
    QPushButton {{
        background-color: {theme.accent};
        color: white;
        border: none;
        border-radius: 6px;
        padding: 8px 20px;
        font-size: 16px;
        font-weight: 500;
    }}
    QPushButton:hover {{
        background-color: {theme.accent_hover};
    }}
    QPushButton:pressed {{
        background-color: {theme.accent_hover};
    }}
    QPushButton:disabled {{
        background-color: {theme.border};
        color: {theme.text_disabled};
    }}
    QPushButton#secondary {{
        background-color: transparent;
        color: {theme.accent};
        border: 1px solid {theme.accent};
    }}
    QPushButton#secondary:hover {{
        background-color: {theme.accent_light};
    }}
    QPushButton#danger {{
        background-color: {theme.error};
    }}
    QPushButton#danger:hover {{
        background-color: #C62828;
    }}
    QPushButton#ghost {{
        background-color: transparent;
        color: {theme.text_primary};
        border: 1px solid {theme.border};
        padding: 6px 10px;
    }}
    QPushButton#ghost:hover {{
        background-color: {theme.bg_primary};
    }}
    QPushButton#upgrade {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
            stop:0 #FF6F00, stop:1 #F57C00);
        color: white;
        font-weight: bold;
        border: none;
        border-radius: 12px;
        padding: 6px 16px;
    }}

    /* ====== 输入框 ====== */
    QLineEdit, QTextEdit, QPlainTextEdit {{
        background-color: {theme.bg_secondary};
        color: {theme.text_primary};
        border: 1px solid {theme.border};
        border-radius: 6px;
        padding: 8px 12px;
        font-size: 16px;
    }}
    QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus {{
        border: 1px solid {theme.border_focus};
    }}

    /* ====== 下拉框 ====== */
    QComboBox {{
        background-color: {theme.bg_secondary};
        color: {theme.text_primary};
        border: 1px solid {theme.border};
        border-radius: 6px;
        padding: 6px 12px;
        font-size: 16px;
    }}
    QComboBox:hover {{
        border-color: {theme.accent};
    }}
    QComboBox::drop-down {{
        border: none;
        width: 24px;
    }}
    QComboBox QAbstractItemView {{
        background-color: {theme.bg_secondary};
        color: {theme.text_primary};
        border: 1px solid {theme.border};
        selection-background-color: {theme.accent_light};
        selection-color: {theme.text_primary};
    }}

    /* ====== 复选框 ====== */
    QCheckBox {{
        spacing: 8px;
        font-size: 16px;
        color: {theme.text_primary};
    }}
    QCheckBox::indicator {{
        width: 18px;
        height: 18px;
        border: 2px solid {theme.border};
        border-radius: 3px;
        background: {theme.bg_secondary};
    }}
    QCheckBox::indicator:checked {{
        background-color: {theme.accent};
        border-color: {theme.accent};
    }}
    QCheckBox::indicator:hover {{
        border-color: {theme.accent};
    }}

    /* ====== 滚动条 ====== */
    QScrollBar:vertical {{
        background: transparent;
        width: 8px;
        margin: 0;
    }}
    QScrollBar::handle:vertical {{
        background: {theme.scrollbar};
        border-radius: 4px;
        min-height: 30px;
    }}
    QScrollBar::handle:vertical:hover {{
        background: {theme.scrollbar_hover};
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0;
    }}
    QScrollBar:horizontal {{
        background: transparent;
        height: 8px;
    }}
    QScrollBar::handle:horizontal {{
        background: {theme.scrollbar};
        border-radius: 4px;
        min-width: 30px;
    }}

    /* ====== 分割器 ====== */
    QSplitter::handle {{
        background: transparent;
        width: 1px;
    }}
    QSplitter#mainSplitter::handle {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
            stop:0 rgba(255,255,255,0.7),
            stop:0.3 {theme.border},
            stop:0.7 {theme.border},
            stop:1 rgba(0,0,0,0.12));
        width: 6px;
        margin: 1px 2px;
        border-radius: 3px;
    }}
    QSplitter#mainSplitter::handle:hover {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
            stop:0 rgba(255,255,255,0.8),
            stop:0.3 {theme.scrollbar_hover},
            stop:0.7 {theme.scrollbar_hover},
            stop:1 rgba(0,0,0,0.15));
    }}

    /* ====== 列表/树 ====== */
    QListWidget, QTreeWidget {{
        background-color: {theme.bg_secondary};
        color: {theme.text_primary};
        border: 1px solid {theme.border};
        border-radius: 8px;
        outline: none;
    }}
    QListWidget::item, QTreeWidget::item {{
        padding: 8px 12px;
        border-radius: 6px;
    }}
    QListWidget::item:selected {{
        background-color: {theme.accent_light};
        color: {theme.text_primary};
    }}
    QListWidget::item:hover {{
        background-color: {theme.bg_primary};
    }}

    /* ====== 弹窗 ====== */
    QMessageBox {{
        background-color: {theme.bg_secondary};
    }}

    /* ====== 进度条 ====== */
    QProgressBar {{
        background-color: {theme.border};
        border: none;
        border-radius: 4px;
        height: 8px;
        text-align: center;
        font-size: 13px;
        color: transparent;
    }}
    QProgressBar::chunk {{
        background-color: {theme.accent};
        border-radius: 4px;
    }}

    /* ====== Tab ====== */
    QTabWidget::pane {{
        border: 1px solid {theme.border};
        background: {theme.bg_secondary};
        border-radius: 8px;
    }}
    QTabBar::tab {{
        background: {theme.bg_primary};
        color: {theme.text_secondary};
        padding: 8px 20px;
        border: 1px solid {theme.border};
        border-bottom: none;
        border-top-left-radius: 6px;
        border-top-right-radius: 6px;
    }}
    QTabBar::tab:selected {{
        background: {theme.bg_secondary};
        color: {theme.accent};
        font-weight: bold;
    }}

    /* ====== 分组框 ====== */
    QGroupBox {{
        font-weight: bold;
        border: 1px solid {theme.border};
        border-radius: 8px;
        margin-top: 12px;
        padding-top: 16px;
    }}
    QGroupBox::title {{
        subcontrol-origin: margin;
        left: 12px;
        padding: 0 6px;
    }}
    """
