"""
Tests for database/schema.py + database/repo.py.

Uses SQLite on a temporary file for full isolation.
Patches ``database.repo.DB_PATH`` so all CRUD ops hit the test database.
"""
import sqlite3
from unittest.mock import patch

import pytest

import database.repo as repo
import database.schema
from config.models import MediaInfo, Segment, Task, TaskConfig


# ── Fixtures ────────────────────────────────────────────────────────────


@pytest.fixture
def test_db(tmp_path):
    """Create and initialise a temporary database, patching repo's DB_PATH."""
    db_file = tmp_path / "test_videotranscribe.db"
    with patch("database.repo.DB_PATH", db_file):
        database.schema.init_database(str(db_file))
        yield db_file


@pytest.fixture
def saved_task(test_db):
    """Return a Task that has already been saved to the test database."""
    task = Task(
        media=MediaInfo(
            file_path="/videos/test.mp4",
            file_name="test.mp4",
            file_size=1_048_576,
            duration=120.0,
            format="mp4",
        ),
        config=TaskConfig(model_size="base", language="en"),
        status="queued",
    )
    repo.save_task(task)
    return task


# ── Tests ───────────────────────────────────────────────────────────────


class TestInitDatabase:
    def test_all_five_tables_exist(self, test_db):
        conn = sqlite3.connect(str(test_db))
        cur = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        )
        tables = {row[0] for row in cur.fetchall()}
        conn.close()
        expected = {"tasks", "segments", "exports", "app_config", "speakers"}
        missing = expected - tables
        assert not missing, f"Tables missing: {missing}"
        assert len(tables) >= 5


class TestTaskCRUD:
    def test_save_and_get_task(self, saved_task):
        t = repo.get_task(saved_task.task_id)
        assert t is not None
        assert t.task_id == saved_task.task_id
        assert t.media.file_name == "test.mp4"
        assert t.config.model_size == "base"
        assert t.status == "queued"

    def test_get_task_nonexistent(self, test_db):
        assert repo.get_task("no-such-id") is None

    def test_get_all_tasks_ordering(self, test_db):
        t1 = Task()
        repo.save_task(t1)
        t2 = Task()
        repo.save_task(t2)
        tasks = repo.get_all_tasks(limit=10)
        assert len(tasks) >= 2
        assert tasks[0].task_id == t2.task_id  # most recent first

    def test_get_all_tasks_limit(self, test_db):
        for _ in range(5):
            repo.save_task(Task())
        tasks = repo.get_all_tasks(limit=3)
        assert len(tasks) == 3

    def test_get_all_tasks_offset(self, test_db):
        for _ in range(5):
            repo.save_task(Task())
        first_page = repo.get_all_tasks(limit=2, offset=0)
        second_page = repo.get_all_tasks(limit=2, offset=2)
        assert len(first_page) == 2
        assert len(second_page) == 2
        assert first_page[0].task_id != second_page[0].task_id

    def test_delete_task(self, saved_task):
        tid = saved_task.task_id
        assert repo.delete_task(tid) is True
        assert repo.get_task(tid) is None

    def test_delete_nonexistent(self, test_db):
        assert repo.delete_task("no-such-id") is True  # SQL DELETE on 0 rows

    def test_update_task_status(self, saved_task):
        tid = saved_task.task_id
        repo.update_task_status(tid, "done", "")
        t = repo.get_task(tid)
        assert t.status == "done"

    def test_update_task_status_with_error(self, saved_task):
        tid = saved_task.task_id
        repo.update_task_status(tid, "failed", "timeout")
        t = repo.get_task(tid)
        assert t.status == "failed"
        assert t.error_msg == "timeout"

    def test_save_task_without_media(self, test_db):
        task = Task()
        result = repo.save_task(task)
        assert result is True
        loaded = repo.get_task(task.task_id)
        assert loaded.media.file_name == ""


class TestSegmentsCRUD:
    def test_save_and_get_segments(self, saved_task):
        tid = saved_task.task_id
        segs = [
            Segment(start=0.0, end=1.5, text="Hello", speaker="SPK0",
                    is_edited=False, segment_index=0),
            Segment(start=2.0, end=4.5, text="World", speaker="SPK1",
                    is_edited=True, segment_index=1),
        ]
        repo.save_segments(tid, segs)
        retrieved = repo.get_segments(tid)
        assert len(retrieved) == 2
        assert retrieved[0].text == "Hello"
        assert retrieved[0].speaker == "SPK0"
        assert retrieved[1].is_edited is True
        assert retrieved[1].segment_index == 1

    def test_save_empty_segments(self, saved_task):
        repo.save_segments(saved_task.task_id, [])
        assert repo.get_segments(saved_task.task_id) == []

    def test_segments_cascade_on_delete(self, saved_task):
        tid = saved_task.task_id
        segs = [Segment(start=0, end=1, text="Hi", segment_index=0)]
        repo.save_segments(tid, segs)
        repo.delete_task(tid)
        assert repo.get_segments(tid) == []


class TestConfigKV:
    def test_set_and_get(self, test_db):
        repo.set_config("theme", "dark")
        assert repo.get_config("theme") == "dark"

    def test_get_default(self, test_db):
        assert repo.get_config("nonexistent", "fallback") == "fallback"

    def test_get_all_config(self, test_db):
        repo.set_config("k1", "v1")
        repo.set_config("k2", "v2")
        all_cfg = repo.get_all_config()
        assert all_cfg["k1"] == "v1"
        assert all_cfg["k2"] == "v2"

    def test_overwrite_value(self, test_db):
        repo.set_config("key", "old")
        repo.set_config("key", "new")
        assert repo.get_config("key") == "new"


class TestExports:
    def test_save_export(self, saved_task, test_db):
        tid = saved_task.task_id
        repo.save_export(tid, ["txt", "srt"], "/tmp/exports", 2)
        conn = sqlite3.connect(str(test_db))
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT * FROM exports WHERE task_id=?", (tid,)
        ).fetchone()
        conn.close()
        assert row is not None
        assert row["file_count"] == 2


class TestSpeakerNames:
    def test_set_and_get(self, saved_task):
        tid = saved_task.task_id
        repo.set_speaker_name(tid, "SPK0", "Alice")
        repo.set_speaker_name(tid, "SPK1", "Bob")
        names = repo.get_speaker_names(tid)
        assert names["SPK0"] == "Alice"
        assert names["SPK1"] == "Bob"
        assert len(names) == 2

    def test_get_empty(self, saved_task):
        assert repo.get_speaker_names(saved_task.task_id) == {}

    def test_overwrite_speaker_name(self, saved_task):
        tid = saved_task.task_id
        repo.set_speaker_name(tid, "SPK0", "Alice")
        repo.set_speaker_name(tid, "SPK0", "Alice2")
        names = repo.get_speaker_names(tid)
        assert names["SPK0"] == "Alice2"
