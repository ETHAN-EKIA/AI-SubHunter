"""
付费订阅弹窗 — 买断授权 + 云端时长充值
"""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTabWidget, QWidget, QGroupBox, QRadioButton, QSpinBox,
    QFrame, QMessageBox, QLineEdit, QProgressBar,
)


class PayPopup(QDialog):
    """付费订阅主弹窗

    两个 Tab:
    1. 买断完整版 — 一次性付费永久解锁
    2. 云端时长 — 按需充值分钟数
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("升级完整版")
        self.setMinimumWidth(560)
        self.setMinimumHeight(520)
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        # 标题
        title = QLabel("解锁全部功能")
        title.setObjectName("title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 21px; font-weight: bold; color: #212121;")
        layout.addWidget(title)

        subtitle = QLabel("选择适合你的付费方案，一次买断永久使用或按需充值云端时长")
        subtitle.setWordWrap(True)
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle.setStyleSheet("font-size: 15px; color: #757575;")
        layout.addWidget(subtitle)

        layout.addSpacing(8)

        # Tab 切换
        self._tabs = QTabWidget()
        self._tabs.addTab(self._build_buyout_tab(), "💎 买断完整版")
        self._tabs.addTab(self._build_cloud_tab(), "☁️ 云端时长")
        layout.addWidget(self._tabs)

        # 关闭
        close_btn = QPushButton("关闭")
        close_btn.setObjectName("ghost")
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn, alignment=Qt.AlignmentFlag.AlignCenter)

    # ======================== 买断 Tab ========================

    def _build_buyout_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(12)

        # 当前状态
        status_group = QGroupBox("当前状态")
        status_layout = QVBoxLayout(status_group)

        self._buyout_status_label = QLabel("免费版 — 功能受限")
        self._buyout_status_label.setStyleSheet(
            "font-size: 17px; font-weight: bold; color: #757575; padding: 4px;"
        )
        status_layout.addWidget(self._buyout_status_label)

        layout.addWidget(status_group)

        # 功能对比速览
        features_group = QGroupBox("买断完整版权益")
        features_layout = QVBoxLayout(features_group)

        items = [
            "✅ 全部导出格式（TXT/SRT/PDF/DOCX/Excel/MD/VTT/JSON）",
            "✅ 全部Whisper模型（tiny→large，更高精度）",
            "✅ GPU硬件加速识别（速度提升3-5倍）",
            "✅ 多人说话人分离（最多8人）",
            "✅ 批量文件夹递归导入",
            "✅ 在线视频链接下载",
            "✅ AI摘要/关键词/大纲",
            "✅ 字幕回嵌视频 + 音频导出",
            "✅ 行业术语库 + 双语翻译",
            "✅ 深色专业主题",
        ]
        for item in items:
            label = QLabel(item)
            label.setStyleSheet("font-size: 15px; color: #424242; padding: 2px 0;")
            features_layout.addWidget(label)

        layout.addWidget(features_group)

        # 价格与激活
        action_group = QGroupBox("激活完整版")
        action_layout = QVBoxLayout(action_group)

        price_label = QLabel("💎 买断价: ¥599 (永久有效，免费更新)")
        price_label.setStyleSheet(
            "font-size: 19px; font-weight: bold; color: #E65100; padding: 4px;"
        )
        price_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        action_layout.addWidget(price_label)

        action_layout.addSpacing(8)

        # 授权码输入
        input_row = QHBoxLayout()
        self._license_key_input = QLineEdit()
        self._license_key_input.setPlaceholderText("已有授权码? 在此输入 XXXX-XXXX-XXXX-XXXXXXXX")
        self._license_key_input.setMaxLength(35)
        self._license_key_input.setStyleSheet(
            "font-family: monospace; font-size: 17px; padding: 6px;"
        )
        input_row.addWidget(self._license_key_input, 1)

        self._activate_btn = QPushButton("激活")
        self._activate_btn.setObjectName("primary")
        self._activate_btn.clicked.connect(self._on_activate)
        input_row.addWidget(self._activate_btn)

        action_layout.addLayout(input_row)

        # 购买按钮
        self._buy_buyout_btn = QPushButton("💳 立即购买 ¥599")
        self._buy_buyout_btn.setStyleSheet(
            """
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #E65100, stop:1 #FF6F00);
                color: white; font-size: 18px; font-weight: bold;
                border: none; border-radius: 6px; padding: 10px;
            }
            QPushButton:hover { background: #FF8F00; }
            """
        )
        self._buy_buyout_btn.clicked.connect(self._on_buy_buyout)
        action_layout.addWidget(self._buy_buyout_btn)

        layout.addWidget(action_group)
        layout.addStretch()

        self._refresh_buyout_status()
        return tab

    def _refresh_buyout_status(self):
        """刷新买断状态显示"""
        try:
            from core.subscription_auth import BuyoutLicense
            if BuyoutLicense.is_activated():
                self._buyout_status_label.setText("专业版 ✓ 已激活")
                self._buyout_status_label.setStyleSheet(
                    "font-size: 17px; font-weight: bold; color: #43A047; padding: 4px;"
                )
                self._license_key_input.setVisible(False)
                self._activate_btn.setVisible(False)
                self._buy_buyout_btn.setVisible(False)
        except Exception:
            pass

    def _on_activate(self):
        """激活买断授权"""
        key = self._license_key_input.text().strip()
        if not key:
            QMessageBox.warning(self, "提示", "请输入授权码")
            return

        try:
            from core.subscription_auth import BuyoutLicense
            success, msg = BuyoutLicense.activate(key)
            if success:
                QMessageBox.information(self, "激活成功", msg)
                self._refresh_buyout_status()
            else:
                QMessageBox.warning(self, "激活失败", msg)
        except Exception as e:
            QMessageBox.warning(self, "错误", f"激活过程出错: {e}")

    def _on_buy_buyout(self):
        """通过 CMS 创建订单购买完整版"""
        reply = QMessageBox.question(
            self, "确认购买",
            "即将购买「AI SubHunter 完整版」¥599\n\n"
            "确认后系统将生成激活授权码。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        try:
            import urllib.request
            import json as _json
            from core.auth_control import CMS_URL

            data = _json.dumps({
                "product": "pro_buyout",
                "amount": 599.0,
            }).encode("utf-8")
            req = urllib.request.Request(
                f"{CMS_URL}/api/orders/create",
                data=data,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                result = _json.loads(resp.read().decode("utf-8"))

            if not result.get("success"):
                QMessageBox.warning(self, "购买失败", result.get("message", "未知错误"))
                return

            order = result["data"]
            license_key = order["license_key"]

            QMessageBox.information(
                self, "购买成功",
                f"恭喜！已生成授权码，请点击「激活」使用。\n\n"
                f"授权码: {license_key}",
            )

            # 自动填入激活框
            if hasattr(self, '_license_key_input'):
                self._license_key_input.setText(license_key)

        except Exception as e:
            QMessageBox.warning(self, "购买失败", f"CMS 不可达: {e}")

    # ======================== 云端时长 Tab ========================

    def _build_cloud_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(12)

        # 当前余额
        balance_group = QGroupBox("当前余额")
        balance_layout = QVBoxLayout(balance_group)

        self._cloud_balance_label = QLabel("加载中...")
        self._cloud_balance_label.setStyleSheet(
            "font-size: 21px; font-weight: bold; color: #1565C0; padding: 8px;"
        )
        self._cloud_balance_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        balance_layout.addWidget(self._cloud_balance_label)

        layout.addWidget(balance_group)

        # 套餐选择
        plans_group = QGroupBox("选择套餐")
        plans_layout = QVBoxLayout(plans_group)

        self._plan_radios = []
        plans = [
            ("100分钟体验包", 100, "¥19.9"),
            ("500分钟标准包", 500, "¥39.9", True),
            ("1000分钟畅享包", 1000, "¥69.9"),
        ]

        for name, minutes, price, *rest in plans:
            recommended = rest and rest[0]
            radio = QRadioButton(f"{name}  —  {price}")
            radio.setProperty("minutes", minutes)
            if recommended:
                radio.setStyleSheet(
                    "font-size: 16px; color: #1565C0; font-weight: bold; padding: 6px;"
                )
                rec_label = QLabel("推荐")
                rec_label.setStyleSheet(
                    "background: #1565C0; color: white; border-radius: 4px;"
                    "padding: 2px 8px; font-size: 14px; font-weight: bold;"
                )
                plan_row = QHBoxLayout()
                plan_row.addWidget(radio)
                plan_row.addWidget(rec_label)
                plan_row.addStretch()
                plans_layout.addLayout(plan_row)
            else:
                radio.setStyleSheet("font-size: 16px; padding: 6px;")
                self._plan_radios.append(radio)
                plans_layout.addWidget(radio)

            self._plan_radios.append(radio)

        # 默认选中标准包
        if len(self._plan_radios) >= 2:
            self._plan_radios[1].setChecked(True)

        layout.addWidget(plans_group)

        # 充值说明
        info_label = QLabel(
            "云端加速模式下按音频时长 1:1 扣除分钟数，\n"
            "不足1分钟按1分钟计。仅在使用云端识别时消耗。"
        )
        info_label.setWordWrap(True)
        info_label.setStyleSheet("font-size: 14px; color: #9E9E9E;")
        layout.addWidget(info_label)

        # 充值按钮
        self._top_up_btn = QPushButton("💳 立即充值")
        self._top_up_btn.setStyleSheet(
            """
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #1565C0, stop:1 #1E88E5);
                color: white; font-size: 18px; font-weight: bold;
                border: none; border-radius: 6px; padding: 10px;
            }
            QPushButton:hover { background: #42A5F5; }
            """
        )
        self._top_up_btn.clicked.connect(self._on_top_up)
        layout.addWidget(self._top_up_btn)

        layout.addStretch()

        self._refresh_cloud_balance()
        return tab

    def _refresh_cloud_balance(self):
        """刷新云端时长余额显示"""
        try:
            from core.subscription_auth import CloudSubscription
            status = CloudSubscription.get_status()
            minutes = status.get("remain_minutes", 0.0)
            from core.subscription_auth import SubscriptionManager
            formatted = SubscriptionManager.format_cloud_remain(minutes)
            self._cloud_balance_label.setText(f"⏱ 剩余 {formatted}")
        except Exception:
            self._cloud_balance_label.setText("⏱ 剩余 0分钟")

    def _on_top_up(self):
        """通过 CMS 充值云端时长"""
        selected_minutes = 0
        for radio in self._plan_radios:
            if radio.isChecked():
                selected_minutes = radio.property("minutes")
                break

        if selected_minutes <= 0:
            QMessageBox.warning(self, "提示", "请先选择套餐")
            return

        plan_names = {100: "trial", 500: "standard", 1000: "premium"}
        plan_name = plan_names.get(selected_minutes, "standard")

        reply = QMessageBox.question(
            self, "确认充值",
            f"即将充值 {selected_minutes} 分钟云端时长",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        try:
            from core.subscription_auth import CloudSubscription
            success = CloudSubscription.top_up(selected_minutes, plan_name)
            if success:
                QMessageBox.information(
                    self, "充值成功",
                    f"已成功充值 {selected_minutes} 分钟云端时长！",
                )
                self._refresh_cloud_balance()
            else:
                QMessageBox.warning(self, "充值失败", "CMS 不可达，充值失败，请确认后台管理已启动。")
        except Exception as e:
            QMessageBox.warning(self, "错误", f"充值过程出错: {e}")
