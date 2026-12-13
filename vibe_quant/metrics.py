"""用输入序列演示成交量和净值统计。"""

import math
from statistics import mean


def _numbers(raw):
    try:
        values = [float(value.strip()) for value in raw.split(",")]
    except ValueError:
        raise ValueError("请提供用逗号分隔的数字。") from None
    if not all(math.isfinite(value) and value >= 0 for value in values):
        raise ValueError("序列的每一项都必须是有限的非负数。")
    return values


def volume_review(raw):
    volumes = _numbers(raw)
    if len(volumes) != 4:
        raise ValueError("成交量示例需要按时间顺序输入连续四日的成交量。")
    previous_average = mean(volumes[:3])
    if previous_average == 0:
        raise ValueError("前三日平均成交量必须大于零。")
    ratio = volumes[3] / previous_average
    if not math.isfinite(ratio):
        raise ValueError("成交量倍数超出可表示范围。")
    return {
        "volumes": volumes,
        "previous_three_day_average": previous_average,
        "volume_ratio": ratio,
        "description": "成交量示例计算，第四日成交量除以前三日平均成交量。",
    }


def nav_metrics(raw):
    values = _numbers(raw)
    if len(values) < 2 or values[0] == 0:
        raise ValueError("至少需要两个净值，且首个净值必须大于零。")

    cumulative_return = values[-1] / values[0] - 1
    if not math.isfinite(cumulative_return):
        raise ValueError("累计收益率超出可表示范围。")

    peak_position = worst_peak_position = worst_trough_position = 1
    peak_value = values[0]
    max_drawdown = 0.0
    for position, value in enumerate(values[1:], start=2):
        if value > peak_value:
            peak_position = position
            peak_value = value
        drawdown = 1 - value / peak_value
        if drawdown > max_drawdown:
            max_drawdown = drawdown
            worst_peak_position = peak_position
            worst_trough_position = position
    return {
        "cumulative_return": cumulative_return,
        "max_drawdown": max_drawdown,
        "peak_position": worst_peak_position,
        "peak_value": values[worst_peak_position - 1],
        "trough_position": worst_trough_position,
        "trough_value": values[worst_trough_position - 1],
        "description": "累计收益率和最大回撤以比例表示，回撤峰谷位置从 1 开始。",
    }
