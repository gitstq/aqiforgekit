# AqiForgeKit

Air quality index (AQI) toolkit: China AQI per HJ 633-2012 and U.S. EPA AQI,
zero dependencies, pure Python 3 standard library.

[简体中文](README.md) · [繁體中文](README.zh-TW.md) · [English](README.en.md)

## Features

- China AQI: individual indices (IAQI) by linear interpolation for PM2.5,
  PM10, SO2 (24h/1h), NO2 (24h/1h), CO (24h/1h, mg/m³) and O3 (1h/8h);
  AQI is the maximum, with primary pollutant(s) reported when AQI > 50
  (all ties listed).
- U.S. AQI: EPA breakpoint tables (PM2.5 as revised in 2024), truncating
  concentrations to EPA reporting precision first (PM2.5 to 0.1 µg/m³,
  O3 to 0.001 ppm, etc.).
- Level/category, colour (name + hex), health advice and sensitive-group
  advice in Chinese and English.
- Inverse calculation: concentration that yields a target AQI.
- CLI with `cn` / `us` / `level` / `invert` / `table` subcommands and
  `--json` output.

> Health advice is general public information, not medical advice. China
> O3 8h is defined only up to IAQI 300 and U.S. O3 1h only from AQI 101;
> out-of-range input raises an error suggesting the other averaging period.

## Units

| System | PM2.5 / PM10 | SO2 / NO2 | CO | O3 |
|---|---|---|---|---|
| China `cn` | µg/m³ (24h) | µg/m³ (24h, plus `_1h`) | mg/m³ (24h, plus `_1h`) | µg/m³ (`o3_1h` / `o3_8h`) |
| U.S. `us` | µg/m³ (24h) | ppb (1h) | ppm (8h) | ppm (`o3_8h` / `o3_1h`) |

Pollutant keys: `pm25` (alias `pm2.5`), `pm10`, `so2`, `so2_1h`, `no2`,
`no2_1h`, `co`, `co_1h`, `o3_1h`, `o3_8h` (alias `o3`).

## Install

Zero dependencies, Python ≥ 3.9. Drop `aqiforgekit.py` into your project,
or clone and run directly:

```bash
git clone <repo-url> aqiforgekit
cd aqiforgekit
python3 -m aqiforgekit --help
```

## Usage

```bash
# China AQI: PM2.5 115 µg/m³, O3 8h 160 µg/m³
python3 -m aqiforgekit cn --pm25 115 --o3-8h 160
# AQI (CN): 150
# Level 3: 轻度污染 / Lightly polluted (orange #FF7E00)
# Sub-indices: pm25=150, o3_8h=100
# Primary pollutant(s): pm25
# ...

# U.S. AQI as JSON
python3 -m aqiforgekit us --pm25 35.4 --o3-8h 0.07 --json

# Level and advice only
python3 -m aqiforgekit level 175
python3 -m aqiforgekit level 175 --system us

# Inverse: PM2.5 concentration for AQI 150
python3 -m aqiforgekit invert pm25 150        # 115 µg/m³
python3 -m aqiforgekit invert o3_8h 100 --system us

# Print breakpoint tables
python3 -m aqiforgekit table
python3 -m aqiforgekit table --system us
```

## API

```python
import aqiforgekit as aq

aq.iaqi_cn("pm25", 75)                 # 100
aq.iaqi_us("pm25", 35.4)               # 100
aq.iaqi_us("pm25", 35.49)              # 100 (truncated to 35.4 first)

r = aq.aqi_cn({"pm25": 115, "o3_8h": 160})
r.aqi                                  # 150
r.primary_pollutants                   # ["pm25"]
r.sub_indices                          # {"pm25": 150, "o3_8h": 100}
r.level.name_en, r.level.color_hex     # ("Lightly polluted", "#FF7E00")
r.to_dict()                            # JSON-serializable

aq.level_cn(75).name_zh                # "良"
aq.level_us(101).name_en               # "Unhealthy for sensitive groups"
aq.concentration_for_aqi("pm25", 150)          # 115.0
aq.concentration_for_aqi("pm25", 100, "us")    # 35.4
aq.pollutants("cn")                    # supported pollutant keys
```

Errors: negative/NaN concentrations, unknown pollutants and AQI values
outside a pollutant's defined range raise `ValueError`; wrong types raise
`TypeError`. The CLI exits with code 2 on error.

## Tests

```bash
python3 -m unittest -v
```

40 tests covering breakpoints, interpolation, truncation, tied primary
pollutants, level boundaries, inverse round-trips and the CLI.

## License

MIT, see [LICENSE](LICENSE).
