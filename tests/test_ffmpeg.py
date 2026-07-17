"""
Tests for utils/ffmpeg.py — FFmpeg/FFprobe detection and subprocess calls.

All tests mock ``shutil.which`` and ``subprocess.run`` so they never
actually invoke FFmpeg (which may not be installed on the test machine).
"""
from unittest.mock import patch

import utils.ffmpeg as ffmpeg


# ==================== find_ffmpeg ====================


class TestFindFFmpeg:
    def test_returns_path_when_on_path(self):
        with patch("shutil.which", return_value="/usr/bin/ffmpeg"):
            assert ffmpeg.find_ffmpeg() == "/usr/bin/ffmpeg"

    def test_returns_none_when_not_found(self):
        with patch("shutil.which", return_value=None), \
                patch("os.path.exists", return_value=False):
            assert ffmpeg.find_ffmpeg() is None


# ==================== find_ffprobe ====================


class TestFindFFprobe:
    def test_returns_path_when_on_path(self):
        with patch("shutil.which", return_value="/usr/bin/ffprobe"):
            assert ffmpeg.find_ffprobe() == "/usr/bin/ffprobe"

    def test_returns_none_when_not_found(self):
        with patch("shutil.which", return_value=None), \
                patch("os.path.exists", return_value=False):
            assert ffmpeg.find_ffprobe() is None


# ==================== is_ffmpeg_available ====================


class TestIsFFmpegAvailable:
    def test_true_when_found(self):
        with patch("utils.ffmpeg.find_ffmpeg",
                   return_value="/usr/bin/ffmpeg"):
            assert ffmpeg.is_ffmpeg_available() is True

    def test_false_when_not_found(self):
        with patch("utils.ffmpeg.find_ffmpeg", return_value=None):
            assert ffmpeg.is_ffmpeg_available() is False


# ==================== run_ffmpeg ====================


class TestRunFFmpegWithoutFFmpeg:
    def test_returns_error_when_not_found(self):
        with patch("utils.ffmpeg.find_ffmpeg", return_value=None):
            ok, stdout, stderr = ffmpeg.run_ffmpeg(["-i", "input.mp4"])
            assert ok is False
            assert "FFmpeg" in stderr
            assert "未安装" in stderr


class TestRunFFmpegSuccess:
    def test_calls_subprocess_and_returns_success(self):
        with patch("utils.ffmpeg.find_ffmpeg",
                   return_value="/usr/bin/ffmpeg"), \
                patch("subprocess.run") as mock_run:
            mock_run.return_value.returncode = 0
            mock_run.return_value.stdout = "success"
            mock_run.return_value.stderr = ""
            ok, stdout, stderr = ffmpeg.run_ffmpeg(["-i", "input.mp4"])
            assert ok is True
            assert stdout == "success"


class TestRunFFmpegFailure:
    def test_calls_subprocess_and_returns_failure(self):
        with patch("utils.ffmpeg.find_ffmpeg",
                   return_value="/usr/bin/ffmpeg"), \
                patch("subprocess.run") as mock_run:
            mock_run.return_value.returncode = 1
            mock_run.return_value.stdout = ""
            mock_run.return_value.stderr = "error msg"
            ok, stdout, stderr = ffmpeg.run_ffmpeg(["-i", "bad.mp4"])
            assert ok is False
            assert stderr == "error msg"


class TestRunFFmpegTimeout:
    def test_catches_timeout_and_returns_error(self):
        import subprocess
        with patch("utils.ffmpeg.find_ffmpeg",
                   return_value="/usr/bin/ffmpeg"), \
                patch("subprocess.run",
                      side_effect=subprocess.TimeoutExpired(cmd="ffmpeg",
                                                            timeout=10)):
            ok, stdout, stderr = ffmpeg.run_ffmpeg(["-i", "large.mp4"],
                                                   timeout=10)
            assert ok is False
            assert "超时" in stderr


# ==================== run_ffprobe ====================


class TestRunFFprobeWithoutFFprobe:
    def test_returns_error_when_not_found(self):
        with patch("utils.ffmpeg.find_ffprobe", return_value=None):
            ok, stdout, stderr = ffmpeg.run_ffprobe(["-i", "input.mp4"])
            assert ok is False
            assert "FFprobe" in stderr


# ==================== get_media_info ====================


class TestGetMediaInfo:
    def test_returns_error_dict_when_ffprobe_missing(self):
        with patch("utils.ffmpeg.run_ffprobe",
                   return_value=(False, "", "FFprobe 未安装")):
            result = ffmpeg.get_media_info("/videos/test.mp4")
            assert "error" in result
            assert "FFprobe" in result["error"]


