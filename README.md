# AqiForgeKit

空气质量指数（AQI）工具：按中国《环境空气质量指数（AQI）技术规定（试行）》
HJ 633-2012 与美国 EPA 断点表计算 AQI，零依赖、纯 Python 3 标准库。

[简体中文](README.md) · [繁體中文](README.zh-TW.md) · [English](README.en.md)

## 功能

- 中国 AQI：PM2.5、PM10、SO2（24h/1h）、NO2（24h/1h）、CO（24h/1h，mg/m³）、
  O3（1h/8h）分指数（IAQI）线性插值，取最大值，AQI > 50 时判定首要污染物
  （并列时列出全部）。
- 美国 AQI：EPA 断点表（PM2.5 为 2024 年修订断点），按 EPA 规则先截断浓度
  精度（PM2.5 截到 0.1 µg/m³、O3 截到 0.001 ppm 等）再插值。
- 等级、颜色（名称 + 十六进制）、健康建议与敏感人群建议（中英双语）。
- 浓度 ↔ AQI 反算：给定目标 AQI 反推某污染物浓度。
- CLI：`cn` / `us` / `level` / `invert` / `table` 子命令，支持 `--json`。

> 健康建议为一般公众信息，不构成医疗建议。O3 8h 中国标准仅定义到
> IAQI 300、美国 O3 1h 仅从 AQI 101 起定义，超出范围会报错并提示改用
> 另一 averaging 时段。

## 单位

| 体系 | PM2.5 / PM10 | SO2 / NO2 | CO | O3 |
|---|---|---|---|---|
| 中国 `cn` | µg/m³（24h） | µg/m³（24h，另有 `_1h`） | mg/m³（24h，另有 `_1h`） | µg/m³（`o3_1h` / `o3_8h`） |
| 美国 `us` | µg/m³（24h） | ppb（1h） | ppm（8h） | ppm（`o3_8h` / `o3_1h`） |

污染物键名：`pm25`（别名 `pm2.5`）、`pm10`、`so2`、`so2_1h`、`no2`、
`no2_1h`、`co`、`co_1h`、`o3_1h`、`o3_8h`（别名 `o3`）。

## 安装

零依赖，Python ≥ 3.9。把 `aqiforgekit.py` 放进项目即可，或克隆后直接运行：

```bash
git clone <repo-url> aqiforgekit
cd aqiforgekit
python3 -m aqiforgekit --help
```

## 用法

```bash
# 中国 AQI：PM2.5 115 µg/m³、O3 8h 160 µg/m³
python3 -m aqiforgekit cn --pm25 115 --o3-8h 160
# AQI (CN): 150
# Level 3: 轻度污染 / Lightly polluted (orange #FF7E00)
# Sub-indices: pm25=150, o3_8h=100
# Primary pollutant(s): pm25
# ...

# 美国 AQI（JSON 输出）
python3 -m aqiforgekit us --pm25 35.4 --o3-8h 0.07 --json

# 只查等级与建议
python3 -m aqiforgekit level 175
python3 -m aqiforgekit level 175 --system us

# 反算：PM2.5 达到 AQI 150 的浓度
python3 -m aqiforgekit invert pm25 150        # 115 µg/m³
python3 -m aqiforgekit invert o3_8h 100 --system us

# 打印断点表
python3 -m aqiforgekit table
python3 -m aqiforgekit table --system us
```

## API

```python
import aqiforgekit as aq

aq.iaqi_cn("pm25", 75)                 # 100
aq.iaqi_us("pm25", 35.4)               # 100
aq.iaqi_us("pm25", 35.49)              # 100（先截断到 35.4）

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
aq.pollutants("cn")                    # 支持的污染物键名
```

异常：浓度为负、NaN、未知污染物、AQI 超出该污染物定义范围时抛
`ValueError`；类型错误抛 `TypeError`。CLI 出错返回退出码 2。

## 测试

```bash
python3 -m unittest -v
```

40 个测试，覆盖断点、插值、截断、首要污染物并列、等级边界、反算往返与 CLI。

## 许可证

MIT，见 [LICENSE](LICENSE)。
