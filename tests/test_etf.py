import math
import unittest
from dataclasses import replace
from datetime import date, datetime, time, timedelta
from unittest.mock import patch

from vibe_quant import allocation, astock, backtest, execution, history, market, rules
from vibe_quant.indicators import History
from vibe_quant.rules import screen


FUND, OTHER = "510300", "518880"
CODES = rules._catalog()[41]["codes"]


def sessions(count, start=date(2023, 1, 2)):
    days = []
    while len(days) < count:
        if start.weekday() < 5:
            days.append(start.isoformat())
        start += timedelta(days=1)
    return days


def bar(day, code=FUND, price=1.0, **overrides):
    row = {"code": code, "date": day, "board": "etf", "st": False, "age": 500,
           "open": price, "high": price, "low": price, "close": price,
           "adj_open": price, "adj_high": price, "adj_low": price, "adj_close": price,
           "volume": 10_000_000, "custom_signal": 1}
    row.update(overrides)
    return row


def dataset(rows):
    return {"id": "etf_test", "name": "ETF 测试", "source": "import", "rows": rows}


def custom(**overrides):
    config = {"boards": ["etf"], "slots": 1, "keep": 1, "frequency": "daily", "capital": 10_000,
              "commission": 0, "min_fee": 0, "slippage": 0,
              "ranks": [{"key": "custom_signal", "direction": "desc", "weight": 1}]}
    config.update(overrides)
    return config


def price_rows(returns_by_code, start=1.0):
    count = max(map(len, returns_by_code.values())) + 1
    days, rows = sessions(count), []
    for code, returns in returns_by_code.items():
        price = start
        # Shorter series are listed later, so all of them end on the same day.
        for i, day in enumerate(days[count - len(returns) - 1:]):
            price *= 1 + returns[i - 1] if i else 1
            rows.append(bar(day, code, price))
    return rows


class AllocationTests(unittest.TestCase):
    def weights(self, returns_by_code):
        rows = price_rows(returns_by_code)
        prepared = History(dataset(rows))
        return allocation.epo_weights(prepared, len(prepared.sessions) - 1, list(returns_by_code))

    def test_two_funds_match_the_closed_form(self):
        first = [0.012 if i % 3 else -0.015 for i in range(90)]
        second = [0.004 if i % 2 else -0.002 for i in range(90)]
        n = len(first)
        s1, s2 = sum(first) / n, sum(second) / n
        v1 = sum((x - s1) ** 2 for x in first) / (n - 1)
        v2 = sum((y - s2) ** 2 for y in second) / (n - 1)
        cov = 0.8 * sum((x - s1) * (y - s2) for x, y in zip(first, second)) / (n - 1)
        det = v1 * v2 - cov * cov

        def inverse(x, y):
            return (v2 * x - cov * y) / det, (v1 * y - cov * x) / det

        a1, a2 = v2 / (v1 + v2), v1 / (v1 + v2)
        q1, q2 = inverse(s1, s2)
        gamma = math.sqrt((a1 * a1 * v1 + 2 * a1 * a2 * cov + a2 * a2 * v2) / (s1 * q1 + s2 * q2))
        raw = inverse(0.8 * gamma * s1 + 0.2 * v1 * a1, 0.8 * gamma * s2 + 0.2 * v2 * a2)
        self.assertGreater(min(raw), 0)
        result = self.weights({FUND: first, OTHER: second})
        self.assertAlmostEqual(result[FUND], raw[0] / sum(raw), places=9)
        self.assertAlmostEqual(sum(result.values()), 1, places=12)

    def test_negative_weights_are_dropped_and_no_positive_weight_means_cash(self):
        up = [0.012 if i % 2 else -0.002 for i in range(80)]
        down = [-value for value in up]
        falling = [-0.02 if i % 4 < 2 else 0.005 for i in range(80)]
        self.assertEqual(self.weights({FUND: up, OTHER: falling}), {FUND: 1.0})
        self.assertEqual(self.weights({FUND: down, OTHER: falling}), {})
        self.assertEqual(allocation.epo_weights(None, 0, []), {})

    def test_short_or_flat_history_falls_back_to_equal_weights(self):
        moving = [0.01 if i % 2 else -0.004 for i in range(80)]
        equal = {FUND: 0.5, OTHER: 0.5}
        self.assertEqual(self.weights({FUND: moving, OTHER: moving[:59]}), equal)
        self.assertEqual(self.weights({FUND: moving, OTHER: [0.0] * 80}), equal)
        third = [0.02 if i % 3 else -0.01 for i in range(60)]
        self.assertNotEqual(self.weights({FUND: moving, OTHER: third}), equal)

    def test_a_suspended_day_repeats_the_last_price(self):
        rows = price_rows({FUND: [0.01, 0.02, -0.01], OTHER: [0.01, 0.01, 0.01]})
        gap = rows.pop(2)
        returns = allocation._returns(History(dataset(rows)), 3, FUND)
        self.assertIsNone(returns[0])
        self.assertEqual(returns[2], 0)
        self.assertAlmostEqual(returns[3], 1.02 * 0.99 - 1)
        self.assertEqual(gap["code"], FUND)

    def test_only_the_lookback_window_is_used(self):
        rows = price_rows({FUND: [0.01] * 9})
        with patch.object(allocation, "LOOKBACK", 4):
            self.assertEqual(len(allocation._returns(History(dataset(rows)), 9, FUND)), 4)


