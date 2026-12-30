import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout

import aqiforgekit as aq


class TestChinaIaqi(unittest.TestCase):
    def test_zero(self):
        self.assertEqual(aq.iaqi_cn("pm25", 0), 0)

    def test_pm25_breakpoints(self):
        for conc, expected in [(35, 50), (75, 100), (115, 150), (150, 200),
                               (250, 300), (350, 400), (500, 500)]:
            self.assertEqual(aq.iaqi_cn("pm25", conc), expected, conc)

    def test_pm25_interpolation(self):
        # 55 µg/m³ is halfway between 35 (50) and 75 (100)
        self.assertEqual(aq.iaqi_cn("pm25", 55), 75)

    def test_pm10_breakpoints(self):
        self.assertEqual(aq.iaqi_cn("pm10", 50), 50)
        self.assertEqual(aq.iaqi_cn("pm10", 150), 100)
        self.assertEqual(aq.iaqi_cn("pm10", 600), 500)

    def test_so2_no2(self):
        self.assertEqual(aq.iaqi_cn("so2", 150), 100)
        self.assertEqual(aq.iaqi_cn("no2", 80), 100)
        self.assertEqual(aq.iaqi_cn("no2_1h", 200), 100)

    def test_co_mg(self):
        self.assertEqual(aq.iaqi_cn("co", 4), 100)
        self.assertEqual(aq.iaqi_cn("co_1h", 10), 100)
        self.assertEqual(aq.iaqi_cn("co", 3), 75)

    def test_o3(self):
        self.assertEqual(aq.iaqi_cn("o3_8h", 160), 100)
        self.assertEqual(aq.iaqi_cn("o3_8h", 800), 300)
        self.assertEqual(aq.iaqi_cn("o3_1h", 200), 100)

    def test_alias_o3_and_pm(self):
        self.assertEqual(aq.iaqi_cn("o3", 160), 100)
        self.assertEqual(aq.iaqi_cn("PM2.5", 75), 100)

    def test_above_top_extrapolates(self):
        self.assertGreater(aq.iaqi_cn("pm25", 600), 500)

    def test_negative_rejected(self):
        with self.assertRaises(ValueError):
            aq.iaqi_cn("pm25", -1)

    def test_unknown_pollutant(self):
        with self.assertRaises(ValueError):
            aq.iaqi_cn("lead", 1)

    def test_nan_rejected(self):
        with self.assertRaises(ValueError):
            aq.iaqi_cn("pm25", float("nan"))


class TestUsIaqi(unittest.TestCase):
    def test_pm25_2024_breakpoints(self):
        self.assertEqual(aq.iaqi_us("pm25", 9.0), 50)
        self.assertEqual(aq.iaqi_us("pm25", 35.4), 100)
        self.assertEqual(aq.iaqi_us("pm25", 55.4), 150)

    def test_pm25_truncation(self):
        # 35.49 truncates to 35.4 -> AQI 100, not 101
        self.assertEqual(aq.iaqi_us("pm25", 35.49), 100)

    def test_pm10(self):
        self.assertEqual(aq.iaqi_us("pm10", 54), 50)
        self.assertEqual(aq.iaqi_us("pm10", 154), 100)

    def test_o3_8h_ppm(self):
        self.assertEqual(aq.iaqi_us("o3_8h", 0.054), 50)
        self.assertEqual(aq.iaqi_us("o3_8h", 0.070), 100)
        self.assertEqual(aq.iaqi_us("o3_8h", 0.200), 300)

    def test_o3_1h_range(self):
        self.assertEqual(aq.iaqi_us("o3_1h", 0.125), 101)
        with self.assertRaises(ValueError):
            aq.iaqi_us("o3_1h", 0.05)

    def test_co_so2_no2(self):
        self.assertEqual(aq.iaqi_us("co", 4.4), 50)
        self.assertEqual(aq.iaqi_us("so2", 75), 100)
        self.assertEqual(aq.iaqi_us("no2", 100), 100)

    def test_us_rejects_cn_only_key(self):
        with self.assertRaises(ValueError):
            aq.iaqi_us("co_1h", 5)


