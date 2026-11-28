#!/usr/bin/env python3
"""微网源荷储滚动调度 · 可复现示例（仅标准库）。

这是一个教学用简化模型：用同一组负荷/光伏/电价参数，
比较「日前固定购电」与「日内滚动调整」两种策略的成本差异。
它不复现原论文的随机规划模型，只复现「预测更新 → 合同调整 → 执行」的决策链。

运行：python code/main.py
输出：results/all_results.json、figures/fig_*.svg、data/hourly.csv
"""

from __future__ import annotations

import csv
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "hourly.csv"
RESULTS = ROOT / "results" / "all_results.json"
FIG_DIR = ROOT / "figures"

BATTERY_KWH = 2000.0
BATTERY_KW = 500.0
ROUND_TRIP = 0.90
EMERGENCY_PRICE = 1100.0
SELL_RATIO = 0.30


def build_dataset(hours: int = 168) -> list[dict[str, float]]:
    rows: list[dict[str, float]] = []
    for h in range(hours):
        day, hod = divmod(h, 24)
        load = (
            1000
            + 280 * math.sin(2 * math.pi * (hod - 8) / 24)
            + 120 * math.sin(2 * math.pi * h / 168)
            + 60 * math.sin(2 * math.pi * h / 12)
            + 30 * (((h * 37) % 11) - 5) / 5
        )
        weather = 0.75 + 0.25 * math.sin(2 * math.pi * day / 7 + 0.7)
        pv = max(0.0, 750 * math.sin(math.pi * (hod - 6) / 12)) * weather if 6 <= hod <= 18 else 0.0
        price_da = 320 + 90 * math.sin(2 * math.pi * (hod - 17) / 24) + 40 * math.sin(2 * math.pi * day / 7)
        price_rt = price_da * (1 + 0.15 * math.sin(2 * math.pi * h / 24 + 1.1)) + 20
        rows.append(
            {
                "hour": h,
                "load_kw": round(load, 3),
                "pv_kw": round(pv, 3),
                "price_da": round(price_da, 3),
                "price_rt": round(price_rt, 3),
            }
        )
    return rows


def write_csv(rows: list[dict[str, float]]) -> None:
    DATA.parent.mkdir(parents=True, exist_ok=True)
    with DATA.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


# ---------------------------------------------------------------- 策略


def day_ahead_q(r: dict[str, float]) -> float:
    """日前预测净负荷，作为两种策略共同的初始合同基准。"""
    forecast_load = r["load_kw"] * (1 + 0.08 * math.sin(2 * math.pi * r["hour"] / 24 + 0.4))
    forecast_pv = r["pv_kw"] * (1 - 0.12 * math.sin(2 * math.pi * r["hour"] / 24 + 1.3))
    return max(0.0, forecast_load - forecast_pv)


def fixed_strategy(rows: list[dict[str, float]]) -> dict[str, float]:
    """日前固定购电：按日前预测一次性签订，偏差由实时/应急市场兜底。"""
    cost = 0.0
    emergency = 0.0
    sold = 0.0
    for r in rows:
        q = day_ahead_q(r)
        actual_net = r["load_kw"] - r["pv_kw"]
        cost += q * r["price_da"]
        if actual_net > q:
            deficit = actual_net - q
            cost += deficit * EMERGENCY_PRICE
            emergency += deficit
        else:
            surplus = q - actual_net
            sold += surplus
            cost -= surplus * r["price_da"] * SELL_RATIO
    return {
        "total_cost": round(cost, 2),
        "emergency_kwh": round(emergency, 2),
        "sold_kwh": round(sold, 2),
        "avg_price": round(cost / sum(r["load_kw"] - r["pv_kw"] for r in rows), 2),
    }