class TrendTests(unittest.TestCase):
    def test_trend_matches_a_least_squares_fit_and_needs_every_session(self):
        days = sessions(40)
        prices = [math.exp(0.002 * i + 0.01 * math.sin(i)) for i in range(40)]
        rows = [bar(day, price=price) for day, price in zip(days, prices)]
        prepared = History(dataset(rows))
        y = [math.log(price) for price in prices[-34:]]
        mx, my = 16.5, sum(y) / 34
        sxx, sxy = sum((x - mx) ** 2 for x in range(34)), sum((x - mx) * (v - my) for x, v in enumerate(y))
        slope = sxy / sxx
        r2 = 1 - sum((v - my - slope * (x - mx)) ** 2 for x, v in enumerate(y)) / sum((v - my) ** 2 for v in y)
        self.assertAlmostEqual(prepared.value(39, FUND, "trend34"), (math.exp(slope * 250) - 1) * r2, places=9)
        self.assertIsNone(prepared.value(32, FUND, "trend34"))
        broken = History(dataset(rows[:20] + rows[21:] + [bar(days[20], OTHER)]))
        self.assertIsNone(broken.value(39, FUND, "trend34"))

    def test_a_perfect_line_scores_its_annualized_growth_and_a_flat_one_scores_zero(self):
        days = sessions(34)
        for daily, expected in ((0.001, math.exp(0.25) - 1), (-0.001, math.exp(-0.25) - 1), (0, 0)):
            rows = [bar(day, price=math.exp(daily * i)) for i, day in enumerate(days)]
            with self.subTest(daily=daily):
                self.assertAlmostEqual(History(dataset(rows)).value(33, FUND, "trend34"), expected, places=9)


