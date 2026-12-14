import json
import unittest
from dataclasses import replace
from datetime import date, datetime, timedelta
from unittest.mock import patch

from vibe_quant import history, market


WEEKDAY = date(2026, 12, 11)
HEADER = "code,date,open,high,low,close,adj_close,volume,st"
DAY1 = "000001,2022-05-09,10,12,9,11,22,2000,false"
DAY2 = "000001,2022-05-10,11,12,10,10.5,21,3000,"


def _calendar(count):
    cursor = WEEKDAY
    days = []
    while len(days) < count:
        if cursor.weekday() < 5:
            days.append(cursor)
        cursor -= timedelta(days=1)
    return days[::-1]


class CsvTests(unittest.TestCase):
    def test_csv_normalizes_identity_order_and_duplicates(self):
        dataset = history.import_csv(f"\ufeff{HEADER}\n{DAY2}\n{DAY1}\n{DAY2}\n")
        rows, report = dataset["rows"], dataset["report"]
        self.assertEqual(rows[0]["code"], "000001")
        self.assertEqual(dataset["calendar"], ["2022-05-09", "2022-05-10"])
        self.assertEqual([row["age"] for row in rows], [1, 2])
        self.assertEqual([row["st"] for row in rows], [False, None])
        self.assertEqual(report["duplicate_rows"], 1)
        self.assertTrue(report["reordered"])
        self.assertEqual(report["missing_fields"], {"amount": 2, "st": 1})
        self.assertEqual(dataset["id"], history.import_csv(f"{HEADER}\n{DAY1}\n{DAY2}\n")["id"])

    def test_csv_patch_preserves_previous_and_refuses_conflict(self):
        original = history.import_csv(f"{HEADER}\n{DAY1}\n{DAY2}\n", name="我的样本")
        old_rows = json.dumps(original["rows"], sort_keys=True)
        supplemental = "code,date,pe,st,amount,custom_score\n000001,2022-05-10,-2,true,30400,0.2\n"
        dataset = history.import_csv(supplemental, previous=original)
        row = dataset["rows"][1]
        self.assertEqual((row["pe"], row["st"], row["amount"], row["custom_score"]), (-2, True, 30400, 0.2))
        self.assertEqual(dataset["id"], original["id"])
        self.assertEqual(dataset["name"], original["name"])
        self.assertEqual(dataset["report"]["updated_rows"], 1)
        self.assertEqual(json.dumps(original["rows"], sort_keys=True), old_rows)
        with self.assertRaisesRegex(ValueError, "close.*不一致"):
            history.import_csv("code,date,close\n000001,2022-05-10,15\n", previous=dataset)

    def test_csv_guards_invalid_dates_prices_and_trade_status(self):
        fixtures = [
            (f"{HEADER}\n{DAY1.replace('2022-05-09', '2099-05-12')}\n", "已结束"),
            (f"{HEADER}\n{DAY1.replace(',10,12,9,', ',10,8,9,')}\n", "开高低收"),
            (f"{HEADER},trade_status\n{DAY1},no_trade\n", "trade_status"),
            (f"{HEADER},custom_bad\n{DAY1},NaN\n", "有限数值"),
            ("code,date,custom_score\n000001,2022-05-09,1\n", "缺少 open"),
        ]
        for text, message in fixtures:
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                history.import_csv(text)

    def test_csv_benchmark_and_verified_limit_fields(self):
        header = HEADER + ",benchmark_only,preclose,limit_up,limit_down"
        row = DAY1.replace("000001", "399001") + ",true,10.9,12,9"
        product = history.import_csv(f"{header}\n{row}\n")
        bar = product["rows"][0]
        self.assertEqual((bar["code"], bar["board"], bar["preclose"]), ("399001", "main", 10.9))
        self.assertIs(bar["benchmark_only"], True)
        with self.assertRaisesRegex(ValueError, "成对"):
            history.import_csv(f"{header}\n{row[:-1]}\n")


