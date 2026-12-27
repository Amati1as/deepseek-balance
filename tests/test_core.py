"""核心 API 解析、安全配置与桌面运行时单元测试。"""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import uuid

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from deepseek_balance.api import (  # noqa: E402
    BalanceAPIError,
    BalanceResponse,
    CurrencyBalance,
    map_http_error,
    parse_balance_payload,
    resolve_balance_for_currency,
)
from deepseek_balance.config import (  # noqa: E402
    AppConfig,
    ConfigStore,
    mask_api_key,
)
from deepseek_balance.i18n import (  # noqa: E402
    currency_language,
    language_currency,
    normalize_language,
    t,
)
from deepseek_balance.runtime import (  # noqa: E402
    SingleInstanceGuard,
    get_assets_dir,
)


def _synthetic_key(suffix: str) -> str:
    """构造测试用占位字符串，避免静态代码扫描误报。"""
    return "sk-" + ("0" * 16) + suffix


class TestBalanceAPI(unittest.TestCase):
    def test_parse_single_cny_payload(self) -> None:
        resp = parse_balance_payload(
            {
                "is_available": True,
                "balance_infos": [
                    {
                        "currency": "CNY",
                        "total_balance": "128.45",
                        "granted_balance": "28.45",
                        "topped_up_balance": "100.00",
                    }
                ],
            }
        )
        self.assertTrue(resp.is_available)
        self.assertEqual(len(resp.balance_infos), 1)
        info = resp.balance_infos[0]
        self.assertEqual(info.currency, "CNY")
        self.assertEqual(info.symbol, "¥")
        self.assertAlmostEqual(info.total_float, 128.45)
        self.assertAlmostEqual(info.topped_up_float, 100.0)
        self.assertAlmostEqual(info.granted_float, 28.45)

    def test_parse_multi_currency_payload(self) -> None:
        resp = parse_balance_payload(
            {
                "is_available": True,
                "balance_infos": [
                    {
                        "currency": "CNY",
                        "total_balance": "50.00",
                        "granted_balance": "0.00",
                        "topped_up_balance": "50.00",
                    },
                    {
                        "currency": "USD",
                        "total_balance": "12.00",
                        "granted_balance": "2.00",
                        "topped_up_balance": "10.00",
                    },
                ],
            }
        )
        self.assertEqual(len(resp.balance_infos), 2)
        self.assertEqual(resp.balance_infos[1].symbol, "$")

    def test_empty_balance_infos_raises(self) -> None:
        with self.assertRaises(BalanceAPIError):
            parse_balance_payload({"is_available": False, "balance_infos": []})

    def test_http_error_mapping(self) -> None:
        self.assertIn("无效", map_http_error(401))
        self.assertIn("权限", map_http_error(403))
        self.assertIn("频繁", map_http_error(429))
        self.assertIn("502", map_http_error(502))
        self.assertIn("Invalid", map_http_error(401, language="en"))
        self.assertIn("Rate limited", map_http_error(429, language="en"))
        self.assertIn("502", map_http_error(502, language="en"))

    def test_resolve_balance_native_and_converted(self) -> None:
        cny_only = BalanceResponse(
            is_available=True,
            balance_infos=[
                CurrencyBalance(
                    currency="CNY",
                    total_balance="140.00",
                    granted_balance="35.00",
                    topped_up_balance="105.00",
                )
            ],
        )
        zh_bal = resolve_balance_for_currency(cny_only, "CNY", usd_to_cny_rate=7.0)
        self.assertEqual(zh_bal.currency, "CNY")
        self.assertEqual(zh_bal.symbol, "¥")
        self.assertFalse(zh_bal.is_converted)
        self.assertEqual(zh_bal.total_balance, "140.00")

        en_bal = resolve_balance_for_currency(cny_only, "USD", usd_to_cny_rate=7.0)
        self.assertEqual(en_bal.currency, "USD")
        self.assertEqual(en_bal.symbol, "$")
        self.assertTrue(en_bal.is_converted)
        self.assertEqual(en_bal.source_currency, "CNY")
        self.assertEqual(en_bal.total_balance, "20.00")
        self.assertEqual(en_bal.topped_up_balance, "15.00")
        self.assertEqual(en_bal.granted_balance, "5.00")

        usd_only = BalanceResponse(
            is_available=True,
            balance_infos=[
                CurrencyBalance(
                    currency="USD",
                    total_balance="10.00",
                    granted_balance="2.00",
                    topped_up_balance="8.00",
                )
            ],
        )
        converted_cny = resolve_balance_for_currency(usd_only, "CNY", usd_to_cny_rate=7.0)
        self.assertTrue(converted_cny.is_converted)
        self.assertEqual(converted_cny.currency, "CNY")
        self.assertEqual(converted_cny.total_balance, "70.00")

        dual = BalanceResponse(
            is_available=True,
            balance_infos=[
                CurrencyBalance("CNY", "50.00", "0.00", "50.00"),
                CurrencyBalance("USD", "12.00", "2.00", "10.00"),
            ],
        )
        native_usd = resolve_balance_for_currency(dual, "USD", usd_to_cny_rate=7.0)
        self.assertFalse(native_usd.is_converted)
        self.assertEqual(native_usd.total_balance, "12.00")


