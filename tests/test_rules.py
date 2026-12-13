import math
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from vibe_quant.rules import required, screen


def stock(number=1, **overrides):
    prefix = {"gem": "300", "star": "688"}.get(overrides.get("board"), "000")
    values = {
        "code": f"{prefix}{number:03d}", "date": "2024-01-02", "board": "main", "st": False,
        "volume": 100_000, "age": 550, "amount20": 20_000_000, "close": 10,
        "float_cap": 55, "cap": 65, "bias20": -0.01, "div_yield": 3,
        "vol500_5": 0.05, "vol20": 0.01, "vol60": 0.02, "vol120": 0.03,
        "vol240": 0.04, "vol250": 0.04, "pe": 12, "pb": 2, "roe": 10,
        "turn20": 0.6, "turn250": 0.8, "turn_lag7": 1.1, "turn_std20": 0.3,
        "ocf_margin": 0.1, "sales_yoy": 40, "profit_yoy": 40, "q_profit_yoy": 35,
        "q_sales_yoy": 35, "change": 1, "pv_corr60": -0.3, "volume15": 200_000,
        "industry": "example", "ps": 2, "pcf": 3, "assets": 100_000, "liabilities": 40_000,
        "turn_corr20": -0.5, "ret60": -0.1, "range40": 1.3, "sales_growth242": 30,
        "profit_growth242": 1100, "ocf_growth242": 25, "net_margin": 12,
        "float_shares": 0.5, "profit_ttm": 8_000, "ocf_ttm": 10_000, "gross_margin": 30,
    }
    values.update(overrides)
    return values


def codes(result):
    return [item["code"] for item in result["selected"]]


