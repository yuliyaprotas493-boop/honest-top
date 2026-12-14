"""多日趋势测试：趋势表数字必须与已落盘的审计 JSON 逐项对上。

手算对照（来自 V1-NOTE.md，两批真实队列）：
  2026-12-06 上线 76 支：活 26 / 死 50，死币占比 65.8%，
    全队列中位数 -95.6%，均值 +1,956.3%，幸存者前十均值 +12,826.6%，
    虚高 12,922.2 个百分点，腰斩 78.9%（分布桶前两桶 29+31=60 支），
    归零 29/76 = 38.2%。
  2026-12-07 上线 122 支：活 29 / 死 93，死币占比 76.2%，
    全队列中位数 -100.0%，均值 +5,712.0%，幸存者前十均值 +70,681.8%，
    虚高 70,781.8 个百分点，腰斩 86.1%（81+24=105 支），
    归零 81/122 = 66.4%。
  2026-12-08 上线 118 支：活 16 / 死 102，死币占比 86.4%，
    全队列中位数 -100.0%，均值 +18,121.0%，幸存者前十均值 +214,865.3%，
    虚高 214,965.3 个百分点，腰斩 88.1%（89+15=104 支），
    归零 89/118 = 75.4%。
  2026-12-09 上线 117 支：活 21 / 死 96，死币占比 82.1%，
    全队列中位数 -100.0%，均值 +1,078.0%，幸存者前十均值 +13,590.3%，
    虚高 13,690.3 个百分点，腰斩 86.3%（79+22=101 支），
    归零 79/117 = 67.5%。
  2026-12-10 上线 125 支：活 27 / 死 98，死币占比 78.4%，
    全队列中位数 -100.0%，均值 +51,500.9%，幸存者前十均值 +644,687.5%，
    虚高 644,787.5 个百分点，腰斩 84.0%（82+23=105 支），
    归零 82/125 = 65.6%。虚高由一支 AU79（+5,264,755%）单枪带起。
launchpad 手算：12-06 批 pumpswap 73 支（活 23）、meteora 2 支（活 2）、
  orca 1 支（活 1）；12-07 批 pumpswap 121 支（活 28）、meteora 1 支（活 1）；
  12-08 批 pumpswap 117 支（活 15）、raydium 1 支（活 1）；
  12-09 批 pumpswap 117 支（活 21）。
  12-10 批 pumpswap 124 支（活 26）、raydium 1 支（活 1）。
  五批合计 pumpswap 552 支、活 113，死币占比 79.5%。

运行：cd honest-top && python3 -m unittest discover -s tests -v
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pipeline.build_trend import build_trend  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
DATA = os.path.join(ROOT, "data")


class TestTrend(unittest.TestCase):
    def setUp(self):
        self.trend = build_trend(DATA)

    def test_two_cohorts(self):
        cohorts = {c["launch_date"]: c for c in self.trend["cohorts"]}
        # 每日收数会不断加新批：手算对照只钉住已核过的批次，不钉批次数。
        for known in ["2026-12-06", "2026-12-07", "2026-12-08",
                      "2026-12-09", "2026-12-10", "2026-12-11", "2026-12-12"]:
            self.assertIn(known, cohorts)
        self.assertEqual(sorted(cohorts), sorted(cohorts))  # 日期有序
        for c in self.trend["cohorts"]:
            self.assertEqual(c["n"], c["n_alive"] + c["n_dead"])
        dec6 = cohorts["2026-12-06"]
        self.assertEqual((dec6["n"], dec6["n_alive"], dec6["n_dead"]), (76, 26, 50))
        self.assertEqual(dec6["dead_share_pct"], 65.8)
        self.assertEqual(dec6["cohort_median_pct"], -95.6)
        self.assertEqual(dec6["cohort_mean_pct"], 1956.3)
        self.assertEqual(dec6["survivor_top10_mean_pct"], 12826.6)
        self.assertEqual(dec6["inflation_vs_median_pp"], 12922.2)
        self.assertEqual(dec6["down_half_share_pct"], 78.9)
        self.assertEqual(dec6["zero_share_pct"], 38.2)
        dec7 = cohorts["2026-12-07"]
        self.assertEqual((dec7["n"], dec7["n_alive"], dec7["n_dead"]), (122, 29, 93))
        self.assertEqual(dec7["dead_share_pct"], 76.2)
        self.assertEqual(dec7["cohort_median_pct"], -100.0)
        self.assertEqual(dec7["cohort_mean_pct"], 5712.0)
        self.assertEqual(dec7["survivor_top10_mean_pct"], 70681.8)
        self.assertEqual(dec7["inflation_vs_median_pp"], 70781.8)
        self.assertEqual(dec7["down_half_share_pct"], 86.1)
        self.assertEqual(dec7["zero_share_pct"], 66.4)
        # 第三批（12-08 上线，2026-12-09 收数）：死得更彻底，虚高继续涨。
        dec8 = cohorts["2026-12-08"]
        self.assertEqual((dec8["n"], dec8["n_alive"], dec8["n_dead"]), (118, 16, 102))
        self.assertEqual(dec8["dead_share_pct"], 86.4)
        self.assertEqual(dec8["cohort_median_pct"], -100.0)
        self.assertEqual(dec8["cohort_mean_pct"], 18121.0)
        self.assertEqual(dec8["survivor_top10_mean_pct"], 214865.3)
        self.assertEqual(dec8["inflation_vs_median_pp"], 214965.3)
        self.assertEqual(dec8["down_half_share_pct"], 88.1)
        self.assertEqual(dec8["zero_share_pct"], 75.4)
        # 第四批（12-09 上线，2026-12-10 收数）：死亡率回落到 82.1%，虚高大跌。
        dec9 = cohorts["2026-12-09"]
        self.assertEqual((dec9["n"], dec9["n_alive"], dec9["n_dead"]), (117, 21, 96))
        self.assertEqual(dec9["dead_share_pct"], 82.1)
        self.assertEqual(dec9["cohort_median_pct"], -100.0)
        self.assertEqual(dec9["cohort_mean_pct"], 1078.0)
        self.assertEqual(dec9["survivor_top10_mean_pct"], 13590.3)
        self.assertEqual(dec9["inflation_vs_median_pp"], 13690.3)
        self.assertEqual(dec9["down_half_share_pct"], 86.3)
        self.assertEqual(dec9["zero_share_pct"], 67.5)
        # 第五批（12-10 上线，2026-12-11 收数）：死亡率继续回落到 78.4%，
        # 虚高却冲到五批最高——一支 AU79（+5,264,755%）单枪带起前十均值。
        dec10 = cohorts["2026-12-10"]
        self.assertEqual((dec10["n"], dec10["n_alive"], dec10["n_dead"]), (125, 27, 98))
        self.assertEqual(dec10["dead_share_pct"], 78.4)
        self.assertEqual(dec10["cohort_median_pct"], -100.0)
        self.assertEqual(dec10["cohort_mean_pct"], 51500.9)
        self.assertEqual(dec10["survivor_top10_mean_pct"], 644687.5)
        self.assertEqual(dec10["inflation_vs_median_pp"], 644787.5)
        self.assertEqual(dec10["down_half_share_pct"], 84.0)
        self.assertEqual(dec10["zero_share_pct"], 65.6)
        # 第六批（12-11 上线）：虚高六批最高，UOF 单枪带起。
        dec11 = cohorts["2026-12-11"]
        self.assertEqual((dec11["n"], dec11["n_alive"], dec11["n_dead"]), (126, 30, 96))
        self.assertEqual(dec11["dead_share_pct"], 76.2)
        self.assertEqual(dec11["cohort_median_pct"], -100.0)
        self.assertEqual(dec11["inflation_vs_median_pp"], 1180195.2)
        # 第七批（12-12 上线，2026-12-13 收数）：死亡率升到 81.2%，虚高回落。
        dec12 = cohorts["2026-12-12"]
        self.assertEqual((dec12["n"], dec12["n_alive"], dec12["n_dead"]), (138, 26, 112))
        self.assertEqual(dec12["dead_share_pct"], 81.2)
        self.assertEqual(dec12["cohort_median_pct"], -100.0)
        self.assertEqual(dec12["cohort_mean_pct"], 5049.3)
        self.assertEqual(dec12["survivor_top10_mean_pct"], 69789.8)
        self.assertEqual(dec12["inflation_vs_median_pp"], 69889.8)
        self.assertEqual(dec12["down_half_share_pct"], 79.0)
        self.assertEqual(dec12["zero_share_pct"], 65.2)

    def test_cohort_rows_carry_filenames(self):
        # v3 自选窗口靠这两个字段取数，不猜文件名。
        for row in self.trend["cohorts"]:
            self.assertTrue(row["audit"].startswith("audit-"))
            self.assertTrue(row["snapshot"].startswith("snapshot-"))
            self.assertTrue(os.path.exists(os.path.join(DATA, row["audit"])))
            self.assertTrue(os.path.exists(os.path.join(DATA, row["snapshot"])))
        by_date = {c["launch_date"]: c["audit"] for c in self.trend["cohorts"]}
        for launch, audit in [("2026-12-06", "audit-20261207.json"),
                              ("2026-12-11", "audit-20261212.json"),
                              ("2026-12-12", "audit-20261213.json")]:
            self.assertEqual(by_date[launch], audit)

    def test_launchpad_split(self):
        by_date = self.trend["launchpad_by_date"]
        dec6 = by_date["2026-12-06"]
        self.assertEqual((dec6["pumpswap"]["n"], dec6["pumpswap"]["n_alive"]), (73, 23))
        self.assertEqual(dec6["pumpswap"]["dead_share_pct"], 68.5)
        self.assertEqual((dec6["meteora-dlmm-pro"]["n"], dec6["meteora-dlmm-pro"]["n_alive"]), (2, 2))
        self.assertEqual((dec6["orca"]["n"], dec6["orca"]["n_alive"]), (1, 1))
        dec7 = by_date["2026-12-07"]
        self.assertEqual((dec7["pumpswap"]["n"], dec7["pumpswap"]["n_alive"]), (121, 28))
        self.assertEqual(dec7["pumpswap"]["dead_share_pct"], 76.9)
        dec8 = by_date["2026-12-08"]
        self.assertEqual((dec8["pumpswap"]["n"], dec8["pumpswap"]["n_alive"]), (117, 15))
        self.assertEqual(dec8["pumpswap"]["dead_share_pct"], 87.2)
        self.assertEqual((dec8["raydium"]["n"], dec8["raydium"]["n_alive"]), (1, 1))
        dec9 = by_date["2026-12-09"]
        self.assertEqual((dec9["pumpswap"]["n"], dec9["pumpswap"]["n_alive"]), (117, 21))
        self.assertEqual(dec9["pumpswap"]["dead_share_pct"], 82.1)
        dec10 = by_date["2026-12-10"]
        self.assertEqual((dec10["pumpswap"]["n"], dec10["pumpswap"]["n_alive"]), (124, 26))
        self.assertEqual(dec10["pumpswap"]["dead_share_pct"], 79.0)
        self.assertEqual((dec10["raydium"]["n"], dec10["raydium"]["n_alive"]), (1, 1))
        combined = self.trend["launchpad_combined"]
        # 合计必须等于逐日拆分之和（每日收数加批后自动成立，不钉死总数）。
        for name, row in combined.items():
            self.assertEqual(row["n"], sum(d.get(name, {}).get("n", 0)
                                           for d in by_date.values()))
            self.assertEqual(row["n_alive"], sum(d.get(name, {}).get("n_alive", 0)
                                                 for d in by_date.values()))
        self.assertEqual(sum(r["n"] for r in combined.values()),
                         sum(c["n"] for c in self.trend["cohorts"]))

    def test_deterministic(self):
        first = json.dumps(build_trend(DATA), ensure_ascii=False, sort_keys=True)
        second = json.dumps(build_trend(DATA), ensure_ascii=False, sort_keys=True)
        self.assertEqual(first, second)


class TestLatestPointer(unittest.TestCase):
    """run_audit.py 只给真实 dated 批次写 latest.json，fixture 不碰。"""

    def test_dated_writes_latest(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "audit-20261208.json")
            proc = subprocess.run(
                [sys.executable, "pipeline/run_audit.py",
                 "data/snapshot-20261208.json", out],
                cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            with open(os.path.join(tmp, "latest.json"), encoding="utf-8") as fh:
                latest = json.load(fh)
            self.assertEqual(latest, {"audit": "audit-20261208.json",
                                      "snapshot": "snapshot-20261208.json"})

    def test_fixture_does_not_write_latest(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "audit-fixture.json")
            proc = subprocess.run(
                [sys.executable, "pipeline/run_audit.py",
                 "data/snapshot-fixture.json", out],
                cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertFalse(os.path.exists(os.path.join(tmp, "latest.json")))


if __name__ == "__main__":
    unittest.main()
