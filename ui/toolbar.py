"""
顶部导航工具栏 — 模式切换、模型设置、操作入口
"""
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QWidget, QHBoxLayout, QLabel, QPushButton,
    QComboBox, QCheckBox, QSpinBox,
)

from core.animation_manager import AnimationManager


class Toolbar(QWidget):
    """顶部导航工具栏"""

    model_changed = pyqtSignal(str)           # tiny/base/small/medium/large
    gpu_toggled = pyqtSignal(bool)
    noise_level_changed = pyqtSignal(str)     # "" / "light" / "medium" / "strong"
    bgm_toggled = pyqtSignal(bool)            # 背景音乐降低开关
    filler_filter_toggled = pyqtSignal(bool)  # 语气词过滤开关
    diarize_toggled = pyqtSignal(bool)        # 说话人分离开关
    max_speakers_changed = pyqtSignal(int)    # 说话人数量变化
    language_changed = pyqtSignal(str)        # auto/zh/en/ja/ko/fr/de/es
    mode_changed = pyqtSignal(str)            # offline/cloud
    edit_mode_changed = pyqtSignal(str)       # 剪辑模式/办公文稿模式
    cache_clean_requested = pyqtSignal()
    export_history_requested = pyqtSignal()
    upgrade_requested = pyqtSignal()
    settings_requested = pyqtSignal()
    cloud_config_requested = pyqtSignal()  # 云端ASR配置面板

    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()

    def _setup_ui(self):
        self.setObjectName("toolbar")
        self.setFixedHeight(56)
        self.setStyleSheet("""
            QWidget#toolbar {
                background: rgba(255,255,255,0.5);
                border-bottom: 1px solid rgba(0,0,0,0.08);
            }
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 0, 16, 0)
        layout.setSpacing(10)

        # ===== Left: App icon + title =====
        left_layout = QHBoxLayout()
        left_layout.setSpacing(10)

        # App icon placeholder
        self.icon_label = QLabel("🎬")
        self.icon_label.setFixedSize(32, 32)
        self.icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.icon_label.setStyleSheet("font-size: 23px;")

        self.title_label = QLabel("AI SubHunter")
        self.title_label.setStyleSheet(
            "font-size: 19px; font-weight: bold; color: #212121;"
        )

        left_layout.addWidget(self.icon_label)
        left_layout.addWidget(self.title_label)

        # 编辑模式切换
        self.edit_mode_combo = QComboBox()
        self.edit_mode_combo.addItem("剪辑模式")
        self.edit_mode_combo.addItem("文稿模式")
        self.edit_mode_combo.setFixedWidth(120)
        self.edit_mode_combo.setFixedHeight(32)
        self.edit_mode_combo.setStyleSheet(self._combo_style())
        self.edit_mode_combo.currentIndexChanged.connect(self._on_edit_mode_changed)
        left_layout.addWidget(self.edit_mode_combo)

        # ===== Center: Mode switcher + model settings + noise + cloud =====
        center_layout = QHBoxLayout()
        center_layout.setSpacing(10)

        # Mode combo
        self.mode_combo = QComboBox()
        self.mode_combo.addItems(["离线本地", "云端加速"])
        self.mode_combo.setFixedWidth(130)
        self.mode_combo.setFixedHeight(32)
        self.mode_combo.setStyleSheet(self._combo_style())
        self.mode_combo.currentIndexChanged.connect(self._on_mode_changed)

        # Separator
        sep1 = QLabel("|")
        sep1.setStyleSheet("color: #E0E0E0; font-size: 17px;")

        # Model combo
        self.model_combo = QComboBox()
        self.model_combo.addItem("Tiny (最快)", "tiny")
        self.model_combo.addItem("Base (均衡)", "base")
        self.model_combo.addItem("Small (推荐)", "small")
        self.model_combo.addItem("Medium (高精度)", "medium")
        self.model_combo.addItem("Large (最佳)", "large")
        self.model_combo.setFixedWidth(140)
        self.model_combo.setFixedHeight(32)
        self.model_combo.setStyleSheet(self._combo_style())
        self.model_combo.currentIndexChanged.connect(self._on_model_changed)

        # GPU checkbox
        self.gpu_check = QCheckBox("GPU加速")
        self.gpu_check.setStyleSheet(self._check_style())
        self.gpu_check.toggled.connect(self.gpu_toggled.emit)

        # Noise reduction combo (取代之前的 checkbox)
        self.noise_combo = QComboBox()
        self.noise_combo.addItem("降噪: 关闭", "")
        self.noise_combo.addItem("降噪: 轻度", "light")
        self.noise_combo.addItem("降噪: 中等", "medium")
        self.noise_combo.addItem("降噪: 强力", "strong")
        self.noise_combo.setFixedWidth(130)
        self.noise_combo.setFixedHeight(32)
        self.noise_combo.setStyleSheet(self._combo_style())
        self.noise_combo.currentIndexChanged.connect(self._on_noise_changed)

        # BG music reduction checkbox
        self.bgm_check = QCheckBox("降低背景音乐")
        self.bgm_check.setStyleSheet(self._check_style())
        self.bgm_check.toggled.connect(self.bgm_toggled.emit)

        # Filler word filter checkbox
        self.filler_check = QCheckBox("过滤语气词")
        self.filler_check.setStyleSheet(self._check_style())
        self.filler_check.setChecked(True)
        self.filler_check.toggled.connect(self.filler_filter_toggled.emit)

        # 说话人分离
        self._diarize_cb = QCheckBox("说话人分离")
        self._diarize_cb.setStyleSheet(self._check_style())
        self._diarize_cb.toggled.connect(self._on_diarize_toggled)

        self._max_speakers_spin = QSpinBox()
        self._max_speakers_spin.setRange(2, 8)
        self._max_speakers_spin.setValue(2)
        self._max_speakers_spin.setPrefix("说话人: ")
        self._max_speakers_spin.setToolTip("设置自动识别的说话人数（2-8人）")
        self._max_speakers_spin.setFixedWidth(120)
        self._max_speakers_spin.setFixedHeight(32)
        self._max_speakers_spin.setEnabled(False)
        self._max_speakers_spin.valueChanged.connect(self._on_max_speakers_changed)
        self._diarize_cb.toggled.connect(self._max_speakers_spin.setEnabled)

        center_layout.addWidget(self.mode_combo)
        center_layout.addWidget(self.model_combo)
        center_layout.addWidget(self.gpu_check)
        center_layout.addWidget(self.noise_combo)
        center_layout.addWidget(self.bgm_check)
        center_layout.addWidget(self.filler_check)
        center_layout.addWidget(self._diarize_cb)
        center_layout.addWidget(self._max_speakers_spin)

        # Model download status label (hidden by default)
        self._model_status_label = QLabel("")
        self._model_status_label.setObjectName("secondary")
        self._model_status_label.setVisible(False)
        self._model_status_label.setStyleSheet("color: #AB47BC; font-size: 15px;")
        center_layout.addWidget(self._model_status_label)

        # ===== Right: Action buttons =====
        right_layout = QHBoxLayout()
        right_layout.setSpacing(10)

        # Cloud mode label (clickable — opens config panel)
        self.cloud_label = QLabel("☁️ 云端加速 (付费)")
        self.cloud_label.setStyleSheet("""
            font-size: 14px;
            color: #E65100;
            padding: 2px 12px;
            border: 1px solid #FFB74D;
            border-radius: 10px;
            background: #FFF3E0;
        """)
        self.cloud_label.setFixedHeight(32)
        self.cloud_label.setToolTip("点击配置云端加速API密钥")
        self.cloud_label.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cloud_label.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.cloud_label.mousePressEvent = lambda _: self.cloud_config_requested.emit()
        self.cloud_label.keyPressEvent = lambda e: (
            self.cloud_config_requested.emit()
            if e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Space)
            else QLabel.keyPressEvent(self.cloud_label, e)
        )
        right_layout.addWidget(self.cloud_label)

        # Cache clean button
        self.cache_btn = QPushButton("清理缓存")
        self.cache_btn.setObjectName("ghost")
        self.cache_btn.setFixedHeight(32)
        self.cache_btn.setStyleSheet(self._ghost_btn_style())
        self.cache_btn.clicked.connect(self.cache_clean_requested.emit)

        # Language combo
        self.lang_combo = QComboBox()
        self._populate_languages()
        self.lang_combo.setFixedWidth(140)
        self.lang_combo.setFixedHeight(32)
        self.lang_combo.setStyleSheet(self._combo_style())
        self.lang_combo.currentIndexChanged.connect(self._on_language_changed)

        # Export history button
        self.export_history_btn = QPushButton("导出历史")
        self.export_history_btn.setObjectName("ghost")
        self.export_history_btn.setFixedHeight(32)
        self.export_history_btn.setStyleSheet(self._ghost_btn_style())
        self.export_history_btn.clicked.connect(self.export_history_requested.emit)

        # Settings button
        self.settings_btn = QPushButton("设置")
        self.settings_btn.setObjectName("ghost")
        self.settings_btn.setFixedHeight(32)
        self.settings_btn.setStyleSheet(self._ghost_btn_style())
        self.settings_btn.clicked.connect(self.settings_requested.emit)

        # Upgrade button
        self.upgrade_btn = QPushButton("升级专业版")
        self.upgrade_btn.setObjectName("upgrade")
        self.upgrade_btn.setFixedHeight(32)
        self.upgrade_btn.setStyleSheet("""
            QPushButton#upgrade {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #FF6F00, stop:1 #F57C00);
                color: white;
                font-weight: bold;
                border: none;
                border-radius: 16px;
                padding: 6px 18px;
                font-size: 16px;
            }
            QPushButton#upgrade:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #E65100, stop:1 #EF6C00);
            }
        """)
        self.upgrade_btn.setToolTip(
            "解锁全部格式导出、GPU加速、批量处理、说话人识别"
        )
        self.upgrade_btn.clicked.connect(self._on_upgrade_clicked)

        right_layout.addWidget(self.cache_btn)
        right_layout.addWidget(self.export_history_btn)
        right_layout.addWidget(self.lang_combo)
        right_layout.addWidget(self.settings_btn)
        right_layout.addWidget(self.upgrade_btn)

        # ===== Assemble layout =====
        layout.addLayout(left_layout)
        layout.addLayout(center_layout)
        layout.addLayout(right_layout)

    # ===== Styles =====

    def _combo_style(self) -> str:
        return """
            QComboBox {
                background: #F5F5F5;
                color: #212121;
                border: 1px solid #E0E0E0;
                border-radius: 6px;
                padding: 4px 6px;
                font-size: 16px;
                min-height: 26px;
            }
            QComboBox:!editable {
                text-align: center;
            }
            QComboBox:hover {
                border-color: #1565C0;
            }
            QComboBox::drop-down {
                border: none;
                width: 18px;
            }
            QComboBox QAbstractItemView {
                background: #FFFFFF;
                color: #212121;
                border: 1px solid #E0E0E0;
                border-radius: 4px;
                selection-background-color: #E3F2FD;
                selection-color: #1565C0;
                padding: 4px;
                outline: none;
            }
            QComboBox QAbstractItemView::item {
                padding: 4px 8px;
                min-height: 24px;
                border-radius: 4px;
            }
        """

    def _check_style(self) -> str:
        return """
            QCheckBox {
                spacing: 6px;
                font-size: 15px;
                color: #424242;
            }
            QCheckBox::indicator {
                width: 16px;
                height: 16px;
                border: 2px solid #BDBDBD;
                border-radius: 3px;
                background: #FFFFFF;
            }
            QCheckBox::indicator:checked {
                background-color: #1565C0;
                border-color: #1565C0;
            }
            QCheckBox::indicator:hover {
                border-color: #1565C0;
            }
        """

    def _ghost_btn_style(self) -> str:
        return """
            QPushButton {
                background: transparent;
                color: #616161;
                border: 1px solid #E0E0E0;
                border-radius: 6px;
                padding: 4px 14px;
                font-size: 15px;
            }
            QPushButton:hover {
                background: #F5F5F5;
                color: #1565C0;
                border-color: #1565C0;
            }
            QPushButton:pressed {
                background: #E0E0E0;
            }
        """

    # ===== Internal handlers =====

    def _on_model_changed(self, index: int):
        data = self.model_combo.itemData(index)
        if data is not None:
            self.model_changed.emit(data)

    def _on_mode_changed(self, index: int):
        mode = "offline" if index == 0 else "cloud"
        self.mode_changed.emit(mode)

    def _on_language_changed(self, index: int):
        data = self.lang_combo.itemData(index)
        if data is not None:
            self.language_changed.emit(data)

    def _on_noise_changed(self, index: int):
        data = self.noise_combo.itemData(index)
        if data is not None:
            self.noise_level_changed.emit(data)

    def _on_edit_mode_changed(self, index: int):
        mode = "剪辑模式" if index == 0 else "办公文稿模式"
        self.edit_mode_changed.emit(mode)

    def _on_upgrade_clicked(self):
        AnimationManager.instance().scale_tap(self.upgrade_btn)
        self.upgrade_requested.emit()

    def _on_diarize_toggled(self, checked: bool):
        self.diarize_toggled.emit(checked)

    def _on_max_speakers_changed(self, value: int):
        self.max_speakers_changed.emit(value)

    def _populate_languages(self):
        """填充完整 Whisper 支持的语言列表（~99 种）"""
        languages = [
            ("自动检测", "auto"),
            ("简体中文 (zh)", "zh"),
            ("英文 (en)", "en"),
            ("日语 (ja)", "ja"),
            ("韩语 (ko)", "ko"),
            ("法语 (fr)", "fr"),
            ("德语 (de)", "de"),
            ("西班牙语 (es)", "es"),
            ("南非语 (af)", "af"),
            ("阿姆哈拉语 (am)", "am"),
            ("阿拉伯语 (ar)", "ar"),
            ("阿萨姆语 (as)", "as"),
            ("阿塞拜疆语 (az)", "az"),
            ("巴什基尔语 (ba)", "ba"),
            ("白俄罗斯语 (be)", "be"),
            ("保加利亚语 (bg)", "bg"),
            ("孟加拉语 (bn)", "bn"),
            ("藏语 (bo)", "bo"),
            ("布列塔尼语 (br)", "br"),
            ("波斯尼亚语 (bs)", "bs"),
            ("加泰罗尼亚语 (ca)", "ca"),
            ("捷克语 (cs)", "cs"),
            ("威尔士语 (cy)", "cy"),
            ("丹麦语 (da)", "da"),
            ("希腊语 (el)", "el"),
            ("爱沙尼亚语 (et)", "et"),
            ("巴斯克语 (eu)", "eu"),
            ("波斯语 (fa)", "fa"),
            ("芬兰语 (fi)", "fi"),
            ("法罗语 (fo)", "fo"),
            ("加利西亚语 (gl)", "gl"),
            ("古吉拉特语 (gu)", "gu"),
            ("豪萨语 (ha)", "ha"),
            ("希伯来语 (he)", "he"),
            ("印地语 (hi)", "hi"),
            ("克罗地亚语 (hr)", "hr"),
            ("海地语 (ht)", "ht"),
            ("匈牙利语 (hu)", "hu"),
            ("亚美尼亚语 (hy)", "hy"),
            ("印尼语 (id)", "id"),
            ("冰岛语 (is)", "is"),
            ("意大利语 (it)", "it"),
            ("爪哇语 (jv)", "jv"),
            ("格鲁吉亚语 (ka)", "ka"),
            ("哈萨克语 (kk)", "kk"),
            ("高棉语 (km)", "km"),
            ("卡纳达语 (kn)", "kn"),
            ("吉尔吉斯语 (ky)", "ky"),
            ("卢森堡语 (lb)", "lb"),
            ("老挝语 (lo)", "lo"),
            ("立陶宛语 (lt)", "lt"),
            ("拉脱维亚语 (lv)", "lv"),
            ("马尔加什语 (mg)", "mg"),
            ("毛利语 (mi)", "mi"),
            ("马其顿语 (mk)", "mk"),
            ("马拉雅拉姆语 (ml)", "ml"),
            ("蒙古语 (mn)", "mn"),
            ("马拉地语 (mr)", "mr"),
            ("马来语 (ms)", "ms"),
            ("马耳他语 (mt)", "mt"),
            ("缅甸语 (my)", "my"),
            ("尼泊尔语 (ne)", "ne"),
            ("荷兰语 (nl)", "nl"),
            ("挪威尼诺斯克语 (nn)", "nn"),
            ("挪威语 (no)", "no"),
            ("奥克语 (oc)", "oc"),
            ("旁遮普语 (pa)", "pa"),
            ("波兰语 (pl)", "pl"),
            ("普什图语 (ps)", "ps"),
            ("葡萄牙语 (pt)", "pt"),
            ("罗马尼亚语 (ro)", "ro"),
            ("俄语 (ru)", "ru"),
            ("梵语 (sa)", "sa"),
            ("信德语 (sd)", "sd"),
            ("僧伽罗语 (si)", "si"),
            ("斯洛伐克语 (sk)", "sk"),
            ("斯洛文尼亚语 (sl)", "sl"),
            ("绍纳语 (sn)", "sn"),
            ("索马里语 (so)", "so"),
            ("阿尔巴尼亚语 (sq)", "sq"),
            ("塞尔维亚语 (sr)", "sr"),
            ("巽他语 (su)", "su"),
            ("瑞典语 (sv)", "sv"),
            ("斯瓦希里语 (sw)", "sw"),
            ("泰米尔语 (ta)", "ta"),
            ("泰卢固语 (te)", "te"),
            ("塔吉克语 (tg)", "tg"),
            ("泰语 (th)", "th"),
            ("土库曼语 (tk)", "tk"),
            ("菲律宾语 (tl)", "tl"),
            ("土耳其语 (tr)", "tr"),
            ("鞑靼语 (tt)", "tt"),
            ("乌克兰语 (uk)", "uk"),
            ("乌尔都语 (ur)", "ur"),
            ("乌兹别克语 (uz)", "uz"),
            ("越南语 (vi)", "vi"),
            ("意第绪语 (yi)", "yi"),
            ("约鲁巴语 (yo)", "yo"),
        ]
        for label, code in languages:
            self.lang_combo.addItem(label, code)

    # ===== Public API =====

    def set_model(self, val: str):
        """设置模型下拉框到指定值"""
        for i in range(self.model_combo.count()):
            if self.model_combo.itemData(i) == val:
                self.model_combo.blockSignals(True)
                self.model_combo.setCurrentIndex(i)
                self.model_combo.blockSignals(False)
                return

    def set_noise_level(self, val: str):
        """设置降噪下拉框到指定值"""
        for i in range(self.noise_combo.count()):
            if self.noise_combo.itemData(i) == val:
                self.noise_combo.blockSignals(True)
                self.noise_combo.setCurrentIndex(i)
                self.noise_combo.blockSignals(False)
                return

    def get_settings(self) -> dict:
        """返回所有当前设置"""
        settings = {
            'model_size': self.model_combo.currentData(),
            'language': self.lang_combo.currentData(),
            'enable_gpu': self.gpu_check.isChecked(),
            'noise_level': self.noise_combo.currentData(),
            'reduce_bgm': self.bgm_check.isChecked(),
            'enable_filler_filter': self.filler_check.isChecked(),
            'mode': "offline" if self.mode_combo.currentIndex() == 0 else "cloud",
        }
        if hasattr(self, '_diarize_cb'):
            settings['enable_diarize'] = self._diarize_cb.isChecked()
            settings['max_speakers'] = self._max_speakers_spin.value()
        return settings

    def set_from_config(self, config_dict: dict):
        """从已保存的配置字典恢复设置"""
        self.blockSignals(True)

        model_size = config_dict.get('model_size', 'small')
        self.set_model(model_size)

        lang = config_dict.get('language', 'auto')
        for i in range(self.lang_combo.count()):
            if self.lang_combo.itemData(i) == lang:
                self.lang_combo.setCurrentIndex(i)
                break

        gpu = config_dict.get('enable_gpu', 'True') == 'True'
        self.gpu_check.setChecked(gpu)

        noise_level = config_dict.get('noise_level', 'medium')
        self.set_noise_level(noise_level)

        reduce_bgm = config_dict.get('reduce_bgm', 'False') == 'True'
        self.bgm_check.setChecked(reduce_bgm)

        enable_filler_filter = config_dict.get('enable_filler_filter', 'True') == 'True'
        self.filler_check.setChecked(enable_filler_filter)

        mode = config_dict.get('mode', 'offline')
        self.mode_combo.setCurrentIndex(0 if mode == 'offline' else 1)

        enable_diarize = config_dict.get('enable_diarize', 'False') == 'True'
        self._diarize_cb.setChecked(enable_diarize)

        max_speakers = int(config_dict.get('max_speakers', '2'))
        self._max_speakers_spin.setValue(max_speakers)
        self._max_speakers_spin.setEnabled(enable_diarize)

        self.blockSignals(False)

    def set_pro_status(self, is_pro: bool):
        """设置 pro 状态，显示专业版标记或升级按钮"""
        if is_pro:
            self.upgrade_btn.setText("专业版 ✓")
            self.upgrade_btn.setStyleSheet("""
                QPushButton#upgrade {
                    background: transparent;
                    color: #43A047;
                    font-weight: bold;
                    border: 1px solid #43A047;
                    border-radius: 16px;
                    padding: 6px 18px;
                    font-size: 16px;
                }
                QPushButton#upgrade:hover {
                    background: #E8F5E9;
                }
            """)
            self.cloud_label.setStyleSheet("""
                font-size: 14px;
                color: #E65100;
                padding: 2px 12px;
                border: 1px solid #FFB74D;
                border-radius: 10px;
                background: #FFF3E0;
            """)
            self.cloud_label.setFixedHeight(32)
            self.cloud_label.setToolTip("点击配置云端ASR · 云端加速模式消耗订阅时长")
            self.cloud_label.setCursor(Qt.CursorShape.PointingHandCursor)
        else:
            self.upgrade_btn.setText("升级专业版")
            self.upgrade_btn.setStyleSheet("""
                QPushButton#upgrade {
                    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                        stop:0 #FF6F00, stop:1 #F57C00);
                    color: white;
                    font-weight: bold;
                    border: none;
                    border-radius: 16px;
                    padding: 6px 18px;
                    font-size: 16px;
                }
                QPushButton#upgrade:hover {
                    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                        stop:0 #E65100, stop:1 #EF6C00);
                }
            """)
            self.cloud_label.setStyleSheet("""
                font-size: 14px;
                color: #E65100;
                padding: 2px 12px;
                border: 1px solid #FFB74D;
                border-radius: 10px;
                background: #FFF3E0;
            """)
            self.cloud_label.setFixedHeight(32)
            self.cloud_label.setToolTip("☁️ 云端加速 — 配置API密钥后使用")
            self.cloud_label.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_gpu_allowed(self, allowed: bool):
        """设置GPU选项可用性"""
        if hasattr(self, 'gpu_check'):
            self.gpu_check.setEnabled(allowed)
            self.gpu_check.setToolTip(
                "" if allowed else "🔒 升级专业版解锁GPU加速"
            )
            if not allowed:
                self.gpu_check.setChecked(False)

    def show_model_status(self, visible: bool, text: str = ""):
        """显示/隐藏模型加载状态"""
        self._model_status_label.setVisible(visible)
        if text:
            self._model_status_label.setText(text)