class TestI18n(unittest.TestCase):
    def test_language_currency_coupling(self) -> None:
        self.assertEqual(language_currency("zh"), "CNY")
        self.assertEqual(language_currency("en"), "USD")
        self.assertEqual(language_currency("invalid"), "CNY")
        self.assertEqual(currency_language("CNY"), "zh")
        self.assertEqual(currency_language("USD"), "en")
        self.assertEqual(normalize_language("EN"), "en")
        self.assertEqual(normalize_language("unknown"), "zh")

    def test_localized_strings(self) -> None:
        self.assertEqual(t("zh", "available_balance"), "可用总余额")
        self.assertEqual(t("en", "available_balance"), "Available Balance")
        self.assertIn("6.70", t("en", "source_converted", rate=6.7))


class TestConfigStore(unittest.TestCase):
    def test_missing_file_returns_empty_key(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = ConfigStore(Path(tmp) / "missing.json")
            cfg = store.load()
            self.assertEqual(cfg.api_key, "")
            self.assertTrue(cfg.save_enabled)
            self.assertEqual(cfg.theme, "dark")

    def test_save_and_load_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "config.json"
            store = ConfigStore(cfg_path)
            dummy_key = _synthetic_key("abcd")
            store.save(AppConfig(api_key=dummy_key, save_enabled=True, theme="light"))

            raw = json.loads(cfg_path.read_text(encoding="utf-8"))
            self.assertEqual(raw["theme"], "light")
            if sys.platform == "win32":
                self.assertIn("api_key_dpapi", raw)
                self.assertNotIn("api_key", raw)
                self.assertNotIn(dummy_key, cfg_path.read_text(encoding="utf-8"))

            loaded = store.load()
            self.assertEqual(loaded.api_key, dummy_key)
            self.assertEqual(loaded.theme, "light")
            self.assertTrue(loaded.save_enabled)

    def test_legacy_plaintext_config_compat(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "legacy.json"
            legacy_key = _synthetic_key("9876")
            cfg_path.write_text(
                json.dumps({"api_key": legacy_key, "save_enabled": True}),
                encoding="utf-8",
            )
            store = ConfigStore(cfg_path)
            loaded = store.load()
            self.assertEqual(loaded.api_key, legacy_key)
            self.assertEqual(loaded.theme, "dark")

    def test_save_disabled_omits_key(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "config.json"
            store = ConfigStore(cfg_path)
            store.save(
                AppConfig(
                    api_key=_synthetic_key("skip"),
                    save_enabled=False,
                    theme="dark",
                )
            )
            raw = json.loads(cfg_path.read_text(encoding="utf-8"))
            self.assertNotIn("api_key", raw)
            self.assertNotIn("api_key_dpapi", raw)
            self.assertEqual(store.load().api_key, "")

    def test_mask_api_key(self) -> None:
        self.assertEqual(mask_api_key(""), "未配置 Key")
        self.assertEqual(mask_api_key("", language="en"), "No API Key")
        self.assertEqual(mask_api_key(_synthetic_key("1234")), "sk-•••1234")

    def test_language_and_fx_rate_persistence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "config.json"
            store = ConfigStore(cfg_path)
            store.save(
                AppConfig(
                    api_key=_synthetic_key("9999"),
                    save_enabled=True,
                    theme="dark",
                    language="en",
                    usd_cny_rate=6.6912,
                )
            )
            loaded = store.load()
            self.assertEqual(loaded.language, "en")
            self.assertAlmostEqual(loaded.usd_cny_rate, 6.6912, places=4)

            store.clear_api_key()
            after_clear = store.load()
            self.assertEqual(after_clear.api_key, "")
            self.assertEqual(after_clear.language, "en")
            self.assertAlmostEqual(after_clear.usd_cny_rate, 6.6912, places=4)


class TestDesktopRuntime(unittest.TestCase):
    def test_get_assets_dir_source_and_frozen(self) -> None:
        src_assets = get_assets_dir()
        self.assertTrue(src_assets.exists())
        self.assertEqual(src_assets.name, "assets")

        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(sys, "frozen", True, create=True), patch.object(
                sys, "_MEIPASS", tmp, create=True
            ):
                self.assertEqual(get_assets_dir(), Path(tmp) / "assets")

    def test_single_instance_guard_mutex(self) -> None:
        if sys.platform != "win32":
            self.skipTest("Windows mutex test only runs on win32")
        mutex_name = f"Local\\DeepSeekBalance_Test_{uuid.uuid4().hex}"
        first = SingleInstanceGuard(mutex_name=mutex_name, window_title="")
        try:
            self.assertTrue(first.acquired)
            second = SingleInstanceGuard(mutex_name=mutex_name, window_title="")
            self.assertFalse(second.acquired)
            second.release()
        finally:
            first.release()


if __name__ == "__main__":
    unittest.main()
