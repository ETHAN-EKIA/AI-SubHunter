"""
SQLite 数据库 Schema — 自动建表 + 迁移
"""
from config.constants import DB_PATH

SCHEMA_SQL = """
-- tasks: 历史任务
CREATE TABLE IF NOT EXISTS tasks (
    task_id         TEXT PRIMARY KEY,
    video_name      TEXT NOT NULL,
    video_path      TEXT NOT NULL,
    video_format    TEXT DEFAULT '',
    duration_sec    REAL DEFAULT 0,
    file_size       INTEGER DEFAULT 0,
    model_size      TEXT DEFAULT 'small',
    language        TEXT DEFAULT 'auto',
    status          TEXT DEFAULT 'queued',
    total_segments  INTEGER DEFAULT 0,
    error_msg       TEXT DEFAULT '',
    created_at      TEXT DEFAULT (datetime('now','localtime')),
    updated_at      TEXT DEFAULT (datetime('now','localtime'))
);

-- segments: 转写段落
CREATE TABLE IF NOT EXISTS segments (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id         TEXT NOT NULL REFERENCES tasks(task_id) ON DELETE CASCADE,
    segment_index   INTEGER NOT NULL,
    start_time      REAL NOT NULL,
    end_time        REAL NOT NULL,
    text            TEXT NOT NULL DEFAULT '',
    speaker         TEXT DEFAULT '',
    is_edited       INTEGER DEFAULT 0,
    UNIQUE(task_id, segment_index)
);

-- exports: 导出记录
CREATE TABLE IF NOT EXISTS exports (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id         TEXT NOT NULL REFERENCES tasks(task_id) ON DELETE CASCADE,
    formats         TEXT NOT NULL,
    output_dir      TEXT NOT NULL,
    file_count      INTEGER DEFAULT 0,
    created_at      TEXT DEFAULT (datetime('now','localtime'))
);

-- app_config: 配置键值
CREATE TABLE IF NOT EXISTS app_config (
    key             TEXT PRIMARY KEY,
    value           TEXT NOT NULL
);

-- speakers: 发言人别名
CREATE TABLE IF NOT EXISTS speakers (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id         TEXT NOT NULL REFERENCES tasks(task_id) ON DELETE CASCADE,
    speaker_key     TEXT NOT NULL,
    display_name    TEXT NOT NULL DEFAULT '',
    UNIQUE(task_id, speaker_key)
);

-- 创建索引
CREATE INDEX IF NOT EXISTS idx_segments_task_id ON segments(task_id);
CREATE INDEX IF NOT EXISTS idx_exports_task_id ON exports(task_id);
CREATE INDEX IF NOT EXISTS idx_speakers_task_id ON speakers(task_id);

-- auth_info: 买断本地授权 (Stage 1 新增)
CREATE TABLE IF NOT EXISTS auth_info (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    device_finger   TEXT NOT NULL DEFAULT '',
    license_data    TEXT NOT NULL DEFAULT '',
    is_unlock       INTEGER DEFAULT 0,
    expire_time     TEXT DEFAULT '',
    function_mask   INTEGER DEFAULT 0,
    created_at      TEXT DEFAULT (datetime('now','localtime')),
    updated_at      TEXT DEFAULT (datetime('now','localtime'))
);

-- cloud_subscribe: 云端ASR订阅 (Stage 1 新增)
CREATE TABLE IF NOT EXISTS cloud_subscribe (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_token      TEXT NOT NULL DEFAULT '',
    remain_minutes  REAL DEFAULT 0.0,
    last_sync_time  TEXT DEFAULT '',
    plan_type       TEXT DEFAULT 'none',
    created_at      TEXT DEFAULT (datetime('now','localtime')),
    updated_at      TEXT DEFAULT (datetime('now','localtime'))
);

CREATE INDEX IF NOT EXISTS idx_auth_info_device ON auth_info(device_finger);
"""


def init_database(db_path: str = None) -> str:
    """初始化数据库，建表。返回数据库路径"""
    import sqlite3
    path = db_path or str(DB_PATH)
    conn = sqlite3.connect(path)
    conn.executescript(SCHEMA_SQL)
    # 迁移：segments 表增加 translated_text 列
    _migrate_add_column(conn, "segments", "translated_text",
                        "TEXT DEFAULT ''")
    conn.commit()
    conn.close()
    return path


def _migrate_add_column(conn, table: str, column: str, col_def: str):
    """如果指定列不存在则添加"""
    cursor = conn.execute(f"PRAGMA table_info({table})")
    existing = {row[1] for row in cursor.fetchall()}
    if column not in existing:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {col_def}")