class ExecutionTests(unittest.TestCase):
    def test_opening_gap_decides_whether_an_etf_can_trade(self):
        days = sessions(4)
        for price, reasons, codes in ((1.095, ["etf_open_high"], []), (1.094, [], [FUND]),
                                      (0.905, ["etf_open_low"], []), (0.906, [], [FUND])):
            rows = [bar(days[0]), bar(days[1], price=price, preclose=1.0)]
            with self.subTest(price=price):
                result = backtest.run(dataset(rows), custom())
                self.assertEqual([item["reason"] for item in result["unfilled"]], reasons)
                self.assertEqual([trade["code"] for trade in result["trades"]], codes)

    def test_a_low_open_blocks_the_sale_and_a_high_open_does_not(self):
        days = sessions(5)
        for price, sold in ((0.9, False), (1.1, True)):
            rows = [bar(day) for day in days[:3]]
            rows[2].update(custom_signal=0)
            rows += [bar(days[3], price=price, preclose=1.0, custom_signal=0)]
            config = custom(filters=[{"key": "custom_signal", "op": ">", "value": 0}])
            with self.subTest(price=price):
                result = backtest.run(dataset(rows), config)
                self.assertEqual([t["date"] for t in result["trades"] if t["side"] == "sell"], [days[3]] if sold else [])

    def test_prices_keep_three_decimals_and_no_stamp_duty_is_charged(self):
        days = sessions(4)
        rows = [bar(days[0]), bar(days[1], price=1.234), bar(days[2], price=1.234, custom_signal=0),
                bar(days[3], price=1.234, custom_signal=0)]
        result = backtest.run(dataset(rows), custom(
            commission=0.001, filters=[{"key": "custom_signal", "op": ">", "value": 0}]))
        buy, sell = result["trades"]
        self.assertEqual((buy["price"], buy["shares"]), (1.234, 8_000))
        self.assertAlmostEqual(buy["fee"], 9.872, places=3)
        self.assertAlmostEqual(sell["fee"], 9.872, places=3)

    def test_split_and_dividend_change_the_share_count_not_the_value(self):
        days = sessions(5)
        # 1 share becomes 2 on the third day; a 0.1 dividend is paid on the fourth.
        raw = [2.0, 2.0, 1.0, 0.9, 0.9]
        rows = [bar(day, price=price, adj_open=2.0, adj_close=2.0, adj_high=2.0, adj_low=2.0)
                for day, price in zip(days, raw)]
        for row in rows:
            row["preclose"] = {2.0: 2.0, 1.0: 1.0, 0.9: 0.9}[row["close"]]
        result = backtest.run(dataset(rows), custom(capital=100_000))
        self.assertEqual(len(result["trades"]), 1)
        for point in result["curve"]:  # only the fraction of a share is lost
            self.assertAlmostEqual(point["equity"], 100_000, delta=1)
        self.assertTrue(any("份额折算或分红" in text for text in result["warnings"]))
        self.assertEqual([day["shares"] for day in result["positions"]], [50_000, 100_000, 111_111, 111_111])

    def test_share_change_snaps_to_simple_ratios_and_ignores_rounding(self):
        def row(close, adjusted):
            return {"close": close, "adj_close": adjusted}

        self.assertEqual(execution.share_change(row(3.0, 3.0), row(1.5, 3.0)), 2)
        self.assertEqual(execution.share_change(row(1.0, 1.0), row(3.0, 1.0)), 1 / 3)
        self.assertEqual(execution.share_change(row(1.234, 2.0006), row(1.244, 2.0168)), 1)
        self.assertAlmostEqual(execution.share_change(row(1.0, 1.0), row(0.98, 1.0)), 1 / 0.98)
        self.assertEqual(execution.share_change(None, row(1, 1)), 1)
        # Half of 1.001 is saved as 0.501, just inside the rounding range.
        self.assertEqual(execution.share_change(row(1.0, 0.5), row(1.001, 0.501)), 1)
        self.assertEqual(execution.share_change(row(1, None), row(1, 1)), 1)


class PositionLimitTests(unittest.TestCase):
    """Four funds, two slots. The top two change on the second day, so both old holdings should be sold."""

    codes = ["159901", "159902", "159903", "159904"]

    def run_with_low_opens(self, blocked):
        days = sessions(3)
        rows = [bar(day, code, 0.9 if i == 2 and code in blocked else 1.0, preclose=1.0,
                    custom_signal=(2 if n < 2 else 1) if i == 0 else (1 if n < 2 else 2))
                for i, day in enumerate(days) for n, code in enumerate(self.codes)]
        return days[-1], backtest.run(dataset(rows), custom(slots=2, keep=2, sizing="epo", reweight=True))

    def test_a_blocked_sale_keeps_its_slot(self):
        for blocked, bought in (([], self.codes[2:]), (self.codes[:1], self.codes[2:3]), (self.codes[:2], [])):
            with self.subTest(blocked=blocked):
                last, result = self.run_with_low_opens(blocked)
                self.assertEqual([trade["code"] for trade in result["trades"]
                                  if trade["date"] == last and trade["side"] == "buy"], bought)
                self.assertEqual({row["code"] for row in result["holdings"]}, {*blocked, *bought})
                full = [item["code"] for item in result["unfilled"] if item["reason"] == "position_limit"]
                self.assertEqual(full, [code for code in self.codes[2:] if code not in bought])


