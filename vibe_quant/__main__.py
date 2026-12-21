"""vibe-quant 的命令行入口。"""

import argparse
import errno
import json
import os
import re
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

from . import APP_NAME, __version__, astock, rules
from .demo import SYNTHETIC_PREFIX, demo_rows
from .metrics import nav_metrics, volume_review

CATALOG = Path(__file__).with_name("catalog.json")
SCOPE = "范围仅限输入的证券篮子，排名和分位以篮子为基准。单日模拟研究，实际交易执行数为 0。"
DEMO_SCOPE = "使用纯合成篮子演示单日筛选。排名和分位以合成篮子为基准，实际交易执行数为 0。"


class InputError(ValueError):
    """可附带结构化信息的命令行错误。"""

    def __init__(self, message, **details):
        super().__init__(message)
        self.details = details


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise InputError(f"命令参数有误。{message}")


def _parser():
    parser = Parser(prog="python3 -m vibe_quant", description="公开 A 股策略规则与单日筛选")
    parser.add_argument("--version", action="version", version=f"{APP_NAME} {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list", help="列出公开策略及自动取数能力")
    for command, help_text in (
        ("show", "查看单条策略规则和字段"),
        ("demo", "用合成篮子演示"),
        ("fetch", "为指定股票篮子获取所需公开数据"),
        ("run", "用输入文件中的股票篮子做单日筛选"),
    ):
        subparser = commands.add_parser(command, help=help_text)
        subparser.add_argument("sid", type=int, help="策略编号")
        if command == "demo":
            subparser.add_argument("--rows", action="store_true", help="附上可供 run 使用的合成输入")
        if command == "fetch":
            subparser.add_argument("--codes", required=True, help="逗号分隔的六位 A 股代码")
        if command == "run":
            subparser.add_argument("--input", type=Path, required=True, help="UTF-8 JSON 文件路径")
            subparser.add_argument("--held", help="逗号分隔的已持有代码")
    review = commands.add_parser("review", help="演示第四日成交量相对前三日均量的倍数")
    review.add_argument("values", help="按时间顺序输入四个成交量，以逗号分隔")
    metrics = commands.add_parser("metrics", help="计算累计收益率和最大回撤")
    metrics.add_argument("values", help="按时间顺序输入净值，以逗号分隔")
    ui = commands.add_parser("ui", help="启动本机研究界面")
    ui.add_argument("--port", type=int, default=8765, help="本机端口，默认 8765")
    ui.add_argument("--no-browser", action="store_true", help="启动后由用户打开浏览器")
    backtest = commands.add_parser("backtest", help="按本地历史数据复算策略")
    selection = backtest.add_mutually_exclusive_group()
    selection.add_argument("--config", type=Path, help="界面导出的配置或裸策略 JSON")
    selection.add_argument("--strategy", type=int, help="内置策略编号，1 到 42")
    backtest.add_argument("--data", help="demo、已有数据集编号或 UTF-8 CSV 路径。裸配置须指定。")
    data = commands.add_parser("data", help="管理本机日线数据集")
    data_commands = data.add_subparsers(dest="data_command", required=True)
    data_commands.add_parser("list", help="列出合成示例和本机数据集摘要")
    load = data_commands.add_parser("fetch", help="拉取自选 A 股或 ETF 日线并保存为新版本")
    load.add_argument("--codes", required=True, help="逗号分隔的六位 A 股或 ETF 代码")
    load.add_argument("--count", type=int, default=360, help="历史窗口，120 到 640 个交易日。全是 ETF 时最多 3200")
    load.add_argument("--previous", help="用于增量更新的旧数据集编号")
    ingest = data_commands.add_parser("import", help="导入本机 CSV 并保存为新版本")
    ingest.add_argument("--file", type=Path, required=True, help="UTF-8 CSV 文件路径")
    ingest.add_argument("--previous", help="补充已有行情或因子的旧数据集编号")
    export = data_commands.add_parser("export", help="将数据集行情写入新 CSV")
    export.add_argument("--dataset", required=True, help="数据集编号或 demo")
    export.add_argument("--out", required=True, type=Path, help="新 CSV 文件路径")
    return parser


def _catalog():
    return json.loads(CATALOG.read_text(encoding="utf-8"))


def _summary(entry, fields):
    unsupported = [field for field in fields if field not in astock.SUPPORTED]
    return {
        "id": entry["id"],
        "title": entry["title"],
        "url": rules.source_url(entry),
        "can_fetch": not unsupported,
        "unsupported_fields": unsupported,
    }


def _codes(values, label, synthetic=False):
    if any(not isinstance(code, str) or not re.fullmatch(r"[0-9]{6}", code) for code in values):
        raise InputError(f"{label}须为六位数字字符串，并保留原有的前导零。")
    if any(code.startswith(SYNTHETIC_PREFIX) != synthetic for code in values):
        raise InputError(f"{label}与数据来源不一致。99 开头的代码仅用于带 synthetic 标记的合成输入。")
    if len(set(values)) != len(values):
        raise InputError(f"{label}存在重复代码。")
    return values


