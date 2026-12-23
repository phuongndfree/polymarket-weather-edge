"""Lấy dự báo thời tiết từ Open-Meteo (miễn phí, không cần key).

Hỗ trợ:
- Forecast thường + ensemble members (dùng cho fair_value.py)
- Historical forecast (dữ liệu quá khứ để backtest)

Docs: https://open-meteo.com/en/docs
"""
from __future__ import annotations

import argparse
import json
from datetime import date, timedelta

import requests

BASE = "https://api.open-meteo.com/v1"


def daily_forecast(lat: float, lon: float, target_date: str, timezone: str = "auto") -> dict:
    """Tmax/Tmin dự báo cho một ngày cụ thể."""
    d0 = date.fromisoformat(target_date)
    params = {
        "latitude": lat,
        "longitude": lon,
        "start_date": d0.isoformat(),
        "end_date": d0.isoformat(),
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum",
        "timezone": timezone,
    }
    r = requests.get(f"{BASE}/forecast", params=params, timeout=30)
    r.raise_for_status()
    j = r.json()["daily"]
    return {
        "date": target_date,
        "tmax_c": j["temperature_2m_max"][0],
        "tmin_c": j["temperature_2m_min"][0],
        "precip_mm": j["precipitation_sum"][0],
    }


ENSEMBLE_MODELS = ("gfs_seamless", "ecmwf_ifs025", "icon_seamless")


def ensemble_members(lat: float, lon: float, target_date: str) -> list[float]:
    """Danh sách Tmax (độ C) từ nhiều nguồn:

    1. Các model deterministic khác nhau (GFS / ECMWF / ICON / best_match)
       -> mỗi model cho 1 giá trị Tmax.
    2. Nếu Open-Meteo trả về ensemble members theo giờ (tương lai API có thể hỗ trợ),
       ta max-hot từng member trong ngày.

    Kết quả dùng làm mẫu phân phối cho fair_value.py.
    """
    lead = (date.fromisoformat(target_date) - date.today()).days
    if lead < 0 or lead > 14:
        raise ValueError("Hỗ trợ forecast trong khoảng 0-14 ngày tới.")

    vals: list[float] = []

    # 1) Deterministic per-model Tmax
    r = requests.get(f"{BASE}/forecast", params={
        "latitude": lat, "longitude": lon,
        "models": ",".join(ENSEMBLE_MODELS),
        "daily": "temperature_2m_max",
        "start_date": target_date, "end_date": target_date,
        "timezone": "auto",
    }, timeout=60)
    if r.ok:
        for k, v in r.json().get("daily", {}).items():
            if k.startswith("temperature_2m_max") and isinstance(v, list):
                vals.extend(float(x) for x in v if x is not None)

    # 2) Ensemble hourly members (nếu API hỗ trợ)
    r = requests.get(f"{BASE}/forecast", params={
        "latitude": lat, "longitude": lon, "ensemble": "true",
        "hourly": "temperature_2m",
        "start_date": target_date, "end_date": target_date,
        "timezone": "auto",
    }, timeout=60)
    if r.ok:
        for k, v in (r.json().get("hourly") or {}).items():
            if k.startswith("temperature_2m") and isinstance(v, list):
                xs = [float(x) for x in v if x is not None]
                if xs:
                    vals.append(max(xs))

    # Dedupe gần đúng & fallback
    if len(vals) < 3:
        fc = daily_forecast(lat, lon, target_date)
        vals.append(fc["tmax_c"])
    return vals


def historical_daily(lat: float, lon: float, start: str, end: str) -> dict:
    """Nhiệt độ thực tế quá khứ (để verify/backtest)."""
    params = {
        "latitude": lat,
        "longitude": lon,
        "start_date": start,
        "end_date": end,
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum",
        "timezone": "auto",
    }
    r = requests.get(f"{BASE}/historical-forecast-api", params=params, timeout=60)
    r.raise_for_status()
    return r.json()["daily"]


def c_to_f(c: float) -> float:
    return c * 9 / 5 + 32


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--lat", type=float, required=True)
    ap.add_argument("--lon", type=float, required=True)
    ap.add_argument("--date", type=str, default=(date.today() + timedelta(days=1)).isoformat())
    args = ap.parse_args()
    fc = daily_forecast(args.lat, args.lon, args.date)
    ens = ensemble_members(args.lat, args.lon, args.date)
    fc["n_ensemble_members"] = len(ens)
    if ens:
        fc["ensemble_mean_c"] = sum(ens) / len(ens)
    print(json.dumps(fc, indent=2))