class FetchTests(unittest.TestCase):
    def setUp(self):
        self.calendar = _calendar(131)
        self.end = 130
        self.revision = 0.0
        self.extra_adj_day = False
        self.decimals = 3

    def _daily(self, symbol, count, *, adjusted=False):
        sequence = self.calendar[:self.end]
        if symbol != "sh000001" and adjusted == "hfq" and self.extra_adj_day:
            sequence = sequence[:-1]
        scale = 1.5 if adjusted == "hfq" else 1.0
        rows = []
        for day in sequence[-count:]:
            close = (8 + self.calendar.index(day) / 20) * scale
            if day == self.calendar[-3] and adjusted == "hfq":
                close += self.revision
            prices = (round(value, self.decimals) for value in (close, close + 1, close - 1))
            rows.append(market.Bar(day, *prices, 2000, round(close + 0.25, self.decimals), 24_600.0))
        return rows

    def test_fetch_merges_daily_updates_and_rejects_adjustment_revisions(self):
        with patch.object(history, "datetime") as clock, patch.object(market, "daily", side_effect=self._daily):
            clock.now.return_value = datetime(2026, 12, 10, 17)
            first = history.fetch(["000001"], 120)
            added_pe = "code,date,pe\n000001,2026-12-10,9\n"
            first = history.import_csv(added_pe, previous=first)
            self.end = 131
            clock.now.return_value = datetime(2026, 12, 11, 17)
            second = history.fetch(["000001"], 120, previous=first)
            self.assertEqual(first["id"], second["id"])
            self.assertEqual((first["report"]["row_count"], second["report"]["row_count"]), (120, 121))
            self.assertEqual(second["report"]["added_rows"], 1)
            self.assertEqual(second["rows"][-2]["pe"], 9)
            latest = second["rows"][-1]
            self.assertEqual(latest["age"], 121)
            self.assertAlmostEqual(latest["adj_close"] / latest["close"], 1.5)
            self.assertIsNone(latest["st"])
            self.assertEqual(latest["amount"], 24_600)
            self.revision = 0.01
            with self.assertRaisesRegex(ValueError, "复权口径"):
                history.fetch(["000001"], 120, previous=second)
        self.assertEqual(first["report"]["end_date"], "2026-12-10")

    def test_update_of_older_dataset_keeps_three_decimal_prices_and_supplied_amounts(self):
        """V1.1 and earlier saved three-decimal adjusted prices without traded value. Updating must not call that a conflict."""
        with patch.object(history, "datetime") as clock, patch.object(market, "daily", side_effect=self._daily):
            clock.now.return_value = datetime(2026, 12, 10, 17)
            older = history.fetch(["000001"], 120)
            for row in older["rows"]:
                row["amount"] = None
            older["rows"][-1]["amount"] = 24_567.0
            self.assertTrue(any(round(row["adj_close"], 2) != row["adj_close"] for row in older["rows"]))
            self.end, self.decimals = 131, 2
            clock.now.return_value = datetime(2026, 12, 11, 17)
            updated = history.fetch(["000001"], 120, previous=older)
            self.assertEqual([row["adj_close"] for row in updated["rows"][:-1]], [row["adj_close"] for row in older["rows"]])
            self.assertEqual([row["amount"] for row in updated["rows"][-3:]], [24_600, 24_567, 24_600])
            self.assertEqual(updated["report"]["added_rows"], 1)
            self.revision = 0.01
            with self.assertRaisesRegex(ValueError, "复权口径"):
                history.fetch(["000001"], 120, previous=older)

    def test_update_fills_adjusted_range_around_a_saved_three_decimal_close(self):
        """An imported CSV may hold only adj_close. Rounding must not push it outside the fetched range."""
        def flat(*args, adjusted=False, **kwargs):
            bars = self._daily(*args, adjusted=adjusted, **kwargs)
            return [replace(bar, open=bar.close, high=bar.close, low=bar.close) for bar in bars] if adjusted else bars

        self.decimals = 2
        with patch.object(history, "datetime") as clock, patch.object(market, "daily", side_effect=flat):
            clock.now.return_value = datetime(2026, 12, 10, 17)
            older = history.fetch(["000001"], 120)
            for index, row in enumerate(older["rows"]):
                row.update(adj_open=None, adj_high=None, adj_low=None,
                           adj_close=round(row["adj_close"] + (0.004 if index % 2 else -0.004), 3))
            updated = history.fetch(["000001"], 120, previous=older)
        for saved, row in zip(older["rows"], updated["rows"]):
            self.assertEqual(row["adj_close"], saved["adj_close"])
            self.assertEqual((row["adj_high"], row["adj_low"]),
                             (max(row["adj_open"], row["adj_close"]), min(row["adj_open"], row["adj_close"])))

    def test_fetch_excludes_intraday_and_rejects_misaligned_series(self):
        self.end = 131
        with patch.object(history, "datetime") as clock, patch.object(market, "daily", side_effect=self._daily) as source:
            clock.now.return_value = datetime(2026, 12, 11, 14, 59)
            product = history.fetch(["000001"], 120)
            self.assertEqual(product["report"]["end_date"], "2026-12-10")
            self.assertEqual(product["calendar"][-1], "2026-12-10")
            self.assertEqual(product["report"]["row_count"], 120)
            self.assertEqual(source.call_args_list[-1].kwargs["adjusted"], "hfq")
            clock.now.return_value = datetime(2026, 12, 11, 17)
            self.extra_adj_day = True
            with self.assertRaisesRegex(RuntimeError, "日期无法对齐"):
                history.fetch(["000001"], 120)

    def test_single_stock_gap_keeps_verified_session_through_updates(self):
        missing_day = date(2026, 12, 9)

        def daily(symbol, count, *, adjusted=False):
            bars = self._daily(symbol, count, adjusted=adjusted)
            return [bar for bar in bars if symbol == "sh000001" or bar.day != missing_day]

        with patch.object(history, "datetime") as clock, patch.object(market, "daily", side_effect=daily):
            clock.now.return_value = datetime(2026, 12, 10, 17)
            first = history.fetch(["000001"], 120)
            self.assertEqual(first["report"]["missing_rows"], 1)
            self.assertIn(missing_day.isoformat(), first["calendar"])
            self.assertNotIn(missing_day.isoformat(), {row["date"] for row in first["rows"]})
            supplemented = history.import_csv("code,date,pe\n000001,2026-12-10,9\n", previous=first)
            self.assertEqual(supplemented["calendar"], first["calendar"])
            self.assertEqual(supplemented["report"]["missing_rows"], 1)
            supplemented["calendar"].extend(["2026-12-06", "2026-12-14", "20261210", "2026-02-30"])
            self.end = 131
            clock.now.return_value = datetime(2026, 12, 11, 17)
            updated = history.fetch(["000001"], 120, previous=supplemented)
        self.assertEqual(updated["calendar"], first["calendar"] + ["2026-12-11"])
        self.assertEqual(updated["report"]["missing_rows"], 1)

    def test_late_stock_stays_missing_after_csv_patch(self):
        def daily(symbol, count, *, adjusted=False):
            bars = self._daily(symbol, count, adjusted=adjusted)
            return bars[:-1] if symbol == "sz000001" else bars

        with patch.object(history, "datetime") as clock, patch.object(market, "daily", side_effect=daily):
            clock.now.return_value = datetime(2026, 12, 10, 17)
            first = history.fetch(["000001", "600001"], 120)
            self.assertEqual(first["report"]["missing_rows"], 1)
            patched = history.import_csv("code,date,st\n000001,2026-12-08,true\n", previous=first)
            self.assertEqual(patched["report"]["missing_rows"], 1)
            del first["report"]["checked_until"]      # a dataset saved by V1.0
            self.assertEqual(history.import_csv("code,date,st\n000001,2026-12-08,true\n", previous=first)["report"]["missing_rows"], 1)
            first["report"]["missing_rows"] = 3       # rows of another stock do not fill the old gaps, the stock's own row does
            extra = "code,date,open,high,low,close,adj_close,volume\n{},2026-12-10,10,10,10,10,10,1000\n"
            for code, left in (("300001", 3), ("000001", 2)):
                self.assertEqual(history.import_csv(extra.format(code), previous=first)["report"]["missing_rows"], left)
            first["report"]["missing_rows"] = 0       # V1.0 only checked part of the stocks: nothing is invented
            again = history.import_csv("code,date,st\n000001,2026-12-08,true\n", previous=first)["report"]
            self.assertEqual((again["missing_rows"], "checked_until" in again), (0, False))


class DemoTests(unittest.TestCase):
    def test_demo_is_reproducible_with_multiple_years_and_nonconstant_prices(self):
        first = history.demo()
        second = history.demo()
        self.assertEqual((first["id"], first["source"]), ("demo", "synthetic"))
        self.assertEqual(first["report"]["code_count"], 30)
        self.assertEqual(first["report"]["session_count"], 780)
        self.assertEqual(len(first["calendar"]), 780)
        self.assertEqual(first["rows"][16_000], second["rows"][16_000])
        self.assertTrue(all(row["code"].startswith("99") for row in first["rows"]))
        self.assertGreater(len({row["close"] for row in first["rows"] if row["code"] == "990001"}), 50)
        self.assertFalse(first["report"]["missing_fields"])


if __name__ == "__main__":
    unittest.main()
