"""Fair value model: dựng phân phối xác suất nhiệt độ từ ensemble forecast.

Cách hoạt động:
1. Lấy N ensemble members cho Tmax (độ C) -> đổi sang đơn vị market (F/C).
2. Kernel-smoothing (KDE Gaussian, bandwidth ~0.4°C quy đổi) để có phân phối liên tục.
3. Tính P(Tmax ∈ [lo, hi]) cho từng bucket của market (vd "62-63°F", "or higher").
4. Kết hợp với độ lệch hệ thống (bias correction) giữa station dự báo vs station Polymarket
   resolve — cần hiệu chỉnh bằng dữ liệu thực tế (xem backtest.py).

Dùng:
    python src/fair_value.py --city NYC --date 2026-12-24 --buckets "[-inf,32),(32,35),[35,inf]"
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

import numpy as np
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from weather_api import c_to_f, ensemble_members  # noqa: E402

CONFIG = yaml.safe_load((Path(__file__).resolve().parents[1] / "config" / "cities.yaml").read_text())


def to_unit(t_c: float | np.ndarray, unit: str) -> np.ndarray | float:
    arr = np.atleast_1d(np.asarray(t_c, dtype=float))
    if unit.upper() == "F":
        arr = arr * 9 / 5 + 32
    return float(arr[0]) if np.ndim(t_c) == 0 else arr


def fair_probabilities(members: list[float], unit: str, buckets: list[tuple[float | None, float | None]],
                       bandwidth: float = 1.0) -> list[float]:
    """P(T ∈ bucket) với T lấy mẫu từ KDE của ensemble members.

    bandwidth tính theo đơn vị của thị trường (1°F ~ 0.56°C smoothing mặc định).
    """
    t = to_unit(np.array(members), unit)
    sigma = bandwidth
    probs = []
    for lo, hi in buckets:
        # tổng xác suất mỗi member rơi vào bucket, làm mượt bằng Gaussian CDF
        def phi(x):  # CDF chuẩn tắc
            return 0.5 * (1 + math.erf(x / math.sqrt(2)))
        p = np.mean([(phi((hi - ti) / sigma) if hi is not None else 1.0)
                     - (phi((lo - ti) / sigma) if lo is not None else 0.0)
                     for ti in t])
        probs.append(float(p))
    # chuẩn hóa để tổng = 1
    s = sum(probs) or 1.0
    return [p / s for p in probs]


def parse_bucket_from_name(name: str) -> tuple[float | None, float | None]:
    """Suy ra khoảng nhiệt độ từ tên outcome kiểu '62-63', 'at least 40', 'below 32', '70 or more'."""
    n = name.lower()
    m = re.search(r"(-?\d+(?:\.\d+)?)\s*(?:-|to)\s*(-?\d+(?:\.\d+)?)", n)
    if m:
        lo, hi = float(m.group(1)), float(m.group(2))
        return (lo, hi + 1)  # bucket nguyên độ: 62-63 nghĩa là [62,64)
    m = re.search(r"(-?\d+(?:\.\d+)?)", n)
    v = float(m.group(1)) if m else None
    if v is None:
        return (None, None)
    if any(k in n for k in ("at least", "or more", "or higher", "above", "over")):
        return (v, None)
    if any(k in n for k in ("below", "under", "less than", "lower than")):
        return (None, v)
    return (v, v + 1)


def compute(city_key: str, target_date: str, bucket_names: list[str] | None = None) -> dict:
    city = CONFIG["cities"][city_key]
    members_c = ensemble_members(city["lat"], city["lon"], target_date)
    if len(members_c) < 3:
        raise SystemExit("Quá ít ensemble members — thử lead time gần hơn hoặc model khác.")
    unit = city["unit"]
    if bucket_names:
        buckets = [parse_bucket_from_name(b) for b in bucket_names]
    else:
        # demo: các mốc quanh median
        t = to_unit(np.array(members_c), unit)
        med = float(np.median(t))
        step = 3 if unit.upper() == "F" else 2
        buckets = [(None, med - step), (med - step, med), (med, med + step), (med + step, None)]
        bucket_names = ["low", "mid-low", "mid-high", "high"]
    probs = fair_probabilities(members_c, unit, buckets)
    t = to_unit(np.array(members_c), unit)
    return {
        "city": city["name"], "date": target_date, "unit": unit,
        "n_members": len(members_c),
        "forecast_mean": round(float(np.mean(t)), 2),
        "forecast_p10": round(float(np.percentile(t, 10)), 2),
        "forecast_p50": round(float(np.percentile(t, 50)), 2),
        "forecast_p90": round(float(np.percentile(t, 90)), 2),
        "fair_probs": {b: round(p, 4) for b, p in zip(bucket_names, probs)},
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--city", required=True, choices=list(CONFIG["cities"].keys()))
    ap.add_argument("--date", required=True)
    ap.add_argument("--buckets", type=str, default=None,
                    help="Tên các outcome của market, phân tách bởi dấu | (vd '62-63|64-65|66 or higher')")
    args = ap.parse_args()
    names = args.buckets.split("|") if args.buckets else None
    print(json.dumps(compute(args.city, args.date, names), indent=2, ensure_ascii=False))
