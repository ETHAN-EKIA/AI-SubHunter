"""
Tests for utils/helpers.py — formatting, file-name sanitisation, cleanup.
"""
from unittest.mock import patch

from utils.helpers import (
    apply_naming_rule,
    clean_temp_files,
    format_file_size,
    format_time,
    get_temp_size,
    parse_time,
    sanitize_filename,
)


# ==================== format_time ====================


class TestFormatTimeSrt:
    def test_full_timestamp(self):
        assert format_time(3661.5, "srt") == "01:01:01,500"

    def test_zero(self):
        assert format_time(0, "srt") == "00:00:00,000"


class TestFormatTimeVtt:
    def test_full_timestamp(self):
        assert format_time(3661.5, "vtt") == "01:01:01.500"


class TestFormatTimeLrc:
    def test_full_timestamp(self):
        assert format_time(3661.5, "lrc") == "[01:01.50]"


class TestFormatTimePlain:
    def test_full_timestamp(self):
        assert format_time(3661.5, "plain") == "01:01:01"

    def test_default_format(self):
        """When fmt is omitted, default is srt."""
        assert format_time(65.0) == "00:01:05,000"


# ==================== parse_time ====================


class TestParseTimeSrt:
    def test_srt_format(self):
        assert parse_time("01:01:01,500") == 3661.5


class TestParseTimeVtt:
    def test_vtt_format(self):
        assert parse_time("01:01:01.500") == 3661.5


class TestParseTimeMmSs:
    def test_mmss_format(self):
        assert parse_time("01:05") == 65.0


class TestParseTimeSeconds:
    def test_float_string(self):
        assert parse_time("65.5") == 65.5


class TestParseTimeEdgeCases:
    def test_empty_string(self):
        assert parse_time("") == 0.0

    def test_invalid(self):
        assert parse_time("abc") == 0.0

    def test_roundtrip(self):
        seconds = 3661.5
        srt = format_time(seconds, "srt")
        parsed = parse_time(srt)
        assert abs(parsed - seconds) < 0.001


# ==================== format_file_size ====================


class TestFormatFileSize:
    def test_bytes(self):
        assert format_file_size(500) == "500.0B"

    def test_kb(self):
        assert format_file_size(2048) == "2.0KB"

    def test_mb(self):
        assert format_file_size(1_048_576) == "1.0MB"

    def test_gb(self):
        assert format_file_size(1_073_741_824) == "1.0GB"

    def test_tb(self):
        assert format_file_size(1_099_511_627_776) == "1.0TB"

    def test_zero(self):
        assert format_file_size(0) == "0.0B"


# ==================== sanitize_filename ====================


class TestSanitizeFilename:
    def test_normal_name_unchanged(self):
        assert sanitize_filename("hello.txt") == "hello.txt"

    def test_replaces_illegal_chars(self):
        result = sanitize_filename('test/file:name"')
        assert "/" not in result
        assert ":" not in result
        assert '"' not in result

    def test_trims_extra_spaces(self):
        assert sanitize_filename("  hello   world  ") == "hello world"

    def test_truncates_long_names(self):
        long_name = "a" * 300
        result = sanitize_filename(long_name)
        assert len(result) == 200

    def test_empty_fallback(self):
        assert sanitize_filename("") == "untitled"


# ==================== apply_naming_rule ====================


class TestApplyNamingRule:
    def test_video_name_and_date(self):
        from datetime import datetime

        result = apply_naming_rule("{video_name}_{date}", "my_video")
        today = datetime.now().strftime("%Y%m%d")
        assert result == f"my_video_{today}"

    def test_custom_kwargs(self):
        result = apply_naming_rule("{model}_{language}", "ignored",
                                   model="large", language="zh")
        assert result == "large_zh"

    def test_unknown_variable_unchanged(self):
        result = apply_naming_rule("{video_name}_{unknown}", "test")
        assert result.startswith("test_")

    def test_sanitize_applied_to_video_name(self):
        result = apply_naming_rule("{video_name}", 'bad/file:name"')
        assert "/" not in result
        assert ":" not in result
        assert '"' not in result


# ==================== clean_temp_files ====================


class TestCleanTempFiles:
    def test_directory_not_exists(self):
        with patch("os.path.exists", return_value=False):
            clean_temp_files("/nonexistent")  # should not raise

    def test_removes_old_files(self):
        with (
            patch("os.path.exists", return_value=True),
            patch("os.listdir", return_value=["old.tmp"]),
            patch("os.path.isfile", return_value=True),
            patch("os.path.getmtime", return_value=0),
            patch("os.remove") as mock_remove,
        ):
            clean_temp_files("/tmp/test", older_than_days=7)
            mock_remove.assert_called_once()
            # Verify the path ends with the filename, accounting for OS separators
            args, _ = mock_remove.call_args
            assert args[0].endswith("old.tmp")

    def test_skips_recent_files(self):
        import time
        with (
            patch("os.path.exists", return_value=True),
            patch("os.listdir", return_value=["recent.tmp"]),
            patch("os.path.isfile", return_value=True),
            patch("os.path.getmtime", return_value=time.time()),
            patch("os.remove") as mock_remove,
        ):
            clean_temp_files("/tmp/test", older_than_days=7)
            mock_remove.assert_not_called()


# ==================== get_temp_size ====================


class TestGetTempSize:
    def test_directory_not_exists(self):
        with patch("os.path.exists", return_value=False):
            assert get_temp_size("/nonexistent") == 0

    def test_accumulates_sizes(self):
        with (
            patch("os.path.exists", return_value=True),
            patch("os.walk", return_value=[("/tmp", [], ["a.txt", "b.txt"])]),
            patch("os.path.getsize", return_value=100),
        ):
            assert get_temp_size("/tmp") == 200
