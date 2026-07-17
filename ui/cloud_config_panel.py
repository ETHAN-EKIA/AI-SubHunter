"""
云端ASR配置面板 — 浮动抽屉
用户在此配置阿里云/腾讯云API密钥
"""
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QComboBox,
    QFrame,
    QMessageBox,
)


class CloudConfigPanel(QWidget):
    """云端ASR配置抽屉面板

    浮动在右侧的配置面板，支持:
    - 提供商切换（阿里云/腾讯云）
    - API密钥输入（密码模式）
    - 加密存储到数据库
    - 连通性测试
    """

    config_changed = pyqtSignal(dict)  # {provider, appkey, secret_id, secret_key}

    def __init__(self, parent=None):
        super().__init__(parent)
        self._crypto = None
        self._setup_ui()
        self._load_saved_config()

    def _setup_ui(self):
        """初始化界面布局"""
        self.setObjectName("cloudConfigPanel")
        self.setFixedWidth(300)
        self.setStyleSheet(
            """
            QWidget#cloudConfigPanel {
                background: #FAFAFA;
                border-left: 1px solid #E0E0E0;
            }
        """
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        # 标题
        title = QLabel("云端ASR配置")
        title.setStyleSheet(
            "font-size: 18px; font-weight: bold; color: #212121;"
        )
        layout.addWidget(title)

        desc = QLabel("使用自己的云服务API密钥启用云端加速识别")
        desc.setWordWrap(True)
        desc.setStyleSheet("font-size: 14px; color: #757575;")
        layout.addWidget(desc)

        layout.addSpacing(8)

        # 服务提供商选择
        layout.addWidget(QLabel("服务提供商:"))
        self._provider_combo = QComboBox()
        self._provider_combo.addItem("阿里云 NLS", "aliyun")
        self._provider_combo.addItem("腾讯云 ASR", "tencent")
        self._provider_combo.currentIndexChanged.connect(
            self._on_provider_changed
        )
        layout.addWidget(self._provider_combo)

        # 阿里云字段
        self._aliyun_group = QWidget()
        aliyun_layout = QVBoxLayout(self._aliyun_group)
        aliyun_layout.setContentsMargins(0, 0, 0, 0)
        aliyun_layout.setSpacing(8)

        aliyun_layout.addWidget(QLabel("AppKey:"))
        self._aliyun_appkey = QLineEdit()
        self._aliyun_appkey.setPlaceholderText("请输入阿里云语音识别AppKey")
        self._aliyun_appkey.setEchoMode(QLineEdit.EchoMode.Password)
        aliyun_layout.addWidget(self._aliyun_appkey)

        aliyun_help = QLabel(
            '<a href="https://nls.aliyun.com/">获取阿里云AppKey →</a>'
        )
        aliyun_help.setOpenExternalLinks(True)
        aliyun_help.setStyleSheet("font-size: 14px; color: #1565C0;")
        aliyun_layout.addWidget(aliyun_help)

        layout.addWidget(self._aliyun_group)

        # 腾讯云字段
        self._tencent_group = QWidget()
        tencent_layout = QVBoxLayout(self._tencent_group)
        tencent_layout.setContentsMargins(0, 0, 0, 0)
        tencent_layout.setSpacing(8)

        tencent_layout.addWidget(QLabel("SecretId:"))
        self._tencent_secret_id = QLineEdit()
        self._tencent_secret_id.setPlaceholderText("请输入腾讯云SecretId")
        self._tencent_secret_id.setEchoMode(QLineEdit.EchoMode.Password)
        tencent_layout.addWidget(self._tencent_secret_id)

        tencent_layout.addWidget(QLabel("SecretKey:"))
        self._tencent_secret_key = QLineEdit()
        self._tencent_secret_key.setPlaceholderText("请输入腾讯云SecretKey")
        self._tencent_secret_key.setEchoMode(QLineEdit.EchoMode.Password)
        tencent_layout.addWidget(self._tencent_secret_key)

        tencent_help = QLabel(
            '<a href="https://console.cloud.tencent.com/asr">获取腾讯云密钥 →</a>'
        )
        tencent_help.setOpenExternalLinks(True)
        tencent_help.setStyleSheet("font-size: 14px; color: #1565C0;")
        tencent_layout.addWidget(tencent_help)

        layout.addWidget(self._tencent_group)

        # 根据当前选择的提供商显示/隐藏对应字段
        self._on_provider_changed(0)

        layout.addSpacing(8)

        # 测试连接按钮
        self._test_btn = QPushButton("测试连接")
        self._test_btn.setObjectName("ghost")
        self._test_btn.clicked.connect(self._on_test_connection)
        layout.addWidget(self._test_btn)

        # 保存配置按钮
        self._save_btn = QPushButton("保存配置")
        self._save_btn.setObjectName("primary")
        self._save_btn.clicked.connect(self._on_save_config)
        layout.addWidget(self._save_btn)

        layout.addStretch()

    def _on_provider_changed(self, index: int):
        """切换服务提供商时显示/隐藏对应字段"""
        provider = self._provider_combo.currentData()
        self._aliyun_group.setVisible(provider == "aliyun")
        self._tencent_group.setVisible(provider == "tencent")

    def _load_saved_config(self):
        """从数据库加载已保存的配置"""
        try:
            import database.repo as repo

            config_json = repo.get_config("cloud_asr_config", "")
            if config_json:
                # 优先尝试解密（加密存储）
                try:
                    from utils.encrypt_tool import LicenseCrypto

                    crypto = LicenseCrypto()
                    config = crypto.decrypt(config_json)
                    if config:
                        self._apply_config(config)
                        return
                except Exception:
                    pass

                # 解密失败则尝试明文JSON（兼容旧数据）
                try:
                    import json

                    config = json.loads(config_json)
                    self._apply_config(config)
                except Exception:
                    pass
        except Exception:
            pass

    def _apply_config(self, config: dict):
        """将已保存的配置填入界面字段"""
        provider = config.get("provider", "aliyun")
        for i in range(self._provider_combo.count()):
            if self._provider_combo.itemData(i) == provider:
                self._provider_combo.setCurrentIndex(i)
                break
        self._aliyun_appkey.setText(config.get("appkey", ""))
        self._tencent_secret_id.setText(config.get("secret_id", ""))
        self._tencent_secret_key.setText(config.get("secret_key", ""))

    def _get_config(self) -> dict:
        """收集当前界面中的配置值"""
        return {
            "provider": self._provider_combo.currentData(),
            "appkey": self._aliyun_appkey.text().strip(),
            "secret_id": self._tencent_secret_id.text().strip(),
            "secret_key": self._tencent_secret_key.text().strip(),
        }

    def _on_test_connection(self):
        """测试云端API连接"""
        from core.cloud_asr import CloudASREngine

        config = self._get_config()
        success, msg = CloudASREngine.test_connection(config["provider"], config)
        if success:
            QMessageBox.information(self, "连接测试", f"连接成功\n{msg}")
        else:
            QMessageBox.warning(self, "连接失败", f"连接失败\n{msg}")

    def _on_save_config(self):
        """保存云端ASR配置到数据库（加密存储）"""
        config = self._get_config()

        # 校验输入
        if config["provider"] == "aliyun" and not config["appkey"]:
            QMessageBox.warning(self, "配置错误", "请输入阿里云AppKey")
            return
        if config["provider"] == "tencent" and (
            not config["secret_id"] or not config["secret_key"]
        ):
            QMessageBox.warning(
                self, "配置错误", "请输入腾讯云SecretId和SecretKey"
            )
            return

        # 加密保存到数据库
        try:
            from utils.encrypt_tool import LicenseCrypto

            crypto = LicenseCrypto()
            encrypted = crypto.encrypt(config)
            import database.repo as repo

            repo.set_config("cloud_asr_config", encrypted)
            QMessageBox.information(
                self, "保存成功", "云端ASR配置已保存（加密存储）"
            )
            self.config_changed.emit(config)
        except Exception as e:
            QMessageBox.warning(self, "保存失败", f"配置保存失败: {e}")
