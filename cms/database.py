"""
CMS Database — license key management, activation logs, admin users
Own SQLite database at cms/cms.db (separate from desktop app's DB).
"""
import bcrypt
import re
import secrets
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

DB_DIR = Path(__file__).parent
DB_PATH = DB_DIR / "cms.db"

LICENSE_KEY_REGEX = re.compile(r'^[A-F0-9]{4}-[A-F0-9]{4}-[A-F0-9]{4}-[A-F0-9]{8}$')


def hash_password(password: str) -> str:
    """使用bcrypt哈希密码"""
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')


def verify_password(password: str, hashed: str) -> bool:
    """验证bcrypt密码"""
    try:
        return bcrypt.checkpw(password.encode('utf-8'), hashed.encode('utf-8'))
    except Exception:
        return False


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    """Create all tables and default admin user if not exists."""
    conn = _connect()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS licenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            license_key TEXT UNIQUE NOT NULL,
            status TEXT DEFAULT 'active',
            activated_at TEXT,
            activated_machine TEXT,
            created_at TEXT DEFAULT (datetime('now','localtime')),
            expires_at TEXT,
            notes TEXT
        );

        CREATE TABLE IF NOT EXISTS activation_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            license_key TEXT NOT NULL,
            action TEXT,
            machine_id TEXT,
            ip_address TEXT,
            timestamp TEXT DEFAULT (datetime('now','localtime'))
        );

        CREATE TABLE IF NOT EXISTS admin_users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TEXT DEFAULT (datetime('now','localtime'))
        );

        CREATE TABLE IF NOT EXISTS cloud_accounts (
            device_id TEXT PRIMARY KEY,
            remain_minutes REAL DEFAULT 0.0,
            plan_type TEXT DEFAULT 'none',
            updated_at TEXT DEFAULT (datetime('now','localtime'))
        );

        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id TEXT UNIQUE NOT NULL,
            product TEXT NOT NULL,
            license_key TEXT,
            cloud_minutes INTEGER DEFAULT 0,
            amount REAL DEFAULT 0.0,
            status TEXT DEFAULT 'pending',
            paid_at TEXT,
            created_at TEXT DEFAULT (datetime('now','localtime'))
        );
    """)
    conn.commit()

    # Create default admin (admin / admin123) if not exists
    # WARNING: change this password immediately after first login
    existing = conn.execute(
        "SELECT id FROM admin_users WHERE username=?", ("admin",)
    ).fetchone()
    if not existing:
        pwd_hash = hash_password("admin123")
        conn.execute(
            "INSERT INTO admin_users (username, password_hash) VALUES (?, ?)",
            ("admin", pwd_hash),
        )
        conn.commit()

    conn.close()


def generate_license_key() -> str:
    """Generate XXXX-XXXX-XXXX-XXXXXXXX format 32-hex-char key."""
    parts = [
        secrets.token_hex(2).upper(),
        secrets.token_hex(2).upper(),
        secrets.token_hex(2).upper(),
        secrets.token_hex(4).upper(),
    ]
    return "-".join(parts)


def add_license(key: str, notes: str = "", expires_at: Optional[str] = None) -> bool:
    """Insert a new license. Returns True on success."""
    if not LICENSE_KEY_REGEX.match(key):
        return False
    conn = _connect()
    try:
        conn.execute(
            "INSERT INTO licenses (license_key, notes, expires_at) VALUES (?, ?, ?)",
            (key, notes, expires_at),
        )
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()


def revoke_license(key: str) -> bool:
    """Set license status to 'revoked'. Returns True if a row was updated."""
    conn = _connect()
    cur = conn.execute(
        "UPDATE licenses SET status='revoked' WHERE license_key=? AND status IN ('active','used')",
        (key,),
    )
    conn.commit()
    affected = cur.rowcount > 0
    conn.close()
    return affected


def get_license(key: str) -> Optional[Dict]:
    """Return a license dict or None."""
    conn = _connect()
    row = conn.execute(
        "SELECT * FROM licenses WHERE license_key=?", (key,)
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def list_licenses(status: Optional[str] = None) -> List[Dict]:
    """List all licenses, optionally filtered by status."""
    conn = _connect()
    if status:
        rows = conn.execute(
            "SELECT * FROM licenses WHERE status=? ORDER BY created_at DESC",
            (status,),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM licenses ORDER BY created_at DESC"
        ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def log_activation(key: str, action: str, machine_id: str = "", ip_address: str = ""):
    """Append a row to the activation log."""
    conn = _connect()
    conn.execute(
        "INSERT INTO activation_logs (license_key, action, machine_id, ip_address) VALUES (?, ?, ?, ?)",
        (key, action, machine_id, ip_address),
    )
    conn.commit()
    conn.close()


def verify_admin(username: str, password: str) -> bool:
    """Check admin credentials. Password is hashed with bcrypt."""
    conn = _connect()
    row = conn.execute(
        "SELECT password_hash FROM admin_users WHERE username=?",
        (username,),
    ).fetchone()
    conn.close()
    if row is None:
        return False
    return verify_password(password, row["password_hash"])


def activate_license_by_key(key: str, machine_id: str) -> bool:
    """Mark an 'active' license as 'used', recording machine info."""
    if not LICENSE_KEY_REGEX.match(key):
        return False
    conn = _connect()
    cur = conn.execute(
        """UPDATE licenses
           SET status='used', activated_at=datetime('now','localtime'), activated_machine=?
           WHERE license_key=? AND status='active'""",
        (machine_id, key),
    )
    conn.commit()
    affected = cur.rowcount > 0
    conn.close()
    return affected


def seed_default_licenses():
    """Pre-seed 10 license keys if the licenses table is empty."""
    conn = _connect()
    count = conn.execute("SELECT COUNT(*) FROM licenses").fetchone()[0]
    if count == 0:
        for _ in range(10):
            key = generate_license_key()
            conn.execute(
                "INSERT INTO licenses (license_key, notes) VALUES (?, ?)",
                (key, "预生成测试密钥"),
            )
        conn.commit()
    conn.close()


# ======================== Cloud Accounts ========================

def get_cloud_account(device_id: str) -> dict:
    """Return cloud account dict or default (remain=0)."""
    conn = _connect()
    row = conn.execute(
        "SELECT * FROM cloud_accounts WHERE device_id=?", (device_id,)
    ).fetchone()
    conn.close()
    if row:
        return dict(row)
    return {"device_id": device_id, "remain_minutes": 0.0, "plan_type": "none"}


def deduct_cloud_minutes(device_id: str, minutes: float) -> bool:
    """Deduct minutes from cloud account. Returns False if insufficient."""
    conn = _connect()
    row = conn.execute(
        "SELECT remain_minutes FROM cloud_accounts WHERE device_id=?", (device_id,)
    ).fetchone()
    if not row or row["remain_minutes"] < minutes:
        conn.close()
        return False
    conn.execute(
        "UPDATE cloud_accounts SET remain_minutes=remain_minutes-?, updated_at=datetime('now','localtime') WHERE device_id=?",
        (minutes, device_id),
    )
    conn.commit()
    conn.close()
    return True


def top_up_cloud(device_id: str, minutes: float, plan_type: str = "standard"):
    """Top up cloud account minutes (upsert)."""
    conn = _connect()
    conn.execute(
        """INSERT INTO cloud_accounts (device_id, remain_minutes, plan_type, updated_at)
           VALUES (?, ?, ?, datetime('now','localtime'))
           ON CONFLICT(device_id) DO UPDATE SET
               remain_minutes=remain_minutes+?,
               plan_type=?,
               updated_at=datetime('now','localtime')""",
        (device_id, minutes, plan_type, minutes, plan_type),
    )
    conn.commit()
    conn.close()