class StrategyTests(unittest.TestCase):
    def rows(self, count=80, codes=None):
        codes = codes or CODES
        returns = {code: [0.002 + 0.0004 * n + (0.004 if (i + n) % 3 else -0.006) for i in range(count - 1)]
                   for n, code in enumerate(codes)}
        return price_rows(returns)

    def test_strategy_42_ranks_by_trend_and_sizes_with_epo(self):
        rows = self.rows()
        prepared = History(dataset(rows))
        result = backtest.run(dataset(rows), {"template": 42})
        first = result["schedule"][0]
        index = prepared.sessions.index(date.fromisoformat(first["signal_date"]))
        ranked = sorted(CODES, key=lambda code: (-prepared.value(index, code, "trend34"), code))[:3]
        weights = allocation.epo_weights(prepared, index, ranked)
        trades = [trade for trade in result["trades"] if trade["date"] == first["date"]]
        self.assertEqual({round(trade["fee"] / trade["amount"], 4) for trade in trades}, {0.001})
        bought = {trade["code"]: trade["amount"] for trade in trades}
        self.assertEqual(set(bought), set(weights))
        for code, weight in weights.items():
            self.assertLessEqual(bought[code], 200_000 * weight + 0.01)
            self.assertGreater(bought[code], 200_000 * weight * 0.99)

    def test_strategy_42_waits_until_seven_funds_are_ranked(self):
        codes = CODES
        early = backtest.run(dataset(self.rows(codes=codes[:6])), {"template": 42})
        self.assertEqual(early["trades"], [])
        self.assertTrue(any("已上市的 ETF 不足 7 只" in text for text in early["warnings"]))
        returns = {code: [0.002 + (0.004 if i % 3 else -0.006) for i in range(139 if n < 6 else 60)]
                   for n, code in enumerate(codes[:7])}
        rows = price_rows(returns)
        listed = min(row["date"] for row in rows if row["code"] == codes[6])
        result = backtest.run(dataset(rows), {"template": 42})
        self.assertEqual(result["schedule"][0]["signal_date"], listed)
        result = backtest.run(dataset(rows), {"template": 42, "start": "2023-03-01"})
        self.assertGreater(result["trades"][0]["date"], listed)
        self.assertTrue(any("前 2 次调仓没有进行" in text for text in result["warnings"]))

    def test_a_suspended_fund_still_counts_as_listed(self):
        rows = self.rows(codes=CODES[:7])
        config = {"template": 42, "start": "2023-03-01"}
        self.assertEqual(backtest.run(dataset(rows), config)["trades"][0]["date"], "2023-03-01")
        halted = [row for row in rows if row["code"] != CODES[6] or not "2023-02-24" <= row["date"] <= "2023-03-02"]
        for data in (halted, [dict(row, volume=0) if row not in halted else row for row in rows]):
            result = backtest.run(dataset(data), config)
            self.assertEqual(result["trades"][0]["date"], "2023-03-01")
            self.assertFalse(any("已上市的 ETF 不足" in text for text in result["warnings"]))

    def test_funds_outside_the_pool_do_not_start_strategy_42(self):
        rows = self.rows(codes=CODES[:6])
        halted = [dict(row, volume=0) if "2023-02-28" <= row["date"] <= "2023-03-31" else row for row in rows]
        outside = [bar(row["date"], "159901", row["close"]) for row in rows if row["code"] == CODES[0]]
        result = backtest.run(dataset(halted + outside), {"template": 42, "start": "2023-03-01"})
        self.assertEqual(result["trades"], [])
        self.assertTrue(any("已上市的 ETF 不足 7 只" in text for text in result["warnings"]))

    def test_the_first_rebalance_waits_until_a_fund_can_be_ranked(self):
        # Six funds are too young to rank on 28 February, and the only old one is suspended that day.
        returns = {code: [0.002 + (0.004 if i % 3 else -0.006) for i in range(79 if n == 0 else 50)]
                   for n, code in enumerate(CODES[:7])}
        rows = [dict(row, volume=0) if row["code"] == CODES[0] and row["date"] == "2023-02-28" else row
                for row in price_rows(returns)]
        config = {"template": 42, "start": "2023-03-01"}
        result = backtest.run(dataset(rows), config)
        self.assertEqual(result["trades"][0]["date"], "2023-04-03")
        self.assertTrue(any("有 1 次调仓时没有一只 ETF 的数据够算排序" in text for text in result["warnings"]))
        with self.assertRaisesRegex(ValueError, "缺少可用因子 trend34"):
            backtest.run(dataset(rows), {**config, "end": "2023-03-20"})

    def test_a_fund_benchmark_saved_as_a_main_board_stock_still_follows_splits(self):
        days = sessions(6)
        rows = [bar(day, OTHER) for day in days]
        rows += [bar(day, board="main", benchmark_only=True, price=1.0 if i < 3 else 0.5,
                     adj_open=1.0, adj_high=1.0, adj_low=1.0, adj_close=1.0) for i, day in enumerate(days)]
        result = backtest.run(dataset(rows), custom(benchmark=FUND))
        self.assertEqual({round(point["benchmark"], 9) for point in result["curve"]}, {1.0})

    def test_the_schedule_reports_the_computed_weights(self):
        rows = self.rows()
        prepared = History(dataset(rows))
        for item in backtest.run(dataset(rows), {"template": 42})["schedule"]:
            index = prepared.sessions.index(date.fromisoformat(item["signal_date"]))
            self.assertEqual(item["weights"], allocation.epo_weights(prepared, index, list(item["weights"])))
        plain = backtest.run(dataset(rows), custom())
        self.assertTrue(all("weights" not in item for item in plain["schedule"]))

    def test_the_pool_of_strategy_42_cannot_be_changed(self):
        data = dataset(self.rows(40))
        for key, value in (("codes", [FUND]), ("min_pool", 1), ("boards", ["etf"]), ("min_age", 0),
                           ("exclude_st", False), ("filters", []), ("ranks", [])):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, f"{key} 由内置策略固定"):
                backtest.run(data, {"template": 42, key: value})
        for key, value in (("codes", [FUND]), ("min_pool", 1)):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, f"{key} 由内置策略固定"):
                backtest.run(data, custom(**{key: value}))

    def test_other_funds_and_stocks_are_ignored(self):
        rows = self.rows()
        extra = [dict(bar(row["date"], "159901", row["close"] ** 3)) for row in rows if row["code"] == FUND]
        base = backtest.run(dataset(rows), {"template": 42})
        self.assertEqual(backtest.run(dataset(rows + extra), {"template": 42})["trades"], base["trades"])

    def test_single_day_ranking_states_that_weights_need_history(self):
        rows = [{"code": code, "date": "2024-01-31", "board": "etf", "volume": 100, "age": 1, "trend34": value}
                for code, value in ((FUND, 0.4), (OTHER, 0.9), ("159915", -0.1))]
        result = screen(42, rows)
        self.assertEqual([pick["code"] for pick in result["selected"]], [OTHER, FUND])
        self.assertIn("回测", result["sizing_note"])

    def test_industries_apply_to_stocks_only(self):
        with self.assertRaisesRegex(ValueError, "industries 只适用于股票"):
            backtest.run(dataset(self.rows(40)), custom(industries=["银行"]))

    def test_settings_reject_mixed_boards_and_misplaced_epo(self):
        rows = self.rows(40)
        for config, message in (
            ({"boards": ["etf", "main"]}, "ETF 不能和股票板块放在一起"),
            ({"boards": ["main"], "sizing": "epo"}, "只适用于 ETF"),
            ({"sizing": "epo", "reweight": False}, "reweight 须为 true"),
            ({"sizing": "other"}, "sizing 须为"),
        ):
            with self.subTest(config=config), self.assertRaisesRegex(ValueError, message):
                backtest.run(dataset(rows), custom(**config))

    def test_source_links(self):
        self.assertEqual(rules.source_url({"source": "https://example.com/a", "post": None}), "https://example.com/a")
        self.assertTrue(rules.source_url(rules._catalog()[0]).startswith("https://www.vibe-quant.com/community/?post="))


