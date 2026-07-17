"""
VideoTranscribe 对话框 — 设置/关于/首次运行/升级/授权激活/术语库/清理
"""
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QComboBox,
    QCheckBox, QSpinBox, QPushButton, QDialogButtonBox,
    QStackedWidget, QWidget, QTableWidget, QTableWidgetItem,
    QHeaderView, QFormLayout, QGroupBox, QScrollArea, QFileDialog,
    QInputDialog, QMessageBox, QLineEdit,
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap, QFont

from ui.styles import get_theme_names, is_theme_allowed
from config.constants import (
    APP_DISPLAY_NAME, APP_VERSION, WHISPER_MODELS, DEFAULT_MODEL,
    DEFAULT_LANGUAGE, MAX_CONCURRENT_TASKS, ASSETS_DIR,
)
from config.defaults import AppDefaults
from core.term_lib import TerminologyLibrary
from utils.helpers import (
    get_temp_size, format_file_size, get_cache_sizes,
    clean_cache, get_model_cache_size, get_last_clean_time,
)


class SettingsDialog(QDialog):
    """应用设置对话框"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._auth_manager = None
        self.setWindowTitle("设置")
        self.setMinimumWidth(450)
        self._build_ui()

    def set_auth_manager(self, auth_manager):
        """设置授权管理器引用，并更新 UI 以反映当前授权状态"""
        self._auth_manager = auth_manager
        self.update_auth_ui()

    def update_auth_ui(self):
        """根据当前授权状态更新主题下拉列表等 UI 元素"""
        is_pro = True
        if self._auth_manager is not None:
            is_pro = self._auth_manager.get_license_info().get("is_pro", False)

        # 重建主题下拉，根据授权状态过滤 dark 主题
        current_data = self.theme_combo.currentData()
        if current_data is None:
            current_data = AppDefaults.theme
        self.theme_combo.blockSignals(True)
        self.theme_combo.clear()

        theme_names = get_theme_names()
        for key, display in theme_names.items():
            allowed = is_theme_allowed(key, is_pro)
            if allowed:
                self.theme_combo.addItem(display, key)
            else:
                self.theme_combo.addItem(f"{display}（付费）", key)
                idx = self.theme_combo.count() - 1
                self.theme_combo.setItemData(
                    idx, "升级专业版解锁深色主题", Qt.ItemDataRole.ToolTipRole,
                )

        # 恢复当前选中项；如果当前主题不可用，自动切回 light
        index = self.theme_combo.findData(current_data)
        if index >= 0:
            self.theme_combo.setCurrentIndex(index)
        else:
            light_idx = self.theme_combo.findData("light")
            if light_idx >= 0:
                self.theme_combo.setCurrentIndex(light_idx)

        self.theme_combo.blockSignals(False)

    def _build_ui(self):
        layout = QVBoxLayout(self)

        # --- 识别设置 ---
        recog_group = QGroupBox("识别设置")
        recog_layout = QFormLayout(recog_group)

        # 模型选择
        self.model_combo = QComboBox()
        for key, info in WHISPER_MODELS.items():
            self.model_combo.addItem(f"{info['label']}", key)
        index = self.model_combo.findData(DEFAULT_MODEL)
        if index >= 0:
            self.model_combo.setCurrentIndex(index)
        recog_layout.addRow("模型:", self.model_combo)

        # GPU 加速
        self.gpu_check = QCheckBox("启用 GPU 加速 (CUDA)")
        self.gpu_check.setChecked(AppDefaults.enable_gpu)
        recog_layout.addRow("", self.gpu_check)

        # 语言
        self.lang_combo = QComboBox()
        languages = [
            ("auto", "自动检测"),
            ("zh", "简体中文"),
            ("en", "英语"),
            ("ja", "日语"),
            ("ko", "韩语"),
            ("fr", "法语"),
            ("de", "德语"),
            ("es", "西班牙语"),
            ("ru", "俄语"),
            ("pt", "葡萄牙语"),
            ("it", "意大利语"),
            ("th", "泰语"),
            ("vi", "越南语"),
            ("ar", "阿拉伯语"),
        ]
        for code, label in languages:
            self.lang_combo.addItem(label, code)
        index = self.lang_combo.findData(DEFAULT_LANGUAGE)
        if index >= 0:
            self.lang_combo.setCurrentIndex(index)
        recog_layout.addRow("语言:", self.lang_combo)

        layout.addWidget(recog_group)

        # --- 任务设置 ---
        task_group = QGroupBox("任务设置")
        task_layout = QFormLayout(task_group)

        self.concurrent_spin = QSpinBox()
        self.concurrent_spin.setRange(1, 4)
        self.concurrent_spin.setValue(AppDefaults.max_concurrent)
        task_layout.addRow("最大并行任务数:", self.concurrent_spin)

        layout.addWidget(task_group)

        # --- 主题设置 ---
        theme_group = QGroupBox("界面设置")
        theme_layout = QFormLayout(theme_group)

        self.theme_combo = QComboBox()
        # 主题列表将在 update_auth_ui() 中根据授权状态动态填充
        theme_layout.addRow("主题:", self.theme_combo)

        layout.addWidget(theme_group)

        # --- 术语库管理按钮 ---
        term_group = QGroupBox("行业术语库")
        term_layout = QVBoxLayout(term_group)
        term_btn = QPushButton("术语库管理")
        term_btn.setObjectName("ghost")
        term_btn.clicked.connect(self._open_terminology_dialog)
        term_layout.addWidget(term_btn)
        layout.addWidget(term_group)

        # --- 按钮 ---
        layout.addStretch()
        btn_layout = QHBoxLayout()
        ok_btn = QPushButton("确定")
        cancel_btn = QPushButton("取消")
        cancel_btn.setObjectName("ghost")
        ok_btn.clicked.connect(self.accept)
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addStretch()
        btn_layout.addWidget(cancel_btn)
        btn_layout.addWidget(ok_btn)
        layout.addLayout(btn_layout)

        # 以默认状态（所有主题可见）初始化下拉列表
        self.update_auth_ui()

    def _open_terminology_dialog(self):
        """打开术语库管理对话框"""
        dlg = TerminologyDialog(self)
        dlg.exec()

    def get_settings(self) -> dict:
        """返回设置字典"""
        return {
            'model_size': self.model_combo.currentData(),
            'enable_gpu': self.gpu_check.isChecked(),
            'language': self.lang_combo.currentData(),
            'max_concurrent': self.concurrent_spin.value(),
            'theme': self.theme_combo.currentData(),
        }


class AboutDialog(QDialog):
    """关于对话框"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"关于 {APP_DISPLAY_NAME}")
        self.setFixedSize(380, 260)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        title = QLabel(APP_DISPLAY_NAME)
        title.setObjectName("title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        version_label = QLabel(f"版本 {APP_VERSION}")
        version_label.setObjectName("secondary")
        version_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(version_label)

        layout.addSpacing(16)

        desc = QLabel("基于 OpenAI Whisper + FFmpeg")
        desc.setAlignment(Qt.AlignmentFlag.AlignCenter)
        desc.setWordWrap(True)
        layout.addWidget(desc)

        layout.addSpacing(8)

        extra = QLabel(
            "支持多种视频格式，自动语音识别，\n"
            "一键导出为 TXT / SRT / DOCX / PDF 等格式"
        )
        extra.setObjectName("secondary")
        extra.setAlignment(Qt.AlignmentFlag.AlignCenter)
        extra.setWordWrap(True)
        layout.addWidget(extra)

        layout.addStretch()

        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn, alignment=Qt.AlignmentFlag.AlignCenter)