class ScreeningTests(unittest.TestCase):
    def test_all_41_execute_using_the_declared_raw_fields(self):
        for sid in range(1, 42):
            with self.subTest(sid=sid):
                fields = required(sid)
                self.assertEqual(len(fields), len(set(fields)))
                self.assertEqual("amount20" in fields, sid in range(3, 12) or sid == 18)
                rows = [
                    stock(i, board="main" if i % 2 else "gem", float_cap=110 if sid == 12 else 55,
                          vol240=i, turn_lag7=11 - i, ps=i, sales_yoy=60 - i)
                    for i in range(1, 11)
                ]
                rows = [{field: row[field] for field in fields} for row in rows]
                result = screen(sid, rows)
                self.assertEqual(result["id"], sid)
                self.assertGreater(result["eligible"], 0)
                self.assertEqual(result["selected"][0]["rank"], 1)
                self.assertTrue(all(set(row) == set(fields) for row in rows))

    def test_listing_volume_board_and_turnover_value_boundaries(self):
        rows = [
            stock(1, age=60, amount20=10_000_000, close=3.01),
            stock(2, age=59),
            stock(3, st=True),
            stock(4, volume=0),
            stock(5, amount20=9_999_999),
            stock(6, close=3),
        ]
        result = screen(4, rows)
        self.assertEqual(result["pool_size"], 2)
        self.assertEqual(codes(result), ["000001"])
        self.assertEqual(result["cash_slots"], 5)
        self.assertEqual(codes(screen(16, [stock(1), stock(2, board="gem"), stock(3, board="star")])), ["300002"])
        self.assertEqual(codes(screen(27, [stock(1, change=9), stock(2, change=8.99)])), ["000002"])
        self.assertEqual(codes(screen(24, [stock(1, age=0), stock(2, age=1)])), ["000002"])

    def test_rejects_bad_snapshot_and_missing_candidate_factors(self):
        invalid = [
            ({"code": 1}, "code"), ({"date": "20240102"}, "YYYY-MM-DD"),
            ({"date": "9999-12-31"}, "future"), ({"board": "other"}, "board"),
            ({"age": True}, "age"), ({"age": -1}, "age"), ({"st": 0}, "st"),
            ({"volume": -1}, "volume"), ({"cap": True}, "cap"),
            ({"cap": float("nan")}, "cap"), ({"cap": float("inf")}, "cap"),
        ]
        for overrides, error in invalid:
            with self.subTest(overrides=overrides), self.assertRaisesRegex(ValueError, error):
                screen(2, [stock(**overrides)])
        no_cap = stock()
        del no_cap["cap"]
        with self.assertRaisesRegex(ValueError, "000001: cap"):
            screen(2, [no_cap])
        self.assertEqual(screen(2, [dict(no_cap, st=True)])["eligible"], 0)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            screen(2, [stock(), stock()])
        with self.assertRaisesRegex(ValueError, "same date"):
            screen(2, [stock(1), stock(2, date="2024-01-03")])
        with self.assertRaisesRegex(ValueError, "strategy id"):
            required(True)
        with self.assertRaisesRegex(ValueError, "strategy id"):
            screen(42, [])
        with self.assertRaisesRegex(ValueError, "held codes"):
            screen(2, [], held=["000001", "000001"])

    def test_empty_snapshot_and_fully_excluded_pool(self):
        for rows in ([], [stock(st=True)]):
            with self.subTest(rows=rows):
                result = screen(29, rows, held=["000009"])
                self.assertEqual(result["date"], "2024-01-02" if rows else None)
                self.assertEqual(result["eligible"], 0)
                self.assertEqual(result["cash_slots"], 20)
                self.assertEqual(result["dropped_held"], ["000009"])

    def test_weekend_and_today_before_close_cannot_be_screened(self):
        cutoff = datetime(2024, 1, 2, 15, 31, tzinfo=timezone(timedelta(hours=8)))
        with patch("vibe_quant.rules.datetime") as clock:
            clock.now.return_value = cutoff - timedelta(seconds=1)
            with self.assertRaisesRegex(ValueError, "15:31"):
                screen(2, [stock()])
            clock.now.return_value = cutoff
            self.assertEqual(codes(screen(2, [stock()])), ["000001"])
        for weekend in ("2024-01-06", "2024-01-07"):
            with self.subTest(weekend=weekend), self.assertRaisesRegex(ValueError, "weekend"):
                screen(2, [stock(date=weekend)])

    def test_real_board_must_match_supported_a_share_code(self):
        rows = [stock(1, code="600519"), stock(2, board="gem"), stock(3, board="star")]
        self.assertEqual(codes(screen(2, rows)), ["300002", "600519", "688003"])
        with self.assertRaisesRegex(ValueError, "board must be main"):
            screen(2, [stock(code="600519", board="gem", st=True)])
        with self.assertRaisesRegex(ValueError, "830000"):
            screen(2, [stock(code="830000")])
        with self.assertRaisesRegex(ValueError, "830000"):
            screen(2, [], held=["830000"])

    def test_synthetic_mode_requires_a_separate_code_namespace(self):
        synthetic = stock(code="990001", board="gem")
        result = screen(16, [synthetic], held=["990001"], synthetic=True)
        self.assertEqual(codes(result), ["990001"])
        self.assertTrue(result["selected"][0]["retained"])
        with self.assertRaisesRegex(ValueError, "synthetic=True"):
            screen(2, [synthetic])
        with self.assertRaisesRegex(ValueError, "synthetic=True"):
            screen(2, [stock()], held=["990001"])
        with self.assertRaisesRegex(ValueError, "99 prefix"):
            screen(2, [synthetic, stock(st=True)], synthetic=True)
        with self.assertRaisesRegex(ValueError, "99 prefix"):
            screen(2, [synthetic], held=["000001"], synthetic=True)
        with self.assertRaisesRegex(ValueError, "synthetic must be a boolean"):
            screen(2, [synthetic], synthetic=1)

    def test_prices_and_caps_in_rankings_must_be_positive(self):
        for sid, field, value in ((1, "float_cap", 0), (2, "cap", -1), (8, "float_cap", 0), (27, "close", -1)):
            for synthetic in (False, True):
                with self.subTest(sid=sid, synthetic=synthetic):
                    row = stock(code="990001" if synthetic else "000001", **{field: value})
                    with self.assertRaisesRegex(ValueError, f"{field} must be positive"):
                        screen(sid, [row], synthetic=synthetic)

    def test_holds_within_keep_window_before_filling_empty_slots(self):
        rows = [stock(i, float_cap=i) for i in range(13, 0, -1)]
        result = screen(4, rows, held=["000013", "000012", "000014", "000011"])
        self.assertEqual([item["rank"] for item in result["selected"]], [1, 2, 3, 4, 11, 12])
        self.assertEqual([item["retained"] for item in result["selected"]], [False] * 4 + [True] * 2)
        self.assertEqual(result["dropped_held"], ["000013", "000014"])
        self.assertEqual(result["cash_slots"], 0)
        self.assertFalse(result["reweight"])
        self.assertTrue(screen(12, [])["reweight"])

    def test_preliminary_rankings_apply_before_final_factor(self):
        rows = [stock(i, float_cap=min(i, 8), bias20=-i) for i in range(9, 0, -1)]
        result = screen(1, rows)
        self.assertEqual(result["eligible"], 8)
        self.assertEqual(codes(result), ["000008", "000007", "000006", "000005"])
        self.assertEqual(result["selected"][0]["factors"]["shortlist_float_cap_rank"], 8)

        for sid, limit in ((15, 100), (23, 300)):
            with self.subTest(sid=sid):
                rows = [stock(i, div_yield=limit + 2 - i, cap=-i + limit + 2, vol250=1 / i)
                        for i in range(1, limit + 2)]
                rows.append(stock(limit + 2, div_yield=0, cap=0.1, vol250=0.0))
                result = screen(sid, rows)
                self.assertEqual(result["eligible"], limit)
                self.assertEqual(result["selected"][0]["code"], f"{limit:06d}")

    def test_composite_preferences_average_ties_and_break_final_ties_by_code(self):
        rows = [stock(4, float_cap=60, close=9), stock(3, float_cap=55, close=6),
                stock(2, float_cap=55, close=7), stock(1, float_cap=50, close=8)]
        result = screen(8, rows)
        self.assertEqual(codes(result), ["000003", "000001", "000002", "000004"])
        self.assertEqual(result["selected"][0]["factors"]["float_cap_preferred_pct"], 0.625)
        self.assertEqual(result["selected"][0]["score"], 0.8125)
        self.assertEqual(codes(screen(8, [rows[2], rows[3]])), ["000001", "000002"])

    def test_market_percentiles_and_z_scores_use_the_entire_eligible_universe(self):
        turns = (10, 9, 7, 8, 6, 5, 4, 3, 2, 1)
        rows = [stock(i, vol240=i, turn_lag7=turns[i - 1], volume15=i * 100,
                      vol60=0.25, vol120=11 - i) for i in range(1, 11)]
        rows.append(stock(11, st=True, vol240=0, turn_lag7=11, volume15=999_999))
        result = screen(29, rows)
        self.assertEqual(result["pool_size"], 10)
        self.assertEqual(codes(result), ["000003", "000002", "000001"])
        best = result["selected"][0]
        self.assertEqual(best["factors"]["market_vol240_pct"], 0.3)
        self.assertEqual(best["factors"]["market_turn_lag7_pct"], 0.7)
        self.assertEqual(best["factors"]["market_vol60_z"], 0.0)
        self.assertAlmostEqual(best["score"], 2 * (3 - 5.5) / math.sqrt(8.25))

    def test_industry_percentile_uses_peers_before_profit_filter(self):
        rows = [stock(i, industry="A", ps=i, sales_yoy=60 - i, profit_yoy=0 if i == 1 else 1)
                for i in range(1, 8)]
        rows += [stock(10 + i, industry="B", ps=100 + i, sales_yoy=60 - i) for i in range(1, 7)]
        rows += [stock(20 + i, industry="C", ps=i, sales_yoy=60 - i) for i in range(1, 6)]
        result = screen(31, rows)
        self.assertEqual(codes(result), ["000011"])
        self.assertEqual(result["selected"][0]["factors"]["industry_ps_pct"], 1 / 6)
        self.assertEqual(result["selected"][0]["factors"]["industry_sales_yoy_pct"], 1)
        with self.assertRaisesRegex(ValueError, "industry"):
            screen(31, [stock(industry=" ")])

    def test_valuation_ratios_and_published_strict_or_inclusive_filters(self):
        rows = [stock(1, pe=10, profit_yoy=100), stock(2, pe=40, profit_yoy=20),
                stock(3, pe=40.01, profit_yoy=20), stock(4, roe=6), stock(5, profit_yoy=1)]
        self.assertEqual(codes(screen(19, rows)), ["000001", "000002"])
        self.assertEqual(codes(screen(18, [stock(1, close=4, profit_yoy=0, sales_yoy=0),
                                           stock(2, div_yield=0), stock(3, ocf_margin=0)])), ["000001"])
        result = screen(32, [stock(1, pcf=-2), stock(2, pcf=4)])
        self.assertEqual(codes(result), ["000002", "000001"])
        self.assertEqual(result["selected"][0]["factors"]["cash_yield"], 0.25)
        with self.assertRaisesRegex(ValueError, "invalid pcf"):
            screen(32, [stock(pcf=0)])
        result = screen(34, [stock(1, assets=0), stock(2, assets=100, liabilities=40)])
        self.assertEqual(result["selected"][0]["factors"]["leverage"], 0.4)

    def test_long_horizon_growth_leverage_and_price_boundaries(self):
        self.assertEqual(codes(screen(39, [stock(1), stock(2, float_shares=1), stock(3, close=20),
                                           stock(4, sales_growth242=10), stock(5, net_margin=5)])), ["000001"])
        rows = [stock(1, float_cap=5), stock(2, float_cap=60), stock(3, float_cap=60.01),
                stock(4, profit_growth242=1000), stock(5, ocf_growth242=10)]
        self.assertEqual(codes(screen(40, rows)), ["000001", "000002"])
        result = screen(41, [stock(1), stock(2, close=30, assets=0)])
        self.assertEqual(codes(result), ["000001"])
        factors = result["selected"][0]["factors"]
        self.assertEqual(factors["profit_assets"], 0.08)
        self.assertEqual(factors["ocf_assets"], 0.1)
        self.assertEqual(factors["leverage"], 0.4)
        with self.assertRaisesRegex(ValueError, "invalid assets"):
            screen(41, [stock(assets=0)])


if __name__ == "__main__":
    unittest.main()
