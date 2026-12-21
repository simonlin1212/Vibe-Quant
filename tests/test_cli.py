import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from vibe_quant import __main__ as cli

ROOT = Path(__file__).resolve().parents[1]


class CliTest(unittest.TestCase):
    def invoke(self, *args):
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = cli.main(list(args))
        if code == 0:
            self.assertEqual(stderr.getvalue(), "")
            result = json.loads(stdout.getvalue())
            self.assertTrue(result["ok"])
        else:
            self.assertEqual(stdout.getvalue(), "")
            result = json.loads(stderr.getvalue())
            self.assertFalse(result["ok"])
        return code, result

    def test_module_outputs_utf8(self):
        process = subprocess.run(
            [sys.executable, "-B", "-m", "vibe_quant", "show", "1"],
            cwd=ROOT,
            env={**os.environ, "PYTHONIOENCODING": "ascii"},
            capture_output=True,
            check=True,
        )
        result = json.loads(process.stdout.decode("utf-8"))
        self.assertEqual(result["strategy"]["title"], "小盘均线回归")
        self.assertIn("bias20", result["required_fields"])
        self.assertEqual(process.stderr, b"")

    def test_strategy_list_reports_fetch_capability(self):
        code, result = self.invoke("list")
        self.assertEqual(code, 0)
        entries = result["strategies"]
        self.assertEqual([entry["id"] for entry in entries], list(range(1, 43)))
        self.assertTrue(entries[0]["can_fetch"])
        for entry in entries:
            source = "https://www.joinquant.com/post/" if entry["id"] == 42 else "https://www.vibe-quant.com/community/?post="
            self.assertTrue(entry["url"].startswith(source))
            self.assertEqual(entry["can_fetch"], not entry["unsupported_fields"])

    def test_every_public_strategy_runs_on_synthetic_data(self):
        for sid in range(1, 43):
            with self.subTest(strategy=sid):
                code, result = self.invoke("demo", str(sid))
                self.assertEqual(code, 0)
                self.assertEqual(result["data_source"], "synthetic")
                self.assertTrue(result["selected"])
                self.assertTrue(all(item["code"].startswith("99") for item in result["selected"]))

    def test_exported_demo_can_be_run_and_keep_a_holding(self):
        _, demo = self.invoke("demo", "1", "--rows")
        self.assertEqual([item["code"] for item in demo["selected"]], ["990001", "990004", "990007", "990002"])
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rows.json"
            path.write_text(json.dumps(demo, ensure_ascii=False), encoding="utf-8")
            code, result = self.invoke("run", "1", "--input", str(path), "--held", "990003")
            self.assertEqual(code, 0)
            self.assertEqual(result["data_source"], "synthetic")
            self.assertTrue(any(item["code"] == "990003" and item["retained"] for item in result["selected"]))

            code, result = self.invoke("run", "1", "--input", str(path), "--held", "600519")
            self.assertNotEqual(code, 0)
            self.assertIn("数据来源", result["error"])

            path.write_text(json.dumps(demo["rows"]), encoding="utf-8")
            code, result = self.invoke("run", "1", "--input", str(path))
            self.assertNotEqual(code, 0)
            self.assertIn("synthetic", result["error"])

            demo["rows"][0]["code"] = "600519"
            path.write_text(json.dumps(demo), encoding="utf-8")
            code, result = self.invoke("run", "1", "--input", str(path))
            self.assertNotEqual(code, 0)
            self.assertIn("数据来源", result["error"])

    def test_missing_required_input_field_is_an_error(self):
        row = cli.demo_rows(cli.rules.required(1))[0]
        row["code"] = "600519"
        row.pop("bias20")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rows.json"
            path.write_text(json.dumps([row]), encoding="utf-8")
            code, result = self.invoke("run", "1", "--input", str(path))
        self.assertNotEqual(code, 0)
        self.assertIn("bias20", result["error"])

    def test_fetch_forwards_required_fields_and_keeps_leading_zero(self):
        expected_codes = ["600519", "000001", "600036"]
        expected_fields = cli.rules.required(1)
        rows = cli.demo_rows(expected_fields)[:3]
        for row, code in zip(rows, expected_codes):
            row["code"] = code
            row["board"] = "main"
        with patch.object(cli.astock, "fetch_rows", autospec=True, return_value=rows) as fetch_rows:
            code, result = self.invoke("fetch", "1", "--codes", "600519,000001,600036")
        self.assertEqual(code, 0)
        self.assertEqual(result["rows"], rows)
        self.assertEqual(result["data_source"], "public_data")
        self.assertEqual(len(result["selected"]), 3)
        self.assertEqual(result["cash_slots"], 1)
        fetch_rows.assert_called_once_with(expected_codes, expected_fields, policy=cli._catalog()[0])

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rows.json"
            path.write_text(json.dumps(rows), encoding="utf-8")
            code, rerun = self.invoke("run", "1", "--input", str(path))
            self.assertEqual(code, 0)
            self.assertEqual(rerun["data_source"], "user_input")
            self.assertEqual(rerun["selected"], result["selected"])

            wrong_board = {**rows[1], "board": "gem"}
            path.write_text(json.dumps([wrong_board]), encoding="utf-8")
            code, invalid = self.invoke("run", "1", "--input", str(path))
            self.assertNotEqual(code, 0)
            self.assertIn("000001", invalid["error"])

        new_stock = {field: rows[2][field] for field in ("code", "date", "board", "st", "volume", "age")}
        new_stock["age"] = 2
        with patch.object(cli.astock, "fetch_rows", return_value=[*rows[:2], new_stock]):
            code, result = self.invoke("fetch", "1", "--codes", "600519,000001,600036")
        self.assertEqual(code, 0)
        self.assertEqual({item["code"] for item in result["selected"]}, {"000001", "600519"})

        with patch.object(cli.astock, "fetch_rows", return_value=rows[:2]):
            code, result = self.invoke("fetch", "1", "--codes", "600519,000001,600036")
        self.assertNotEqual(code, 0)
        self.assertIn("股票代码与请求不一致", result["error"])

    def test_fetch_marks_local_archives_without_exposing_path(self):
        fields = cli.rules.required(4)
        self.assertIn("amount20", fields)
        row = {**cli.demo_rows(fields)[0], "code": "600519"}
        directory = "/private/configured-tdx-archives"
        with patch.dict(os.environ, {"VIBE_QUANT_TDX_DIR": directory}):
            with patch.object(cli.astock, "fetch_rows", return_value=[row]):
                code, result = self.invoke("fetch", "4", "--codes", "600519")
        self.assertEqual(code, 0)
        self.assertEqual(result["data_source"], "public_data_with_local_archives")
        self.assertNotIn(directory, json.dumps(result))

    def test_fetch_without_any_eligible_rows_does_not_claim_local_archives(self):
        row = {"code": "600519", "date": "2025-06-30", "board": "main", "st": False, "volume": 100, "age": 2}
        with patch.dict(os.environ, {"VIBE_QUANT_TDX_DIR": "/private/configured-tdx-archives"}):
            with patch.object(cli.astock, "fetch_rows", return_value=[row]):
                code, result = self.invoke("fetch", "4", "--codes", "600519")
        self.assertEqual(code, 0)
        self.assertEqual(result["eligible"], 0)
        self.assertEqual(result["rows"], [row])
        self.assertEqual(result["data_source"], "public_data")

    def test_unsupported_fetch_exits_before_requesting_data(self):
        with patch.object(cli.astock, "SUPPORTED", set()), patch.object(cli.astock, "fetch_rows") as fetch_rows:
            code, result = self.invoke("fetch", "1", "--codes", "600519")
        self.assertNotEqual(code, 0)
        self.assertIn("bias20", result["unsupported_fields"])
        self.assertIn("A-Stock-Data", result["error"])
        self.assertIn("docs/data.md", result["error"])
        fetch_rows.assert_not_called()

    def test_review_uses_first_three_days_as_the_baseline(self):
        code, result = self.invoke("review", "100,120,80,160")
        self.assertEqual(code, 0)
        self.assertEqual(result["previous_three_day_average"], 100)
        self.assertEqual(result["volume_ratio"], 1.6)

    def test_metrics_report_return_and_drawdown_positions(self):
        code, result = self.invoke("metrics", "1,1.2,0.9,1.1")
        self.assertEqual(code, 0)
        self.assertAlmostEqual(result["cumulative_return"], 0.1)
        self.assertAlmostEqual(result["max_drawdown"], 0.25)
        self.assertEqual((result["peak_position"], result["trough_position"]), (2, 3))

    def test_invalid_arguments_and_series_use_stderr_json(self):
        for args in (("show", "43"), ("fetch", "1"), ("review", "0,0,0,100"), ("metrics", "1,nan")):
            with self.subTest(args=args):
                code, result = self.invoke(*args)
                self.assertNotEqual(code, 0)
                self.assertTrue(result["error"])
