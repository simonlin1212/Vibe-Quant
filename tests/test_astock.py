import json
import os
import struct
import unittest
from datetime import date, datetime, timedelta
from io import BytesIO
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from zipfile import ZipFile

from vibe_quant import astock, market


DAY = date(2026, 12, 11)
NOW = datetime(2026, 12, 13, 10, 0)


def trading_days(count):
    days = []
    current = DAY
    while len(days) < count:
        if current.weekday() < 5:
            days.append(current)
        current -= timedelta(days=1)
    return days[::-1]


def quote(symbol, stamp=datetime(2026, 12, 11, 16, 0)):
    fields = [""] * 47
    fields[1] = "Ｓ*ＳＴ测试" if symbol == "sz000001" else "示例"
    fields[2] = symbol[2:]
    for index, value in {3: 80, 30: stamp.strftime("%Y%m%d%H%M%S"), 32: -0.25,
                         35: "80/123/1000000", 39: 8, 44: 30, 45: 60, 46: 2}.items():
        fields[index] = str(value)
    return market.Quote(stamp, fields)


class FetchTests(unittest.TestCase):
    def setUp(self):
        self.days = trading_days(80)
        self.bars = [market.Bar(day, i, i + 1, i - 0.5, i * 100)
                     for i, day in enumerate(self.days, 1)]

    def test_snapshot_and_technical_fields(self):
        fields = ["float_cap", "cap", "close", "bias20", "vol60", "pe", "pb",
                  "change", "ret60", "range40", "volume15"]
        fixtures = {name: quote(name) for name in ("sh000001", "sh688017", "sz000001")}
        with patch.object(astock, "datetime") as clock, patch.object(market, "quotes", return_value=fixtures), \
                patch.object(market, "daily", side_effect=lambda symbol, count, **kwargs: self.bars[-count:]), \
                patch.object(market, "archive_amounts") as archive:
            clock.now.return_value = NOW
            star, main = astock.fetch_rows(["688017", "000001"], fields)
        archive.assert_not_called()
        self.assertEqual((star["board"], main["board"]), ("star", "main"))
        self.assertEqual((star["volume"], main["volume"]), (123, 12300))
        self.assertEqual((star["st"], main["st"]), (False, True))
        self.assertEqual((star["date"], main["date"], star["age"]), (DAY.isoformat(), DAY.isoformat(), 80))
        self.assertEqual((star["float_cap"], star["cap"], star["pe"], star["pb"]), (30, 60, 8, 2))
        self.assertEqual((star["close"], star["change"], star["volume15"]), (80, -0.25, 7300))
        self.assertAlmostEqual(star["bias20"], 80 / 70.5 - 1)
        self.assertAlmostEqual(star["ret60"], 3)
        self.assertAlmostEqual(star["range40"], 2)
        self.assertGreater(star["vol60"], 0)

    def test_bad_inputs_fail_before_network(self):
        with patch.object(market, "quotes") as fetch:
            for codes, fields in [(["510300"], []), (["000001", "000001"], []),
                                  (["688017"], ["turn20"])]:
                with self.subTest(codes=codes, fields=fields), self.assertRaises(ValueError):
                    astock.fetch_rows(codes, fields)
        fetch.assert_not_called()

    def test_age_and_factors_require_same_date(self):
        fixtures = {name: quote(name) for name in ("sh000001", "sh688017")}
        with patch.object(astock, "datetime") as clock, patch.object(market, "quotes", return_value=fixtures), \
                patch.object(market, "daily", side_effect=[self.bars, self.bars, self.bars[-21:-1]]):
            clock.now.return_value = NOW
            with self.assertRaisesRegex(RuntimeError, "连续 20"):
                astock.fetch_rows(["688017"], ["bias20"])

    def test_latest_session_guard(self):
        with patch.object(market, "exchange_open_days", return_value={date(2026, 12, 14)}):
            with self.assertRaisesRegex(RuntimeError, "2026-12-14"):
                astock._close_date(quote("sh000001"), self.days, datetime(2026, 12, 14, 16, 0))
        partial = quote("sh000001", datetime(2026, 12, 11, 14, 59))
        with self.assertRaisesRegex(RuntimeError, "收盘"):
            astock._close_date(partial, self.days, NOW)

    def test_amount_uses_the_last_twenty_market_sessions(self):
        fixtures = {name: quote(name) for name in ("sh000001", "sh688017")}
        def archive(day, symbols):
            return {symbols[0]: (self.days.index(day) + 1) * 1_000_000}

        with patch.object(astock, "datetime") as clock, patch.object(market, "quotes", return_value=fixtures), \
                patch.object(market, "daily", return_value=self.bars), \
                patch.object(market, "archive_amounts", side_effect=archive) as source:
            clock.now.return_value = NOW
            row = astock.fetch_rows(["688017"], ["amount20"])[0]
        self.assertEqual(row["amount20"], 70_500_000)
        self.assertEqual(sorted(call.args[0] for call in source.call_args_list), self.days[-20:])

    def test_pool_gates_skip_factors_and_keep_input_rows(self):
        fixtures = {name: quote(name) for name in ("sh000001", "sh600001", "sh600519", "sh688017")}
        fixtures["sh600001"].fields[44] = fixtures["sh600519"].fields[44] = ""

        def daily(symbol, count, *, adjusted=False):
            return self.bars[-10:] if symbol == "sh600001" else self.bars[-count:]

        def archive(day, symbols):
            return {symbol: amount for symbol, amount in zip(symbols, [5_000_000, 30_000_000])}

        policy = {"boards": ["main", "star"], "age": 60, "amount_floor": 10_000_000}
        with patch.object(astock, "datetime") as clock, patch.object(market, "quotes", return_value=fixtures), \
                patch.object(market, "daily", side_effect=daily) as history, \
                patch.object(market, "archive_amounts", side_effect=archive) as amounts:
            clock.now.return_value = NOW
            young, illiquid, eligible = astock.fetch_rows(
                ["600001", "600519", "688017"], ["amount20", "bias20", "float_cap"], policy=policy,
            )
            self.assertEqual(young["age"], 10)
            self.assertEqual(young.keys(), {"code", "date", "board", "st", "volume", "age"})
            self.assertEqual(illiquid.keys(), young.keys() | {"amount20"})
            self.assertEqual(illiquid["amount20"], 5_000_000)
            self.assertIn("bias20", eligible)
            self.assertTrue(all(call.args[1] == ["sh600519", "sh688017"] for call in amounts.call_args_list))
            self.assertEqual([call.args[0] for call in history.call_args_list if call.kwargs.get("adjusted")],
                             ["sh688017"])
            amounts.reset_mock()
            astock.fetch_rows(["600001"], ["amount20", "bias20"], policy=policy)
            amounts.assert_not_called()