class FirstRunDialog(QDialog):
    """首次运行引导对话框 — 3 页 step-by-step 指南"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("欢迎使用")
        self.setFixedSize(600, 450)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self._build_ui()

    def _build_ui(self):
        # 外层半透明背景
        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)

        # 白色卡片容器
        card = QWidget()
        card.setObjectName("first_run_card")
        card.setStyleSheet("""
            QWidget#first_run_card {
                background: #FFFFFF;
                border-radius: 16px;
            }
        """)
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(40, 36, 40, 24)
        card_layout.setSpacing(12)

        # 页面栈
        self.stack = QStackedWidget()

        # 第 1 页：欢迎
        page1 = self._create_welcome_page()
        self.stack.addWidget(page1)

        # 第 2 页：三步上手
        page2 = self._create_howto_page()
        self.stack.addWidget(page2)

        # 第 3 页：功能提示
        page3 = self._create_tips_page()
        self.stack.addWidget(page3)

        card_layout.addWidget(self.stack, stretch=1)

        # 页面指示点
        self.dots = QHBoxLayout()
        self.dots.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.dots.setSpacing(10)
        self.dot_widgets = []
        dot_style_active = (
            "background: #1565C0; border-radius: 5px; "
            "min-width: 10px; min-height: 10px; max-width: 10px; max-height: 10px;"
        )
        dot_style_inactive = (
            "background: #BDBDBD; border-radius: 5px; "
            "min-width: 10px; min-height: 10px; max-width: 10px; max-height: 10px;"
        )
        for i in range(3):
            dot = QLabel()
            dot.setFixedSize(10, 10)
            dot.setStyleSheet(dot_style_active if i == 0 else dot_style_inactive)
            self.dot_widgets.append(dot)
            self.dots.addWidget(dot)
        card_layout.addLayout(self.dots)

        card_layout.addSpacing(8)

        # 导航按钮
        nav_layout = QHBoxLayout()
        nav_layout.setSpacing(12)

        self.prev_btn = QPushButton("上一步")
        self.prev_btn.setObjectName("ghost")
        self.prev_btn.setEnabled(False)
        self.prev_btn.setStyleSheet("""
            QPushButton#ghost {
                background: transparent;
                color: #616161;
                border: 1px solid #E0E0E0;
                border-radius: 8px;
                padding: 8px 24px;
                font-size: 17px;
            }
            QPushButton#ghost:hover {
                background: #F5F5F5;
                color: #1565C0;
                border-color: #1565C0;
            }
            QPushButton#ghost:disabled {
                color: #BDBDBD;
                border-color: #EEEEEE;
            }
        """)
        self.prev_btn.clicked.connect(self._go_prev)

        self.next_btn = QPushButton("下一步")
        self.next_btn.setStyleSheet("""
            QPushButton {
                background: #1565C0;
                color: white;
                font-weight: bold;
                border: none;
                border-radius: 8px;
                padding: 8px 32px;
                font-size: 17px;
            }
            QPushButton:hover {
                background: #0D47A1;
            }
        """)
        self.next_btn.clicked.connect(self._go_next)

        self.start_btn = QPushButton("开始使用")
        self.start_btn.setVisible(False)
        self.start_btn.setStyleSheet("""
            QPushButton {
                background: #43A047;
                color: white;
                font-weight: bold;
                border: none;
                border-radius: 8px;
                padding: 8px 32px;
                font-size: 17px;
            }
            QPushButton:hover {
                background: #2E7D32;
            }
        """)
        self.start_btn.clicked.connect(self.accept)

        nav_layout.addWidget(self.prev_btn)
        nav_layout.addStretch()
        nav_layout.addWidget(self.next_btn)
        nav_layout.addWidget(self.start_btn)

        # 下方"不再显示"复选框
        bottom_layout = QHBoxLayout()
        self.skip_check = QCheckBox("下次不再显示")
        self.skip_check.setStyleSheet("""
            QCheckBox {
                spacing: 8px;
                font-size: 16px;
                color: #757575;
            }
            QCheckBox::indicator {
                width: 18px;
                height: 18px;
                border: 2px solid #BDBDBD;
                border-radius: 4px;
                background: #FFFFFF;
            }
            QCheckBox::indicator:checked {
                background-color: #1565C0;
                border-color: #1565C0;
            }
        """)
        bottom_layout.addWidget(self.skip_check)
        bottom_layout.addStretch()

        card_layout.addLayout(nav_layout)
        card_layout.addLayout(bottom_layout)

        outer_layout.addWidget(card)

        # 点击外部区域可以关闭（用 escape 关闭）
        self.setWindowModality(Qt.WindowModality.ApplicationModal)

    # ---- Page builders ----

    def _create_welcome_page(self) -> QWidget:
        """第 1 页：欢迎"""
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(16)

        # 大图标
        icon = QLabel()
        pixmap = QPixmap(str(ASSETS_DIR / "logo.ico"))
        icon.setPixmap(pixmap.scaled(80, 80, Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation))
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(icon)

        layout.addSpacing(8)

        title = QLabel("欢迎使用 AI SubHunter")
        title.setStyleSheet(
            "font-size: 29px; font-weight: bold; color: #212121;"
        )
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        layout.addSpacing(4)

        desc = QLabel("专业的视频转文字处理工具")
        desc.setStyleSheet("font-size: 19px; color: #616161;")
        desc.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(desc)

        layout.addSpacing(8)

        detail = QLabel("支持拖拽上传、语音识别、多格式导出，一站式完成视频转文字")
        detail.setStyleSheet("font-size: 17px; color: #9E9E9E;")
        detail.setAlignment(Qt.AlignmentFlag.AlignCenter)
        detail.setWordWrap(True)
        layout.addWidget(detail)

        subtitle = QLabel("完全本地离线处理，保障数据隐私安全")
        subtitle.setStyleSheet(
            "font-size: 16px; color: #1565C0; font-weight: bold;"
        )
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(subtitle)

        layout.addStretch()
        return page

    def _create_howto_page(self) -> QWidget:
        """第 2 页：三步快速上手"""
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(12)

        title = QLabel("三步快速上手")
        title.setStyleSheet("font-size: 25px; font-weight: bold; color: #212121;")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        layout.addSpacing(16)

        # Step 1
        step1 = self._create_step_widget(
            "📁", "拖拽视频",
            "将视频文件或文件夹拖入中间区域，或粘贴视频链接自动下载"
        )
        layout.addWidget(step1)

        # Step 2
        step2 = self._create_step_widget(
            "🤖", "自动识别",
            "系统自动提取音频并转为文字，支持多种语言和说话人区分"
        )
        layout.addWidget(step2)

        # Step 3
        step3 = self._create_step_widget(
            "📄", "导出文档",
            "底部选择格式一键批量导出，支持TXT/Word/PDF/字幕等格式"
        )
        layout.addWidget(step3)

        layout.addStretch()
        return page

    def _create_step_widget(self, icon_text: str, step_title: str, description: str) -> QWidget:
        """创建单个步骤卡片"""
        w = QWidget()
        w.setStyleSheet("""
            QWidget {
                background: #F5F5F5;
                border-radius: 10px;
            }
        """)
        w.setFixedHeight(70)
        row = QHBoxLayout(w)
        row.setContentsMargins(16, 8, 16, 8)
        row.setSpacing(16)

        icon_lbl = QLabel(icon_text)
        icon_lbl.setStyleSheet("font-size: 35px;")
        icon_lbl.setFixedSize(48, 48)
        icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        row.addWidget(icon_lbl)

        text_col = QVBoxLayout()
        text_col.setSpacing(2)
        step_label = QLabel(step_title)
        step_label.setStyleSheet("font-size: 18px; font-weight: bold; color: #212121;")
        text_col.addWidget(step_label)

        desc_label = QLabel(description)
        desc_label.setStyleSheet("font-size: 15px; color: #757575;")
        desc_label.setWordWrap(True)
        text_col.addWidget(desc_label)

        row.addLayout(text_col, stretch=1)
        return w

    def _create_tips_page(self) -> QWidget:
        """第 3 页：功能提示"""
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(16)

        title = QLabel("功能提示")
        title.setStyleSheet("font-size: 25px; font-weight: bold; color: #212121;")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        layout.addSpacing(12)

        tips = [
            ("📋", "左侧任务面板：管理所有转写任务，支持批量操作"),
            ("✏️", "右侧编辑面板：修改文字、搜索替换、AI摘要提取"),
            ("📥", "底部导出栏：常驻可见，多格式同时导出"),
        ]
        for icon_text, tip_text in tips:
            tip_w = self._create_tip_row(icon_text, tip_text)
            layout.addWidget(tip_w)

        layout.addStretch()
        return page

    def _create_tip_row(self, icon_text: str, text: str) -> QWidget:
        """创建单条功能提示行"""
        w = QWidget()
        row = QHBoxLayout(w)
        row.setContentsMargins(16, 4, 16, 4)
        row.setSpacing(12)

        icon_lbl = QLabel(icon_text)
        icon_lbl.setStyleSheet("font-size: 27px;")
        icon_lbl.setFixedSize(36, 36)
        icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        row.addWidget(icon_lbl)

        text_lbl = QLabel(text)
        text_lbl.setStyleSheet("font-size: 17px; color: #424242;")
        text_lbl.setWordWrap(True)
        row.addWidget(text_lbl, stretch=1)
        return w

    # ---- Navigation ----

    def _update_dots(self, index: int):
        """更新页面指示点"""
        dot_style_active = (
            "background: #1565C0; border-radius: 5px; "
            "min-width: 10px; min-height: 10px; max-width: 10px; max-height: 10px;"
        )
        dot_style_inactive = (
            "background: #BDBDBD; border-radius: 5px; "
            "min-width: 10px; min-height: 10px; max-width: 10px; max-height: 10px;"
        )
        for i, dot in enumerate(self.dot_widgets):
            dot.setStyleSheet(dot_style_active if i == index else dot_style_inactive)

    def _go_next(self):
        current = self.stack.currentIndex()
        if current < self.stack.count() - 1:
            self.stack.setCurrentIndex(current + 1)
            self._update_dots(current + 1)
            self.prev_btn.setEnabled(True)
            if current + 1 == self.stack.count() - 1:
                self.next_btn.setVisible(False)
                self.start_btn.setVisible(True)

    def _go_prev(self):
        current = self.stack.currentIndex()
        if current > 0:
            self.stack.setCurrentIndex(current - 1)
            self._update_dots(current - 1)
            self.next_btn.setVisible(True)
            self.start_btn.setVisible(False)
            if current - 1 == 0:
                self.prev_btn.setEnabled(False)

    def keyPressEvent(self, event):
        """按 Esc 关闭对话框"""
        if event.key() == Qt.Key.Key_Escape:
            self.accept()
        super().keyPressEvent(event)


class UpgradeDialog(QDialog):
    """升级到完整版对话框 — 功能对比"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("升级到完整版")
        self.setMinimumWidth(500)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)

        title = QLabel("功能对比")
        title.setObjectName("title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        layout.addSpacing(12)

        # 功能对比表格
        table = QTableWidget()
        table.setColumnCount(3)
        table.setHorizontalHeaderLabels(["功能", "免费版", "完整版"])
        table.horizontalHeader().setStretchLastSection(True)
        table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch
        )
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)

        features = [
            ("视频转文字", "✓", "✓"),
            ("SRT / VTT 字幕", "✓", "✓"),
            ("批量处理", "最多 2 个", "无限制"),
            ("说话人分离", "✗", "✓"),
            ("DOCX 导出", "✗", "✓"),
            ("PDF 导出", "✗", "✓"),
            ("在线视频下载", "✗", "✓"),
            ("自定义主题", "3 种", "全部"),
            ("优先支持", "✗", "✓"),
        ]
        table.setRowCount(len(features))
        for i, (feat, free, pro) in enumerate(features):
            table.setItem(i, 0, QTableWidgetItem(feat))
            f_item = QTableWidgetItem(free)
            f_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            table.setItem(i, 1, f_item)
            p_item = QTableWidgetItem(pro)
            p_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            table.setItem(i, 2, p_item)

        layout.addWidget(table)

        layout.addSpacing(16)

        # 按钮
        btn_layout = QHBoxLayout()

        buy_btn = QPushButton("购买完整版")
        buy_btn.setObjectName("upgrade")
        buy_btn.clicked.connect(self._on_buy)

        close_btn = QPushButton("关闭")
        close_btn.setObjectName("ghost")
        close_btn.clicked.connect(self.accept)

        btn_layout.addStretch()
        btn_layout.addWidget(close_btn)
        btn_layout.addWidget(buy_btn)
        layout.addLayout(btn_layout)

    def _on_buy(self):
        """购买按钮 — 当前仅占位"""
        from PyQt6.QtWidgets import QMessageBox
        QMessageBox.information(
            self, "功能即将开放",
            "在线购买功能即将上线。\n\n"
            "当前可使用授权码激活完整版。\n"
            "请通过「设置 → 授权管理」输入授权码。"
        )