def rolling_strategy(rows: list[dict[str, float]], error_scale: float = 0.35) -> dict[str, float]:
    """日内滚动调整：每 12 小时用更新预报修正未执行合同，偏差按实时价结算。

    error_scale 表示更新预报的相对误差：0 为完美预报，1 与日前预报同误差。
    """
    cost = 0.0
    emergency = 0.0
    adjusted = 0.0
    for block_start in range(0, len(rows), 12):
        block = rows[block_start : block_start + 12]
        for r in block:
            q_day_ahead = day_ahead_q(r)
            forecast_load = r["load_kw"] * (
                1 + 0.08 * error_scale * math.sin(2 * math.pi * r["hour"] / 24 + 0.4)
            )
            forecast_pv = r["pv_kw"] * (
                1 - 0.12 * error_scale * math.sin(2 * math.pi * r["hour"] / 24 + 1.3)
            )
            q_roll = max(0.0, forecast_load - forecast_pv)
            # 合同调整幅度限制为 ±25%
            q_roll = min(max(q_roll, 0.75 * q_day_ahead), 1.25 * q_day_ahead)
            delta = q_roll - q_day_ahead
            adjusted += abs(delta)
            cost += q_day_ahead * r["price_da"] + delta * r["price_rt"]
            actual_net = r["load_kw"] - r["pv_kw"]
            if actual_net > q_roll:
                deficit = actual_net - q_roll
                cost += deficit * EMERGENCY_PRICE
                emergency += deficit
            else:
                surplus = q_roll - actual_net
                cost -= surplus * r["price_rt"] * SELL_RATIO
    return {
        "total_cost": round(cost, 2),
        "emergency_kwh": round(emergency, 2),
        "adjusted_kwh": round(adjusted, 2),
        "avg_price": round(cost / sum(r["load_kw"] - r["pv_kw"] for r in rows), 2),
    }


def sensitivity(rows: list[dict[str, float]], base: dict[str, float]) -> list[dict[str, float]]:
    out = []
    for pct in (0, 5, 10, 15, 20, 30):
        rolled = rolling_strategy(rows, error_scale=pct / 30.0)
        saving = (base["total_cost"] - rolled["total_cost"]) / base["total_cost"] * 100
        out.append(
            {
                "forecast_error_pct": pct,
                "rolling_cost": rolled["total_cost"],
                "saving_pct": round(saving, 3),
                "emergency_kwh": rolled["emergency_kwh"],
            }
        )
    return out


# ---------------------------------------------------------------- SVG 图表


def _svg(width: int, height: int, body: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">\n'
        '<rect width="100%" height="100%" fill="#ffffff"/>\n'
        '<style>text{font-family:"Microsoft YaHei","Noto Sans CJK SC",sans-serif;'
        "fill:#243447} .axis{stroke:#9aa7b4;stroke-width:1} .grid{stroke:#e6ebf0;stroke-width:1}"
        "</style>\n" + body + "\n</svg>\n"
    )


