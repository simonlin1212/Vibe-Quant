"""本机研究界面、JSON 接口和文件存储。"""

import errno
import json
import os
import re
import tempfile
import webbrowser
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

from . import APP_NAME, __version__

PACKAGE = Path(__file__).resolve().parent
MAX_REQUEST = 8 * 1024 * 1024
MAX_DATASET = 32 * 1024 * 1024
MAX_CONFIG = 256 * 1024
POST_URL = "https://www.vibe-quant.com/community/?post={}"
STATIC = {
    "/": ("index.html", "text/html"),
    "/index.html": ("index.html", "text/html"),
    "/app.js": ("app.js", "text/javascript"),
    "/messages.js": ("messages.js", "text/javascript"),
    "/i18n.js": ("i18n.js", "text/javascript"),
    "/style.css": ("style.css", "text/css"),
}
GET_PARAMETERS = {"/api/state": "dataset", "/api/data.csv": "dataset", "/api/demo": "strategy"}
POST_ROUTES = {"/api/fetch", "/api/import", "/api/strategy", "/api/backtest"}


class RequestError(ValueError):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def _json_bytes(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False).encode("utf-8")


def _invalid_number(_):
    raise ValueError("JSON 数字必须有限。")


def _json_object(payload):
    try:
        value = json.loads(payload.decode("utf-8-sig"), parse_constant=_invalid_number)
    except (ValueError, RecursionError):
        raise RequestError("请输入有效的 UTF-8 JSON 对象。") from None
    if not isinstance(value, dict):
        raise RequestError("请输入 JSON 对象。")
    return value


def _read(path, limit):
    with path.open("rb") as handle:
        payload = handle.read(limit + 1)
    if len(payload) > limit:
        raise RequestError("文件超出本机允许的大小。", 413)
    return payload


def _name(value):
    if not isinstance(value, str):
        raise RequestError("名称须为文字。")
    name = value.strip()
    if not 1 <= len(name) <= 80 or any(ord(char) < 32 for char in name):
        raise RequestError("名称须为 1 到 80 个文字或字符。")
    return name


def _configuration(value):
    if not isinstance(value, dict):
        raise RequestError("请提供 JSON 对象形式的策略配置。")
    for key in ("exclude_st", "reweight", "retry_sells"):
        if key in value and type(value[key]) is not bool:
            raise RequestError(f"配置中的 {key} 须为 true 或 false。")
    if len(_json_bytes(value)) > MAX_CONFIG:
        raise RequestError("策略配置超过 256 KB。", 413)
    return value


def _strategy_id(value):
    from . import rules

    if type(value) is not int or value not in rules.RULES:
        raise RequestError(f"策略编号须为 1 到 {len(rules.RULES)}。")
    return value


@lru_cache(maxsize=1)
def _demo_dataset():
    from . import history

    return history.demo()


def _dataset_summary(dataset):
    rows = dataset["rows"]
    dates = [row["date"] for row in rows]
    return {
        "id": dataset["id"],
        "name": dataset["name"],
        "source": dataset["source"],
        "start": min(dates, default=None),
        "end": max(dates, default=None),
        "rows": len(rows),
        "codes": sorted({row["code"] for row in rows}),
        "report": dataset["report"],
    }


class LocalStore:
    def __init__(self, home=None):
        configured = home or os.environ.get("VIBE_QUANT_HOME") or Path.home() / ".vibe-quant"
        self.home = Path(configured).expanduser().resolve()
        if self.home == PACKAGE.parent or PACKAGE.parent in self.home.parents:
            raise RequestError("请将 VIBE_QUANT_HOME 指向源码目录之外。")

    def _folder(self, kind):
        folder = self.home / kind
        if folder.is_symlink():
            raise RequestError("本机存储子目录须为普通目录。")
        return folder

    def _all(self, kind, limit):
        for path in sorted(self._folder(kind).glob("*.json")):
            if re.fullmatch(r"[0-9a-f]{32}", path.stem) and not path.is_symlink():
                yield _json_object(_read(path, limit))

    def _save(self, kind, record, limit):
        payload = _json_bytes(record)
        if len(payload) > limit:
            raise RequestError("数据超过本机存储限制。", 413)
        self.home.mkdir(parents=True, exist_ok=True, mode=0o700)
        folder = self._folder(kind)
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        destination = folder / f"{record['id']}.json"
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(dir=folder, delete=False) as handle:
                temporary = Path(handle.name)
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            temporary.replace(destination)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)

    def dataset(self, identifier):
        if identifier == "demo":
            return _demo_dataset()
        if not isinstance(identifier, str) or not re.fullmatch(r"[0-9a-f]{32}", identifier):
            raise RequestError("请选择有效的数据集编号。")
        path = self._folder("datasets") / f"{identifier}.json"
        if path.is_symlink() or not path.is_file():
            raise RequestError("找不到该数据集。", 404)
        return _json_object(_read(path, MAX_DATASET))

    def dataset_summaries(self):
        datasets = [_dataset_summary(_demo_dataset())]
        datasets.extend(_dataset_summary(item) for item in self._all("datasets", MAX_DATASET))
        return datasets

    def save_dataset(self, dataset):
        record = {**dataset, "id": uuid4().hex, "name": _name(dataset["name"])}
        summary = _dataset_summary(record)
        self._save("datasets", record, MAX_DATASET)
        return summary

    def strategies(self):
        return list(self._all("strategies", MAX_CONFIG))

    def save_strategy(self, name, config, dataset=None):
        record = {"id": uuid4().hex, "name": _name(name), "config": _configuration(config)}
        if dataset is not None:
            self.dataset(dataset)
            record["dataset"] = dataset
        self._save("strategies", record, MAX_CONFIG)
        return record