# ==================== check_video_has_audio ====================


class TestCheckVideoHasAudio:
    def test_true_when_audio_present(self):
        with patch("utils.ffmpeg.run_ffprobe",
                   return_value=(True, "audio", "")):
            assert ffmpeg.check_video_has_audio("/video.mp4") is True

    def test_false_when_no_audio(self):
        with patch("utils.ffmpeg.run_ffprobe",
                   return_value=(True, "", "")):
            assert ffmpeg.check_video_has_audio("/video.mp4") is False

    def test_false_on_error(self):
        with patch("utils.ffmpeg.run_ffprobe",
                   return_value=(False, "", "error")):
            assert ffmpeg.check_video_has_audio("/video.mp4") is False


# ==================== extract_audio ====================


class TestExtractAudio:
    def test_success(self):
        with patch("utils.ffmpeg.run_ffmpeg",
                   return_value=(True, "", "")):
            ok, err = ffmpeg.extract_audio("input.mp4", "output.wav")
            assert ok is True
            assert err == ""

    def test_failure(self):
        with patch("utils.ffmpeg.run_ffmpeg",
                   return_value=(False, "", "error")):
            ok, err = ffmpeg.extract_audio("input.mp4", "output.wav")
            assert ok is False
            assert err == "error"


# ==================== split_audio ====================


class TestSplitAudio:
    def test_returns_input_on_failure(self):
        with patch("os.makedirs"), \
                patch("utils.ffmpeg.run_ffmpeg",
                      return_value=(False, "", "error")):
            chunks = ffmpeg.split_audio("input.wav", "/tmp/output")
            assert chunks == ["input.wav"]

    def test_returns_chunks_on_success(self):
        with patch("os.makedirs"), \
                patch("utils.ffmpeg.run_ffmpeg",
                      return_value=(True, "", "")), \
                patch("glob.glob",
                      return_value=["chunk_001.wav", "chunk_002.wav"]):
            chunks = ffmpeg.split_audio("input.wav", "/tmp/output",
                                        segment_seconds=600)
            assert len(chunks) == 2
            assert "chunk_001.wav" in chunks[0]


# ==================== denoise_audio ====================


class TestDenoiseAudio:
    def test_success(self):
        with patch("utils.ffmpeg.run_ffmpeg",
                   return_value=(True, "", "")):
            ok, err = ffmpeg.denoise_audio("input.wav", "output.wav",
                                           level="light")
            assert ok is True

    def test_failure(self):
        with patch("utils.ffmpeg.run_ffmpeg",
                   return_value=(False, "", "error")):
            ok, err = ffmpeg.denoise_audio("input.wav", "output.wav")
            assert ok is False


# ==================== get_audio_streams ====================


class TestGetAudioStreams:
    def test_empty_on_error(self):
        with patch("utils.ffmpeg.run_ffprobe",
                   return_value=(False, "", "error")):
            assert ffmpeg.get_audio_streams("video.mp4") == []

    def test_returns_streams(self):
        import json
        data = {"streams": [{"index": 0}, {"index": 1}]}
        with patch("utils.ffmpeg.run_ffprobe",
                   return_value=(True, json.dumps(data), "")):
            streams = ffmpeg.get_audio_streams("video.mp4")
            assert len(streams) == 2


# ==================== burn_subtitles ====================


class TestBurnSubtitles:
    def test_success(self):
        with patch("utils.ffmpeg.run_ffmpeg",
                   return_value=(True, "", "")):
            ok, err = ffmpeg.burn_subtitles("video.mp4", "sub.srt",
                                            "output.mp4")
            assert ok is True

    def test_failure(self):
        with patch("utils.ffmpeg.run_ffmpeg",
                   return_value=(False, "", "error")):
            ok, err = ffmpeg.burn_subtitles("video.mp4", "sub.srt",
                                            "output.mp4")
            assert ok is False


# ==================== extract_audio_only ====================


class TestExtractAudioOnly:
    def test_success(self):
        with patch("utils.ffmpeg.run_ffmpeg",
                   return_value=(True, "", "")):
            ok, err = ffmpeg.extract_audio_only("video.mp4", "audio.mp3")
            assert ok is True

    def test_failure(self):
        with patch("utils.ffmpeg.run_ffmpeg",
                   return_value=(False, "", "error")):
            ok, err = ffmpeg.extract_audio_only("video.mp4", "audio.mp3")
            assert ok is False

    def test_wav_format(self):
        with patch("utils.ffmpeg.run_ffmpeg",
                   return_value=(True, "", "")) as mock_run:
            ok, err = ffmpeg.extract_audio_only("video.mp4", "audio.wav",
                                                format="wav")
            assert ok is True
