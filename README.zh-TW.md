# AqiForgeKit

空氣品質指數（AQI）工具：依中國《環境空氣品質指數（AQI）技術規定（試行）》
HJ 633-2012 與美國 EPA 斷點表計算 AQI，零相依、純 Python 3 標準函式庫。

[简体中文](README.md) · [繁體中文](README.zh-TW.md) · [English](README.en.md)

## 功能

- 中國 AQI：PM2.5、PM10、SO2（24h/1h）、NO2（24h/1h）、CO（24h/1h，mg/m³）、
  O3（1h/8h）分指數（IAQI）線性插值，取最大值，AQI > 50 時判定首要污染物
  （並列時列出全部）。
- 美國 AQI：EPA 斷點表（PM2.5 為 2024 年修訂斷點），依 EPA 規則先截斷濃度
  精度（PM2.5 截到 0.1 µg/m³、O3 截到 0.001 ppm 等）再插值。
- 等級、顏色（名稱 + 十六進位）、健康建議與敏感族群建議（中英雙語）。
- 濃度 ↔ AQI 反算：給定目標 AQI 反推某污染物濃度。
- CLI：`cn` / `us` / `level` / `invert` / `table` 子命令，支援 `--json`。

> 健康建議為一般公眾資訊，不構成醫療建議。O3 8h 中國標準僅定義到
> IAQI 300、美國 O3 1h 僅從 AQI 101 起定義，超出範圍會報錯並提示改用
> 另一平均時段。

## 單位

| 體系 | PM2.5 / PM10 | SO2 / NO2 | CO | O3 |
|---|---|---|---|---|
| 中國 `cn` | µg/m³（24h） | µg/m³（24h，另有 `_1h`） | mg/m³（24h，另有 `_1h`） | µg/m³（`o3_1h` / `o3_8h`） |
| 美國 `us` | µg/m³（24h） | ppb（1h） | ppm（8h） | ppm（`o3_8h` / `o3_1h`） |

污染物鍵名：`pm25`（別名 `pm2.5`）、`pm10`、`so2`、`so2_1h`、`no2`、
`no2_1h`、`co`、`co_1h`、`o3_1h`、`o3_8h`（別名 `o3`）。

## 安裝

零相依，Python ≥ 3.9。把 `aqiforgekit.py` 放進專案即可，或 clone 後直接執行：

```bash
git clone <repo-url> aqiforgekit
cd aqiforgekit
python3 -m aqiforgekit --help
```

## 用法

```bash
# 中國 AQI：PM2.5 115 µg/m³、O3 8h 160 µg/m³
python3 -m aqiforgekit cn --pm25 115 --o3-8h 160
# AQI (CN): 150
# Level 3: 轻度污染 / Lightly polluted (orange #FF7E00)
# Sub-indices: pm25=150, o3_8h=100
# Primary pollutant(s): pm25
# ...

# 美國 AQI（JSON 輸出）
python3 -m aqiforgekit us --pm25 35.4 --o3-8h 0.07 --json

# 只查等級與建議
python3 -m aqiforgekit level 175
python3 -m aqiforgekit level 175 --system us

# 反算：PM2.5 達到 AQI 150 的濃度
python3 -m aqiforgekit invert pm25 150        # 115 µg/m³
python3 -m aqiforgekit invert o3_8h 100 --system us

# 列印斷點表
python3 -m aqiforgekit table
python3 -m aqiforgekit table --system us
```

## API

```python
import aqiforgekit as aq

aq.iaqi_cn("pm25", 75)                 # 100
aq.iaqi_us("pm25", 35.4)               # 100
aq.iaqi_us("pm25", 35.49)              # 100（先截斷到 35.4）

r = aq.aqi_cn({"pm25": 115, "o3_8h": 160})
r.aqi                                  # 150
r.primary_pollutants                   # ["pm25"]
r.sub_indices                          # {"pm25": 150, "o3_8h": 100}
r.level.name_zh, r.level.color_hex     # ("轻度污染", "#FF7E00")
r.to_dict()                            # 可 JSON 序列化

aq.level_cn(75).name_zh                # "良"
aq.level_us(101).name_en               # "Unhealthy for sensitive groups"
aq.concentration_for_aqi("pm25", 150)          # 115.0
aq.concentration_for_aqi("pm25", 100, "us")    # 35.4
aq.pollutants("cn")                    # 支援的污染物鍵名
```

例外：濃度為負、NaN、未知污染物、AQI 超出該污染物定義範圍時拋出
`ValueError`；型別錯誤拋出 `TypeError`。CLI 出錯回傳結束碼 2。

## 測試

```bash
python3 -m unittest -v
```

40 個測試，涵蓋斷點、插值、截斷、首要污染物並列、等級邊界、反算往返與 CLI。

## 授權

MIT，見 [LICENSE](LICENSE)。
