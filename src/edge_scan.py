"""Edge scanner: so khớp fair probability (từ ensemble) với giá trên Polymarket.

Pipeline:
  Polymarket weather markets -> parse bucket từ question/outcome
  -> fair_value.compute() -> edge = fair_prob - ask_price - costs
  -> xếp hạng & gợi ý stake theo Kelly.

Dùng:
    python src/edge_scan.py --min-edge 0.05 [--dry-run]
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import date, timedelta
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fair_value import compute  # noqa: E402
from polymarket_api import best_bid_ask, list_weather_markets  # noqa: E402

CONFIG = yaml.safe_load((Path(__file__).resolve().parents[1] / "config" / "cities.yaml").read_text())

CITY_KEYWORDS = {
    "NYC": ["new york", "nyc"], "LAX": ["los angeles"], "CHI": ["chicago"],
    "DEN": ["denver"], "MIA": ["miami"], "ATL": ["atlanta"], "DAL": ["dallas"],
    "SEA": ["seattle"], "LON": ["london"], "PAR": ["paris"],
}


def match_city(text: str) -> str | None:
    t = text.lower()
    for key, kws in CITY_KEYWORDS.items():
        if any(k in t for k in kws):
            return key
    return None


def match_date(text: str) -> str | None:
    """Polymarket weather markets thường ghi 'on December 24' trong question/event."""
    months = {m.lower(): i for i, m in enumerate(
        ["January", "February", "March", "April", "May", "June", "July",
         "August", "September", "October", "November", "December"], start=1)}
    m = re.search(r"(january|february|march|april|may|june|july|august|september|october|november|december)\s+(\d{1,2})",
                  text, re.I)
    if not m:
        return None
    month, day = months[m.group(1).lower()], int(m.group(2))
    y = date.today().year
    try:
        d = date(y, month, day)
    except ValueError:
        return None
    if d < date.today() - timedelta(days=1):
        d = date(y + 1 if month < date.today().month else y, month, day)
    return d.isoformat()


def kelly_stake(fair_p: float, price: float, bankroll: float, fraction: float, cap_pct: float) -> float:
    """Kelly cho binary contract trả 1$: f* = (p - price) / (1 - price)."""
    if price >= 1:
        return 0.0
    f = (fair_p - price) / (1 - price)
    return max(0.0, min(f * fraction, cap_pct)) * bankroll


def scan(min_edge: float) -> None:
    risk = CONFIG["risk"]
    rows = []
    for m in list_weather_markets():
        text = f"{m.get('event_title') or ''} {m['question'] or ''}"
        city = match_city(text)
        d = match_date(text)
        if not city or not d or not (date.today() <= date.fromisoformat(d) <= date.today() + timedelta(days=14)):
            continue
        names = [o["name"] for o in m["outcomes"]]
        try:
            fv = compute(city, d, names)
        except SystemExit:
            continue
        fair = fv["fair_probs"]
        for o in m["outcomes"]:
            fp = fair.get(o["name"])
            if fp is None:
                continue
            bid, ask = (best_bid_ask(o["token_id"]) if o["token_id"] else (None, o["price"]))
            entry = ask if ask is not None else o["price"]
            edge = fp - entry - risk["fee_slippage_buffer"]
            if edge >= min_edge and entry > 0:
                stake = kelly_stake(fp, entry, risk["bankroll_usd"],
                                    risk["kelly_fraction"], risk["max_stake_pct"])
                rows.append((edge, stake, m["slug"], o["name"], entry, fp))

    rows.sort(reverse=True)
    if not rows:
        print("Không tìm thấy edge nào vượt ngưỡng. Thị trường đang định giá khá sát mô hình.")
        return
    print(f"{'EDGE':>6} {'STAKE$':>8}  {'ENTRY':>6} {'FAIR':>6}  MARKET / OUTCOME")
    for edge, stake, slug, name, entry, fp in rows:
        print(f"{edge:>6.3f} {stake:>8.2f}  {entry:>6.3f} {fp:>6.3f}  [{slug}] {name}")
    print("\nLưu ý: luôn verify cách Polymarket resolve (station nào, múi giờ nào) trước khi vào lệnh!")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--min-edge", type=float, default=CONFIG["risk"]["min_edge"])
    args = ap.parse_args()
    scan(args.min_edge)