def _state(store, identifier):
    from . import astock, backtest, rules

    dataset = store.dataset(identifier)
    state = backtest.describe(dataset)
    entries = {entry["id"]: entry for entry in rules._catalog()}
    templates = []
    for item in state["templates"]:
        entry = entries[item["id"]]
        fields = rules.required(item["id"])
        unsupported = [field for field in fields if field not in astock.SUPPORTED]
        templates.append({
            **entry, **item,
            "url": POST_URL.format(entry["post"]), "required_fields": fields,
            "can_fetch": not unsupported, "unsupported_fields": unsupported,
        })
    return {
        "name": APP_NAME,
        "version": __version__,
        "datasets": store.dataset_summaries(),
        "active": _dataset_summary(dataset),
        "strategies": store.strategies(),
        "factors": state["factors"],
        "industries": state["industries"],
        "templates": templates,
    }


def _demo_screen(strategy):
    from . import rules
    from .demo import demo_rows

    sid = _strategy_id(int(strategy) if strategy and re.fullmatch(r"[0-9]{1,2}", strategy) else None)
    rows = demo_rows(rules.required(sid))
    return {**rules.screen(sid, rows, synthetic=True), "source": "synthetic", "input_rows": len(rows)}


def _post(store, route, payload):
    if route == "/api/strategy":
        return {"strategy": store.save_strategy(payload.get("name"), payload.get("config"), payload.get("dataset"))}
    if route == "/api/backtest":
        from . import backtest

        return backtest.run(store.dataset(payload.get("dataset")), _configuration(payload.get("config")))

    from . import history

    previous_id = payload.get("previous")
    previous = None if previous_id is None else store.dataset(previous_id)
    if route == "/api/import":
        csv_text = payload.get("text")
        if not isinstance(csv_text, str) or not csv_text.strip():
            raise RequestError("请提供 CSV 文本。")
        dataset = history.import_csv(csv_text, name=_name(payload.get("name", "CSV 导入")), previous=previous)
    else:
        codes, count = payload.get("codes"), payload.get("count", 360)
        if not isinstance(codes, list) or not codes or any(
            not isinstance(code, str) or not re.fullmatch(r"[0-9]{6}", code) for code in codes
        ):
            raise RequestError("请提供六位沪深 A 股代码列表。")
        if type(count) is not int or count < 1:
            raise RequestError("交易日数须为正整数。")
        dataset = history.fetch(codes, count=count, previous=previous)
    return {"dataset": store.save_dataset(dataset)}


