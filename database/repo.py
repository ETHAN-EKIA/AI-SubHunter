"""
数据库 CRUD 操作封装 — 所有模块通过此模块读写数据
"""
import json
import sqlite3
from typing import List, Optional, Dict, Any
from config.constants import DB_PATH
from config.models import Task, Segment, MediaInfo, AudioStreamInfo, TaskConfig


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


# ======================== Tasks ========================
def save_task(task: Task) -> bool:
    conn = None
    try:
        conn = _connect()
        conn.execute("PRAGMA foreign_keys=OFF")
        conn.execute(
            """INSERT OR REPLACE INTO tasks
            (task_id, video_name, video_path, video_format, duration_sec,
             file_size, model_size, language, status, total_segments, error_msg,
             created_at, updated_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (task.task_id, task.media.file_name if task.media else '',
             task.media.file_path if task.media else '',
             task.media.format if task.media else '',
             task.media.duration if task.media else 0,
             task.media.file_size if task.media else 0,
             task.config.model_size, task.config.language,
             task.status, len(task.segments), task.error_msg,
             task.created_at, task.updated_at)
        )
        conn.commit()
        return True
    except Exception:
        return False
    finally:
        if conn:
            conn.close()


def get_task(task_id: str) -> Optional[Task]:
    conn = _connect()
    row = conn.execute("SELECT * FROM tasks WHERE task_id=?", (task_id,)).fetchone()
    conn.close()
    if not row:
        return None
    return _row_to_task(row)


def get_all_tasks(limit: int = 100, offset: int = 0) -> List[Task]:
    conn = _connect()
    rows = conn.execute(
        "SELECT * FROM tasks ORDER BY created_at DESC LIMIT ? OFFSET ?",
        (limit, offset)
    ).fetchall()
    conn.close()
    return [_row_to_task(r) for r in rows]


def delete_task(task_id: str) -> bool:
    conn = None
    try:
        conn = _connect()
        conn.execute("DELETE FROM tasks WHERE task_id=?", (task_id,))
        conn.commit()
        return True
    except Exception:
        return False
    finally:
        if conn:
            conn.close()


def update_task_status(task_id: str, status: str, error_msg: str = ""):
    conn = _connect()
    try:
        conn.execute(
            "UPDATE tasks SET status=?, error_msg=?, updated_at=datetime('now','localtime') WHERE task_id=?",
            (status, error_msg, task_id)
        )
        conn.commit()
    finally:
        conn.close()


def _row_to_task(row) -> Task:
    task = Task(
        task_id=row['task_id'],
        status=row['status'],
        error_msg=row['error_msg'],
        created_at=row['created_at'],
        updated_at=row['updated_at'],
        config=TaskConfig(model_size=row['model_size'], language=row['language']),
        media=MediaInfo(
            file_path=row['video_path'],
            file_name=row['video_name'],
            duration=row['duration_sec'],
            format=row['video_format'],
            file_size=row['file_size'],
        )
    )
    return task


# ======================== Segments ========================
def save_segments(task_id: str, segments: List[Segment]):
    if not segments:
        return
    conn = _connect()
    try:
        conn.execute("PRAGMA foreign_keys=OFF")
        conn.executemany(
            """INSERT OR REPLACE INTO segments
            (task_id, segment_index, start_time, end_time, text, speaker,
             is_edited, translated_text)
            VALUES (?,?,?,?,?,?,?,?)""",
            [(task_id, s.segment_index, s.start, s.end, s.text, s.speaker,
              1 if s.is_edited else 0, s.translated_text) for s in segments]
        )
        conn.execute(
            "UPDATE tasks SET total_segments=?, updated_at=datetime('now','localtime') WHERE task_id=?",
            (len(segments), task_id)
        )
        conn.commit()
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    except Exception as e:
        print(f"DEBUG save_segments EXCEPTION for {task_id}: {e}")
        raise
    finally:
        conn.close()


def get_segments(task_id: str) -> List[Segment]:
    conn = _connect()
    rows = conn.execute(
        "SELECT * FROM segments WHERE task_id=? ORDER BY segment_index",
        (task_id,)
    ).fetchall()
    conn.close()
    return [
        Segment(
            start=r['start_time'], end=r['end_time'],
            text=r['text'], speaker=r['speaker'] or '',
            is_edited=bool(r['is_edited']),
            segment_index=r['segment_index'],
            translated_text=r['translated_text'] or '',
        ) for r in rows
    ]


# ======================== Config ========================
def get_config(key: str, default: str = "") -> str:
    conn = _connect()
    row = conn.execute(
        "SELECT value FROM app_config WHERE key=?", (key,)
    ).fetchone()
    conn.close()
    return row['value'] if row else default


def set_config(key: str, value: str):
    conn = _connect()
    conn.execute(
        "INSERT OR REPLACE INTO app_config (key, value) VALUES (?,?)",
        (key, value)
    )
    conn.commit()
    conn.close()


def get_all_config() -> Dict[str, str]:
    conn = _connect()
    rows = conn.execute("SELECT key, value FROM app_config").fetchall()
    conn.close()
    return {r['key']: r['value'] for r in rows}


# ======================== Exports ========================
def save_export(task_id: str, formats: List[str], output_dir: str, file_count: int):
    conn = _connect()
    try:
        conn.execute(
            "INSERT INTO exports (task_id, formats, output_dir, file_count) VALUES (?,?,?,?)",
            (task_id, json.dumps(formats), output_dir, file_count)
        )
        conn.commit()
    finally:
        conn.close()


def get_exports(limit: int = 50, offset: int = 0) -> List[Dict[str, Any]]:
    """获取导出历史，按时间倒序，JOIN tasks 获取视频名称"""
    conn = _connect()
    rows = conn.execute(
        """SELECT e.id, e.task_id, e.formats, e.output_dir, e.file_count, e.created_at,
                  t.video_name
           FROM exports e
           LEFT JOIN tasks t ON e.task_id = t.task_id
           ORDER BY e.created_at DESC
           LIMIT ? OFFSET ?""",
        (limit, offset)
    ).fetchall()
    conn.close()
    result = []
    for r in rows:
        result.append({
            'id': r['id'],
            'task_id': r['task_id'],
            'formats': json.loads(r['formats']) if r['formats'] else [],
            'output_dir': r['output_dir'],
            'file_count': r['file_count'],
            'created_at': r['created_at'],
            'video_name': r['video_name'] or '',
        })
    return result


# ======================== Speakers ========================
def set_speaker_name(task_id: str, speaker_key: str, display_name: str):
    conn = _connect()
    try:
        conn.execute(
            "INSERT OR REPLACE INTO speakers (task_id, speaker_key, display_name) VALUES (?,?,?)",
            (task_id, speaker_key, display_name)
        )
        conn.commit()
    finally:
        conn.close()


def get_speaker_names(task_id: str) -> Dict[str, str]:
    conn = _connect()
    rows = conn.execute(
        "SELECT speaker_key, display_name FROM speakers WHERE task_id=?",
        (task_id,)
    ).fetchall()
    conn.close()
    return {r['speaker_key']: r['display_name'] for r in rows}


# ======================== Auth Info (买断授权) ========================
def save_auth_info(device_finger: str, license_data: str, is_unlock: bool,
                   expire_time: str = "", function_mask: int = 0) -> bool:
    """保存买断授权信息"""
    conn = _connect()
    try:
        # Only one row — always update id=1
        existing = conn.execute("SELECT id FROM auth_info LIMIT 1").fetchone()
        if existing:
            conn.execute("""UPDATE auth_info SET device_finger=?, license_data=?,
                is_unlock=?, expire_time=?, function_mask=?, updated_at=datetime('now','localtime')
                WHERE id=?""", (device_finger, license_data, 1 if is_unlock else 0,
                expire_time, function_mask, existing['id']))
        else:
            conn.execute("""INSERT INTO auth_info (device_finger, license_data, is_unlock,
                expire_time, function_mask) VALUES (?,?,?,?,?)""",
                (device_finger, license_data, 1 if is_unlock else 0, expire_time, function_mask))
        conn.commit()
        return True
    except Exception:
        return False
    finally:
        if conn: conn.close()


def get_auth_info() -> dict:
    """读取当前买断授权"""
    conn = _connect()
    row = conn.execute("SELECT * FROM auth_info LIMIT 1").fetchone()
    conn.close()
    if not row:
        return {"is_unlock": False, "function_mask": 0, "device_finger": "",
                "license_data": "", "expire_time": ""}
    return {
        "is_unlock": bool(row["is_unlock"]),
        "function_mask": row["function_mask"],
        "device_finger": row["device_finger"],
        "license_data": row["license_data"],
        "expire_time": row["expire_time"],
    }


# ======================== Cloud Subscribe (云端订阅) ========================
def save_cloud_subscribe(user_token: str, remain_minutes: float,
                          plan_type: str = "none") -> bool:
    conn = _connect()
    try:
        existing = conn.execute("SELECT id FROM cloud_subscribe LIMIT 1").fetchone()
        if existing:
            conn.execute("""UPDATE cloud_subscribe SET user_token=?, remain_minutes=?,
                plan_type=?, last_sync_time=datetime('now','localtime'),
                updated_at=datetime('now','localtime') WHERE id=?""",
                (user_token, remain_minutes, plan_type, existing['id']))
        else:
            conn.execute("""INSERT INTO cloud_subscribe (user_token, remain_minutes, plan_type)
                VALUES (?,?,?)""", (user_token, remain_minutes, plan_type))
        conn.commit()
        return True
    except Exception:
        return False
    finally:
        if conn: conn.close()


def get_cloud_subscribe() -> dict:
    conn = _connect()
    row = conn.execute("SELECT * FROM cloud_subscribe LIMIT 1").fetchone()
    conn.close()
    if not row:
        return {"user_token": "", "remain_minutes": 0.0, "plan_type": "none",
                "last_sync_time": ""}
    return dict(row)


def deduct_cloud_minutes(amount: float) -> bool:
    """扣减云端订阅剩余时长, 返回是否成功"""
    conn = _connect()
    try:
        row = conn.execute("SELECT id, remain_minutes FROM cloud_subscribe LIMIT 1").fetchone()
        if not row:
            return False
        new_remain = max(0.0, row["remain_minutes"] - amount)
        conn.execute("UPDATE cloud_subscribe SET remain_minutes=?, updated_at=datetime('now','localtime') WHERE id=?", (new_remain, row["id"]))
        conn.commit()
        return True
    except Exception:
        return False
    finally:
        if conn: conn.close()
