import codecs
import csv
import io
import json
import os
import tempfile
import unittest
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from vibe_quant import history, server
from vibe_quant.__main__ import _write_new_csv, main
from vibe_quant.data_io import encode_csv


CSV = ("code,date,open,high,low,close,adj_close,volume,st,pe,industry,custom_score\n"
       "000001,2022-05-09,10,12,9,11,22,2000,false,-12.5,银行,0.25\n"
       "000001,2022-05-10,11,12,10,10.5,21,3000,,8,银行,-0.1\n")


class CsvExportTests(unittest.TestCase):
    def test_real_bars_round_trip_with_leading_zeroes_and_missing_fields(self):
        source = history.import_csv(CSV)
        payload = encode_csv(source)
        self.assertTrue(payload.startswith(codecs.BOM_UTF8))
        self.assertIn(b"\r\n000001,", payload)
        reopened = history.import_csv(payload.decode("utf-8-sig"))
        self.assertEqual(reopened["rows"], source["rows"])

    def test_spreadsheet_text_is_treated_as_literal_and_numeric_signs_survive(self):
        dataset = history.import_csv(CSV)
        dataset["rows"][0]["industry"] = " ＝1+1"
        dataset["rows"][1]["industry"] = "\t@示例"
        dataset["rows"][1]["private_extra"] = "=1+1"
        rows = list(csv.DictReader(io.StringIO(encode_csv(dataset).decode("utf-8-sig"))))
        self.assertEqual([row["industry"] for row in rows], ["' ＝1+1", "'\t@示例"])
        self.assertEqual([row["pe"] for row in rows], ["-12.5", "8.0"])
        self.assertNotIn("private_extra", rows[1])

    def test_synthetic_csv_cannot_be_imported_as_real_data(self):
        dataset = history.import_csv(CSV)
        dataset["source"] = "synthetic"
        with self.assertRaisesRegex(ValueError, "分别导出"):
            encode_csv(dataset)
        for row in dataset["rows"]:
            row["code"] = "990001"
        with self.assertRaisesRegex(ValueError, "99 开头"):
            history.import_csv(encode_csv(dataset).decode("utf-8-sig"))


class DataCommandTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        root = Path(self.directory.name)
        self.home = root / "data"
        self.quotes = root / "quotes.csv"
        self.quotes.write_text(CSV, encoding="utf-8-sig")
        self.options = patch.dict(os.environ, {"VIBE_QUANT_HOME": str(self.home)})
        self.options.start()
        self.addCleanup(self.options.stop)

    def command(self, *args, expected_status=0):
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            status = main(list(args))
        self.assertEqual(status, expected_status, stderr.getvalue())
        return json.loads(stderr.getvalue() if status else stdout.getvalue())

    def test_import_and_export_preserve_local_versions_and_do_not_overwrite(self):
        with patch.object(history, "fetch") as fetch:
            original = self.command("data", "import", "--file", str(self.quotes))["dataset"]
            patch_file = self.quotes.with_name("supplement.csv")
            patch_file.write_text("code,date,custom_extra\n000001,2022-05-10,0.4\n", encoding="utf-8")
            newer = self.command("data", "import", "--file", str(patch_file),
                                 "--previous", original["id"])["dataset"]
        fetch.assert_not_called()
        self.assertNotEqual(original["id"], newer["id"])
        self.assertEqual(newer["report"]["updated_rows"], 1)
        self.assertNotIn("custom_extra", server.LocalStore().dataset(original["id"])["rows"][1])
        listed = self.command("data", "list")["datasets"]
        self.assertEqual({row["id"] for row in listed}, {"demo", original["id"], newer["id"]})
        target = self.quotes.with_name("exported.csv")
        command = "data", "export", "--dataset", newer["id"], "--out", str(target)
        exported = self.command(*command)
        before = target.read_bytes()
        self.assertEqual(exported["bytes"], len(before))
        self.assertEqual(exported["dataset"]["id"], newer["id"])
        self.assertIn("已存在", self.command(*command, expected_status=2)["error"])
        self.assertEqual(target.read_bytes(), before)

    def test_export_write_interruption_never_exposes_a_partial_destination(self):
        target = self.quotes.with_name("interrupted.csv")
        payload = b"code,date\r\n000001,2022-05-10\r\n"
        files_before = set(target.parent.iterdir())

        @contextmanager
        def interrupted_writer(**options):
            with tempfile.NamedTemporaryFile(**options) as handle:
                write = handle.write

                def partial_write(contents):
                    write(contents[:8])
                    handle.flush()
                    self.assertFalse(target.exists())
                    raise OSError("模拟写入中断")

                with patch.object(handle, "write", side_effect=partial_write):
                    yield handle

        with patch("vibe_quant.__main__.NamedTemporaryFile", side_effect=interrupted_writer):
            with self.assertRaisesRegex(OSError, "模拟写入中断"):
                _write_new_csv(target, payload)
        self.assertEqual(set(target.parent.iterdir()), files_before)
        _write_new_csv(target, payload)
        with self.assertRaisesRegex(ValueError, "已存在"):
            _write_new_csv(target, b"replacement")
        self.assertEqual(target.read_bytes(), payload)
        self.assertEqual(set(target.parent.iterdir()), files_before | {target})

    def test_fetch_passes_codes_count_and_previous_to_public_adapter(self):
        old = self.command("data", "import", "--file", str(self.quotes))["dataset"]
        returned = {**history.import_csv(CSV), "source": "astock"}
        with patch.object(history, "fetch", return_value=returned) as fetch:
            new = self.command("data", "fetch", "--codes", "000001", "--count", "360",
                               "--previous", old["id"])["dataset"]
        fetch.assert_called_once_with(["000001"], count=360, previous=server.LocalStore().dataset(old["id"]))
        self.assertNotEqual(new["id"], old["id"])
        self.assertEqual(new["source"], "astock")

    def test_template_selection_and_config_are_mutually_exclusive(self):
        with patch.object(server, "replay", return_value={"selected": True}) as replay:
            self.assertTrue(self.command("backtest", "--strategy", "12", "--data", "demo")["selected"])
        replay.assert_called_once_with(None, data="demo", strategy=12)
        result = self.command("backtest", "--strategy", "12", "--config", "sample.json", expected_status=2)
        self.assertIn("命令参数有误", result["error"])


if __name__ == "__main__":
    unittest.main()