class TestCombineAndLevels(unittest.TestCase):
    def test_aqi_cn_max_and_primary(self):
        r = aq.aqi_cn({"pm25": 115, "pm10": 50, "o3_8h": 100})
        self.assertEqual(r.aqi, 150)
        self.assertEqual(r.primary_pollutants, ["pm25"])
        self.assertEqual(r.sub_indices["pm10"], 50)

    def test_no_primary_when_good(self):
        r = aq.aqi_cn({"pm25": 20})
        self.assertLessEqual(r.aqi, 50)
        self.assertEqual(r.primary_pollutants, [])

    def test_tied_primary(self):
        r = aq.aqi_cn({"pm25": 75, "pm10": 150})
        self.assertEqual(sorted(r.primary_pollutants), ["pm10", "pm25"])

    def test_empty_readings(self):
        with self.assertRaises(ValueError):
            aq.aqi_cn({})

    def test_aqi_us(self):
        r = aq.aqi_us({"pm25": 35.4, "o3_8h": 0.054})
        self.assertEqual((r.aqi, r.primary_pollutants), (100, ["pm25"]))

    def test_level_cn_boundaries(self):
        names = [aq.level_cn(v).name_zh for v in (50, 51, 100, 150, 200, 300, 301)]
        self.assertEqual(names, ["优", "良", "良", "轻度污染", "中度污染", "重度污染", "严重污染"])

    def test_level_us_names_and_colors(self):
        self.assertEqual(aq.level_us(50).name_en, "Good")
        self.assertEqual(aq.level_us(101).name_en, "Unhealthy for sensitive groups")
        self.assertEqual(aq.level_us(500).color_hex, "#7E0023")
        self.assertEqual(aq.level_cn(75).color_name, "yellow")

    def test_level_advice_present(self):
        for v in (10, 75, 125, 175, 250, 400):
            self.assertTrue(aq.level_cn(v).advice_zh)
            self.assertTrue(aq.level_us(v).advice_en)
            self.assertTrue(aq.level_cn(v).sensitive_zh)

    def test_level_negative(self):
        with self.assertRaises(ValueError):
            aq.level_cn(-5)

    def test_result_to_dict_jsonable(self):
        d = aq.aqi_cn({"pm25": 75}).to_dict()
        self.assertEqual(json.loads(json.dumps(d))["aqi"], 100)


class TestInverse(unittest.TestCase):
    def test_inverse_cn_breakpoint(self):
        self.assertEqual(aq.concentration_for_aqi("pm25", 100), 75.0)

    def test_inverse_cn_midpoint(self):
        self.assertAlmostEqual(aq.concentration_for_aqi("pm25", 75), 55.0)

    def test_inverse_roundtrip_cn(self):
        for conc in (10, 60, 130, 300):
            aqi = aq.iaqi_cn("pm10", conc)
            back = aq.concentration_for_aqi("pm10", aqi)
            self.assertAlmostEqual(back, conc, delta=2.0)

    def test_inverse_us(self):
        self.assertAlmostEqual(
            aq.concentration_for_aqi("pm25", 100, "us"), 35.4)
        self.assertAlmostEqual(
            aq.concentration_for_aqi("o3_8h", 50, "us"), 0.054)

    def test_inverse_out_of_range(self):
        with self.assertRaises(ValueError):
            aq.concentration_for_aqi("o3_8h", 400)          # CN o3_8h max 300
        with self.assertRaises(ValueError):
            aq.concentration_for_aqi("o3_1h", 50, "us")     # US o3_1h min 101
        with self.assertRaises(ValueError):
            aq.concentration_for_aqi("pm25", 600)

    def test_pollutants_listing(self):
        self.assertIn("pm25", aq.pollutants("cn"))
        self.assertIn("o3_8h", aq.pollutants("us"))
        with self.assertRaises(ValueError):
            aq.pollutants("eu")


class TestCli(unittest.TestCase):
    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = aq.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_cli_cn(self):
        code, out, _ = self.run_cli(["cn", "--pm25", "75", "--pm10", "50"])
        self.assertEqual(code, 0)
        self.assertIn("AQI (CN): 100", out)
        self.assertIn("pm25", out)

    def test_cli_us_json(self):
        code, out, _ = self.run_cli(["us", "--pm25", "35.4", "--json"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["aqi"], 100)

    def test_cli_level_and_invert(self):
        code, out, _ = self.run_cli(["level", "175"])
        self.assertEqual(code, 0)
        self.assertIn("中度污染", out)
        code, out, _ = self.run_cli(["invert", "pm25", "100"])
        self.assertEqual(code, 0)
        self.assertIn("75", out)

    def test_cli_table(self):
        code, out, _ = self.run_cli(["table", "--system", "us"])
        self.assertEqual(code, 0)
        self.assertIn("pm25", out)

    def test_cli_error_code(self):
        code, _out, err = self.run_cli(["cn"])
        self.assertEqual(code, 2)
        self.assertIn("error", err)


if __name__ == "__main__":
    unittest.main()
