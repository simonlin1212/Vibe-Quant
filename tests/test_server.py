import csv
import io
import json
import os
import re
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import vibe_quant
from vibe_quant import astock, history, rules, server
from vibe_quant.demo import demo_rows


class CatalogTest(unittest.TestCase):
    def test_community_history_matches_each_published_card(self):
        entries = rules._catalog()
        self.assertEqual([entry["id"] for entry in entries], list(range(1, 43)))
        self.assertEqual(len({rules.source_url(entry) for entry in entries}), 42)
        for entry in entries:
            sid = entry["id"]
            with self.subTest(sid=sid):
                card = (server.PACKAGE.parent / "strategies" / f"VQ{sid:02d}.md").read_text(encoding="utf-8")
                self.assertIn(f"\n# VQ{sid:02d} · {entry['title']}\n", card)
                self.assertIn(f"]({rules.source_url(entry)})", card.splitlines()[0])
                section = card.split("## 公开历史回测\n", 1)[1].split("\n## ", 1)[0]
                parts = re.findall(r"^\| (全区间|研究段|验证段|留出段) \| (.+?) \| (.+?%) \| (.+?%) \|$", section, re.M)
                names = ["全区间", "研究段", "验证段", "留出段"]
                if sid == 42:  # 13 只 ETF 在研究段大多还没上市，只有两段；折扣说明要和成绩写在一起
                    names.remove("研究段")
                self.assertEqual([name for name, *_ in parts], names)
                periods = [{"name": name, "range": span, "annual": annual, "drawdown": drawdown}
                           for name, span, annual, drawdown in parts]
                expected = {"periods": periods}
                if sid == 42:
                    expected |= {"checks": "", "notes": re.findall(r"^- (.+)$", section, re.M)}
                    self.assertGreaterEqual(len(expected["notes"]), 5)
                else:
                    expected["checks"] = next(line for line in section.splitlines()
                                              if line.startswith("同时跑赢两只对照 ETF · "))
                self.assertEqual(entry["community"], expected)


class ServerTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.home = Path(directory.name)
        demo_rows = [{"date": "2025-01-06", "code": "990001"}]
        real_rows = [{"date": "2025-01-07", "code": "000001"}]
        demo = {"id": "demo", "name": "合成示例", "source": "synthetic", "rows": demo_rows, "report": {}}
        imported = {"id": "source", "name": "我的数据", "source": "import", "rows": real_rows,
                    "report": {"duplicate_rows": 2}}
        fetched = {**imported, "source": "astock"}
        self.history = history
        for name, value in (("demo", demo), ("fetch", fetched), ("import_csv", imported)):
            patcher = patch.object(history, name, return_value=value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.backtest = SimpleNamespace(
            describe=Mock(return_value={"factors": [], "industries": ["示例制造"], "templates": [{"id": 1, "available": True, "missing": []}]}),
            run=Mock(return_value={"nav": [1, 1.1]}),
        )
        patcher = patch.object(vibe_quant, "backtest", self.backtest, create=True)
        patcher.start()
        self.addCleanup(patcher.stop)
        server._demo_dataset.cache_clear()
        self.addCleanup(server._demo_dataset.cache_clear)

        self.httpd = server.create_server(0, self.home)
        self.port = self.httpd.server_port
        thread = threading.Thread(target=self.httpd.serve_forever, kwargs={"poll_interval": 0.01})
        thread.start()
        self.addCleanup(self.httpd.server_close)
        self.addCleanup(thread.join, 3)
        self.addCleanup(self.httpd.shutdown)

    def raw_request(self, method, route, body=None, headers=None):
        headers = dict(headers or {})
        if isinstance(body, dict):
            headers["Content-Type"] = "application/json"
            body = json.dumps(body, ensure_ascii=False).encode("utf-8")
        connection = HTTPConnection("127.0.0.1", self.port, timeout=3)
        try:
            connection.request(method, route, body=body, headers=headers)
            reply = connection.getresponse()
            return reply.status, dict(reply.getheaders()), reply.read()
        finally:
            connection.close()

    def request(self, method, route, body=None, headers=None):
        status, response_headers, payload = self.raw_request(method, route, body, headers)
        self.assertIn("application/json", response_headers["Content-Type"])
        return status, json.loads(payload.decode("utf-8"))

    def test_workbench_serves_all_languages_offline(self):
        status, _, content = self.raw_request("GET", "/")
        self.assertEqual(status, 200)
        page = content.decode("utf-8")
        self.assertIn("<title>Vibe-Quant</title>", page)
        self.assertIn("<span>Vibe-Quant</span>", page)
        picker = page.split('<select id="language"', 1)[1].split("</select>", 1)[0]
        self.assertEqual(re.findall(r'<option value="(\w+)"', picker), ["zh", "en", "ko"])
        scripts = re.findall(r'<script src="([^"]+)" defer>', page)
        self.assertEqual(scripts, ["/messages.js", "/i18n.js", "/app.js"])
        for script in scripts:
            with self.subTest(script=script):
                status, headers, body = self.raw_request("GET", script)
                self.assertEqual(status, 200)
                self.assertIn("javascript", headers["Content-Type"])
                self.assertTrue(body)

    def test_state_uses_cached_demo_and_public_catalog(self):
        catalog = rules._catalog()
        self.backtest.describe.return_value["templates"] = [
            {"id": entry["id"], "available": entry["id"] != 1, "missing": ["st"] if entry["id"] == 1 else []}
            for entry in catalog
        ]
        self.assertEqual(self.httpd.server_address[0], "127.0.0.1")
        status, state = self.request("GET", "/api/state?dataset=demo")
        self.assertEqual(status, 200)
        self.assertEqual((state["name"], state["version"]), ("vibe-quant", "V1.4"))
        self.assertEqual(state["active"], state["datasets"][0])
        self.assertEqual(state["industries"], ["示例制造"])
        self.assertEqual(state["active"]["start"], "2025-01-06")
        self.assertEqual(state["active"]["codes"], ["990001"])
        self.assertEqual(state["templates"][0]["title"], "小盘均线回归")
        self.assertEqual(state["templates"][0]["slots"], 4)
        self.assertFalse(state["templates"][0]["available"])
        self.assertEqual(state["templates"][0]["missing"], ["st"])
        self.assertTrue(state["templates"][0]["can_fetch"])
        self.assertTrue(state["templates"][-1]["available"])
        self.assertFalse(state["templates"][-1]["can_fetch"])
        self.assertEqual(len(state["templates"]), 42)
        for template, entry in zip(state["templates"], catalog):
            self.assertEqual(template["id"], entry["id"])
            self.assertEqual(template["community"], entry["community"])
            self.assertEqual(template["url"], rules.source_url(entry))
            fields = rules.required(entry["id"])
            self.assertEqual(template["required_fields"], fields)
            unsupported = [field for field in fields if field not in astock.SUPPORTED]
            self.assertEqual(template["unsupported_fields"], unsupported)
            self.assertEqual(template["can_fetch"], not unsupported)
        self.assertEqual(self.request("GET", "/api/state")[0], 200)
        self.history.demo.assert_called_once()

    def test_demo_route_returns_same_snapshot_as_single_day_screen(self):
        rows = demo_rows(rules.required(27))
        expected = rules.screen(27, rows, synthetic=True)
        status, reply = self.request("GET", "/api/demo?strategy=27")
        self.assertEqual(status, 200, reply)
        self.assertEqual(reply, {**expected, "source": "synthetic", "input_rows": len(rows), "ok": True})
        for route in ("/api/demo", "/api/demo?strategy=0", "/api/demo?strategy=43"):
            self.assertEqual(self.request("GET", route)[0], 400)
        self.history.demo.assert_not_called()

    def test_csv_download_uses_saved_cleaned_dataset(self):
        clean = {
            "code": "000001", "date": "2025-01-07", "board": "main", "st": False, "age": 200,
            "open": 10, "high": 12, "low": 9, "close": 11, "adj_close": 11, "volume": 1000,
        }
        self.history.import_csv.return_value["rows"] = [clean]
        _, outcome = self.request("POST", "/api/import", {"text": "code,date\n000001,2025-01-07"})
        identifier = outcome["dataset"]["id"]
        status, headers, payload = self.raw_request("GET", f"/api/data.csv?dataset={identifier}")
        self.assertEqual(status, 200, payload)
        self.assertEqual(headers["Content-Type"], "text/csv; charset=utf-8")
        self.assertEqual(headers["Content-Disposition"], f'attachment; filename="vibe-quant-{identifier}.csv"')
        rows = list(csv.DictReader(io.StringIO(payload.decode("utf-8-sig"))))
        self.assertEqual([(row["code"], row["date"], row["board"]) for row in rows], [("000001", "2025-01-07", "main")])
        self.assertEqual(headers["Content-Length"], str(len(payload)))
        self.assertEqual(self.request("GET", "/api/data.csv")[0], 400)
        self.assertEqual(self.request("GET", "/api/data.csv?dataset=../local")[0], 400)
        self.assertEqual(self.request("GET", f"/api/data.csv?dataset={'c' * 32}")[0], 404)

    def test_imports_and_strategies_persist_and_previous_is_passed(self):
        status, outcome = self.request("POST", "/api/import", {"text": "code,date\n000001,2025-01-07", "name": "我的数据"})
        self.assertEqual(status, 200, outcome)
        summary = outcome["dataset"]
        self.assertEqual(summary["codes"], ["000001"])
        self.assertEqual(summary["report"], {"duplicate_rows": 2})
        identifier = summary["id"]

        status, outcome = self.request("POST", "/api/fetch", {"codes": ["000001"], "count": 360, "previous": identifier})
        self.assertEqual(status, 200, outcome)
        reloaded = server.LocalStore(self.home).dataset(identifier)
        self.history.fetch.assert_called_once_with(["000001"], count=360, previous=reloaded)
        self.assertNotEqual(outcome["dataset"]["id"], identifier)

        config = {"template": 1, "capital": 100_000, "filters": [{"key": "close", "op": ">", "value": 4}]}
        status, outcome = self.request("POST", "/api/strategy", {"name": "筛选测试", "config": config})
        self.assertEqual(status, 200, outcome)
        self.assertEqual(outcome["strategy"]["config"], config)
        state = self.request("GET", f"/api/state?dataset={identifier}")[1]
        self.assertEqual(state["active"], summary)
        self.assertEqual(len(state["datasets"]), 3)
        self.assertEqual(state["strategies"], server.LocalStore(self.home).strategies())
        self.assertEqual(state["strategies"], [outcome["strategy"]])
        self.assertNotIn("dataset", outcome["strategy"])

        status, outcome = self.request("POST", "/api/strategy", {"name": "原数据策略", "dataset": identifier, "config": config})
        self.assertEqual(status, 200, outcome)
        self.assertEqual(outcome["strategy"]["dataset"], identifier)
        self.assertIn(outcome["strategy"], server.LocalStore(self.home).strategies())
        status, invalid = self.request("POST", "/api/strategy", {"name": "缺数据策略", "dataset": "c" * 32, "config": config})
        self.assertEqual(status, 404, invalid)

    def test_same_engine_receives_http_and_exported_cli_configuration(self):
        config = {"template": 1, "start": "2025-01-06", "end": "2025-02-06"}
        status, reply = self.request("POST", "/api/backtest", {"dataset": "demo", "config": config},
                                     headers={"Origin": f"http://127.0.0.1:{self.port}"})
        self.assertEqual(status, 200, reply)
        path = self.home / "configuration.json"
        path.write_text(json.dumps({"dataset": "demo", "config": config}), encoding="utf-8")
        with patch.dict(os.environ, {"VIBE_QUANT_HOME": str(self.home)}):
            self.assertEqual(server.replay(path), {"nav": reply["nav"]})
            with self.assertRaisesRegex(ValueError, "原数据集的日期"):
                server.replay(path, "b" * 32)
            self.assertEqual(server.replay(data="demo"), {"nav": reply["nav"]})
        demo = self.history.demo.return_value
        self.assertEqual([call.args for call in self.backtest.run.call_args_list],
                         [(demo, config), (demo, config), (demo, {"template": 1})])

    def test_bare_configuration_requires_an_explicit_dataset(self):
        config = {"template": 0, "exclude_st": False}
        path = self.home / "configuration.json"
        path.write_text(json.dumps(config), encoding="utf-8")
        with patch.dict(os.environ, {"VIBE_QUANT_HOME": str(self.home)}):
            with self.assertRaisesRegex(ValueError, "--data"):
                server.replay(path)
            self.backtest.run.assert_not_called()
            self.assertEqual(server.replay(path, "demo"), {"nav": [1, 1.1]})
            self.assertEqual(server.replay(), {"nav": [1, 1.1]})
        demo = self.history.demo.return_value
        self.assertEqual([call.args for call in self.backtest.run.call_args_list], [(demo, config), (demo, {"template": 1})])

    def test_numbered_replay_requires_explicit_data_and_accepts_each_selector(self):
        config = self.home / "config.json"
        with self.assertRaisesRegex(ValueError, "--strategy.*--config"):
            server.replay(config, data="demo", strategy=1)
        with self.assertRaisesRegex(ValueError, "--data"):
            server.replay(strategy=1)
        for number in (0, 43, True, "1"):
            with self.subTest(number=number), self.assertRaisesRegex(ValueError, "1 到 42"):
                server.replay(data="demo", strategy=number)
        self.backtest.run.assert_not_called()

        saved = self.httpd.store.save_dataset(self.history.import_csv.return_value)
        csv_path = self.home / "daily.csv"
        csv_text = "code,date\n000001,2025-01-07\n"
        csv_path.write_text(csv_text, encoding="utf-8")
        with patch.dict(os.environ, {"VIBE_QUANT_HOME": str(self.home)}):
            self.assertEqual(server.replay(data="demo", strategy=3), {"nav": [1, 1.1]})
            server.replay(data=saved["id"], strategy=25)
            server.replay(data=str(csv_path), strategy=41)
        self.history.import_csv.assert_called_once_with(csv_text, name="daily")
        self.assertEqual([call.args for call in self.backtest.run.call_args_list], [
            (self.history.demo.return_value, {"template": 3}),
            (self.httpd.store.dataset(saved["id"]), {"template": 25}),
            (self.history.import_csv.return_value, {"template": 41}),
        ])

    def test_configuration_boolean_values_are_strict(self):
        for key in ("exclude_st", "reweight", "retry_sells"):
            for value in (None, "false", 0):
                with self.subTest(key=key, value=value):
                    status, reply = self.request("POST", "/api/backtest", {"dataset": "demo", "config": {key: value}})
                    self.assertEqual(status, 400)
                    self.assertIn(key, reply["error"])
        self.backtest.run.assert_not_called()

    def test_host_origin_json_size_and_routes_are_enforced(self):
        requests = (
            (403, "GET", "/api/state", None, {"Host": "other.example"}),
            (403, "POST", "/api/backtest", {"dataset": "demo", "config": {}}, {"Origin": "https://other.example"}),
            (404, "GET", "/../catalog.json", None, {}),
            (404, "POST", "/api/unknown", {}, {}),
            (415, "POST", "/api/import", "a,b", {"Content-Type": "text/csv"}),
            (413, "POST", "/api/import", b"", {"Content-Type": "application/json", "Content-Length": str(server.MAX_REQUEST + 1)}),
            (400, "POST", "/api/strategy", {"name": "x" * 81, "config": {}}, {}),
            (400, "GET", "/api/state?dataset=../local", None, {}),
        )
        for expected, method, route, body, headers in requests:
            with self.subTest(expected=expected, route=route):
                status, reply = self.request(method, route, body, headers)
                self.assertEqual(status, expected)
                self.assertFalse(reply["ok"])
                self.assertTrue(reply["error"])
        self.history.demo.assert_not_called()
        self.history.import_csv.assert_not_called()
        self.backtest.run.assert_not_called()

    def test_occupied_port_reports_how_to_start(self):
        with self.assertRaisesRegex(ValueError, "已被占用.*--port"):
            server.serve(self.port, open_browser=False)