class TerminologyDialog(QDialog):
    """行业术语库管理对话框 — 添加/删除/导入/导出术语"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("行业术语库管理")
        self.setMinimumSize(550, 400)

        self._lib = TerminologyLibrary()
        self._build_ui()
        self._refresh_table()

    def _build_ui(self):
        layout = QVBoxLayout(self)

        # 启用/禁用切换
        top_row = QHBoxLayout()
        self._enabled_cb = QCheckBox("启用术语替换")
        self._enabled_cb.setChecked(self._lib.is_enabled())
        self._enabled_cb.toggled.connect(self._on_enabled_toggled)
        top_row.addWidget(self._enabled_cb)
        top_row.addStretch()
        layout.addLayout(top_row)

        # 术语表格
        self._table = QTableWidget()
        self._table.setColumnCount(3)
        self._table.setHorizontalHeaderLabels(["原始词", "替换词", "分类"])
        self._table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch,
        )
        self._table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.Stretch,
        )
        self._table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows,
        )
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self._table, stretch=1)

        # 操作按钮
        btn_row = QHBoxLayout()

        add_btn = QPushButton("添加术语")
        add_btn.clicked.connect(self._on_add_term)
        btn_row.addWidget(add_btn)

        remove_btn = QPushButton("删除选中")
        remove_btn.clicked.connect(self._on_remove_term)
        btn_row.addWidget(remove_btn)

        btn_row.addSpacing(16)

        import_btn = QPushButton("从文件导入")
        import_btn.clicked.connect(self._on_import)
        btn_row.addWidget(import_btn)

        export_btn = QPushButton("导出到文件")
        export_btn.clicked.connect(self._on_export)
        btn_row.addWidget(export_btn)

        btn_row.addStretch()

        close_btn = QPushButton("关闭")
        close_btn.setObjectName("ghost")
        close_btn.clicked.connect(self.accept)
        btn_row.addWidget(close_btn)

        layout.addLayout(btn_row)

    # ---- 槽 ----

    def _refresh_table(self):
        """刷新表格内容"""
        terms = self._lib.list_terms()
        self._table.setRowCount(len(terms))
        for i, term in enumerate(terms):
            self._table.setItem(i, 0, QTableWidgetItem(term["original"]))
            self._table.setItem(i, 1, QTableWidgetItem(term["replacement"]))
            self._table.setItem(i, 2, QTableWidgetItem(term.get("category", "")))

    def _on_enabled_toggled(self, checked: bool):
        self._lib.set_enabled(checked)

    def _on_add_term(self):
        """添加术语 — 弹出输入框"""
        original, ok1 = QInputDialog.getText(
            self, "添加术语", "原始词:",
        )
        if not ok1 or not original.strip():
            return
        replacement, ok2 = QInputDialog.getText(
            self, "添加术语", "替换词:",
        )
        if not ok2 or not replacement.strip():
            return
        category, ok3 = QInputDialog.getText(
            self, "添加术语", "分类（可选）:",
        )
        if not ok3:
            category = ""

        if self._lib.add_term(original.strip(), replacement.strip(), category.strip()):
            self._refresh_table()
        else:
            QMessageBox.warning(self, "提示", f"术语 '{original}' 已存在")

    def _on_remove_term(self):
        """删除选中的术语"""
        row = self._table.currentRow()
        if row < 0:
            QMessageBox.information(self, "提示", "请先选择要删除的术语")
            return
        item = self._table.item(row, 0)
        if item is None:
            return
        original = item.text()
        self._lib.remove_term(original)
        self._refresh_table()

    def _on_import(self):
        """从文件导入术语"""
        filepath, _ = QFileDialog.getOpenFileName(
            self, "导入术语", "", "文本文件 (*.txt);;所有文件 (*)",
        )
        if not filepath:
            return
        count = self._lib.import_from_file(filepath)
        self._refresh_table()
        QMessageBox.information(self, "导入完成", f"成功导入 {count} 条术语")

    def _on_export(self):
        """导出术语到文件"""
        filepath, _ = QFileDialog.getSaveFileName(
            self, "导出术语", "", "文本文件 (*.txt);;所有文件 (*)",
        )
        if not filepath:
            return
        self._lib.export_to_file(filepath)
        QMessageBox.information(self, "导出完成", f"术语已导出到:\n{filepath}")


class LicenseActivationDialog(QDialog):
    """授权激活对话框 — 输入并验证授权码"""

    def __init__(self, auth_manager, parent=None):
        super().__init__(parent)
        self._auth = auth_manager
        self.setWindowTitle("激活完整版")
        self.setMinimumWidth(520)
        self.setMinimumHeight(460)
        self._build_ui()
        self._refresh_state()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        # 标题
        title = QLabel("激活完整版")
        title.setObjectName("title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        # 当前状态
        self._status_label = QLabel()
        self._status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._status_label.setStyleSheet("font-size: 17px; font-weight: bold; padding: 8px;")
        layout.addWidget(self._status_label)

        # 授权码输入
        input_group = QGroupBox("授权码")
        input_layout = QVBoxLayout(input_group)

        self._key_input = QLineEdit()
        self._key_input.setPlaceholderText("XXXX-XXXX-XXXX-XXXXXXXX")
        self._key_input.setMaxLength(32 + 3)  # 32 hex + 3 hyphens
        self._key_input.setStyleSheet("font-family: monospace; font-size: 19px; padding: 8px;")
        input_layout.addWidget(self._key_input)

        btn_row = QHBoxLayout()
        self._activate_btn = QPushButton("激活")
        self._activate_btn.clicked.connect(self._on_activate)
        btn_row.addWidget(self._activate_btn)

        self._deactivate_btn = QPushButton("停用")
        self._deactivate_btn.setObjectName("ghost")
        self._deactivate_btn.clicked.connect(self._on_deactivate)
        btn_row.addWidget(self._deactivate_btn)

        btn_row.addStretch()
        input_layout.addLayout(btn_row)
        layout.addWidget(input_group)

        # 功能对比表
        table_group = QGroupBox("功能对比")
        table_layout = QVBoxLayout(table_group)

        table = QTableWidget()
        table.setColumnCount(3)
        table.setHorizontalHeaderLabels(["功能", "免费版", "专业版"])
        table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch,
        )
        table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents,
        )
        table.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.ResizeMode.ResizeToContents,
        )
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)

        features = [
            ("最大文件大小", "500 MB", "无限制"),
            ("并行任务数", "最多 2 个", "无限制"),
            ("导出格式", "TXT / SRT", "全部格式"),
            ("Whisper 模型", "Tiny / Base", "全部模型"),
            ("GPU 加速", "✗", "✓"),
            ("说话人分离", "✗", "✓"),
            ("批量处理", "✗", "✓"),
            ("AI 工具", "✗", "✓"),
            ("在线视频下载", "✗", "✓"),
            ("音频降噪", "✗", "✓"),
            ("字幕回嵌", "✗", "✓"),
            ("术语库", "✗", "✓"),
        ]
        table.setRowCount(len(features))
        for i, (feat, free_val, pro_val) in enumerate(features):
            table.setItem(i, 0, QTableWidgetItem(feat))
            free_item = QTableWidgetItem(free_val)
            free_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            table.setItem(i, 1, free_item)
            pro_item = QTableWidgetItem(pro_val)
            pro_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            table.setItem(i, 2, pro_item)

        table_layout.addWidget(table)
        layout.addWidget(table_group)

        # 关闭按钮
        close_btn = QPushButton("关闭")
        close_btn.setObjectName("ghost")
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn, alignment=Qt.AlignmentFlag.AlignCenter)

    def _refresh_state(self):
        """刷新 UI 以反映当前授权状态"""
        info = self._auth.get_license_info()
        if info["is_pro"]:
            self._status_label.setText("专业版 ✓")
            self._status_label.setStyleSheet(
                "font-size: 17px; font-weight: bold; padding: 8px; color: #43A047;"
            )
            self._key_input.setText(info["license_key"])
            self._key_input.setEnabled(False)
            self._activate_btn.setVisible(False)
            self._deactivate_btn.setVisible(True)
        else:
            self._status_label.setText("免费版")
            self._status_label.setStyleSheet(
                "font-size: 17px; font-weight: bold; padding: 8px; color: #757575;"
            )
            self._key_input.clear()
            self._key_input.setEnabled(True)
            self._activate_btn.setVisible(True)
            self._deactivate_btn.setVisible(False)

    def _on_activate(self):
        """激活按钮处理"""
        key = self._key_input.text().strip()
        if not key:
            QMessageBox.warning(self, "提示", "请输入授权码")
            return

        success = self._auth.activate_license(key)
        if success:
            QMessageBox.information(
                self, "激活成功",
                "恭喜！完整版已激活。\n\n请重启应用或刷新界面以使用全部功能。",
            )
            self._refresh_state()
        else:
            QMessageBox.warning(self, "激活失败", "授权码无效，请检查后重试。")

    def _on_deactivate(self):
        """停用按钮处理"""
        reply = QMessageBox.question(
            self, "确认停用",
            "确定要停用完整版吗？将降级为免费版。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self._auth.deactivate_license()
            self._refresh_state()
            QMessageBox.information(self, "已停用", "已降级为免费版。")


class CacheCleanupDialog(QDialog):
    """缓存管理对话框 — 分项显示各类缓存大小并提供清理按钮"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("缓存管理")
        self.setMinimumSize(500, 350)
        self._build_ui()
        self._refresh_sizes()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(8)

        # 标题
        title = QLabel("缓存管理")
        title.setStyleSheet("font-size: 19px; font-weight: bold; color: #212121;")
        layout.addWidget(title)

        desc = QLabel("管理各类缓存文件，释放磁盘空间")
        desc.setStyleSheet("font-size: 14px; color: #757575;")
        layout.addWidget(desc)

        layout.addSpacing(8)

        # 1. 临时文件缓存
        self._temp_section = self._build_cache_section(
            "临时文件缓存", "temp",
            "转写过程中生成的临时音频、中间文件等",
        )
        layout.addWidget(self._temp_section)

        # 2. 模型缓存
        self._model_section = self._build_cache_section(
            "模型缓存", "model",
            "Whisper 语音识别模型文件 (~/.cache/whisper/)",
        )
        layout.addWidget(self._model_section)

        # 3. 下载缓存
        self._download_section = self._build_cache_section(
            "下载缓存", "download",
            "已下载的视频文件缓存",
        )
        layout.addWidget(self._download_section)

        # 上次清理时间
        self._last_clean_label = QLabel()
        self._last_clean_label.setStyleSheet("color: #9E9E9E; font-size: 14px;")
        layout.addWidget(self._last_clean_label)

        layout.addStretch()

        # 一键清理 + 关闭按钮
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        self._clean_all_btn = QPushButton("一键清理全部")
        self._clean_all_btn.setStyleSheet("""
            QPushButton {
                background: #EF5350;
                color: white;
                font-weight: bold;
                border: none;
                border-radius: 6px;
                padding: 8px 24px;
                font-size: 16px;
            }
            QPushButton:hover { background: #D32F2F; }
        """)
        self._clean_all_btn.clicked.connect(lambda: self._on_clean("all"))

        self._feedback_label = QLabel()
        self._feedback_label.setStyleSheet("color: #43A047; font-size: 15px; font-weight: bold;")
        self._feedback_label.setVisible(False)

        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(self.accept)

        btn_layout.addWidget(self._feedback_label)
        btn_layout.addWidget(self._clean_all_btn)
        btn_layout.addWidget(close_btn)
        layout.addLayout(btn_layout)

    def _build_cache_section(self, title: str, cache_type: str,
                             description: str) -> QGroupBox:
        """构建单个缓存项区域（标题 + 大小 + 清理按钮）"""
        gbox = QGroupBox(title)
        gbox.setStyleSheet("""
            QGroupBox {
                font-size: 15px; font-weight: bold; color: #424242;
                border: 1px solid #E0E0E0; border-radius: 6px;
                margin-top: 8px; padding-top: 16px;
            }
            QGroupBox::title {
                subcontrol-origin: margin; left: 12px; padding: 0 6px;
            }
        """)
        layout = QHBoxLayout(gbox)
        layout.setContentsMargins(12, 4, 12, 4)

        desc_label = QLabel(description)
        desc_label.setStyleSheet("color: #757575; font-size: 14px; font-weight: normal;")
        desc_label.setWordWrap(True)
        layout.addWidget(desc_label, 1)

        size_label = QLabel("计算中...")
        size_label.setStyleSheet("color: #424242; font-size: 15px; font-weight: bold;")
        size_label.setFixedWidth(80)
        size_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(size_label)

        clean_btn = QPushButton("清理")
        clean_btn.setFixedSize(60, 26)
        clean_btn.setStyleSheet("""
            QPushButton {
                background: transparent;
                color: #1565C0;
                border: 1px solid #1565C0;
                border-radius: 4px;
                font-size: 14px;
            }
            QPushButton:hover { background: #E3F2FD; }
        """)
        clean_btn.clicked.connect(lambda: self._on_clean(cache_type))
        layout.addWidget(clean_btn)

        # 存储引用以便更新
        setattr(self, f"_{cache_type}_size_label", size_label)
        setattr(self, f"_{cache_type}_clean_btn", clean_btn)

        return gbox

    def _refresh_sizes(self):
        """刷新所有缓存大小显示"""
        sizes = get_cache_sizes()
        last_clean = get_last_clean_time()

        if last_clean:
            try:
                from datetime import datetime
                dt = datetime.fromisoformat(last_clean)
                self._last_clean_label.setText(
                    f"上次清理: {dt.strftime('%Y-%m-%d %H:%M')}"
                )
            except ValueError:
                self._last_clean_label.setText("")
        else:
            self._last_clean_label.setText("")

        for key, label_attr in [
            ("temp_size", "_temp_size_label"),
            ("model_size", "_model_size_label"),
        ]:
            label = getattr(self, label_attr, None)
            if label:
                val = sizes.get(key, 0)
                label.setText(format_file_size(val))

    def _on_clean(self, cache_type: str):
        """执行清理并更新显示"""
        freed = clean_cache(cache_type)
        self._refresh_sizes()

        if freed > 0:
            self._feedback_label.setText(f"已释放 {format_file_size(freed)} 空间")
        else:
            self._feedback_label.setText("无需清理")
        self._feedback_label.setVisible(True)


