"""
Tests for core/loader.py — URL validation and FileLoader basics.

FileLoader's validate_file and load_files methods depend on FFmpeg/FFprobe,
so we mock those calls to keep tests independent of system FFmpeg.
"""
from unittest.mock import patch

import pytest

from core.loader import FileLoader


# ==================== URL Validation ====================


class TestValidateUrlValid:
    def test_http_url(self):
        assert FileLoader._validate_url("http://example.com/video.mp4") is True

    def test_https_url(self):
        assert FileLoader._validate_url(
            "https://www.youtube.com/watch?v=abc123"
        ) is True

    def test_url_with_path(self):
        assert FileLoader._validate_url(
            "https://example.com/path/to/video.mp4?query=1#fragment"
        ) is True


class TestValidateUrlInvalid:
    def test_empty_string(self):
        assert FileLoader._validate_url("") is False

    def test_none(self):
        assert FileLoader._validate_url(None) is False

    def test_no_protocol(self):
        assert FileLoader._validate_url("example.com/video.mp4") is False

    def test_ftp_rejected(self):
        assert FileLoader._validate_url("ftp://example.com/file") is False

    def test_plain_text_rejected(self):
        assert FileLoader._validate_url("just some text") is False


class TestValidateUrlDashPrefix:
    def test_dash_prefix_rejected(self):
        """Strings starting with '-' are rejected to prevent argument injection."""
        assert FileLoader._validate_url("-o /tmp/out") is False

    def test_dash_dash_rejected(self):
        assert FileLoader._validate_url("--exec something") is False

    def test_whitespace_stripped(self):
        """Leading whitespace is stripped, then checked for dash prefix."""
        assert FileLoader._validate_url("  -o file") is False


class TestValidateUrlEdgeCases:
    def test_not_a_string(self):
        assert FileLoader._validate_url(12345) is False

    def test_url_with_only_scheme(self):
        assert FileLoader._validate_url("http://") is False


# ==================== FileLoader validate_file (mocked) ====================


class TestFileLoaderValidateFile:
    def test_nonexistent_file(self, qapp):
        loader = FileLoader()
        info = loader.validate_file("/nonexistent/path.mp4")
        assert info is not None
        assert info.error is not None
        assert "不存在" in info.error

    def test_unsupported_extension(self, qapp, tmp_path):
        loader = FileLoader()
        f = tmp_path / "test.txt"
        f.write_text("not a video")
        info = loader.validate_file(str(f))
        assert info.error is not None
        assert "不支持" in info.error

    def test_supported_extension_with_ffprobe_error(self, qapp, tmp_path):
        loader = FileLoader()
        f = tmp_path / "test.mp4"
        f.write_text("fake video data")
        with patch("core.loader.get_media_info",
                   return_value={"error": "ffprobe not found"}):
            info = loader.validate_file(str(f))
            assert info.error is not None

    def test_supported_extension_success(self, qapp, tmp_path):
        loader = FileLoader()
        f = tmp_path / "test.mp4"
        f.write_text("fake")
        with patch("core.loader.get_media_info", return_value={
            "format": {"size": "1024", "duration": "60.0", "format_name": "mp4"},
            "streams": [
                {"codec_type": "audio", "index": 0,
                 "tags": {"language": "eng"}, "codec_name": "aac", "channels": 2},
                {"codec_type": "video", "codec_name": "h264", "width": 1920,
                 "height": 1080},
            ],
        }):
            info = loader.validate_file(str(f))
            assert info is not None
            assert info.error is None
            assert info.file_name == "test.mp4"
            assert info.has_audio is True
            assert len(info.audio_streams) == 1
            assert info.video_codec == "h264"
            assert info.format == "mp4"


class TestFileLoaderAllowBatch:
    def test_default_allow_batch_true(self, qapp):
        loader = FileLoader()
        assert loader._allow_batch is True

    def test_set_allow_batch(self, qapp):
        loader = FileLoader()
        loader.set_allow_batch(False)
        assert loader._allow_batch is False


class TestFileLoaderSignals:
    def test_is_qobject(self, qapp):
        loader = FileLoader()
        assert hasattr(loader, "file_validated")
        assert hasattr(loader, "file_rejected")
        assert hasattr(loader, "download_progress")
        assert hasattr(loader, "download_finished")
        assert hasattr(loader, "folder_scan_done")
