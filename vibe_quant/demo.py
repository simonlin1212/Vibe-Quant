"""构造可复现的合成 A 股和 ETF 风格单日样本。"""

SYNTHETIC_PREFIX = "99"


def _fund_rows(fields):
    """13 条合成 ETF 记录，给只看趋势强度的 ETF 策略用。"""
    rows = []
    for index in range(13):
        row = {
            "code": f"{SYNTHETIC_PREFIX}8{index + 1:03d}",
            "date": "2025-06-30",
            "board": "etf",
            "volume": 0 if index == 9 else 30_000_000 + 2_500_000 * index,
            "age": 420 + 35 * index,
            "amount20": 90_000_000 + 7_500_000 * index,
            "trend34": ((index * 7) % 13 - 5) / 10,
        }
        rows.append({field: row[field] for field in fields})
    return rows


def demo_rows(fields):
    """返回所需字段的合成记录：股票策略 180 条，ETF 策略 13 条。代码使用 99 前缀。"""
    if "trend34" in fields:
        return _fund_rows(fields)
    rows = []
    for index in range(180):
        peer_rank = index // 6
        float_cap = 6 + 0.8 * index
        close = 8 + (index % 11) / 2
        assets = 2_000_000_000 + 25_000_000 * index
        row = {
            "code": f"{SYNTHETIC_PREFIX}{index + 1:04d}",
            "date": "2025-06-30",
            "board": ("main", "gem", "star")[index % 3],
            "st": index == 178,
            "volume": 0 if index == 177 else 4_000_000 + 125_000 * index,
            "age": 0 if index == 179 else 600 + index,
            "amount20": 22_000_000 + 150_000 * index,
            "close": close,
            "float_cap": float_cap,
            "cap": float_cap * (1.2 + (index % 7) / 10),
            "bias20": ((11 * index) % 29 - 14) / 200,
            "div_yield": (index % 36) / 5,
            "vol500_5": 0.015 + (index % 24) / 1000,
            "vol60": 0.009 + (index % 35) / 1000,
            "pe": 9 + index % 19,
            "pb": 0.7 + (index % 21) * 0.13,
            "roe": 7 + (index % 20) / 2,
            "turn20": 0.6 + (index % 20) / 10,
            "turn250": 0.5 + (index % 23) / 10,
            "ocf_margin": 0.07 + (index % 8) / 100,
            "sales_yoy": 75 - 2 * peer_rank,
            "profit_yoy": 40 + index % 27,
            "q_profit_yoy": 27 + index % 29,
            "q_sales_yoy": 25 + index % 19,
            "vol250": 0.013 + (index % 44) / 1000,
            "change": (index % 23) - 9,
            "pv_corr60": ((index % 51) - 25) / 50,
            "vol240": 0.008 + index / 10_000,
            "turn_lag7": 2 - index / 100,
            "volume15": 3_500_000 + 110_000 * index,
            "vol120": 0.01 + (index % 38) / 1000,
            "industry": f"合成行业{index % 6 + 1}",
            "ps": 0.8 + 0.12 * peer_rank,
            "pcf": 5 + index % 34,
            "assets": assets,
            "liabilities": assets * (0.25 + (index % 27) * 0.012),
            "vol20": 0.012 + (index % 32) / 1000,
            "turn_corr20": ((index % 43) - 21) / 40,
            "ret60": ((index % 61) - 30) / 100,
            "range40": 1.1 + (index % 24) / 100,
            "turn_std20": 0.1 + (index % 24) / 100,
            "sales_growth242": 20 + index % 43,
            "profit_growth242": 1080 if index % 11 == 0 else 14 + index % 70,
            "ocf_growth242": 13 + index % 31,
            "net_margin": 8 + (index % 21) / 2,
            "float_shares": float_cap / close,
            "profit_ttm": 120_000_000 + (index % 30) * 9_000_000,
            "ocf_ttm": 100_000_000 + (index % 41) * 12_000_000,
            "gross_margin": 20 + index % 35,
        }
        rows.append({field: row[field] for field in fields})
    return rows
