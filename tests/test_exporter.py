"""
Tests for core/exporter.py — multi-format export engine.

All tests write to temporary directories and verify file content.
"""
import json
import os

import pytest

from core.exporter import Exporter, _phrase_or_fallback
from config.models import ExportConfig, Segment


# ── Fixtures ────────────────────────────────────────────────────────────


@pytest.fixture
def sample_segments():
    """Return basic segments for export testing."""
    return [
        Segment(start=0.0, end=1.5, text="Hello world", speaker="SPK0",
                is_edited=False, segment_index=0),
        Segment(start=2.0, end=4.5, text="Second line", speaker="SPK1",
                is_edited=False, segment_index=1),
    ]


@pytest.fixture
def empty_segments():
    return []


@pytest.fixture
def basic_config(tmp_path):
    return ExportConfig(
        formats=["txt", "srt", "json"],
        output_dir=str(tmp_path),
        naming_rule="export_{video_name}_{date}",
        include_timestamp=True,
        include_speaker=True,
    )


@pytest.fixture
def exporter():
    return Exporter()


# ==================== Export TXT ====================


class TestExportTxt:
    def test_content(self, sample_segments, tmp_path):
        path = str(tmp_path / "test.txt")
        config = ExportConfig(include_timestamp=False, include_speaker=False)
        Exporter._export_txt(sample_segments, path, config)
        with open(path, encoding="utf-8") as f:
            content = f.read()
        assert "Hello world" in content
        assert "Second line" in content

    def test_with_speaker(self, sample_segments, tmp_path):
        path = str(tmp_path / "test.txt")
        config = ExportConfig(include_timestamp=False, include_speaker=True)
        Exporter._export_txt(sample_segments, path, config)
        with open(path, encoding="utf-8") as f:
            content = f.read()
        assert "[SPK0]" in content
        assert "[SPK1]" in content

    def test_with_timestamp(self, sample_segments, tmp_path):
        path = str(tmp_path / "test.txt")
        config = ExportConfig(include_timestamp=True, include_speaker=False)
        Exporter._export_txt(sample_segments, path, config)
        with open(path, encoding="utf-8") as f:
            content = f.read()
        assert "00:00" in content

    def test_bilingual_mode(self, sample_segments, tmp_path):
        path = str(tmp_path / "test.txt")
        config = ExportConfig(include_timestamp=False, include_speaker=False,
                              target_language="zh")
        Exporter._export_txt(sample_segments, path, config)
        with open(path, encoding="utf-8") as f:
            content = f.read()
        assert "【双语】" in content
        assert "|" in content

    def test_empty_segments(self, empty_segments, tmp_path):
        path = str(tmp_path / "empty.txt")
        Exporter._export_txt(empty_segments, path, ExportConfig())
        with open(path, encoding="utf-8") as f:
            assert f.read() == ""


# ==================== Export SRT ====================


class TestExportSrt:
    def test_format_structure(self, sample_segments, tmp_path):
        path = str(tmp_path / "test.srt")
        Exporter._export_srt(sample_segments, path, ExportConfig())
        with open(path, encoding="utf-8") as f:
            content = f.read()
        assert "1" in content
        assert "-->" in content
        assert content.count("-->") == 2  # one per segment

    def test_index_starts_at_1(self, sample_segments, tmp_path):
        path = str(tmp_path / "test.srt")
        Exporter._export_srt(sample_segments, path, ExportConfig())
        with open(path, encoding="utf-8") as f:
            content = f.read()
        assert content.startswith("1\n")

    def test_speaker_in_text(self, sample_segments, tmp_path):
        path = str(tmp_path / "test.srt")
        config = ExportConfig(include_speaker=True)
        Exporter._export_srt(sample_segments, path, config)
        with open(path, encoding="utf-8") as f:
            content = f.read()
        assert "[SPK0]" in content


# ==================== Export JSON ====================


