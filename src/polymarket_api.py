"""Client đọc dữ liệu Polymarket (KHÔNG cần API key).

- Gamma API:  danh sách markets, câu hỏi, giá hiện tại
- CLOB API:   order book / mid price theo token_id

Dùng:
    python src/polymarket_api.py --list          # liệt kê market thời tiết đang mở
    python src/polymarket_api.py --slug <slug>   # chi tiết một market
"""
from __future__ import annotations

import argparse
import json
from typing import Any

import requests

import re

GAMMA_BASE = "https://gamma-api.polymarket.com"
CLOB_BASE = "https://clob.polymarket.com"
WEATHER_TAGS = ("weather", "temperature")
# Regex tránh false-positive kiểu "rain on Ukraine"
WEATHER_RE = re.compile(
    r"(temperature|high temp|°f|°c|degrees? (fahrenheit|celsius)|"
    r"snow(fall|ing)?|hurricane|tornado|heat ?wave|cold ?snap|"
    r"rainfall|does it rain|will it rain|weather)", re.I)


def _get(url: str, params: dict | None = None, timeout: int = 20) -> Any:
    r = requests.get(url, params=params, timeout=timeout)
    r.raise_for_status()
    return r.json()


def list_weather_markets(active: bool = True, closed: bool = False) -> list[dict]:
    """Tìm market thời tiết qua tag 'weather' của Gamma + quét keyword dự phòng."""
    events = _get(f"{GAMMA_BASE}/events",
                  {"limit": 500, "tag_slug": "weather", "active": active, "closed": closed})
    # Quét thêm theo keyword (đề phòng market chưa gán tag)
    extra = _get(f"{GAMMA_BASE}/events", {"limit": 200, "active": active, "closed": False})
    seen = {ev.get("slug") for ev in events}
    for ev in extra:
        if ev.get("slug") not in seen and WEATHER_RE.search(ev.get("title", "")):
            events.append(ev)
            seen.add(ev.get("slug"))
    out = []
    for ev in events:
        for m in ev.get("markets", []) or []:
            out.append(_normalize_market(m, event_title=ev.get("title")))
    return out


def get_market_by_slug(slug: str) -> dict:
    markets = _get(f"{GAMMA_BASE}/markets", {"slug": slug})
    if not markets:
        raise SystemExit(f"Không tìm thấy market với slug={slug}")
    return _normalize_market(markets[0])


def _normalize_market(m: dict, event_title: str | None = None) -> dict:
    def _parse(v):
        if isinstance(v, str):
            try:
                return json.loads(v)
            except Exception:
                return []
        return v or []

    outcomes = _parse(m.get("outcomes"))
    prices = [float(p) for p in _parse(m.get("outcomePrices"))]
    clob_ids = _parse(m.get("clobTokenIds"))
    return {
        "question": m.get("question"),
        "slug": m.get("slug"),
        "event_title": event_title,
        "condition_id": m.get("conditionId"),
        "end_date": m.get("endDate"),
        "volume": float(m.get("volume") or 0),
        "liquidity": float(m.get("liquidity") or 0),
        "outcomes": [
            {"name": o, "price": p, "token_id": t}
            for o, p, t in zip(outcomes, prices, clob_ids)
        ],
    }


def get_orderbook(token_id: str) -> dict:
    """Order book từ CLOB API — dùng để tính spread/slippage thật."""
    return _get(f"{CLOB_BASE}/book", {"token_id": token_id})


def best_bid_ask(token_id: str) -> tuple[float | None, float | None]:
    ob = get_orderbook(token_id)
    bids = ob.get("bids") or []
    asks = ob.get("asks") or []
    bb = max((float(b["price"]) for b in bids), default=None)
    ba = min((float(a["price"]) for a in asks), default=None)
    return bb, ba


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--list", action="store_true", help="Liệt kê market thời tiết đang mở")
    ap.add_argument("--slug", type=str, help="Chi tiết market theo slug")
    args = ap.parse_args()

    if args.slug:
        print(json.dumps(get_market_by_slug(args.slug), indent=2, ensure_ascii=False))
    else:
        ms = list_weather_markets()
        print(f"Tìm thấy {len(ms)} market thời tiết:\n")
        for m in ms:
            prices = ", ".join(f"{o['name']}={o['price']:.3f}" for o in m["outcomes"])
            print(f"- [{m['slug']}] {m['question']}\n    {prices} | vol=${m['volume']:,.0f}")


if __name__ == "__main__":
    main()
