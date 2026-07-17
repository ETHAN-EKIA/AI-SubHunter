"""
Tests for core/ai_features.py — TextRank summarization and TF-IDF keywords.

These algorithms are pure Python and do NOT require any ML models.
"""
import pytest

from core.ai_features import (
    AIFeatures,
    _tokenize,
    _sentence_split,
    _build_word_freq,
    _cosine_sim,
    _textrank,
)
from config.models import Segment


# ── Fixtures ────────────────────────────────────────────────────────────


def _make_segments(texts, start=0.0, gap=2.0):
    """Build a list of Segment objects from plain text strings."""
    return [
        Segment(start=start + i * gap, end=start + i * gap + 1.0, text=t,
                segment_index=i)
        for i, t in enumerate(texts)
    ]


# ==================== Tokenizer ====================


class TestTokenizer:
    def test_filters_stop_words(self):
        tokens = _tokenize("的 了 在 是 hello world")
        assert "的" not in tokens
        assert "hello" in tokens
        assert "world" in tokens

    def test_splits_on_punctuation(self):
        tokens = _tokenize("hello,world!测试")
        assert "hello" in tokens
        assert "world" in tokens
        assert "测试" in tokens

    def test_empty_text(self):
        assert _tokenize("") == []

    def test_all_stop_words(self):
        assert _tokenize("的 了 在 是") == []

    def test_lowercase_normalization(self):
        tokens = _tokenize("Hello World")
        assert "hello" in tokens
        assert "world" in tokens


# ==================== Sentence Split ====================


class TestSentenceSplit:
    def test_splits_chinese_period(self):
        sents = _sentence_split("你好。世界。")
        assert len(sents) == 2

    def test_splits_english_period(self):
        sents = _sentence_split("Hello. World.")
        assert len(sents) == 2

    def test_filters_short_sentences(self):
        sents = _sentence_split("a. bc. def.")
        assert all(len(s) > 2 for s in sents)

    def test_handles_newlines(self):
        sents = _sentence_split("Hello\nWorld")
        assert len(sents) >= 1


# ==================== TextRank ====================


class TestTextRank:
    def test_empty_sentences(self):
        assert _textrank([]) == []

    def test_fewer_sentences_than_num(self):
        result = _textrank(["hello"], num_sentences=5)
        assert result == [0]

    def test_returns_indices_in_order(self):
        sents = [
            "The cat sat on the mat",
            "Dogs play in the park",
            "Summary is about cats",
            "Cats are great pets",
            "More about cat behavior",
            "Dogs are also nice animals",
            "The mat is where the cat sits",
            "Another cat sentence",
            "This is different",
            "The last sentence",
        ]
        indices = _textrank(sents, num_sentences=3)
        assert len(indices) == 3
        assert indices == sorted(indices)  # must be in original order

    def test_returns_integers(self):
        indices = _textrank(["one", "two", "three"], num_sentences=3)
        assert all(isinstance(i, int) for i in indices)


# ==================== Cosine Similarity ====================


class TestCosineSim:
    def test_identical_vectors(self):
        v = {"a": 2.0, "b": 1.0}
        # Allow floating-point rounding
        assert abs(_cosine_sim(v, v) - 1.0) < 1e-10

    def test_orthogonal_vectors(self):
        assert _cosine_sim({"a": 1.0}, {"b": 1.0}) == 0.0

    def test_zero_vector(self):
        assert _cosine_sim({}, {}) == 0.0


# ==================== AIFeatures QObject ====================


class TestGenerateSummary:
    def test_with_sample_segments(self, qapp):
        segs = _make_segments([
            "The quick brown fox jumps over the lazy dog near the river bank",
            "Machine learning is transforming how we process natural language",
            "Artificial intelligence has many applications in daily life",
            "Deep learning models require large amounts of training data",
            "The fox is quick and the dog is lazy in this famous sentence",
            "Natural language processing helps computers understand text",
            "Neural networks are inspired by the human brain structure",
            "Training data quality is important for model performance",
            "The brown fox jumps again over the lazy sleeping dog",
            "AI technology continues to advance at a rapid pace",
        ])
        af = AIFeatures()
        summary = af.generate_summary("test_1", segs)
        assert isinstance(summary, str)
        assert len(summary) > 10

    def test_empty_segments(self, qapp):
        af = AIFeatures()
        summary = af.generate_summary("test_2", [])
        assert summary == ""

    def test_segments_with_only_stop_words(self, qapp):
        af = AIFeatures()
        segs = _make_segments(["的 了 在 是", "a the and or"])
        summary = af.generate_summary("test_3", segs)
        assert isinstance(summary, str)  # may be empty, no crash


class TestGenerateKeywords:
    def test_returns_list_of_dicts(self, qapp):
        segs = _make_segments([
            "machine learning deep learning neural network",
            "artificial intelligence natural language processing",
            "data science big data analytics",
        ])
        af = AIFeatures()
        result = af.generate_keywords("test_4", segs, top_n=5)
        assert isinstance(result, list)
        assert len(result) <= 5
        if result:
            assert "word" in result[0]
            assert "score" in result[0]
            assert isinstance(result[0]["score"], float)

    def test_sorted_descending(self, qapp):
        segs = _make_segments([
            "machine learning deep learning neural network",
            "artificial intelligence natural language processing",
            "data science big data analytics",
        ])
        af = AIFeatures()
        result = af.generate_keywords("test_5", segs, top_n=10)
        scores = [r["score"] for r in result]
        assert all(scores[i] >= scores[i + 1] for i in range(len(scores) - 1))

    def test_empty_segments(self, qapp):
        af = AIFeatures()
        assert af.generate_keywords("test_6", []) == []

    def test_top_n_parameter(self, qapp):
        segs = _make_segments([
            "machine learning deep learning neural network",
            "artificial intelligence natural language processing",
        ])
        af = AIFeatures()
        result_3 = af.generate_keywords("test_7", segs, top_n=3)
        result_10 = af.generate_keywords("test_8", segs, top_n=10)
        assert len(result_3) <= 3
        assert len(result_10) >= len(result_3)


class TestGenerateOutline:
    def test_returns_list_of_dicts(self, qapp):
        segs = _make_segments([
            "Cats are great pets for many people",
            "Cats like to sleep and eat fish",
            "Dogs are loyal and friendly animals",
            "Dogs need daily exercise and walks",
            "Both cats and dogs make wonderful companions",
        ])
        af = AIFeatures()
        result = af.generate_outline("test_9", segs)
        assert isinstance(result, list)
        if result:
            assert "title" in result[0]
            assert "start" in result[0]
            assert "end" in result[0]
            assert "segments" in result[0]

    def test_empty_segments(self, qapp):
        af = AIFeatures()
        assert af.generate_outline("test_10", []) == []