class Handler(BaseHTTPRequestHandler):
    timeout = 15

    def log_message(self, format, *args):
        pass

    def _send(self, status, body, media_type, filename=None):
        self.send_response(status)
        self.send_header("Content-Type", f"{media_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        if filename is not None:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                         "img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, status, value):
        self._send(status, _json_bytes(value), "application/json")

    def send_error(self, code, message=None, explain=None):
        self._json(code, {"ok": False, "error": "本机接口不接受此 HTTP 请求。"})

    def _local_request(self):
        hosts = self.headers.get_all("Host", [])
        origins = self.headers.get_all("Origin", [])
        port = self.server.server_port
        if len(hosts) != 1 or hosts[0].lower() not in {f"127.0.0.1:{port}", f"localhost:{port}"}:
            raise RequestError("仅允许使用本机地址访问。", 403)
        if origins and origins != [f"http://{hosts[0].lower()}"]:
            raise RequestError("请在本机界面使用此接口。", 403)

    def _body(self):
        if self.headers.get_content_type() != "application/json" or len(self.headers.get_all("Content-Type", [])) != 1:
            raise RequestError("提交内容须为 application/json。", 415)
        lengths = self.headers.get_all("Content-Length", [])
        if self.headers.get("Transfer-Encoding") or len(lengths) != 1 or not re.fullmatch(r"[0-9]{1,12}", lengths[0]):
            raise RequestError("提交请求须包含一个有效的 Content-Length。")
        length = int(lengths[0])
        if length > MAX_REQUEST:
            raise RequestError("提交内容超过 8 MB。", 413)
        payload = self.rfile.read(length)
        if len(payload) != length:
            raise RequestError("提交内容不完整。")
        return _json_object(payload)

    def _handle(self, method):
        try:
            self._local_request()
            parts = urlsplit(self.path)
            if parts.scheme or parts.netloc or parts.fragment:
                raise RequestError("找不到请求的页面。", 404)
            if method == "GET" and parts.path in STATIC and not parts.query:
                name, media_type = STATIC[parts.path]
                asset = PACKAGE / "ui" / name
                if not asset.is_file():
                    raise RequestError("本机界面文件缺失。", 404)
                self._send(200, asset.read_bytes(), media_type)
                return
            if method == "GET" and parts.path in GET_PARAMETERS:
                parameter = GET_PARAMETERS[parts.path]
                query = (parse_qs(parts.query, keep_blank_values=True, strict_parsing=True, max_num_fields=1)
                         if parts.query else {})
                if query.keys() - {parameter}:
                    raise RequestError(f"此接口只接受 {parameter} 参数。")
                value = query.get(parameter, [None])[0]
                if parts.path == "/api/state":
                    result = _state(self.server.store, "demo" if value is None else value)
                elif parts.path == "/api/demo":
                    result = _demo_screen(value)
                else:
                    from .data_io import encode_csv

                    dataset = self.server.store.dataset(value)
                    self._send(200, encode_csv(dataset), "text/csv", filename=f"vibe-quant-{value}.csv")
                    return
            elif method == "POST" and parts.path in POST_ROUTES and not parts.query:
                result = _post(self.server.store, parts.path, self._body())
            else:
                raise RequestError("找不到请求的接口。", 404)
            self._json(200, {**result, "ok": True})
        except RequestError as error:
            self._json(error.status, {"ok": False, "error": str(error)})
        except (ValueError, RuntimeError) as error:
            self._json(422, {"ok": False, "error": f"无法完成请求。{error}"})
        except (BrokenPipeError, ConnectionResetError):
            return
        except Exception:
            self._json(500, {"ok": False, "error": "本机资料或界面暂时无法读取。"})

    def do_GET(self):
        self._handle("GET")

    def do_POST(self):
        self._handle("POST")


def create_server(port, home=None):
    store = LocalStore(home)
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.store = store
    return server


def serve(port=8765, open_browser=True):
    if not 1 <= port <= 65535:
        raise RequestError("端口必须在 1 到 65535 之间。")
    try:
        server = create_server(port)
    except OSError as error:
        if error.errno == errno.EADDRINUSE:
            raise RequestError(f"端口 {port} 已被占用，请用 --port 选择另一个端口。") from None
        raise RequestError(f"无法在 127.0.0.1 的 {port} 端口启动本机界面。") from None

    with server:
        server.store.dataset("demo")
        url = f"http://127.0.0.1:{server.server_port}/"
        print(json.dumps({"ok": True, "name": APP_NAME, "version": __version__, "url": url}), flush=True)
        if open_browser:
            try:
                webbrowser.open(url)
            except webbrowser.Error:
                pass
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


def replay(config_path=None, data=None, strategy=None):
    from . import backtest

    if strategy is not None:
        if config_path is not None:
            raise RequestError("--strategy 与 --config 只能选择一个。")
        sid = _strategy_id(strategy)
        if data is None:
            raise RequestError("指定 --strategy 时须用 --data 选择数据集编号、CSV 路径或 demo。")
        config = {"template": sid}
    else:
        config = {"template": 1} if config_path is None else _json_object(_read(config_path, MAX_CONFIG))
    selector = data
    if "config" in config:
        exported_dataset = config.get("dataset")
        config = _configuration(config["config"])
        has_dates = config.get("start") or config.get("end")
        if exported_dataset is not None and data not in (None, exported_dataset) and has_dates:
            raise RequestError("这份配置带有原数据集的日期范围。请核对日期后使用裸配置或重新导出。")
        if selector is None:
            selector = exported_dataset
    if selector is None:
        if config_path is not None:
            raise RequestError("配置未指定数据集。请使用 --data 明确选择数据集编号、CSV 路径或 demo。")
        selector = "demo"
    if not isinstance(selector, str):
        raise RequestError("数据集须使用编号或 CSV 文件路径。")
    if Path(selector).suffix.lower() == ".csv":
        from . import history

        path = Path(selector).expanduser()
        try:
            csv_text = _read(path, MAX_REQUEST).decode("utf-8-sig")
        except UnicodeError:
            raise RequestError("CSV 文件须使用 UTF-8 编码。") from None
        dataset = history.import_csv(csv_text, name=_name(path.stem))
    else:
        dataset = LocalStore().dataset(selector)
    return backtest.run(dataset, _configuration(config))