class MarketTests(unittest.TestCase):
    def test_fund_events_are_sorted_and_checked(self):
        body = '/*x*/var sh512720hfq={"total":2,"data":[{"d":"2026-07-06","s":"2.0","u":"0.1"},{"d":"1900-01-01","s":"1","u":"0"}]}\n/*y*/'
        with patch.object(market, "_get", return_value=body.encode()):
            self.assertEqual(market.fund_events("sh512720"),
                             [(date(1900, 1, 1), 1, 0), (date(2026, 7, 6), 2, 0.1)])
        for broken in ("", "var x={}", '{"data":[]}', '{"data":[{"d":"2026-07-06","s":"0","u":"0"}]}',
                       '{"data":[{"d":"2026-07-06","s":"1","u":"0"},{"d":"2026-07-06","s":"2","u":"0"}]}'):
            with self.subTest(broken=broken), patch.object(market, "_get", return_value=broken.encode()), \
                    self.assertRaisesRegex(RuntimeError, "折算和分红记录格式异常"):
                market.fund_events("sh512720")

    def test_latest_snapshot_refuses_etfs(self):
        with self.assertRaisesRegex(ValueError, "ETF"):
            astock.fetch_rows([FUND], ["ret20"])


class FetchTests(unittest.TestCase):
    """A split of 1 to 2 and a dividend of 0.1 (per share after the split) in a 700-session window."""

    def setUp(self):
        self.days = [date.fromisoformat(day) for day in sessions(700, date(2024, 1, 2))]
        clock = patch.object(history, "datetime")
        clock.start().now.return_value = datetime.combine(self.days[-1], time(17))
        self.addCleanup(clock.stop)
        self.split, self.paid = self.days[300], self.days[500]
        self.events = [(date(1900, 1, 1), 1, 0), (self.split, 2, 0), (self.paid, 2, 0.2)]
        self.calls = []
        for name, value in (("daily", self.daily), ("fund_events", lambda symbol: self.events)):
            patcher = patch.object(market, name, side_effect=value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def daily(self, symbol, count, *, adjusted=False, until=None):
        self.calls.append((symbol, count, adjusted, until))
        self.assertLessEqual(count, 640)
        bars = []
        for i, day in enumerate(self.days):
            split, paid = (2 if day >= self.split else 1), (0.2 if day >= self.paid else 0)
            close = round((4 + (i % 7) * 0.02 - paid) / split, 3)
            if adjusted:  # Tencent subtracts later dividends instead of scaling
                close = round((close * split + paid - 0.2) / 2, 3)
            if until is None or day <= until:
                bars.append(market.Bar(day, close, close + 0.01, close - 0.01, 10_000, close, close * 10_000))
        return bars[-count:]

    def test_long_windows_are_paged_and_events_become_proportional_factors(self):
        data = history.fetch([FUND], 700)
        rows = data["rows"]
        self.assertEqual(len(rows), 700)
        self.assertEqual([row["date"] for row in rows], [day.isoformat() for day in self.days])
        self.assertTrue(any(until for *_, until in self.calls))
        self.assertEqual({(row["board"], row["st"]) for row in rows}, {("etf", False)})
        factor = [row["adj_close"] / row["close"] for row in rows]
        self.assertAlmostEqual(factor[299], 1, places=5)
        self.assertAlmostEqual(factor[300], 2, places=5)
        last = rows[499]["close"]
        self.assertAlmostEqual(factor[500], 2 * last / (last - 0.1), places=5)
        self.assertEqual(data["report"]["adjustment"], "etf_split_dividend_ratio")

    def test_a_missing_event_stops_the_fetch(self):
        self.events = self.events[:-1]
        with self.assertRaisesRegex(RuntimeError, "对不上腾讯前复权价"):
            history.fetch([FUND], 700)

    def test_the_check_against_the_forward_adjusted_price_allows_two_ticks(self):
        self.events = [(date(1900, 1, 1), 1, 0)]
        self.split = self.paid = self.days[-1] + timedelta(days=1)

        def shifted(symbol, count, *, adjusted=False, until=None):
            bars = FetchTests.daily(self, symbol, count, until=until)
            return [replace(b, close=round(b.close + drift, 3)) if adjusted and b.day == self.days[600] else b
                    for b in bars]

        with patch.object(market, "daily", side_effect=shifted):
            drift = 0.002
            self.assertEqual(len(history.fetch([FUND], 200)["rows"]), 200)
            drift = 0.003
            with self.assertRaisesRegex(RuntimeError, "对不上腾讯前复权价"):
                history.fetch([FUND], 200)

    def test_an_unfinished_session_does_not_shorten_the_longest_window(self):
        history.datetime.now.return_value = datetime.combine(self.days[-1], time(11))
        self.assertEqual(history.fetch([FUND], 640)["rows"][-1]["date"], self.days[-2].isoformat())

        def stock(symbol, count, *, adjusted=False, until=None):
            self.assertLessEqual(count, 640)
            days = [day for day in self.days if until is None or day <= until][-count:]
            return [market.Bar(day, 10, 11, 9, 2000, 10.5, 21_000) for day in days]

        with patch.object(market, "daily", side_effect=stock):
            rows = [row for row in history.fetch(["600519"], 640)["rows"] if row["code"] == "600519"]
        self.assertEqual((len(rows), rows[-1]["date"]), (640, self.days[-2].isoformat()))

    def test_updates_continue_the_saved_scale(self):
        longer = history.fetch([FUND], 700)
        updated = history.fetch([FUND], 150, previous=longer)
        before = {row["date"]: row["adj_close"] for row in longer["rows"]}
        for row in updated["rows"]:
            self.assertAlmostEqual(row["adj_close"], before[row["date"]], places=5)

    def test_window_limit_depends_on_the_codes(self):
        with self.assertRaisesRegex(ValueError, "120 到 640"):
            history.fetch([FUND, "600519"], 700)
        with self.assertRaisesRegex(ValueError, "120 到 3200"):
            history.fetch([FUND], 3201)


if __name__ == "__main__":
    unittest.main()
