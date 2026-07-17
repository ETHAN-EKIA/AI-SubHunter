"""
Tests for config/models.py — dataclass property tests.

These tests do NOT require PyQt — all models are pure dataclasses.
"""
from config.models import (
    MediaInfo,
    Segment,
    Task,
    TaskConfig,
    ExportConfig,
    AudioStreamInfo,
)


# ==================== MediaInfo ====================


class TestMediaInfoDurationStr:
    def test_one_hour_one_min(self):
        """3661 s -> 1:01:01"""
        info = MediaInfo(file_path="", file_name="", duration=3661.0)
        assert info.duration_str == "1:01:01"

    def test_under_one_hour(self):
        """65 s -> 01:05"""
        info = MediaInfo(file_path="", file_name="", duration=65.0)
        assert info.duration_str == "01:05"

    def test_zero(self):
        info = MediaInfo(file_path="", file_name="", duration=0.0)
        assert info.duration_str == "00:00"


class TestMediaInfoSizeStr:
    def test_bytes(self):
        info = MediaInfo(file_path="", file_name="", file_size=500)
        assert info.size_str == "500.0B"

    def test_kb(self):
        info = MediaInfo(file_path="", file_name="", file_size=2048)
        assert info.size_str == "2.0KB"

    def test_mb(self):
        info = MediaInfo(file_path="", file_name="", file_size=1_048_576)
        assert info.size_str == "1.0MB"

    def test_gb(self):
        info = MediaInfo(file_path="", file_name="", file_size=1_073_741_824)
        assert info.size_str == "1.0GB"

    def test_tb(self):
        info = MediaInfo(file_path="", file_name="", file_size=1_099_511_627_776)
        assert info.size_str == "1.0TB"


# ==================== Segment ====================


class TestSegmentTimestamps:
    def test_start_str_srt_format(self):
        seg = Segment(start=3661.5, end=0, text="")
        assert seg.start_str == "01:01:01,500"

    def test_end_str_srt_format(self):
        seg = Segment(start=0, end=3661.5, text="")
        assert seg.end_str == "01:01:01,500"

    def test_start_str_subsecond(self):
        seg = Segment(start=0.001, end=0, text="")
        assert seg.start_str == "00:00:00,001"


class TestSegmentProperties:
    def test_default_speaker_is_empty(self):
        seg = Segment(start=0, end=1, text="hi")
        assert seg.speaker == ""

    def test_default_is_edited_is_false(self):
        seg = Segment(start=0, end=1, text="hi")
        assert seg.is_edited is False

    def test_default_segment_index_is_zero(self):
        seg = Segment(start=0, end=1, text="hi")
        assert seg.segment_index == 0


# ==================== Task ====================


class TestTaskStatus:
    def test_set_status_changes_status_and_updated_at(self):
        task = Task()
        old_updated = task.updated_at
        task.set_status("done")
        assert task.status == "done"
        assert task.updated_at != old_updated

    def test_set_error_sets_failed_and_message(self):
        task = Task()
        task.set_error("Something went wrong")
        assert task.status == "failed"
        assert task.error_msg == "Something went wrong"

    def test_set_error_updates_timestamp(self):
        task = Task()
        old = task.updated_at
        task.set_error("err")
        assert task.updated_at != old


class TestTaskStatusLabel:
    def test_queued(self):
        assert Task(status="queued").status_label == "等待处理"

    def test_done(self):
        assert Task(status="done").status_label == "已完成"

    def test_failed(self):
        assert Task(status="failed").status_label == "失败"

    def test_extracting(self):
        assert Task(status="extracting").status_label == "音频提取中"

    def test_unknown_status(self):
        assert Task(status="nonexistent").status_label == "nonexistent"


class TestTaskDefaults:
    def test_task_id_is_generated(self):
        task = Task()
        assert len(task.task_id) == 12  # uuid4 hex[:12]

    def test_task_id_unique(self):
        ids = {Task().task_id for _ in range(100)}
        assert len(ids) == 100

    def test_default_status_queued(self):
        assert Task().status == "queued"

    def test_default_progress_zero(self):
        assert Task().progress == 0.0


# ==================== ExportConfig ====================


class TestExportConfigDefaults:
    def test_default_formats(self):
        cfg = ExportConfig()
        assert cfg.formats == ["txt", "srt"]

    def test_naming_rule_default(self):
        cfg = ExportConfig()
        assert cfg.naming_rule == "{video_name}_{date}"

    def test_include_timestamp_default(self):
        cfg = ExportConfig()
        assert cfg.include_timestamp is True

    def test_include_speaker_default(self):
        cfg = ExportConfig()
        assert cfg.include_speaker is True

    def test_export_range_default(self):
        cfg = ExportConfig()
        assert cfg.export_range == "all"

    def test_target_language_default(self):
        cfg = ExportConfig()
        assert cfg.target_language == ""


# ==================== TaskConfig ====================


class TestTaskConfigFields:
    def test_default_model_size(self):
        cfg = TaskConfig()
        assert cfg.model_size == "small"

    def test_default_language(self):
        cfg = TaskConfig()
        assert cfg.language == "auto"

    def test_enable_gpu_default(self):
        cfg = TaskConfig()
        assert cfg.enable_gpu is True

    def test_enable_diarize_default(self):
        cfg = TaskConfig()
        assert cfg.enable_diarize is False

    def test_noise_reduction_default(self):
        cfg = TaskConfig()
        assert cfg.noise_reduction is True

    def test_split_long_audio_default(self):
        cfg = TaskConfig()
        assert cfg.split_long_audio is True

    def test_max_chunk_seconds_default(self):
        cfg = TaskConfig()
        assert cfg.max_chunk_seconds == 1800


# ==================== AudioStreamInfo ====================


class TestAudioStreamInfo:
    def test_creation_with_values(self):
        info = AudioStreamInfo(index=0, language="eng", codec="aac", channels=2)
        assert info.index == 0
        assert info.language == "eng"
        assert info.codec == "aac"
        assert info.channels == 2

    def test_default_values(self):
        info = AudioStreamInfo(index=0)
        assert info.language == ""
        assert info.codec == ""
        assert info.channels == 0
