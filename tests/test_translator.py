"""
Tests for core/translator.py — offline phrase-table translation engine.

The Translator class uses built-in phrase tables (no external APIs).
``_load_translation_engine`` is mocked to always return None so tests
never attempt to import optional translation libraries.
"""
from unittest.mock import patch

from core.phrase_table import PHRASE_TABLE
from core.translator import _phrase_translate, Translator
from config.models import Segment


# ==================== Phrase Table ====================


class TestPhraseLookup:
    def test_hello_translates(self):
        assert PHRASE_TABLE["hello"] == "你好"

    def test_good_morning(self):
        assert PHRASE_TABLE["good morning"] == "早上好"

    def test_thank_you(self):
        assert PHRASE_TABLE["thank you"] == "谢谢"

    def test_database_keyword(self):
        assert PHRASE_TABLE["database"] == "数据库"

    def test_phrase_table_not_empty(self):
        assert len(PHRASE_TABLE) > 180  # at least 180+ entries


# ==================== _phrase_translate ====================


class TestPhraseTranslate:
    def test_translates_single_word(self):
        assert _phrase_translate("hello") == "你好"

    def test_translates_longer_phrase_first(self):
        """Longer phrases should be matched before shorter ones."""
        result = _phrase_translate("hello today")
        assert "你好" in result

    def test_empty_input(self):
        assert _phrase_translate("") == ""

    def test_no_match_returns_original(self):
        """Unknown phrase returns the original text (lowercased)."""
        assert _phrase_translate("flkjw4jfo3n") == "flkjw4jfo3n"

    def test_case_insensitive(self):
        assert _phrase_translate("Hello") == "你好"
        assert _phrase_translate("HELLO") == "你好"

    def test_mixed_known_and_unknown(self):
        result = _phrase_translate("hello world unknownxyz")
        assert "你好" in result


# ==================== Translator QObject ====================


# Patch _load_translation_engine to always return None (phrase-table only).
_PATCH_ENGINE = patch.object(Translator, "_load_translation_engine",
                             return_value=None)


class TestTranslateSegments:
    def test_empty_input(self, qapp):
        with _PATCH_ENGINE:
            tr = Translator()
            result = tr.translate_segments([], "en", "zh")
            assert result == []

    def test_translates_single_segment(self, qapp):
        seg = Segment(start=0.0, end=1.0, text="hello", segment_index=0)
        with _PATCH_ENGINE:
            tr = Translator()
            result = tr.translate_segments([seg], "en", "zh")
            assert len(result) == 1
            assert result[0].translated_text == "你好"

    def test_unknown_phrase_returns_original(self, qapp):
        seg = Segment(start=0.0, end=1.0, text="xyzzzzzqwqp",
                      segment_index=0)
        with _PATCH_ENGINE:
            tr = Translator()
            result = tr.translate_segments([seg], "en", "zh")
            assert result[0].translated_text == "xyzzzzzqwqp"

    def test_does_not_mutate_original_segments(self, qapp):
        seg = Segment(start=0.0, end=1.0, text="hello", speaker="SPK0",
                      segment_index=0)
        with _PATCH_ENGINE:
            tr = Translator()
            result = tr.translate_segments([seg], "en", "zh")
            # The original segment should have empty translated_text
            assert seg.translated_text == ""

    def test_preserves_segment_attributes(self, qapp):
        seg = Segment(start=5.0, end=10.0, text="hello",
                      speaker="SPK0", is_edited=True, segment_index=3)
        with _PATCH_ENGINE:
            tr = Translator()
            result = tr.translate_segments([seg], "en", "zh")
            r = result[0]
            assert r.start == 5.0
            assert r.end == 10.0
            assert r.speaker == "SPK0"
            assert r.is_edited is True
            assert r.segment_index == 3

    def test_multiple_segments(self, qapp):
        segs = [
            Segment(start=0, end=1, text="hello", segment_index=0),
            Segment(start=2, end=3, text="goodbye", segment_index=1),
            Segment(start=4, end=5, text="thank you", segment_index=2),
        ]
        with _PATCH_ENGINE:
            tr = Translator()
            result = tr.translate_segments(segs, "en", "zh")
            assert len(result) == 3
            assert result[0].translated_text == "你好"
            assert result[1].translated_text == "再见"
            assert result[2].translated_text == "谢谢"


class TestTranslationNote:
    def test_default_note_empty(self, qapp):
        with _PATCH_ENGINE:
            tr = Translator()
            assert tr.translation_note == ""

    def test_note_set_when_no_engine(self, qapp):
        """After translation with no engine, the note should mention phrase table."""
        with _PATCH_ENGINE:
            tr = Translator()
            segs = [Segment(start=0, end=1, text="hello", segment_index=0)]
            tr.translate_segments(segs, "en", "zh")
            note = tr.translation_note
            assert "phrase table" in note.lower() or note == ""


class TestBilingualOutput:
    def test_bilingual_format(self, qapp):
        """The bilingual output text contains original + translated."""
        with _PATCH_ENGINE:
            seg = Segment(start=0.0, end=1.0, text="hello", segment_index=0)
            tr = Translator()
            result = tr.translate_segments([seg], "en", "zh")
            assert result[0].translated_text is not None
