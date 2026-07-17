"""
硬件指纹采集 + 授权加解密工具
"""
import hashlib
import platform
import subprocess
import os
import uuid
import hmac
import json
import base64
from cryptography.fernet import Fernet


def get_device_fingerprint() -> str:
    """采集本机硬件指纹，返回 SHA256 hex 摘要"""
    parts = []
    system = platform.system()

    if system == 'Windows':
        # CPU ID
        try:
            out = subprocess.check_output(
                'wmic cpu get processorid', shell=True, text=True, timeout=5
            )
            lines = [l.strip() for l in out.splitlines() if l.strip()]
            if len(lines) > 1:
                parts.append(lines[1])
        except Exception:
            pass
        # Disk serial
        try:
            out = subprocess.check_output(
                'wmic diskdrive get serialnumber', shell=True, text=True, timeout=5
            )
            lines = [l.strip() for l in out.splitlines() if l.strip()]
            if len(lines) > 1:
                parts.append(lines[1])
        except Exception:
            pass

    elif system == 'Darwin':
        # macOS hardware info
        try:
            out = subprocess.check_output(
                'system_profiler SPHardwareDataType', shell=True, text=True, timeout=10
            )
            for line in out.splitlines():
                if 'Serial Number' in line or 'Hardware UUID' in line:
                    parts.append(line.split(':')[-1].strip())
        except Exception:
            pass
        # Disk info
        try:
            out = subprocess.check_output(
                'diskutil info /', shell=True, text=True, timeout=5
            )
            for line in out.splitlines():
                if 'Volume UUID' in line:
                    parts.append(line.split(':')[-1].strip())
        except Exception:
            pass

    # MAC address (cross-platform)
    try:
        mac = uuid.getnode()
        if mac and mac != 0:
            parts.append(hex(mac))
    except Exception:
        pass

    # Fallback
    if not parts:
        parts.append(str(uuid.uuid1()))
        parts.append(platform.node())

    raw = ''.join(parts).encode('utf-8')
    return hashlib.sha256(raw).hexdigest()


class LicenseCrypto:
    """授权信息加解密 — 基于 Fernet (AES-CBC + HMAC)"""

    def __init__(self, key: bytes = None):
        if key is None:
            fp = get_device_fingerprint()
            raw = hashlib.sha256(fp.encode()).digest()
            key = base64.urlsafe_b64encode(raw)
        self.fernet = Fernet(key)

    def encrypt(self, data: dict) -> str:
        """将 dict 加密为 base64 字符串"""
        return self.fernet.encrypt(json.dumps(data).encode()).decode()

    def decrypt(self, token: str) -> dict:
        """解密 token，失败返回空 dict"""
        try:
            return json.loads(self.fernet.decrypt(token.encode()))
        except Exception:
            return {}

    def sign(self, data: str) -> str:
        """HMAC-SHA256 签名"""
        return hmac.new(
            self.fernet._signing_key, data.encode(), 'sha256'
        ).hexdigest()

    def verify(self, data: str, sig: str) -> bool:
        """验证 HMAC-SHA256 签名（常量时间比较）"""
        expected = self.sign(data)
        return hmac.compare_digest(expected, sig)


class HardwareBinder:
    """硬件绑定 — 将授权信息与设备指纹绑定"""

    def __init__(self, crypto: LicenseCrypto = None):
        self.crypto = crypto or LicenseCrypto()

    def bind_device(self, license_data: dict) -> str:
        """嵌入设备指纹并加密返回 token"""
        fp = get_device_fingerprint()
        license_data['_device_fp'] = fp
        return self.crypto.encrypt(license_data)

    def verify_bind(self, token: str) -> bool:
        """解密 token 并比对设备指纹"""
        data = self.crypto.decrypt(token)
        if not data or '_device_fp' not in data:
            return False
        return data['_device_fp'] == get_device_fingerprint()
