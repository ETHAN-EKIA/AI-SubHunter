"""
Tests for core/auth_control.py — license validation, tier config, AuthManager.

AuthManager talks to ``database.repo`` on init and activate/deactivate.
We mock ``repo.get_config`` and ``repo.set_config`` so tests don't need a real DB.
"""
from unittest.mock import patch, MagicMock

import pytest

from core.auth_control import (
    AuthManager,
    LicenseLevel,
    TierConfig,
    get_tier,
)


# ==================== License Key Validation ====================


class TestValidateLicenseKeyFormat:
    def test_valid_format(self):
        assert AuthManager.validate_license_key_format(
            "A1B2-C3D4-E5F6-01234567"
        ) is True

    def test_valid_lowercase(self):
        assert AuthManager.validate_license_key_format(
            "a1b2-c3d4-e5f6-89abcdef"
        ) is True

    def test_invalid_too_short(self):
        assert AuthManager.validate_license_key_format("short") is False

    def test_invalid_wrong_separator(self):
        assert AuthManager.validate_license_key_format(
            "A1B2_C3D4_E5F6_01234567"
        ) is False

    def test_invalid_non_hex(self):
        assert AuthManager.validate_license_key_format(
            "ZZZZ-YYYY-XXXX-WWWWWWWW"
        ) is False

    def test_invalid_empty_string(self):
        assert AuthManager.validate_license_key_format("") is False

    def test_invalid_none(self):
        assert AuthManager.validate_license_key_format(None) is False

    def test_invalid_not_string(self):
        assert AuthManager.validate_license_key_format(12345) is False


# ==================== TierConfig ====================


class TestTierFreeRestrictions:
    def test_max_file_size_500mb(self):
        tier = get_tier(LicenseLevel.FREE)
        assert tier.max_file_size == 500 * 1024 * 1024

    def test_max_concurrent_2(self):
        assert get_tier(LicenseLevel.FREE).max_concurrent == 2

    def test_only_txt_srt_formats(self):
        tier = get_tier(LicenseLevel.FREE)
        assert tier.allowed_formats == ["txt", "srt"]

    def test_only_tiny_base_models(self):
        tier = get_tier(LicenseLevel.FREE)
        assert tier.allowed_models == ["tiny", "base"]

    def test_restricted_features(self):
        tier = get_tier(LicenseLevel.FREE)
        assert tier.allow_gpu is False
        assert tier.allow_diarize is False
        assert tier.allow_batch is False
        assert tier.allow_ai_tools is False
        assert tier.allow_url_download is False
        assert tier.allow_denoise is False
        assert tier.allow_export_range is False
        assert tier.allow_terminology is False
        assert tier.allow_subtitle_embed is False


class TestTierProUnrestricted:
    def test_max_file_size_zero(self):
        tier = get_tier(LicenseLevel.PRO)
        assert tier.max_file_size == 0  # unlimited

    def test_max_concurrent_4(self):
        assert get_tier(LicenseLevel.PRO).max_concurrent == 4

    def test_all_formats(self):
        tier = get_tier(LicenseLevel.PRO)
        assert "txt" in tier.allowed_formats
        assert "docx" in tier.allowed_formats
        assert "json" in tier.allowed_formats

    def test_all_models(self):
        tier = get_tier(LicenseLevel.PRO)
        assert "large" in tier.allowed_models

    def test_all_features_enabled(self):
        tier = get_tier(LicenseLevel.PRO)
        assert tier.allow_gpu is True
        assert tier.allow_diarize is True
        assert tier.allow_batch is True
        assert tier.allow_ai_tools is True
        assert tier.allow_url_download is True
        assert tier.allow_denoise is True
        assert tier.allow_export_range is True
        assert tier.allow_terminology is True
        assert tier.allow_subtitle_embed is True


class TestGetTier:
    def test_get_tier_free(self):
        tier = get_tier(LicenseLevel.FREE)
        assert isinstance(tier, TierConfig)
        assert tier.allow_gpu is False

    def test_get_tier_pro(self):
        tier = get_tier(LicenseLevel.PRO)
        assert isinstance(tier, TierConfig)
        assert tier.allow_gpu is True


# ==================== AuthManager ====================


@pytest.fixture
def mock_repo():
    """Returns a dict-backed mock for repo.get_config / repo.set_config."""
    storage = {}

    def fake_get_config(key, default=""):
        return storage.get(key, default)

    def fake_set_config(key, value):
        storage[key] = value

    return storage, fake_get_config, fake_set_config