def _read_input(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError as error:
        raise InputError(f"无法读取输入文件。{error}") from None
    except (UnicodeError, json.JSONDecodeError):
        raise InputError("输入文件必须是有效的 UTF-8 JSON。") from None

    synthetic = isinstance(data, dict) and data.get("data_source") == "synthetic"
    rows = data.get("rows") if isinstance(data, dict) else data
    if not isinstance(rows, list) or not rows or any(not isinstance(row, dict) for row in rows):
        raise InputError("输入必须是非空数据行数组，或带有 rows 数组的 JSON 对象。")
    _codes([row.get("code") for row in rows], "输入代码", synthetic)
    return rows, synthetic


def _screen(strategy, rows, held=(), *, data_source):
    synthetic = data_source == "synthetic"
    result = rules.screen(strategy["id"], rows, held=held, synthetic=synthetic)
    return {
        **result,
        "strategy": strategy,
        "data_source": data_source,
        "scope": DEMO_SCOPE if synthetic else SCOPE,
        "input_rows": len(rows),
    }


def _write_new_csv(path, payload):
    temporary = None
    unsupported = "当前文件系统不支持此方式保存 CSV。请选择其他本机目录。"
    try:
        with NamedTemporaryFile(mode="wb", dir=path.parent, prefix=".vibe-quant-csv-", delete=False) as handle:
            temporary = Path(handle.name)
            if handle.write(payload) != len(payload):
                raise OSError("CSV 未写入完整。")
            handle.flush()
            os.fsync(handle.fileno())
        try:
            os.link(temporary, path)
        except FileExistsError:
            raise InputError("输出文件已存在。请指定新的 CSV 文件路径。") from None
        except (AttributeError, NotImplementedError) as error:
            raise InputError(unsupported) from error
        except OSError as error:
            if (errno.errorcode.get(error.errno) in {"ENOSYS", "ENOTSUP", "EOPNOTSUPP", "EXDEV", "EPERM"}
                    or getattr(error, "winerror", None) in {1, 50}):
                raise InputError(unsupported) from error
            raise
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _data(args):
    from . import history
    from .server import MAX_DATASET, LocalStore, _dataset_summary, _read

    store = LocalStore()
    action = args.data_command
    if action == "list":
        return {"datasets": store.dataset_summaries()}
    if action == "export":
        from .data_io import encode_csv

        dataset = store.dataset(args.dataset)
        payload = encode_csv(dataset)
        path = args.out.expanduser()
        _write_new_csv(path, payload)
        return {"dataset": _dataset_summary(dataset), "path": str(path), "bytes": len(payload)}

    previous = store.dataset(args.previous) if args.previous is not None else None
    if previous is not None and previous["source"] == "synthetic":
        raise InputError("合成示例仅供核对。导入或更新真实数据时请选择真实数据集或新建。")
    if action == "fetch":
        codes = _codes([code.strip() for code in args.codes.split(",")], "股票代码")
        dataset = history.fetch(codes, count=args.count, previous=previous)
    else:
        path = args.file.expanduser()
        try:
            content = _read(path, MAX_DATASET).decode("utf-8-sig")
        except UnicodeError:
            raise InputError("CSV 文件须使用 UTF-8 编码。") from None
        dataset = history.import_csv(content, name=path.stem, previous=previous)
    return {"dataset": store.save_dataset(dataset)}


def _dispatch(args):
    command = args.command
    if command == "review":
        return volume_review(args.values)
    if command == "metrics":
        return nav_metrics(args.values)
    if command == "backtest":
        from .server import replay

        return replay(args.config, data=args.data, strategy=args.strategy)
    if command == "data":
        return _data(args)

    catalog = _catalog()
    if command == "list":
        return {"strategies": [_summary(entry, rules.required(entry["id"])) for entry in catalog]}
    if not 1 <= args.sid <= len(catalog):
        raise InputError(f"策略编号须为 1 到 {len(catalog)}。")
    entry = catalog[args.sid - 1]
    fields = rules.required(args.sid)
    strategy = _summary(entry, fields)

    if command == "show":
        return {"strategy": {**entry, **strategy}, "required_fields": fields}
    if command == "demo":
        rows = demo_rows(fields)
        result = _screen(strategy, rows, data_source="synthetic")
        if args.rows:
            result["rows"] = rows
        return result
    if command == "fetch":
        if entry["boards"] == ["etf"]:
            raise InputError("ETF 策略不做单日取数。请用 data fetch 拉取历史日线，再用 backtest 查看选出的 ETF 和仓位。")
        if not strategy["can_fetch"]:
            raise InputError(
                "这条策略有字段需要由用户提供。请按 docs/data.md 的 A-Stock-Data 说明补齐后用 run 筛选。字段缺失时停止计算。",
                unsupported_fields=strategy["unsupported_fields"],
            )
        codes = _codes([code.strip() for code in args.codes.split(",")], "股票代码")
        rows = astock.fetch_rows(codes, fields, policy=entry)
        returned_codes = _codes([row.get("code") for row in rows], "取数代码")
        if set(returned_codes) != set(codes):
            raise InputError("取数结果的股票代码与请求不一致。")
        local_archives = os.environ.get("VIBE_QUANT_TDX_DIR") and any("amount20" in row for row in rows)
        source = "public_data_with_local_archives" if local_archives else "public_data"
        return {**_screen(strategy, rows, data_source=source), "rows": rows}

    rows, synthetic = _read_input(args.input)
    held = [] if args.held is None else [code.strip() for code in args.held.split(",")]
    _codes(held, "已持有代码", synthetic)
    return _screen(strategy, rows, held, data_source="synthetic" if synthetic else "user_input")


def _write_json(payload, stream):
    output = json.dumps(payload, ensure_ascii=False, allow_nan=False, indent=2) + "\n"
    binary = getattr(stream, "buffer", None)
    if binary is None:
        stream.write(output)
    else:
        binary.write(output.encode("utf-8"))


def main(argv=None):
    try:
        args = _parser().parse_args(argv)
        if args.command == "ui":
            from .server import serve

            serve(args.port, open_browser=not args.no_browser)
            return 0
        result = _dispatch(args)
        _write_json({"ok": True, **result}, sys.stdout)
    except (ValueError, RuntimeError, OSError) as error:
        _write_json({"ok": False, "error": str(error), **getattr(error, "details", {})}, sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