class ExportHistoryDialog(QDialog):
    """导出历史对话框 — 展示所有导出记录"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("导出历史")
        self.setMinimumWidth(700)
        self.setMinimumHeight(400)
        self._build_ui()
        self._load_data()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        title = QLabel("导出历史")
        title.setStyleSheet("font-size: 19px; font-weight: bold; color: #212121;")
        layout.addWidget(title)

        self._table = QTableWidget()
        self._table.setColumnCount(6)
        self._table.setHorizontalHeaderLabels(
            ["视频名称", "格式", "输出目录", "文件数", "导出时间"]
        )
        self._table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch,
        )
        self._table.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.ResizeMode.Stretch,
        )
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.verticalHeader().setVisible(False)
        self._table.setAlternatingRowColors(True)
        layout.addWidget(self._table, stretch=1)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        close_btn = QPushButton("关闭")
        close_btn.setObjectName("ghost")
        close_btn.clicked.connect(self.accept)
        btn_layout.addWidget(close_btn)
        layout.addLayout(btn_layout)

    def _load_data(self):
        import database.repo as repo

        records = repo.get_exports()
        self._table.setRowCount(len(records))

        for i, rec in enumerate(records):
            self._table.setItem(i, 0, QTableWidgetItem(rec['video_name']))

            fmt_str = ", ".join(rec['formats']).upper()
            self._table.setItem(i, 1, QTableWidgetItem(fmt_str))

            dir_item = QTableWidgetItem(rec['output_dir'])
            dir_item.setToolTip(rec['output_dir'])
            self._table.setItem(i, 2, dir_item)

            count_item = QTableWidgetItem(str(rec['file_count']))
            count_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self._table.setItem(i, 3, count_item)

            self._table.setItem(i, 4, QTableWidgetItem(rec['created_at']))

        self._table.setColumnCount(6)
        self._table.setHorizontalHeaderItem(5, QTableWidgetItem("操作"))
        self._table.horizontalHeader().setSectionResizeMode(
            5, QHeaderView.ResizeMode.ResizeToContents,
        )

        for i, rec in enumerate(records):
            open_btn = QPushButton("打开文件夹")
            open_btn.setStyleSheet("""
                QPushButton {
                    background: transparent;
                    color: #1565C0;
                    border: 1px solid #1565C0;
                    border-radius: 4px;
                    padding: 2px 10px;
                    font-size: 14px;
                }
                QPushButton:hover {
                    background: #E3F2FD;
                }
            """)
            output_dir = rec['output_dir']
            open_btn.clicked.connect(
                lambda checked, d=output_dir: self._open_folder(d)
            )
            self._table.setCellWidget(i, 5, open_btn)

    def _open_folder(self, path: str):
        import os
        import subprocess
        import sys
        try:
            if sys.platform == 'win32':
                os.startfile(path)
            elif sys.platform == 'darwin':
                subprocess.run(['open', path])
            else:
                subprocess.run(['xdg-open', path])
        except Exception:
            from PyQt6.QtWidgets import QMessageBox
            QMessageBox.warning(self, "提示", f"无法打开目录:\n{path}")
