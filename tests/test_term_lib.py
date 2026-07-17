"""
Tests for core/term_lib.py — industry-specific terminology library.

TerminologyLibrary persists to a JSON file on disk. We patch
TERMINOLOGY_FILE to use a temporary path for each test.
"""
import json
import os

import pytest

from core.term_lib import TerminologyLibrary
from config.constants import TERMINOLOGY_FILE
from config.models import Segment


# ── Fixtures ────────────────────────────────────────────────────────────


@pytest.fixture
def temp_terms(qapp, tmp_path):
    """Patch TERMINOLOGY_FILE to a temp path and return a fresh library."""
    original = str(TERMINOLOGY_FILE)
    test_file = tmp_path / "terminology.json"
    test_file.write_text('{"terms": [], "enabled": true}', encoding="utf-8")
    import core.term_lib as tl
    tl.TERMINOLOGY_FILE = test_file
    lib = TerminologyLibrary()
    yield lib
    # Restore (in case other tests depend on it)
    tl.TERMINOLOGY_FILE = original


@pytest.fixture
def preloaded_lib(temp_terms):
    """A library with a few pre-loaded terms."""
    temp_terms.add_term("AI", "人工智能", category="tech")
    temp_terms.add_term("API", "应用程序接口", category="tech")
    temp_terms.add_term("Meeting", "会议", category="business")
    temp_terms.add_term("GDPR", "通用数据保护条例", category="legal")
    return temp_terms


# ==================== Add Term ====================


class TestAddTerm:
    def test_add_valid_term(self, temp_terms):
        assert temp_terms.add_term("AI", "人工智能") is True
        terms = temp_terms.list_terms()
        assert len(terms) == 1
        assert terms[0]["original"] == "AI"
        assert terms[0]["replacement"] == "人工智能"

    def test_add_duplicate_returns_false(self, temp_terms):
        temp_terms.add_term("AI", "人工智能")
        assert temp_terms.add_term("AI", "Artificial Intelligence") is False

    def test_add_empty_returns_false(self, temp_terms):
        assert temp_terms.add_term("", "replacement") is False
        assert temp_terms.add_term("original", "") is False

    def test_add_with_category(self, temp_terms):
        temp_terms.add_term("GPU", "图形处理器", category="tech")
        terms = temp_terms.list_terms(category="tech")
        assert len(terms) == 1

    def test_add_strips_whitespace(self, temp_terms):
        temp_terms.add_term("  AI  ", "  人工智能  ")
        terms = temp_terms.list_terms()
        assert terms[0]["original"] == "AI"
        assert terms[0]["replacement"] == "人工智能"


# ==================== Remove Term ====================


class TestRemoveTerm:
    def test_remove_existing(self, preloaded_lib):
        assert preloaded_lib.remove_term("AI") is True
        assert len(preloaded_lib.list_terms()) == 3

    def test_remove_nonexistent(self, preloaded_lib):
        assert preloaded_lib.remove_term("NONEXISTENT") is False
        assert len(preloaded_lib.list_terms()) == 4

    def test_remove_case_sensitive_key(self, preloaded_lib):
        """remove_term should match exactly (original)."""
        assert preloaded_lib.remove_term("ai") is False
        assert preloaded_lib.remove_term("AI") is True


# ==================== List Terms ====================


class TestListTerms:
    def test_list_all(self, preloaded_lib):
        terms = preloaded_lib.list_terms()
        assert len(terms) == 4

    def test_list_by_category(self, preloaded_lib):
        terms = preloaded_lib.list_terms(category="tech")
        assert len(terms) == 2
        assert all(t.get("category") == "tech" for t in terms)


# ==================== Apply Terms ====================


