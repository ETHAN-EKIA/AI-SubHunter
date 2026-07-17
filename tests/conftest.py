"""
Shared pytest fixtures for all test modules.

pytest-qt provides the ``qapp`` fixture automatically when installed.
Use it as a parameter in any test that needs QApplication:
    def test_foo(qapp):
        ...

The fixtures below are pure-data and do NOT require PyQt.
"""
from config.models import (
    Segment,
    MediaInfo,
    Task,
    TaskConfig,
    ExportConfig,
    AudioStreamInfo,
)


# ── Sample data fixtures ────────────────────────────────────────────────


def sample_segments():
    """Return 5 Segment objects with realistic transcription data."""
    return [
        Segment(
            start=0.0, end=1.5,
            text="Hello everyone, welcome to today's meeting.",
            speaker="SPK0", is_edited=False, segment_index=0,
        ),
        Segment(
            start=2.0, end=4.5,
            text="Today we will discuss AI technology and its applications.",
            speaker="SPK1", is_edited=False, segment_index=1,
        ),
        Segment(
            start=5.0, end=7.5,
            text="The first topic is machine learning fundamentals.",
            speaker="SPK0", is_edited=False, segment_index=2,
        ),
        Segment(
            start=8.0, end=11.0,
            text="This is very important for our project deadline.",
            speaker="SPK1", is_edited=True, segment_index=3,
        ),
        Segment(
            start=12.0, end=15.0,
            text="Let's start with the presentation now.",
            speaker="", is_edited=False, segment_index=4,
        ),
    ]


def sample_media_info():
    """Return MediaInfo with test data (100 MB, 1h1m1s, 1920x1080 h264 mp4)."""
    return MediaInfo(
        file_path="/videos/test_video.mp4",
        file_name="test_video.mp4",
        file_size=104_857_600,  # 100 MB
        duration=3_661.0,        # 1h 1m 1s
        format="mp4",
        has_audio=True,
        audio_streams=[
            AudioStreamInfo(index=0, language="eng", codec="aac", channels=2),
        ],
        video_codec="h264",
        width=1920,
        height=1080,
        thumbnail_path="",
    )


def sample_task():
    """Return a Task with sample media and default config, status=queued."""
    return Task(
        media=sample_media_info(),
        config=TaskConfig(model_size="small", language="zh"),
        status="queued",
        segments=[],
    )


def sample_export_config():
    """Return an ExportConfig with txt/srt/json formats and default settings."""
    return ExportConfig(
        formats=["txt", "srt", "json"],
        output_dir="",
        naming_rule="{video_name}_{date}",
        include_timestamp=True,
        include_speaker=True,
    )