class TestAuthManagerWithMockRepo:
    def test_load_auth_free_by_default(self, qapp, mocker):
        mocker.patch("core.auth_control.repo.get_config", return_value="free")
        mocker.patch("core.auth_control.repo.set_config")
        mgr = AuthManager()
        mgr.load_auth()
        info = mgr.get_license_info()
        assert info["is_pro"] is False

    def test_load_auth_pro(self, qapp, mocker):
        def side_effect(key, default=""):
            store = {
                "license_key": "AAAA-BBBB-CCCC-12345678",
                "license_level": "pro",
                "license_activated_at": "2025-01-01T00:00:00",
                "license_expires": "",
            }
            return store.get(key, default)

        mocker.patch("core.auth_control.repo.get_config", side_effect=side_effect)
        mgr = AuthManager()
        mgr.load_auth()
        info = mgr.get_license_info()
        assert info["is_pro"] is True
        assert info["license_key"] == "AAAA-BBBB-CCCC-12345678"

    def test_load_auth_invalid_key_format_not_pro(self, qapp, mocker):
        def side_effect(key, default=""):
            store = {
                "license_key": "invalid-key",
                "license_level": "pro",
                "license_activated_at": "2025-01-01T00:00:00",
                "license_expires": "",
            }
            return store.get(key, default)

        mocker.patch("core.auth_control.repo.get_config", side_effect=side_effect)
        mgr = AuthManager()
        mgr.load_auth()
        assert mgr._is_pro is False

    def test_load_auth_expired(self, qapp, mocker):
        def side_effect(key, default=""):
            store = {
                "license_key": "AAAA-BBBB-CCCC-12345678",
                "license_level": "pro",
                "license_activated_at": "2024-01-01T00:00:00",
                "license_expires": "2024-06-01T00:00:00",
            }
            return store.get(key, default)

        mocker.patch("core.auth_control.repo.get_config", side_effect=side_effect)
        mgr = AuthManager()
        mgr.load_auth()
        assert mgr._is_pro is False

    def test_activate_license_invalid_format(self, qapp, mocker):
        mocker.patch("core.auth_control.repo.get_config", return_value="[]")
        mocker.patch("core.auth_control.repo.set_config")
        mgr = AuthManager()
        assert mgr.activate_license("bad-key") is False
        assert mgr._is_pro is False

    def test_activate_license_not_in_valid_list(self, qapp, mocker):
        def side_effect(key, default=""):
            return {"valid_licenses": '["OTHER-KEY"]'}.get(key, default)

        mocker.patch("core.auth_control.repo.get_config", side_effect=side_effect)
        mocker.patch("core.auth_control.repo.set_config")
        mgr = AuthManager()
        assert mgr.activate_license("AAAA-BBBB-CCCC-12345678") is False
        assert mgr._is_pro is False

    def test_activate_license_success(self, qapp, mocker):
        key = "AAAA-BBBB-CCCC-12345678"

        def get_side(k, default=""):
            return {"valid_licenses": f'["{key}"]'}.get(k, default)

        mocker.patch("core.auth_control.repo.get_config", side_effect=get_side)
        set_config = mocker.patch("core.auth_control.repo.set_config")
        mgr = AuthManager()
        assert mgr.activate_license(key) is True
        assert mgr._is_pro is True
        set_config.assert_any_call("license_key", key)

    def test_deactivate_license(self, qapp, mocker):
        mocker.patch("core.auth_control.repo.set_config")
        mgr = AuthManager()
        mgr._is_pro = True
        mgr._license_key = "AAAA-BBBB-CCCC-12345678"
        mgr.deactivate_license()
        assert mgr._is_pro is False
        assert mgr._license_key == ""

    def test_is_feature_allowed_free(self, qapp, mocker):
        mocker.patch("core.auth_control.repo.get_config", return_value="free")
        mgr = AuthManager()
        mgr.load_auth()
        assert mgr.is_feature_allowed("gpu") is False
        assert mgr.is_feature_allowed("diarize") is False
        assert mgr.is_feature_allowed("batch") is False

    def test_is_feature_allowed_pro(self, qapp, mocker):
        def side_effect(key, default=""):
            store = {
                "license_key": "AAAA-BBBB-CCCC-12345678",
                "license_level": "pro",
                "valid_licenses": '["AAAA-BBBB-CCCC-12345678"]',
            }
            return store.get(key, default)

        mocker.patch("core.auth_control.repo.get_config", side_effect=side_effect)
        mgr = AuthManager()
        mgr.load_auth()
        assert mgr.is_feature_allowed("gpu") is True
        assert mgr.is_feature_allowed("diarize") is True

    def test_is_feature_allowed_unknown_key(self, qapp, mocker):
        mocker.patch("core.auth_control.repo.get_config", return_value="free")
        mgr = AuthManager()
        mgr.load_auth()
        assert mgr.is_feature_allowed("nonexistent_feature") is True

    def test_get_current_tier_free(self, qapp, mocker):
        mocker.patch("core.auth_control.repo.get_config", return_value="free")
        mgr = AuthManager()
        mgr.load_auth()
        tier = mgr.get_current_tier()
        assert tier.allow_gpu is False

    def test_get_current_tier_pro(self, qapp, mocker):
        def side_effect(key, default=""):
            store = {
                "license_key": "AAAA-BBBB-CCCC-12345678",
                "license_level": "pro",
                "valid_licenses": '["AAAA-BBBB-CCCC-12345678"]',
            }
            return store.get(key, default)

        mocker.patch("core.auth_control.repo.get_config", side_effect=side_effect)
        mgr = AuthManager()
        mgr.load_auth()
        tier = mgr.get_current_tier()
        assert tier.allow_gpu is True

    def test_activated_at_only_stored_for_pro(self, qapp, mocker):
        mocker.patch("core.auth_control.repo.get_config", return_value="free")
        set_config = mocker.patch("core.auth_control.repo.set_config")
        mgr = AuthManager()
        mgr.load_auth()
        assert mgr._activated_at == ""