class TestApplyTerms:
    def test_replaces_single_term(self, preloaded_lib):
        result = preloaded_lib.apply_terms("Using AI for text analysis")
        assert "人工智能" in result

    def test_multiple_terms(self, preloaded_lib):
        result = preloaded_lib.apply_terms(
            "The API and AI meeting was about GDPR"
        )
        for zh in ("应用程序接口", "人工智能", "会议", "通用数据保护条例"):
            assert zh in result

    def test_case_insensitive(self, preloaded_lib):
        result = preloaded_lib.apply_terms("using ai and Api and meeting")
        assert "人工智能" in result
        assert "应用程序接口" in result

    def test_no_match_unchanged(self, preloaded_lib):
        result = preloaded_lib.apply_terms("Nothing to replace here")
        assert result == "Nothing to replace here"

    def test_disabled_library(self, temp_terms):
        temp_terms.add_term("AI", "人工智能")
        temp_terms.set_enabled(False)
        result = temp_terms.apply_terms("Using AI for text")
        assert result == "Using AI for text"

    def test_empty_text(self, preloaded_lib):
        assert preloaded_lib.apply_terms("") == ""


# ==================== Apply To Segments ====================


class TestApplyToSegments:
    def test_modifies_segment_text(self, preloaded_lib):
        segs = [Segment(start=0, end=1, text="Using AI for text", segment_index=0)]
        preloaded_lib.apply_to_segments(segs)
        assert "人工智能" in segs[0].text

    def test_disabled_skips_replacement(self, temp_terms):
        temp_terms.add_term("AI", "人工智能")
        temp_terms.set_enabled(False)
        segs = [Segment(start=0, end=1, text="AI", segment_index=0)]
        temp_terms.apply_to_segments(segs)
        assert segs[0].text == "AI"

    def test_empty_segments(self, preloaded_lib):
        assert preloaded_lib.apply_to_segments([]) == []


# ==================== Import From File ====================


class TestImportFromFile:
    def test_import_valid_file(self, temp_terms, tmp_path):
        f = tmp_path / "terms.txt"
        f.write_text("AI=人工智能\nAPI=应用程序接口\n", encoding="utf-8")
        count = temp_terms.import_from_file(str(f))
        assert count == 2
        assert len(temp_terms.list_terms()) == 2

    def test_import_skips_comments(self, temp_terms, tmp_path):
        f = tmp_path / "terms.txt"
        f.write_text("# This is a comment\nAI=人工智能\n", encoding="utf-8")
        count = temp_terms.import_from_file(str(f))
        assert count == 1

    def test_import_skips_lines_without_equals(self, temp_terms, tmp_path):
        f = tmp_path / "terms.txt"
        f.write_text("AI=人工智能\nnoise line\nAPI=接口\n", encoding="utf-8")
        count = temp_terms.import_from_file(str(f))
        assert count == 2

    def test_import_nonexistent_file(self, temp_terms):
        count = temp_terms.import_from_file("/nonexistent/terms.txt")
        assert count == 0

    def test_import_skips_duplicates(self, temp_terms, tmp_path):
        temp_terms.add_term("AI", "人工智能")
        f = tmp_path / "terms.txt"
        f.write_text("AI=Artificial Intelligence\n", encoding="utf-8")
        count = temp_terms.import_from_file(str(f))
        assert count == 0  # duplicate skipped


# ==================== Export To File ====================


class TestExportToFile:
    def test_export(self, preloaded_lib, tmp_path):
        f = tmp_path / "export.txt"
        preloaded_lib.export_to_file(str(f))
        content = f.read_text(encoding="utf-8")
        assert "AI=" in content
        assert "API=" in content


# ==================== Categories ====================


class TestCategories:
    def test_get_categories(self, preloaded_lib):
        cats = preloaded_lib.get_categories()
        assert "tech" in cats
        assert "business" in cats
        assert "legal" in cats

    def test_get_categories_empty(self, temp_terms):
        assert temp_terms.get_categories() == []


# ==================== Enabled State ====================


class TestEnabledState:
    def test_default_enabled(self, temp_terms):
        assert temp_terms.is_enabled() is True

    def test_set_disabled(self, temp_terms):
        temp_terms.set_enabled(False)
        assert temp_terms.is_enabled() is False

    def test_set_enabled(self, temp_terms):
        temp_terms.set_enabled(False)
        temp_terms.set_enabled(True)
        assert temp_terms.is_enabled() is True
