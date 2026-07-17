"""Tests for core/torch_check.py — subprocess torch health check"""
import json
import subprocess
import sys
from unittest.mock import patch

import pytest

from core.torch_check import check_torch_available, get_torch_status_summary


class TestTorchCheck:
    """Test the subprocess-based torch health check."""

    def test_check_returns_ok_when_subprocess_succeeds(self):
        """When the subprocess returns valid JSON with ok=True, the check should reflect that."""
        ok_output = json.dumps({
            "ok": True,
            "torch_version": "2.6.0",
            "whisper_version": "20240930",
            "cuda_available": False,
            "python_version": sys.version,
        })
        with patch("subprocess.run") as mock_run:
            mock_proc = mock_run.return_value
            mock_proc.stdout = ok_output
            mock_proc.returncode = 0
            mock_proc.stderr = ""

            result = check_torch_available(force_refresh=True)

        assert result["ok"] is True
        assert result["torch_version"] == "2.6.0"
        assert result["whisper_version"] == "20240930"
        assert result["cuda_available"] is False

    def test_check_returns_not_ok_when_subprocess_crashes(self):
        """When the subprocess crashes (e.g., DLL init failure), check should return ok=False."""
        with patch("subprocess.run") as mock_run:
            mock_proc = mock_run.return_value
            mock_proc.stdout = ""
            mock_proc.returncode = -11  # SIGSEGV
            mock_proc.stderr = "Error loading c10.dll"

            result = check_torch_available(force_refresh=True)

        assert result["ok"] is False
        # Should contain useful diagnostic info
        assert "c10" in result.get("error", "") or "异常退出" in result.get("error", "")

    def test_check_returns_not_ok_when_stdout_is_not_json(self):
        """When the subprocess outputs garbage, check should return ok=False."""
        with patch("subprocess.run") as mock_run:
            mock_proc = mock_run.return_value
            mock_proc.stdout = "some random output\nnot json at all"
            mock_proc.returncode = 0
            mock_proc.stderr = ""

            result = check_torch_available(force_refresh=True)

        assert result["ok"] is False

    def test_check_returns_not_ok_on_timeout(self):
        """When the subprocess times out, check should return ok=False."""
        with patch("subprocess.run") as mock_run:
            mock_run.side_effect = subprocess.TimeoutExpired(cmd="python", timeout=60)

            result = check_torch_available(force_refresh=True)

        assert result["ok"] is False
        assert "超时" in result.get("error", "")

    def test_check_returns_not_ok_on_exception(self):
        """When the subprocess can't be launched, check should return ok=False."""
        with patch("subprocess.run") as mock_run:
            mock_run.side_effect = FileNotFoundError("python not found")

            result = check_torch_available(force_refresh=True)

        assert result["ok"] is False

    def test_get_torch_status_summary_when_ok(self):
        """Status summary should be concise and positive when torch is available."""
        with patch("core.torch_check.check_torch_available") as mock_check:
            mock_check.return_value = {
                "ok": True,
                "torch_version": "2.6.0",
                "whisper_version": "20240930",
                "cuda_available": False,
            }

            summary = get_torch_status_summary()

        assert "torch" in summary.lower()
        assert "2.6.0" in summary
        assert "CUDA 不可用" in summary or "unavailable" in summary

    def test_get_torch_status_summary_when_not_ok(self):
        """Status summary should mention the error when torch is unavailable."""
        with patch("core.torch_check.check_torch_available") as mock_check:
            mock_check.return_value = {
                "ok": False,
                "error": "[WinError 1114] DLL初始化例程失败。 Error loading c10.dll",
            }

            summary = get_torch_status_summary()

        assert "1114" in summary or "DLL" in summary or "torch" in summary.lower()
