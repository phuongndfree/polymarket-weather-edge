# Polymarket Weather Edge

Dự án nghiên cứu + công cụ nhằm tìm **lợi thế thống kê (edge)** trong các thị trường
cược thời tiết trên [Polymarket](https://polymarket.com) (nhiệt độ, tuyết, mưa theo ngày/thành phố).

> ⚠️ **Quan trọng**: Không có phương pháp nào "chắc thắng". Cược thời tiết là trò chơi
> tổng âm sau phí/slippage. Mục tiêu của repo này là giúp bạn ra quyết định **có hệ thống,
> đo lường được và quản trị vốn nghiêm ngặt** — không phải hứa hẹn lợi nhuận.

## Kiến trúc dự án

```
polymarket-weather-edge/
├── README.md
├── requirements.txt
├── .env.example          # API keys (KHÔNG commit file .env thật)
├── config/
│   └── cities.yaml       # Danh sách thành phố / đơn vị / mốc nhiệt độ cần theo dõi
├── src/
│   ├── polymarket_api.py # Lấy markets & giá (Gamma API + CLOB API, không cần key để đọc)
│   ├── weather_api.py    # Dự báo từ Open-Meteo (miễn phí) + NOAA/NWS cho Mỹ
│   ├── fair_value.py     # Mô hình phân phối nhiệt độ -> xác suất thực (fair probability)
│   ├── edge_scan.py      # So sánh fair prob vs giá thị trường -> danh sách "edge"
│   ├── backtest.py       # Đánh giá chiến lược trên dữ liệu quá khứ
│   └── Kelly sizing      # (trong backtest.py) stake sizing + cap rủi ro
└── data/                 # Cache dữ liệu (gitignored)
```

## Ý tưởng cốt lõi: vì sao có thể có edge?

1. **Market weather bị định giá bởi cảm tính**, thường lệch so với ensemble forecast
   (ECMWF/GFS/NBM). Ví dụ: thị trường hay đánh giá thấp phương sai của nhiệt độ ngày gần.
2. **Fair value model**: dùng N ensemble members → dựng phân phối P(T_max ∈ bucket) →
   so với giá POA của Polymarket. Chênh lệch dương sau chi phí = tín hiệu.
3. **Chi phí giao dịch**: spread + phí + gas (Polygon) + slippage. Edge phải lớn hơn
   tổng chi phí này mới đáng vào lệnh.
4. **Kelly criterion** với fraction nhỏ (¼–½ Kelly) và cap % bankroll mỗi lệnh.

## Cách dùng nhanh

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env  # điền key nếu cần (đọc API thì KHÔNG cần key)

# 1. Liệt kê market thời tiết đang mở trên Polymarket
python src/polymarket_api.py --list

# 2. Tính fair probability cho một market cụ thể
python src/fair_value.py --city NYC --date 2026-12-24

# 3. Quét toàn bộ thị trường tìm edge
python src/edge_scan.py --min-edge 0.05
```

## Quản trị rủi ro (bắt buộc)

- Chỉ dùng tiền chấp nhận mất được; cap mỗi lệnh ≤ 2% bankroll.
- Ghi nhật ký mọi lệnh (`trades.csv`) và đối chiếu lý thuyết vs kết quả.
- Dừng ngay khi drawdown vượt ngưỡng đã định (ví dụ 15%).
- Kiểm tra điều khoản pháp lý / KYC của Polymarket tại quốc gia của bạn trước khi giao dịch.

## Roadmap

- [x] Skeleton: APIs, fair-value model, edge scanner
- [ ] Ensemble downloader (ECMWF via Open-Meteo) hoàn chỉnh
- [ ] Backtest với dữ liệu historical market (Polymarket subgraph / CLOB timeseries)
- [ ] Bot cảnh báo Telegram khi edge > ngưỡng
- [ ] Execution qua `py-clob-client` (tùy chọn, cần private key)
