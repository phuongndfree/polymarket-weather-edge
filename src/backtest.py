"""Backtest khung: đánh giá chiến lược 'ensemble vs market price' trên dữ liệu quá khứ.

Chi tiết đầy đủ cần lịch sử giá CLOB (API /prices-history của Polymarket).
File này cung cấp:
- Hàm fetch historical price series cho một token_id
- Khung P&L + calibration check (Brier score) để verify mô hình trước khi mạo hiểm tiền thật.

Dùng:
    python src/backtest.py --token-id <clob_token_id> --start 2026-11-01 --end 2026-11-30
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone

import numpy as np
import requests

CLOB_BASE = "https://clob.polymarket.com"


def prices_history(token_id: str, start_iso: str, end_iso: str, fidelity_minutes: int = 60) -> list[dict]:
    """Lịch sử giá mid của một outcome token."""
    params = {
        "market": token_id,
        "startTs": int(datetime.fromisoformat(start_iso).replace(tzinfo=timezone.utc).timestamp()),
        "endTs": int(datetime.fromisoformat(end_iso).replace(tzinfo=timezone.utc).timestamp()),
        "fidelity": fidelity_minutes,
    }
    r = requests.get(f"{CLOB_BASE}/prices-history", params=params, timeout=30)
    r.raise_for_status()
    return r.json().get("history", [])


def brier_score(preds: list[float], outcomes: list[int]) -> float:
    """Đo calibration: 0 = hoàn hảo, 0.25 = ngang dự đoán mù 50/50."""
    p = np.array(preds, dtype=float)
    y = np.array(outcomes, dtype=float)
    return float(np.mean((p - y) ** 2))


def pnl(entries: list[float], settle: list[int], stakes: list[float]) -> dict:
    total = 0.0
    wins = 0
    for e, s, w in zip(entries, stakes, settle):
        if s <= 0:
            continue
        payout = s * (1.0 / e - 1.0) if w == 1 else -s
        total += payout
        wins += int(w == 1)
    n = len([x for x in settle if True])
    return {"total_pnl": round(total, 2), "trades": n, "win_rate": round(wins / n, 3) if n else None}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--token-id", required=True)
    ap.add_argument("--start", required=True)
    ap.add_argument("--end", required=True)
    args = ap.parse_args()
    h = prices_history(args.token_id, args.start, args.end)
    print(json.dumps(h[:10], indent=2))
    print(f"... tổng cộng {len(h)} điểm giá")