class TestExportJson:
    def test_valid_json(self, sample_segments, tmp_path):
        path = str(tmp_path / "test.json")
        Exporter._export_json(sample_segments, path, ExportConfig())
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        assert isinstance(data, list)
        assert len(data) == 2
        assert data[0]["text"] == "Hello world"

    def test_with_speaker(self, sample_segments, tmp_path):
        path = str(tmp_path / "test.json")
        config = ExportConfig(include_speaker=True)
        Exporter._export_json(sample_segments, path, config)
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        assert "speaker" in data[0]

    def test_bilingual_wrapper(self, sample_segments, tmp_path):
        path = str(tmp_path / "test.json")
        config = ExportConfig(include_speaker=False,
                              target_language="zh")
        Exporter._export_json(sample_segments, path, config)
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        assert data["bilingual"] is True
        assert "segments" in data

    def test_empty_segments(self, empty_segments, tmp_path):
        path = str(tmp_path / "empty.json")
        Exporter._export_json(empty_segments, path, ExportConfig())
        with open(path, encoding="utf-8") as f:
            assert json.load(f) == []


# ==================== Export MD ====================


class TestExportMd:
    def test_content(self, sample_segments, tmp_path):
        path = str(tmp_path / "test.md")
        Exporter._export_md(sample_segments, path, ExportConfig())
        with open(path, encoding="utf-8") as f:
            content = f.read()
        assert "# Transcription" in content
        assert "Hello world" in content

    def test_timestamp_in_backticks(self, sample_segments, tmp_path):
        path = str(tmp_path / "test.md")
        config = ExportConfig(include_timestamp=True)
        Exporter._export_md(sample_segments, path, config)
        with open(path, encoding="utf-8") as f:
            content = f.read()
        assert "`" in content


# ==================== Export CSV ====================


class TestExportCsv:
    def test_header_and_rows(self, sample_segments, tmp_path):
        path = str(tmp_path / "test.csv")
        Exporter._export_csv(sample_segments, path, ExportConfig())
        with open(path, encoding="utf-8-sig") as f:
            content = f.read()
        assert "Start,End,Speaker,Text" in content
        assert "Hello world" in content


# ==================== Export VTT ====================


class TestExportVtt:
    def test_header(self, sample_segments, tmp_path):
        path = str(tmp_path / "test.vtt")
        Exporter._export_vtt(sample_segments, path, ExportConfig())
        with open(path, encoding="utf-8") as f:
            content = f.read()
        assert content.startswith("WEBVTT")
        assert "-->" in content


# ==================== Export LRC ====================


class TestExportLrc:
    def test_timestamps(self, sample_segments, tmp_path):
        path = str(tmp_path / "test.lrc")
        Exporter._export_lrc(sample_segments, path, ExportConfig())
        with open(path, encoding="utf-8") as f:
            content = f.read()
        assert content.startswith("[")
        assert "Hello world" in content


# ==================== export_all ====================


class TestExportAll:
    def test_creates_files(self, qapp, sample_segments, basic_config):
        exporter = Exporter()
        exporter.export_all("test_task", sample_segments, basic_config)
        # txt, srt, json should be created
        files = os.listdir(basic_config.output_dir)
        assert any(f.endswith(".txt") for f in files)
        assert any(f.endswith(".srt") for f in files)
        assert any(f.endswith(".json") for f in files)

    def test_allowed_formats_filter(self, qapp, sample_segments, basic_config):
        """Only formats in allowed_formats should be exported."""
        exporter = Exporter()
        exporter.export_all("test_task", sample_segments, basic_config,
                            allowed_formats=["txt"])
        files = os.listdir(basic_config.output_dir)
        txt_count = sum(1 for f in files if f.endswith(".txt"))
        srt_count = sum(1 for f in files if f.endswith(".srt"))
        assert txt_count >= 1
        assert srt_count == 0

    def test_empty_segments(self, qapp, empty_segments, basic_config):
        exporter = Exporter()
        exporter.export_all("test_task", empty_segments, basic_config)
        files = os.listdir(basic_config.output_dir)
        assert len(files) >= 1


# ==================== _phrase_or_fallback ====================


class TestPhraseOrFallback:
    def test_known_word(self):
        assert _phrase_or_fallback("hello") == "你好"

    def test_unknown_word(self):
        assert _phrase_or_fallback("xyzzy") == "xyzzy"

    def test_empty_string(self):
        assert _phrase_or_fallback("") == ""

    def test_case_insensitive(self):
        assert _phrase_or_fallback("HELLO") == "你好"