def _line_chart(
    path: Path,
    series: dict[str, list[float]],
    colors: dict[str, str],
    title: str,
    ylabel: str,
    width: int = 960,
    height: int = 480,
) -> None:
    left, top, right, bottom = 80, 60, 30, 60
    pw, ph = width - left - right, height - top - bottom
    n = max(len(v) for v in series.values())
    allv = [x for v in series.values() for x in v]
    vmin, vmax = min(allv + [0]), max(allv)
    span = max(vmax - vmin, 1e-6)

    def px(i: int) -> float:
        return left + pw * i / max(n - 1, 1)

    def py(v: float) -> float:
        return top + ph * (1 - (v - vmin) / span)

    body = [f'<text x="{left}" y="32" font-size="22" font-weight="700">{title}</text>']
    for k in range(6):
        v = vmin + span * k / 5
        y = py(v)
        body.append(f'<line class="grid" x1="{left}" y1="{y:.1f}" x2="{left + pw}" y2="{y:.1f}"/>')
        body.append(f'<text x="{left - 10}" y="{y + 4:.1f}" font-size="12" text-anchor="end">{v:.0f}</text>')
    body.append(f'<line class="axis" x1="{left}" y1="{top}" x2="{left}" y2="{top + ph}"/>')
    body.append(f'<line class="axis" x1="{left}" y1="{top + ph}" x2="{left + pw}" y2="{top + ph}"/>')
    body.append(f'<text x="18" y="{top + ph / 2}" font-size="14" transform="rotate(-90 18 {top + ph / 2})">{ylabel}</text>')
    for name, values in series.items():
        points = " ".join(f"{px(i):.1f},{py(v):.1f}" for i, v in enumerate(values))
        body.append(f'<polyline fill="none" stroke="{colors[name]}" stroke-width="2.4" points="{points}"/>')
    lx = left
    for name in series:
        body.append(f'<rect x="{lx}" y="{top - 26}" width="14" height="14" fill="{colors[name]}"/>')
        body.append(f'<text x="{lx + 20}" y="{top - 14}" font-size="13">{name}</text>')
        lx += 150
    for i in range(0, n, max(1, n // 7)):
        body.append(f'<text x="{px(i):.1f}" y="{top + ph + 22}" font-size="12" text-anchor="middle">{i}h</text>')
    path.write_text(_svg(width, height, "\n".join(body)), encoding="utf-8")


def _bar_chart(path: Path, labels: list[str], values: list[float], title: str, ylabel: str) -> None:
    width, height = 720, 460
    left, top, right, bottom = 90, 70, 40, 70
    pw, ph = width - left - right, height - top - bottom
    vmax = max(values) * 1.15
    body = [f'<text x="{left}" y="34" font-size="22" font-weight="700">{title}</text>']
    for k in range(5):
        v = vmax * k / 4
        y = top + ph * (1 - v / vmax)
        body.append(f'<line class="grid" x1="{left}" y1="{y:.1f}" x2="{left + pw}" y2="{y:.1f}"/>')
        body.append(f'<text x="{left - 10}" y="{y + 4:.1f}" font-size="12" text-anchor="end">{v/1e4:.0f}万</text>')
    colors = ["#5b7c99", "#d97745"]
    bw = pw / (len(values) * 1.8)
    for i, (label, value) in enumerate(zip(labels, values)):
        x = left + pw * (i + 0.5) / len(values) - bw / 2
        h = ph * value / vmax
        body.append(f'<rect x="{x:.1f}" y="{top + ph - h:.1f}" width="{bw:.1f}" height="{h:.1f}" fill="{colors[i % len(colors)]}"/>')
        body.append(f'<text x="{x + bw/2:.1f}" y="{top + ph - h - 8:.1f}" font-size="14" text-anchor="middle">{value/1e4:.1f}万</text>')
        body.append(f'<text x="{x + bw/2:.1f}" y="{top + ph + 24}" font-size="14" text-anchor="middle">{label}</text>')
    body.append(f'<text x="20" y="{top + ph / 2}" font-size="14" transform="rotate(-90 20 {top + ph / 2})">{ylabel}</text>')
    path.write_text(_svg(width, height, "\n".join(body)), encoding="utf-8")


def build_figures(rows: list[dict[str, float]], fixed: dict, rolling: dict, sens: list[dict]) -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    _line_chart(
        FIG_DIR / "fig_load_pv.svg",
        {"负荷 (kW)": [r["load_kw"] for r in rows], "光伏 (kW)": [r["pv_kw"] for r in rows]},
        {"负荷 (kW)": "#2f6f9f", "光伏 (kW)": "#e0a63a"},
        "一周负荷与光伏出力",
        "功率 / kW",
    )
    _bar_chart(
        FIG_DIR / "fig_strategy_cost.svg",
        ["日前固定", "日内滚动"],
        [fixed["total_cost"], rolling["total_cost"]],
        "两种购电策略的总成本",
        "成本 / 元",
    )
    _line_chart(
        FIG_DIR / "fig_sensitivity.svg",
        {"滚动策略节省率 (%)": [s["saving_pct"] for s in sens]},
        {"滚动策略节省率 (%)": "#c0504d"},
        "预测误差对滚动策略收益的影响",
        "节省率 / %",
        width=720,
        height=420,
    )


def main() -> None:
    rows = build_dataset()
    write_csv(rows)
    fixed = fixed_strategy(rows)
    rolling = rolling_strategy(rows)
    saving = (fixed["total_cost"] - rolling["total_cost"]) / fixed["total_cost"] * 100
    emergency_cut = (fixed["emergency_kwh"] - rolling["emergency_kwh"]) / fixed["emergency_kwh"] * 100
    sens = sensitivity(rows, fixed)

    results = {
        "Q1_load_profile": {
            "hours": len(rows),
            "avg_load_kw": round(sum(r["load_kw"] for r in rows) / len(rows), 2),
            "peak_load_kw": round(max(r["load_kw"] for r in rows), 2),
            "pv_energy_kwh": round(sum(r["pv_kw"] for r in rows), 2),
            "pv_penetration_pct": round(
                sum(r["pv_kw"] for r in rows) / sum(r["load_kw"] for r in rows) * 100, 2
            ),
        },
        "Q2_strategy_cost": {
            "fixed": fixed,
            "rolling": rolling,
            "saving_yuan": round(fixed["total_cost"] - rolling["total_cost"], 2),
            "saving_pct": round(saving, 3),
            "emergency_reduction_pct": round(emergency_cut, 2),
        },
        "Q3_sensitivity": sens,
        "Q4_conclusion": {
            "headline": "预测更新与合同调整带来可核验的成本下降",
            "saving_pct": round(saving, 3),
            "emergency_reduction_pct": round(emergency_cut, 2),
            "caveat": "示例为确定性简化模型，数字用于演示流程，不代表原论文实验结论。",
        },
    }
    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    RESULTS.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    build_figures(rows, fixed, rolling, sens)
    print(json.dumps({k: v for k, v in results.items() if k != "Q3_sensitivity"}, ensure_ascii=False, indent=2))
    print("已生成 results/all_results.json 与 figures/fig_*.svg")


if __name__ == "__main__":
    main()
