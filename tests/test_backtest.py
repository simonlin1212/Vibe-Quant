import unittest
from datetime import date, timedelta

from vibe_quant import backtest, history
from vibe_quant.indicators import History


A, B = "600001", "000001"
TUESDAY, WEDNESDAY, THURSDAY, FRIDAY, MONDAY = (
    "2024-01-02", "2024-01-03", "2024-01-04", "2024-01-05", "2024-01-08",
)


def bar(day, code=A, price=10.0, **overrides):
    row = {
        "code": code, "date": day, "board": "main", "age": 500, "st": False,
        "open": price, "high": price, "low": price, "close": price,
        "adj_open": price, "adj_close": price, "volume": 100_000,
        "custom_signal": 1, "preclose": price,
    }
    row.update(overrides)
    return row


def dataset(rows):
    return {"id": "history_test", "name": "历史测试", "source": "import", "rows": rows}


def custom(**overrides):
    config = {
        "slots": 1, "keep": 1, "frequency": "daily", "capital": 10_000,
        "commission": 0, "min_fee": 0, "stamp": 0, "slippage": 0,
        "ranks": [{"key": "custom_signal", "direction": "desc", "weight": 1}],
    }
    config.update(overrides)
    return config


class BacktestTests(unittest.TestCase):
    def test_previous_close_ranking_and_execution_ignore_later_prices(self):
        days = [TUESDAY, WEDNESDAY, THURSDAY, FRIDAY, MONDAY, "2024-01-09"]
        rows = [bar(day, code, price=price, preclose=10) for i, day in enumerate(days[:5])
                for code, price in ((A, 12 - i * 0.5), (B, 8 + i * 0.5))]
        rows += [bar(days[-1], code) for code in (A, B)]
        config = custom(start=days[-1], end=days[-1], ranks=[{"key": "bias5", "direction": "asc"}])
        result = backtest.run(dataset(rows), config)
        future_rows = [{**row, "close": 500, "adj_close": 500, "high": 500} if row["date"] == days[-1]
                       else row for row in rows]
        altered = backtest.run(dataset(future_rows), config)
        self.assertEqual(result["trades"], altered["trades"])
        self.assertEqual(result["trades"][0]["signal_date"], MONDAY)
        self.assertEqual(result["trades"][0]["date"], days[-1])
        self.assertEqual(result["trades"][0]["code"], A)
        self.assertEqual(result["trades"][0]["price"], 10)
        self.assertEqual(result["curve"][0]["nav"], 1)

    def test_signal_schedule_starts_inside_period_and_crosses_boundaries(self):
        days = ["2024-01-30", "2024-01-31", "2024-02-01", "2024-02-02", "2024-02-05", "2024-02-06"]
        data = dataset([bar(day) for day in days])
        for frequency, expected in (("weekly", [days[1], days[4]]), ("monthly", [days[1], days[2]]),
                                    (2, [days[1], days[3], days[5]])):
            with self.subTest(frequency=frequency):
                result = backtest.run(data, custom(start=days[1], frequency=frequency))
                self.assertEqual([entry["date"] for entry in result["schedule"]], expected)
                self.assertEqual(result["schedule"][0]["signal_date"], days[0])

    def test_market_calendar_retains_empty_execution_and_signal_sessions(self):
        data = dataset([bar(day) for day in (TUESDAY, THURSDAY, FRIDAY)])
        data["calendar"] = [WEDNESDAY, THURSDAY]
        result = backtest.run(data, custom(start=WEDNESDAY))
        self.assertEqual([point["date"] for point in result["curve"]], [TUESDAY, WEDNESDAY, THURSDAY, FRIDAY])
        self.assertEqual(result["schedule"][1], {"date": THURSDAY, "signal_date": WEDNESDAY})
        self.assertEqual([(trade["date"], trade["signal_date"]) for trade in result["trades"]], [(FRIDAY, THURSDAY)])
        self.assertEqual(result["unfilled"][0]["reason"], "missing_bar")
        self.assertTrue(any("信号日缺" in message for message in result["warnings"]))

        data = dataset([bar(day) for day in (TUESDAY, WEDNESDAY, FRIDAY, MONDAY, "2024-01-09")])
        data["calendar"] = [THURSDAY]
        panel = History(data)
        self.assertEqual(len(panel.sessions), 6)
        self.assertIsNone(panel.value(5, A, "bias5"))

    def test_keep_window_and_next_session_sale_enforce_t_plus_one(self):
        rows = [bar(TUESDAY, A, custom_signal=2), bar(TUESDAY, B),
                bar(WEDNESDAY, A), bar(WEDNESDAY, B, custom_signal=2),
                bar(THURSDAY, A), bar(THURSDAY, B, custom_signal=2)]
        retained = backtest.run(dataset(rows), custom(keep=2))
        self.assertEqual([(t["date"], t["side"], t["code"]) for t in retained["trades"]], [(WEDNESDAY, "buy", A)])
        rotated = backtest.run(dataset(rows), custom())
        self.assertEqual([(t["date"], t["side"], t["code"]) for t in rotated["trades"]], [
            (WEDNESDAY, "buy", A), (THURSDAY, "sell", A), (THURSDAY, "buy", B),
        ])

    def test_filters_weights_and_extra_factors_apply_together(self):
        first = [bar(TUESDAY, A, custom_signal=2, custom_cost=8),
                 bar(TUESDAY, B, custom_signal=1, custom_cost=2),
                 bar(TUESDAY, "000002", custom_signal=5, custom_cost=20)]
        rows = first + [{**row, "date": WEDNESDAY} for row in first]
        result = backtest.run(dataset(rows), custom(
            filters=[{"key": "custom_cost", "op": "<", "value": 10}, {"key": "close", "op": ">=", "value": 10}],
            ranks=[{"key": "custom_signal", "direction": "desc", "weight": 1},
                   {"key": "custom_cost", "direction": "asc", "weight": 2}],
        ))
        self.assertEqual(result["trades"][0]["code"], B)

    def test_reweight_only_moves_retained_positions_when_enabled(self):
        rows = [bar(day, code) for day in (TUESDAY, WEDNESDAY) for code in (A, B)]
        rows.extend((bar(THURSDAY, A, price=12), bar(THURSDAY, B, price=8)))
        baseline = backtest.run(dataset(rows), custom(capital=20_000, slots=2, keep=2))
        weighted = backtest.run(dataset(rows), custom(capital=20_000, slots=2, keep=2, reweight=True))
        self.assertEqual(len(baseline["trades"]), 2)
        self.assertEqual([(t["side"], t["code"], t["shares"]) for t in weighted["trades"][2:]], [
            ("sell", A, 100), ("buy", B, 100),
        ])
        self.assertEqual(weighted["curve"][-1]["cash"], 400)

    def test_fees_slippage_integer_lots_and_cash_reconcile(self):
        rows = [bar(TUESDAY, A, custom_signal=2), bar(TUESDAY, B),
                bar(WEDNESDAY, A), bar(WEDNESDAY, B, custom_signal=2),
                bar(THURSDAY, A), bar(THURSDAY, B)]
        result = backtest.run(dataset(rows), custom(commission=0.0003, min_fee=5, stamp=0.0005, slippage=0.001))
        self.assertEqual([(t["shares"], t["price"], t["fee"]) for t in result["trades"]], [
            (900, 10.01, 5.0), (900, 9.99, 9.5), (900, 10.01, 5.0),
        ])
        self.assertEqual(result["summary"]["fees"], 19.5)
        self.assertEqual(result["summary"]["final"], 9953.5)
        self.assertEqual(result["curve"][-1]["cash"], 953.5)
        self.assertEqual(result["holdings"][0]["shares"], 900)
        self.assertAlmostEqual(result["monthly"][0]["return"], -0.00465)
        self.assertTrue(all(point["cash"] >= 0 for point in result["curve"]))

    def test_affordable_shares_use_fee_and_market_lot(self):
        rows = [bar(TUESDAY), bar(WEDNESDAY)]
        result = backtest.run(dataset(rows), custom(min_fee=5))
        self.assertEqual(result["trades"][0]["shares"], 900)
        self.assertEqual(result["unfilled"][0]["reason"], "insufficient_cash")
        self.assertEqual(result["unfilled"][0]["requested_shares"], 1000)
        self.assertEqual(result["curve"][-1]["cash"], 995)
        star = [bar(day, "688001", board="star") for day in (TUESDAY, WEDNESDAY)]
        result = backtest.run(dataset(star), custom(capital=2055, min_fee=5))
        self.assertEqual(result["trades"][0]["shares"], 205)
        self.assertEqual(result["curve"][-1]["cash"], 0)

    def test_missing_or_suspended_holding_blocks_replacement_and_carries_mark(self):
        first = [bar(TUESDAY, A, custom_signal=2), bar(TUESDAY, B)]
        second = [bar(WEDNESDAY, A), bar(WEDNESDAY, B, custom_signal=2)]
        for unavailable, expected in (([], "missing_bar"), ([bar(THURSDAY, A, volume=0)], "no_trade")):
            with self.subTest(reason=expected):
                result = backtest.run(dataset(first + second + unavailable + [bar(THURSDAY, B)]), custom())
                self.assertEqual(len(result["trades"]), 1)
                self.assertEqual([entry["reason"] for entry in result["unfilled"]], [expected, "position_limit"])
                self.assertEqual(result["holdings"][0]["code"], A)
                self.assertTrue(any("估值结转" in message for message in result["warnings"]))

    def test_limits_and_missing_open_prevent_fills(self):
        for updates, reason in (({"open": 11, "limit_up": 11, "limit_down": 9}, "limit_up"),
                                ({"open": None}, "missing_open"),
                                ({"preclose": None, "adj_open": 11}, "adjustment_reference_missing")):
            with self.subTest(reason=reason):
                data = dataset([bar(TUESDAY), bar(WEDNESDAY, **updates)])
                result = backtest.run(data, custom())
                self.assertEqual(result["trades"], [])
                self.assertEqual(result["unfilled"][0]["reason"], reason)
        rows = [bar(TUESDAY, A, custom_signal=2), bar(TUESDAY, B),
                bar(WEDNESDAY, A), bar(WEDNESDAY, B, custom_signal=2),
                bar(THURSDAY, A, open=9, limit_down=9, limit_up=11), bar(THURSDAY, B)]
        result = backtest.run(dataset(rows), custom())
        self.assertEqual(result["unfilled"][0]["reason"], "limit_down")

    def test_adjusted_close_vetoes_stale_limit_reference_without_adjusted_open(self):
        prior = bar(TUESDAY, price=10, adj_close=9.5)
        current = bar(WEDNESDAY, price=9.5, open=10.45, high=10.45, preclose=None, adj_open=None)
        for reference, reason in ((None, "adjustment_reference_missing"), (9.5, "limit_up")):
            with self.subTest(reference=reference):
                data = dataset([prior, {**current, "preclose": reference}])
                result = backtest.run(data, custom())
                self.assertEqual(result["trades"], [])
                self.assertEqual(result["unfilled"][0]["reason"], reason)

    def test_small_dividend_without_reference_never_fills_at_the_limit(self):
        # 10.00 minus a 0.02 dividend: the real reference is 9.98 and the real limit is 10.98.
        prior = bar(TUESDAY, price=10)
        base = bar(WEDNESDAY, price=10.98, preclose=None, adj_open=10.98 * 10 / 9.98, adj_close=10.98 * 10 / 9.98)
        for updates in ({}, {"preclose": 9.98}, {"limit_up": 10.98, "limit_down": 8.98}):
            with self.subTest(updates=updates):
                result = backtest.run(dataset([prior, {**base, **updates}]), custom())
                self.assertEqual(result["trades"], [])
                self.assertEqual(result["unfilled"][0]["reason"], "limit_up")
        ordinary = {**base, "open": 10.5, "adj_open": 10.5 * 10 / 9.98}
        self.assertEqual(backtest.run(dataset([prior, ordinary]), custom())["trades"][0]["price"], 10.5)

    def test_rounded_adjusted_prices_do_not_hide_a_limit_open(self):
        # The real reference is 9.98 (limit 10.98). Adjusted prices published with two decimals make it look like 9.99.
        prior = bar(TUESDAY, price=10, adj_open=5.02, adj_close=5.02)
        row = bar(WEDNESDAY, price=10.98, preclose=None, adj_open=5.52, adj_close=5.52)
        result = backtest.run(dataset([prior, row]), custom())
        self.assertEqual((result["trades"], result["unfilled"][0]["reason"]), ([], "limit_up"))

    def test_mixed_decimal_places_keep_the_tighter_limit(self):
        # One day is published with two decimals, the other with six. The real limits are 72.34 and 24.13.
        for close, opening, old, new, slippage, reason in ((65.83, 72.34, 17.29, 19.016243, 0, "limit_up"),
                                                           (22.22, 24.43, 8.049561, 8.85, 0, "limit_up"),
                                                           (21.96, 24.13, 6.96, 7.650114, 0.0005, "limit_up"),
                                                           (50.77, 55.64, 24.489799, 26.91, 0.001, "slippage_limit")):
            with self.subTest(opening=opening):
                prior = bar(TUESDAY, price=close, adj_open=old, adj_close=old)
                row = bar(WEDNESDAY, price=opening, preclose=None, adj_open=new, adj_close=new)
                result = backtest.run(dataset([prior, row]), custom(capital=100_000, slippage=slippage))
                self.assertEqual((result["trades"], result["unfilled"][0]["reason"]), ([], reason))

    def test_slippage_cannot_cross_the_tighter_estimated_limit(self):
        # A 0.09 dividend on 49.99: the real reference is 49.90, the real limit 54.89, the naive limit 54.99.
        prior = bar(TUESDAY, price=49.99)
        scale = 49.99 / 49.90
        row = bar(WEDNESDAY, price=54.88, preclose=None, adj_open=54.88 * scale, adj_close=54.88 * scale)
        result = backtest.run(dataset([prior, row]), custom(slippage=0.0005))
        self.assertEqual((result["trades"], result["unfilled"][0]["reason"]), ([], "slippage_limit"))

    def test_equal_weighted_ranks_fall_back_to_code_order(self):
        # The first two stocks share the total 2 x rank + rank = 17. Rounded decimals used to put the second one ahead.
        first = [7, 5, 1, 2, 3, 4, 6]
        second = [3, 7, 1, 2, 4, 5, 6]
        rows = [bar(day, f"60000{i + 1}", custom_signal=a, custom_cost=b) for day in (TUESDAY, WEDNESDAY)
                for i, (a, b) in enumerate(zip(first, second))]
        result = backtest.run(dataset(rows), custom(slots=7, keep=7, capital=100_000, ranks=[
            {"key": "custom_signal", "direction": "desc", "weight": 2}, {"key": "custom_cost", "direction": "desc", "weight": 1}]))
        bought = [trade["code"] for trade in result["trades"]]
        self.assertLess(bought.index("600001"), bought.index("600002"))

    def test_rebalance_is_skipped_when_the_selected_boards_have_no_bars(self):
        growth = "300001"
        rows = [bar(day, A) for day in (TUESDAY, WEDNESDAY, FRIDAY)]
        rows += [bar(day, growth, board="gem") for day in (TUESDAY, WEDNESDAY, THURSDAY, FRIDAY)]
        result = backtest.run(dataset(rows), custom(boards=["main"]))
        self.assertEqual([trade["side"] for trade in result["trades"]], ["buy"])
        self.assertIn("信号日缺整个股票池行情，跳过该次调仓。", result["warnings"])
        halted = bar(THURSDAY, "600002", volume=0)   # a suspended stock's empty record is not market data
        result = backtest.run(dataset(rows + [halted]), custom(boards=["main"]))
        self.assertEqual([trade["side"] for trade in result["trades"]], ["buy"])

    def test_default_start_uses_prefilled_factors_without_skipping_later_gaps(self):
        beginning = date(2024, 1, 2)
        days = [beginning + timedelta(days=i) for i in range(140)]
        days = [day.isoformat() for day in days if day.weekday() < 5]
        rows = [bar(day, age=20 + i, vol500_5=0.03) for i, day in enumerate(days)]
        config = custom(ranks=[{"key": "vol500_5", "direction": "asc"}])
        report = backtest.run(dataset(rows), config)
        self.assertEqual(len(report["schedule"]), 99)
        self.assertEqual(report["start"], days[1])
        self.assertEqual((report["dataset"], report["source"]), ("history_test", "import"))

        leading_gap = [{**row, "vol500_5": None} if i < 3 else row for i, row in enumerate(rows)]
        self.assertEqual(backtest.run(dataset(leading_gap), config)["start"], days[4])
        middle_gap = [{**row, "vol500_5": None} if i == 50 else row for i, row in enumerate(rows)]
        with self.assertRaisesRegex(ValueError, f"{days[50]}.*vol500_5"):
            backtest.run(dataset(middle_gap), config)

        unknown_st = [{**leading_gap[0], "st": None}, *leading_gap[1:]]
        with self.assertRaisesRegex(ValueError, "ST 状态"):
            backtest.run(dataset(unknown_st), config)
        with self.assertRaisesRegex(ValueError, "exclude_st.*布尔"):
            backtest.run(dataset(rows), {**config, "exclude_st": None})

    def test_insufficient_window_missing_factor_and_unknown_st_are_explicit(self):
        data = dataset([bar(TUESDAY), bar(WEDNESDAY)])
        with self.assertRaisesRegex(ValueError, "首个执行日"):
            backtest.run(data, custom(start=TUESDAY))
        with self.assertRaisesRegex(ValueError, "bias20.*20 个"):
            backtest.run(data, custom(ranks=[{"key": "bias20", "direction": "asc"}]))
        with self.assertRaisesRegex(ValueError, "pe"):
            backtest.run(data, custom(filters=[{"key": "pe", "op": ">", "value": 0}]))
        unknown = dataset([bar(TUESDAY, st=None), bar(WEDNESDAY, st=None)])
        with self.assertRaisesRegex(ValueError, "ST 状态"):
            backtest.run(unknown, custom())
        self.assertEqual(len(backtest.run(unknown, custom(exclude_st=False))["trades"]), 1)

    def test_rolling_windows_respect_calendar_gaps_and_real_amount(self):
        days = (TUESDAY, WEDNESDAY, THURSDAY, FRIDAY, MONDAY)
        rows = [bar(day, B, amount=20) for day in days] + [bar(day, A) for day in days if day != WEDNESDAY]
        panel = History(dataset(rows))
        self.assertIsNone(panel.value(4, A, "bias5"))
        self.assertEqual(panel.value(4, B, "bias5"), 0.0)
        self.assertIsNone(panel.value(4, A, "amount5"))
        self.assertEqual(panel.value(4, B, "amount5"), 20.0)

    def test_equal_pool_and_optional_index_benchmark(self):
        rows = [bar(TUESDAY, A), bar(TUESDAY, B),
                bar(WEDNESDAY, A, close=11, adj_close=11), bar(WEDNESDAY, B),
                bar(THURSDAY, A, close=12.1, adj_close=12.1),
                bar(WEDNESDAY, "399001", price=100, close=101, adj_close=101, benchmark_only=True),
                bar(THURSDAY, "399001", price=101, close=102, adj_close=102, benchmark_only=True)]
        result = backtest.run(dataset(rows), custom())
        self.assertEqual(result["curve"][0]["benchmark"], 1)
        self.assertAlmostEqual(result["curve"][1]["benchmark"], 1.05)
        self.assertAlmostEqual(result["curve"][2]["benchmark"], 1.1025)
        custom_index = backtest.run(dataset(rows), custom(benchmark="399001"))
        self.assertAlmostEqual(custom_index["summary"]["benchmark_return"], 0.02)
        self.assertTrue(all(position["code"] != "399001" for position in custom_index["positions"]))

    def test_portfolio_and_baselines_use_same_raw_price_during_adjustment(self):
        rows = [bar(TUESDAY), bar(WEDNESDAY), bar(THURSDAY, price=8, adj_close=10)]
        for benchmark in ("equal", A):
            with self.subTest(benchmark=benchmark):
                result = backtest.run(dataset(rows), custom(benchmark=benchmark))
                self.assertAlmostEqual(result["curve"][-1]["nav"], 0.8)
                self.assertAlmostEqual(result["curve"][-1]["benchmark"], 0.8)
                self.assertTrue(any("分红和送转" in message for message in result["warnings"]))

    def test_describe_and_template_1_on_full_demo(self):
        data = history.demo()
        description = backtest.describe(data)
        self.assertGreaterEqual(len(description["factors"]), 30)
        self.assertEqual(len(description["templates"]), 41)
        self.assertTrue(description["templates"][0]["available"])
        report = backtest.run(data, {"template": 1})
        self.assertGreater(report["summary"]["trade_count"], 0)
        self.assertEqual(report["curve"][0]["nav"], 1)
        self.assertTrue(all(trade["signal_date"] < trade["date"] for trade in report["trades"]))


if __name__ == "__main__":
    unittest.main()
