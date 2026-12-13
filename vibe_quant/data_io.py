"""CSV export shared by the local browser and the command line."""

import csv
import math
import re
import unicodedata
from datetime import datetime
from io import StringIO

from . import history
from .demo import SYNTHETIC_PREFIX


_BAR_COLUMNS = (
    "code", "date", "board", "open", "high", "low", "close", "adj_open", "adj_high", "adj_low",
    "adj_close", "volume", "amount", "st", "age", "trade_status",
)
_REQUIRED_FIELDS = ("open", "high", "low", "close", "adj_close", "volume")
_FORMULA_PREFIXES = {"=", "+", "-", "@"}


def _spreadsheet_text(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", value)
    first = next((char for char in normalized if not char.isspace()
                  and unicodedata.category(char) not in {"Cc", "Cf"}), "")
    if first in _FORMULA_PREFIXES or normalized.startswith(("\t", "\r", "\n")):
        return "'" + value
    return value


def _cell(field, row):
    value = row.get(field)
    if value is None or (field == "age" and row.get("age_estimated") is True):
        return ""
    if field in history._TEXT_FIELDS:
        if isinstance(value, str):
            return _spreadsheet_text(value)
    elif field in history._BOOL_FIELDS:
        if type(value) is bool:
            return "true" if value else "false"
    elif type(value) in (int, float):
        try:
            if math.isfinite(value):
                return value
        except OverflowError:
            pass
    raise ValueError(f"{row['code']} {row['date']} 的 {field} 无法写入 CSV")


def encode_csv(dataset: dict) -> bytes:
    """Serialize the dataset's daily bars to a UTF-8 CSV with a BOM."""
    if not isinstance(dataset, dict) or dataset.get("source") not in ("synthetic", "astock", "import"):
        raise ValueError("导出前须确认数据集来源")
    rows = dataset.get("rows")
    if not isinstance(rows, list) or not rows:
        raise ValueError("数据集没有可导出的行情行")

    cutoff = history._close_cutoff(datetime.now(history._CHINA_TIME))
    synthetic = dataset["source"] == "synthetic"
    fields = set()
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("行情行须为对象")
        _, code = history._check_key(row, cutoff)
        if code.startswith(SYNTHETIC_PREFIX) != synthetic:
            raise ValueError("合成代码和真实代码须分别导出")
        if any(row.get(field) is None for field in _REQUIRED_FIELDS):
            raise ValueError(f"{code} {row['date']} 缺少可再导入的价格或成交量字段")
        fields.update(row)
    included = {name for name in fields if name in history._HEADERS or
                (isinstance(name, str) and re.fullmatch(r"custom_[a-z0-9_]+", name))}
    columns = (*_BAR_COLUMNS, *sorted(included.difference(_BAR_COLUMNS)))
    output = StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(columns)
    for row in rows:
        writer.writerow(_cell(field, row) for field in columns)
    return output.getvalue().encode("utf-8-sig")