def daily_entry(day=DAY, amount="1.00"):
    """One Tencent row: date, open, close, high, low, volume, {}, turnover %, traded value in CNY 10,000, blank."""
    return [day.isoformat(), 1, 1, 1, 1, 1, {}, "0.50", amount, ""]


class ProtocolTests(unittest.TestCase):
    def test_quote_field_identity_and_volume_units(self):
        symbol = "sh688017"
        payload = f'v_{symbol}="{"~".join(quote(symbol).fields)}";'.encode("gbk")
        with patch.object(market, "_get", return_value=payload):
            result = market.quotes([symbol])[symbol]
        self.assertEqual(result.time.date(), DAY)
        self.assertEqual(market.shares("123", symbol), 123)
        self.assertEqual(market.shares("123", "sz000001"), 12300)

    def test_explicit_empty_adjusted_data_is_not_replaced(self):
        payload = {"code": 0, "data": {"sh688017": {"day": [daily_entry()], "qfqday": []}}}
        with patch.object(market, "_get", return_value=json.dumps(payload).encode()) as transport:
            with self.assertRaisesRegex(RuntimeError, "前复权"):
                market.daily("sh688017", 1, adjusted=True)
        transport.assert_called_once()

    def test_daily_service_failure_uses_backup_and_cools_failed_endpoint(self):
        data = {"code": 0, "data": {"sh688017": {"day": [daily_entry()]}}}
        payload = json.dumps(data).encode()
        unavailable = HTTPError(market._DAILY_ENDPOINTS[0], 501, "unavailable", {}, None)
        with patch.dict(market._daily_unavailable_until, clear=True), patch.object(market, "monotonic", return_value=1), \
                patch.object(market, "urlopen", side_effect=[unavailable, BytesIO(payload), BytesIO(payload)]) as urlopen:
            self.assertEqual(market.daily("sh688017", 1)[0].day, DAY)
            self.assertEqual(market.daily("sh688017", 1)[0].day, DAY)
        requests = [call.args[0] for call in urlopen.call_args_list]
        self.assertEqual([request.host for request in requests],
                         ["web.ifzq.gtimg.cn", "ifzq.gtimg.cn", "ifzq.gtimg.cn"])
        self.assertEqual(requests[0].selector, requests[1].selector)
        # The retired fqkline path mixes cached history with the live quote and corrupts the newest adjusted bar.
        self.assertTrue(all(endpoint.endswith("/appstock/app/newfqkline/get") for endpoint in market._DAILY_ENDPOINTS))

    def test_daily_reads_traded_value_in_yuan_and_rejects_rows_without_it(self):
        for symbol, adjustment, key in (("sz300750", "hfq", "hfqday"), ("sh688017", False, "day")):
            data = {"code": 0, "data": {symbol: {key: [daily_entry(amount="762737.92")]}}}
            with self.subTest(symbol=symbol), patch.object(market, "_get", return_value=json.dumps(data).encode()):
                self.assertEqual(market.daily(symbol, 1, adjusted=adjustment)[0].amount, 7_627_379_200)
        for blank in ("--", "", None):
            data = {"code": 0, "data": {"sh000001": {"day": [daily_entry(amount=blank)]}}}
            with self.subTest(blank=blank), patch.object(market, "_get", return_value=json.dumps(data).encode()):
                self.assertIsNone(market.daily("sh000001", 1)[0].amount)
        for bad, message in ((daily_entry()[:6], "格式异常"), (daily_entry(amount="nan"), "日线成交额"), (daily_entry(amount="缺"), "日线成交额")):
            data = {"code": 0, "data": {"sh688017": {"day": [bad]}}}
            with self.subTest(bad=bad), patch.object(market, "_get", return_value=json.dumps(data).encode()), \
                    self.assertRaisesRegex(RuntimeError, message):
                market.daily("sh688017", 1)

    def test_daily_all_unavailable_stops_and_reports_failure(self):
        timeout = URLError(TimeoutError("fixture timeout"))
        gateway = HTTPError(market._DAILY_ENDPOINTS[1], 502, "unavailable", {}, None)
        with patch.dict(market._daily_unavailable_until, clear=True), patch.object(market, "monotonic", return_value=1), \
                patch.object(market, "urlopen", side_effect=[timeout, gateway, timeout]) as urlopen:
            with self.assertRaisesRegex(RuntimeError, "fixture timeout.*HTTP 502.*fixture timeout"):
                market.daily("sh688017", 1)
            self.assertEqual(urlopen.call_count, 3)
            with self.assertRaisesRegex(RuntimeError, "暂不可用"):
                market.daily("sh688017", 1)
            self.assertEqual(urlopen.call_count, 3)

    def test_daily_access_denials_and_rate_limits_do_not_use_backup(self):
        with patch.dict(market._daily_unavailable_until, clear=True):
            for code, headers in [(403, {}), (429, {}), (503, {"Retry-After": "120"})]:
                response = HTTPError(market._DAILY_ENDPOINTS[0], code, "fixture refusal", headers, None)
                with self.subTest(code=code), patch.object(market, "urlopen", side_effect=response) as urlopen:
                    with self.assertRaisesRegex(RuntimeError, f"HTTP {code}"):
                        market.daily("sh688017", 1)
                    urlopen.assert_called_once()

    def test_archive_record_offsets_and_missing_symbol(self):
        codes = bytearray(300)
        bars = bytearray(1024)
        codes[:6] = b"688017"
        codes[150:156] = b"600519"
        struct.pack_into("<H", codes, 32, 1)
        struct.pack_into("<d", bars, 512 + 36, 1.50)
        struct.pack_into("<Q", bars, 512 + 56, 1000)
        struct.pack_into("<d", bars, 512 + 72, 1500.50)
        content = BytesIO()
        with ZipFile(content, "w") as fixture:
            fixture.writestr("sh261211.cod", codes)
            fixture.writestr("sh261211.md1", bars)
        with patch.dict(os.environ, {"VIBE_QUANT_TDX_DIR": ""}), \
                patch.object(market, "_get", return_value=content.getvalue()):
            self.assertEqual(market.archive_amounts(DAY, ["sh688017"]), {"sh688017": 1500.50})
            with self.assertRaisesRegex(RuntimeError, "缺少 sh688018"):
                market.archive_amounts(DAY, ["sh688018"])
            with self.assertRaisesRegex(RuntimeError, "缺少有效收盘价"):
                market.archive_amounts(DAY, ["sh600519"])


if __name__ == "__main__":
    unittest.main()
