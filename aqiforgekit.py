"""AqiForgeKit — air quality index toolkit (zero dependencies).

China AQI follows HJ 633-2012 breakpoint tables; U.S. AQI follows the
U.S. EPA breakpoint tables (PM2.5 breakpoints as revised in 2024).
Health advice is general public information, not medical advice.

Units
-----
China (``cn``): PM2.5/PM10/SO2/NO2/O3 in µg/m³, CO in mg/m³.
U.S. (``us``): PM2.5/PM10 in µg/m³, O3/CO in ppm, SO2/NO2 in ppb.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import asdict, dataclass, field

__version__ = "0.1.0"
__all__ = [
    "AqiResult", "Level", "iaqi_cn", "iaqi_us", "aqi_cn", "aqi_us",
    "level_cn", "level_us", "concentration_for_aqi", "pollutants",
    "CN_BREAKPOINTS", "US_BREAKPOINTS",
]

# ---------------------------------------------------------------- tables
# Each table: (iaqi_breakpoints, concentration_breakpoints)
_CN_IAQI = (0, 50, 100, 150, 200, 300, 400, 500)
CN_BREAKPOINTS = {
    "pm25": (_CN_IAQI, (0, 35, 75, 115, 150, 250, 350, 500)),        # 24h µg/m³
    "pm10": (_CN_IAQI, (0, 50, 150, 250, 350, 420, 500, 600)),       # 24h µg/m³
    "so2": (_CN_IAQI, (0, 50, 150, 475, 800, 1600, 2100, 2620)),     # 24h µg/m³
    "so2_1h": (_CN_IAQI, (0, 150, 500, 650, 800, 1600, 2100, 2620)),  # 1h µg/m³
    "no2": (_CN_IAQI, (0, 40, 80, 180, 280, 565, 750, 940)),         # 24h µg/m³
    "no2_1h": (_CN_IAQI, (0, 100, 200, 700, 1200, 2340, 3090, 3840)),  # 1h µg/m³
    "co": (_CN_IAQI, (0, 2, 4, 14, 24, 36, 48, 60)),                 # 24h mg/m³
    "co_1h": (_CN_IAQI, (0, 5, 10, 35, 60, 90, 120, 150)),           # 1h mg/m³
    "o3_1h": (_CN_IAQI, (0, 160, 200, 300, 400, 800, 1000, 1200)),   # 1h µg/m³
    # HJ 633-2012 defines O3 8h only up to IAQI 300; above that use o3_1h.
    "o3_8h": ((0, 50, 100, 150, 200, 300), (0, 100, 160, 215, 265, 800)),
}

_US_IAQI = (0, 50, 100, 150, 200, 300, 400, 500)
# U.S. tables use (low, high) concentration ranges per AQI band; converted
# below to breakpoint pairs. Truncation precision follows EPA guidance.
_US_RANGES = {
    # PM2.5 24h µg/m³, breakpoints revised 2024; truncate to 0.1
    "pm25": ([(0.0, 9.0), (9.1, 35.4), (35.5, 55.4), (55.5, 125.4),
              (125.5, 225.4), (225.5, 325.4)], 1),
    "pm10": ([(0, 54), (55, 154), (155, 254), (255, 354),
              (355, 424), (425, 604)], 0),                            # 24h µg/m³
    "o3_8h": ([(0.0, 0.054), (0.055, 0.070), (0.071, 0.085),
               (0.086, 0.105), (0.106, 0.200)], 3),                  # 8h ppm
    "o3_1h": ([(0.125, 0.164), (0.165, 0.204), (0.205, 0.404),
               (0.405, 0.504), (0.505, 0.604)], 3),                  # 1h ppm, AQI>=101
    "co": ([(0.0, 4.4), (4.5, 9.4), (9.5, 12.4), (12.5, 15.4),
            (15.5, 30.4), (30.5, 50.4)], 1),                         # 8h ppm
    "so2": ([(0, 35), (36, 75), (76, 185), (186, 304),
             (305, 604), (605, 1004)], 0),                           # 1h ppb
    "no2": ([(0, 53), (54, 100), (101, 360), (361, 649),
             (650, 1249), (1250, 2049)], 0),                         # 1h ppb
}
_US_BANDS = ((0, 50), (51, 100), (101, 150), (151, 200), (201, 300), (301, 500))
# O3 1h starts at AQI 101 and splits Hazardous into 301-400 / 401-500.
_US_BAND_OVERRIDES = {"o3_1h": ((101, 150), (151, 200), (201, 300),
                                (301, 400), (401, 500))}
US_BREAKPOINTS = {}
for _name, (_ranges, _dec) in _US_RANGES.items():
    _bands = _US_BAND_OVERRIDES.get(_name, _US_BANDS[:len(_ranges)])
    US_BREAKPOINTS[_name] = (_bands, tuple(_ranges), _dec)

_ALIASES = {
    "pm2.5": "pm25", "pm_25": "pm25", "pm-25": "pm25",
    "o3": "o3_8h", "ozone": "o3_8h",
}


@dataclass(frozen=True)
class Level:
    index: int            # 1..6
    name_zh: str
    name_en: str
    color_name: str
    color_hex: str
    advice_zh: str
    advice_en: str
    sensitive_zh: str = ""
    sensitive_en: str = ""


_CN_LEVELS = (
    Level(1, "优", "Excellent", "green", "#00E400",
          "空气质量令人满意，基本无空气污染，各类人群可正常活动。",
          "Air quality is satisfactory; normal outdoor activity is fine.",
          "敏感人群可正常活动。", "Sensitive groups may be active outdoors."),
    Level(2, "良", "Good", "yellow", "#FFFF00",
          "空气质量可接受，极少数异常敏感人群应减少户外活动。",
          "Air quality is acceptable; unusually sensitive people should reduce prolonged outdoor exertion.",
          "极少数异常敏感人群应减少户外活动。",
          "Unusually sensitive people should reduce prolonged outdoor exertion."),
    Level(3, "轻度污染", "Lightly polluted", "orange", "#FF7E00",
          "易感人群症状有轻度加剧，健康人群出现刺激症状。",
          "Sensitive groups may experience mild symptoms; healthy people may notice irritation.",
          "儿童、老年人及心脏病、呼吸系统疾病患者应减少长时间、高强度的户外锻炼。",
          "Children, older adults and people with heart/lung disease should reduce prolonged or heavy exertion."),
    Level(4, "中度污染", "Moderately polluted", "red", "#FF0000",
          "进一步加剧易感人群症状，可能对健康人群心脏、呼吸系统有影响。",
          "Sensitive groups are more affected; healthy people's heart and lungs may be affected.",
          "儿童、老年人及心脏病、呼吸系统疾病患者避免长时间、高强度的户外锻炼，一般人群适量减少户外运动。",
          "Sensitive groups should avoid prolonged or heavy exertion; everyone else should reduce it."),
    Level(5, "重度污染", "Heavily polluted", "purple", "#99004C",
          "心脏病和肺病患者症状显著加剧，运动耐受力降低，健康人群普遍出现症状。",
          "Heart and lung patients are significantly affected; healthy people commonly notice symptoms.",
          "儿童、老年人和心脏病、肺病患者应停留在室内，停止户外运动，一般人群减少户外运动。",
          "Sensitive groups should stay indoors and stop outdoor exertion; everyone else should reduce it."),
    Level(6, "严重污染", "Severely polluted", "maroon", "#7E0023",
          "健康人群运动耐受力降低，有明显强烈症状，提前出现某些疾病。",
          "Healthy people have reduced exercise tolerance and strong symptoms; some illnesses may appear early.",
          "儿童、老年人和病人应当留在室内，避免体力消耗，一般人群应避免户外活动。",
          "Children, older adults and patients should stay indoors; everyone should avoid outdoor activity."),
)

_US_LEVELS = (
    Level(1, "优", "Good", "green", "#00E400",
          "空气质量令人满意，污染风险很低。",
          "Air quality is satisfactory; pollution poses little or no risk.",
          "敏感人群可正常活动。", "Sensitive groups may be active outdoors."),
    Level(2, "良", "Moderate", "yellow", "#FFFF00",
          "空气质量可接受，极少数异常敏感人群可能受影响。",
          "Air quality is acceptable; unusually sensitive people may be affected.",
          "极少数异常敏感人群考虑减少长时间户外剧烈活动。",
          "Unusually sensitive people should consider reducing prolonged heavy exertion."),
    Level(3, "对敏感人群不健康", "Unhealthy for sensitive groups", "orange", "#FF7E00",
          "敏感人群可能出现健康影响，公众一般不受影响。",
          "Sensitive groups may experience health effects; the general public is less likely to be affected.",
          "敏感人群减少长时间或剧烈户外活动，留意咳嗽、气喘等症状。",
          "Sensitive groups: reduce prolonged/heavy exertion and watch for coughing or shortness of breath."),
    Level(4, "不健康", "Unhealthy", "red", "#FF0000",
          "所有人可能开始受影响，敏感人群影响更明显。",
          "Everyone may begin to experience health effects; sensitive groups more seriously.",
          "敏感人群避免长时间或剧烈户外活动；其他人减少此类活动。",
          "Sensitive groups: avoid prolonged/heavy exertion. Others: reduce it."),
    Level(5, "非常不健康", "Very unhealthy", "purple", "#8F3F97",
          "健康警报：所有人健康影响风险增加。",
          "Health alert: the risk of health effects is increased for everyone.",
          "敏感人群避免一切户外活动；其他人避免长时间或剧烈活动。",
          "Sensitive groups: avoid all outdoor activity. Others: avoid prolonged/heavy exertion."),
    Level(6, "危险", "Hazardous", "maroon", "#7E0023",
          "紧急状况警告：所有人更可能受影响。",
          "Health warning of emergency conditions: everyone is more likely to be affected.",
          "所有人避免一切户外活动；敏感人群留在室内并保持低活动量。",
          "Everyone: avoid all outdoor activity. Sensitive groups: remain indoors and keep activity low."),
)


@dataclass
class AqiResult:
    system: str                      # "cn" or "us"
    aqi: int
    level: Level
    sub_indices: dict = field(default_factory=dict)   # pollutant -> IAQI
    primary_pollutants: list = field(default_factory=list)

    def to_dict(self) -> dict:
        d = asdict(self)
        return d


def pollutants(system: str = "cn") -> tuple:
    """Pollutant keys accepted for a system."""
    if system == "cn":
        return tuple(CN_BREAKPOINTS)
    if system == "us":
        return tuple(US_BREAKPOINTS)
    raise ValueError(f"unknown system: {system!r} (expected 'cn' or 'us')")


def _norm_key(pollutant: str, system: str) -> str:
    key = str(pollutant).strip().lower().replace(" ", "")
    key = _ALIASES.get(key, key)
    table = CN_BREAKPOINTS if system == "cn" else US_BREAKPOINTS
    if key not in table:
        raise ValueError(
            f"unknown pollutant {pollutant!r} for system {system!r}; "
            f"expected one of {', '.join(table)}")
    return key


def _check_concentration(value) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError("concentration must be a number")
    v = float(value)
    if not math.isfinite(v):
        raise ValueError("concentration must be finite")
    if v < 0:
        raise ValueError("concentration must be >= 0")
    return v


def _round_half_up(x: float) -> int:
    return int(math.floor(x + 0.5))


def iaqi_cn(pollutant: str, concentration) -> int:
    """China individual AQI (IAQI) for one pollutant, HJ 633-2012.

    Linear interpolation between breakpoints, rounded half-up to an
    integer. Concentrations above the top breakpoint extrapolate the
    last segment (the standard caps reporting at 500; see ``aqi_cn``).
    """
    key = _norm_key(pollutant, "cn")
    c = _check_concentration(concentration)
    iaqis, concs = CN_BREAKPOINTS[key]
    if c >= concs[-1]:
        i = len(concs) - 2
    else:
        i = next(j for j in range(len(concs) - 1) if concs[j] <= c <= concs[j + 1])
    lo_c, hi_c = concs[i], concs[i + 1]
    lo_i, hi_i = iaqis[i], iaqis[i + 1]
    return _round_half_up(lo_i + (hi_i - lo_i) * (c - lo_c) / (hi_c - lo_c))


def _truncate(value: float, decimals: int) -> float:
    factor = 10 ** decimals
    return math.floor(value * factor + 1e-9) / factor


def iaqi_us(pollutant: str, concentration) -> int:
    """U.S. individual AQI for one pollutant (EPA breakpoints).

    Concentration is truncated to EPA reporting precision first.
    ``o3_1h`` is only defined for AQI >= 101 and ``o3_8h`` only up to
    AQI 300; out-of-range input raises ``ValueError``.
    """
    key = _norm_key(pollutant, "us")
    c = _check_concentration(concentration)
    bands, ranges, decimals = US_BREAKPOINTS[key]
    c = _truncate(c, decimals)
    if c < ranges[0][0]:
        raise ValueError(f"{key} concentration below its defined AQI range")
    if c > ranges[-1][1]:
        # Above the top breakpoint: extrapolate the last band.
        (lo_i, hi_i), (lo_c, hi_c) = bands[-1], ranges[-1]
    else:
        for (lo_i, hi_i), (lo_c, hi_c) in zip(bands, ranges):
            if lo_c <= c <= hi_c:
                break
    return _round_half_up(lo_i + (hi_i - lo_i) * (c - lo_c) / (hi_c - lo_c))


def level_cn(aqi) -> Level:
    """China AQI level (1-6) for an AQI value."""
    return _level(aqi, _CN_LEVELS)


def level_us(aqi) -> Level:
    """U.S. AQI category (1-6) for an AQI value."""
    return _level(aqi, _US_LEVELS)


def _level(aqi, levels) -> Level:
    if isinstance(aqi, bool) or not isinstance(aqi, (int, float)):
        raise TypeError("aqi must be a number")
    if not math.isfinite(float(aqi)) or aqi < 0:
        raise ValueError("aqi must be a finite number >= 0")
    bounds = (50, 100, 150, 200, 300)
    for lvl, bound in zip(levels, bounds):
        if aqi <= bound:
            return lvl
    return levels[-1]


def _combine(system: str, readings: dict) -> AqiResult:
    if not readings:
        raise ValueError("at least one pollutant reading is required")
    fn = iaqi_cn if system == "cn" else iaqi_us
    subs = {}
    for name, conc in readings.items():
        subs[_norm_key(name, system)] = fn(name, conc)
    aqi = max(subs.values())
    # HJ 633-2012: primary pollutant(s) only when AQI > 50.
    # EPA likewise reports the dominant pollutant; we use the same rule.
    primary = [k for k, v in subs.items() if v == aqi] if aqi > 50 else []
    level = level_cn(aqi) if system == "cn" else level_us(aqi)
    return AqiResult(system=system, aqi=aqi, level=level,
                     sub_indices=subs, primary_pollutants=primary)


def aqi_cn(readings: dict) -> AqiResult:
    """China AQI from a mapping like ``{"pm25": 75, "o3_8h": 160}``."""
    return _combine("cn", readings)


def aqi_us(readings: dict) -> AqiResult:
    """U.S. AQI from a mapping like ``{"pm25": 35.4, "o3_8h": 0.07}``."""
    return _combine("us", readings)


def concentration_for_aqi(pollutant: str, aqi, system: str = "cn") -> float:
    """Inverse calculation: concentration that yields the given AQI.

    For China the exact breakpoint interpolation is inverted. For the
    U.S. the band interpolation is inverted (result not truncated).
    Raises ``ValueError`` when the AQI is outside the pollutant's
    defined range (e.g. China ``o3_8h`` above 300, U.S. ``o3_1h``
    below 101).
    """
    if system not in ("cn", "us"):
        raise ValueError(f"unknown system: {system!r} (expected 'cn' or 'us')")
    if isinstance(aqi, bool) or not isinstance(aqi, (int, float)):
        raise TypeError("aqi must be a number")
    a = float(aqi)
    if not math.isfinite(a) or a < 0:
        raise ValueError("aqi must be a finite number >= 0")
    key = _norm_key(pollutant, system)
    if system == "cn":
        iaqis, concs = CN_BREAKPOINTS[key]
        if a > iaqis[-1]:
            raise ValueError(f"AQI {a:g} above defined range for {key} (max {iaqis[-1]})")
        if a == iaqis[-1]:
            return float(concs[-1])
        i = next(j for j in range(len(iaqis) - 1) if iaqis[j] <= a <= iaqis[j + 1])
        lo_i, hi_i, lo_c, hi_c = iaqis[i], iaqis[i + 1], concs[i], concs[i + 1]
        return lo_c + (hi_c - lo_c) * (a - lo_i) / (hi_i - lo_i)
    bands, ranges, _dec = US_BREAKPOINTS[key]
    if a < bands[0][0] or a > bands[-1][1]:
        raise ValueError(
            f"AQI {a:g} outside defined range for {key} "
            f"({bands[0][0]}-{bands[-1][1]})")
    for (lo_i, hi_i), (lo_c, hi_c) in zip(bands, ranges):
        if lo_i <= a <= hi_i:
            return lo_c + (hi_c - lo_c) * (a - lo_i) / (hi_i - lo_i)
    raise ValueError(f"AQI {a:g} outside defined range for {key}")  # pragma: no cover


# ------------------------------------------------------------------- CLI
_POLLUTANT_FLAGS = ["pm25", "pm10", "so2", "so2_1h", "no2", "no2_1h",
                    "co", "co_1h", "o3_1h", "o3_8h"]


def _add_reading_flags(parser):
    for name in _POLLUTANT_FLAGS:
        parser.add_argument(f"--{name.replace('_', '-')}", type=float,
                            dest=name, default=None, metavar="CONC")


def _format_result(r: AqiResult) -> str:
    lvl = r.level
    lines = [
        f"AQI ({r.system.upper()}): {r.aqi}",
        f"Level {lvl.index}: {lvl.name_zh} / {lvl.name_en} ({lvl.color_name} {lvl.color_hex})",
        "Sub-indices: " + ", ".join(f"{k}={v}" for k, v in r.sub_indices.items()),
        "Primary pollutant(s): " + (", ".join(r.primary_pollutants) or "none (AQI <= 50)"),
        f"Advice: {lvl.advice_zh}",
        f"Sensitive groups: {lvl.sensitive_zh}",
    ]
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="aqiforgekit",
        description="Air quality index toolkit: China (HJ 633-2012) and U.S. EPA AQI.")
    parser.add_argument("--version", action="version", version=f"AqiForgeKit {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    for cmd, helptext in (("cn", "China AQI from concentrations"),
                          ("us", "U.S. AQI from concentrations")):
        p = sub.add_parser(cmd, help=helptext)
        _add_reading_flags(p)
        p.add_argument("--json", action="store_true", help="output JSON")

    p = sub.add_parser("level", help="level / colour / advice for an AQI value")
    p.add_argument("aqi", type=float)
    p.add_argument("--system", choices=("cn", "us"), default="cn")
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("invert", help="concentration for a target AQI")
    p.add_argument("pollutant")
    p.add_argument("aqi", type=float)
    p.add_argument("--system", choices=("cn", "us"), default="cn")
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("table", help="print breakpoint tables")
    p.add_argument("--system", choices=("cn", "us"), default="cn")

    args = parser.parse_args(argv)
    try:
        if args.command in ("cn", "us"):
            readings = {k: getattr(args, k) for k in _POLLUTANT_FLAGS
                        if getattr(args, k) is not None}
            result = aqi_cn(readings) if args.command == "cn" else aqi_us(readings)
            print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2)
                  if args.json else _format_result(result))
        elif args.command == "level":
            lvl = level_cn(args.aqi) if args.system == "cn" else level_us(args.aqi)
            if args.json:
                print(json.dumps(asdict(lvl), ensure_ascii=False, indent=2))
            else:
                print(f"Level {lvl.index}: {lvl.name_zh} / {lvl.name_en} "
                      f"({lvl.color_name} {lvl.color_hex})")
                print(f"Advice: {lvl.advice_zh}")
                print(f"Sensitive groups: {lvl.sensitive_zh}")
        elif args.command == "invert":
            conc = concentration_for_aqi(args.pollutant, args.aqi, args.system)
            if args.json:
                print(json.dumps({"pollutant": args.pollutant, "aqi": args.aqi,
                                  "system": args.system, "concentration": conc},
                                 ensure_ascii=False))
            else:
                print(f"{args.pollutant} concentration for AQI {args.aqi:g} "
                      f"({args.system.upper()}): {conc:g}")
        elif args.command == "table":
            if args.system == "cn":
                for name, (iaqis, concs) in CN_BREAKPOINTS.items():
                    print(f"{name}: " + ", ".join(f"{c}->{i}" for c, i in zip(concs, iaqis)))
            else:
                for name, (bands, ranges, _d) in US_BREAKPOINTS.items():
                    print(f"{name}: " + ", ".join(
                        f"{lo}-{hi} conc -> AQI {a}-{b}"
                        for (a, b), (lo, hi) in zip(bands, ranges)))
    except (ValueError, TypeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
