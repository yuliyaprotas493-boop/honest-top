"""Honest Top 数学测试：已知答案的小队列手算对照，零网络可跑。

运行：cd honest-top && python3 -m unittest discover -s tests -v

手算对照（fixture：12 支池子，窗口 2026-11-01~11-15）：
  30 日回报：A +300% B +250% C +180% D +120% E +80% F +50%
              L +50%（上线价 2.00 -> 3.00） G +20% H -20% I -60%
              J -100%（无 d30 快照） K -98%（d30 流动性 50 美元）
  队列：12 支，活 10，死 2（J 无快照、K d30 成交量 40 美元 < 1000）
  （2026-12-07 v1：存活改成交量口径——d30 成交量 >= 1000 美元且价格 > 0
  才算活；fixture 的 d30 成交量与旧流动性口径下的活/死一一对应，
  以下手算值全部不变。）
  幸存者前十均值 = (3.00+2.50+1.80+1.20+0.80+0.50+0.50+0.20-0.20-0.60)/10
                = 9.70/10 = +97.0%
  全队列中位数 = 排序后第 6、7 位 (0.50+0.50)/2 = +50.0%
  全队列均值 = 7.72/12 = +64.3%
  headline 虚高 = 97.0 - 50.0 = 47.0 个百分点（对均值：32.7）
  死币占比 = 2/12 = 16.7%；腰斩占比（<=-50%：I、J、K）= 3/12 = 25.0%
  双胞胎：幸存者中位数 (0.50+0.80)/2 = +65.0%，均值 +97.0%
  分布桶（全队列）：[-100%]1、(-100%,-50%]2、(-50%,0]1、
                   (0,+100%]4、(+100%,+500%]4、(+500%+)0
  半程切分（中点 11-08 00:00）：前半 A~F 中位数 +150.0% 均值 +163.3%；
                   后半 L~K 中位数 -40.0% 均值 -34.7%

测试失败不许硬凑：先核对手算，再看代码。
"""

import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pipeline.audit import audit, is_alive, return_30d, return_at_age  # noqa: E402
from pipeline.fetch import API_BASE, GT_BASE, _base, _onchain_path, get_api_key  # noqa: E402
from pipeline.snapshot import load_snapshot, validate_snapshot  # noqa: E402

FIXTURE = os.path.join(os.path.dirname(__file__), "..", "data", "snapshot-fixture.json")


def load_fixture():
    with open(FIXTURE, encoding="utf-8") as fh:
        return json.load(fh)


class TestSurvival(unittest.TestCase):
    def setUp(self):
        self.pools = {p["token"]: p for p in load_fixture()["pools"]}

    def test_alive_pools(self):
        for token in ("MOON", "ROCKET", "COMET", "NOVA", "ORBIT",
                      "PULSE", "ATLAS", "EMBER", "DRIFT", "FADE"):
            self.assertTrue(is_alive(self.pools[token]), token)

    def test_dead_no_snapshot(self):
        # J：30 天前池子已消失，无 d30 快照
        self.assertFalse(is_alive(self.pools["GHOST"]))

    def test_dead_below_thresholds(self):
        # K：d30 成交量 40 美元（<1000），按成交量口径判死
        self.assertFalse(is_alive(self.pools["DUST"]))

    def test_negative_return_still_alive(self):
        # I 跌 60% 但仍有流动性与交易，算活着（跌不等于死）
        self.assertTrue(is_alive(self.pools["FADE"]))


class TestReturns(unittest.TestCase):
    def setUp(self):
        self.pools = {p["token"]: p for p in load_fixture()["pools"]}

    def test_individual_returns(self):
        expected = {
            "MOON": 3.00, "ROCKET": 2.50, "COMET": 1.80, "NOVA": 1.20,
            "ORBIT": 0.80, "PULSE": 0.50, "ATLAS": 0.50, "EMBER": 0.20,
            "DRIFT": -0.20, "FADE": -0.60, "GHOST": -1.00, "DUST": -0.98,
        }
        for token, want in expected.items():
            self.assertAlmostEqual(return_30d(self.pools[token]), want, places=9, msg=token)

    def test_non_unit_launch_price(self):
        # ATLAS 上线价 2.00 不是 1.00：回报按比例算，不是按绝对价
        self.assertAlmostEqual(return_30d(self.pools["ATLAS"]), 0.50, places=9)

    def test_missing_launch_price_excluded(self):
        pool = {"pool": "x", "token": "NOPRICE", "snapshots": {"d30": {"price_usd": 5.0}}}
        self.assertIsNone(return_30d(pool))


class TestAudit(unittest.TestCase):
    def setUp(self):
        self.result = audit(load_fixture())

    def test_cohort_counts(self):
        cohort = self.result["cohort"]
        self.assertEqual((cohort["n"], cohort["n_alive"], cohort["n_dead"]), (12, 10, 2))
        self.assertAlmostEqual(cohort["dead_share"], 2 / 12, places=6)

    def test_survivor_top10_mean(self):
        self.assertAlmostEqual(self.result["survivor_top10_mean"], 0.97, places=9)
        self.assertEqual(self.result["survivor_top10_mean_pct"], 97.0)

    def test_cohort_median_and_mean(self):
        self.assertAlmostEqual(self.result["cohort_median"], 0.50, places=9)
        self.assertAlmostEqual(self.result["cohort_mean"], 7.72 / 12, places=6)

    def test_headline_inflation(self):
        headline = self.result["headline"]
        self.assertEqual(headline["inflation_vs_median_pp"], 47.0)
        self.assertAlmostEqual(headline["inflation_vs_mean_pp"], 32.7, places=1)

    def test_down_half_share(self):
        self.assertAlmostEqual(self.result["down_half_share"], 0.25, places=9)

    def test_twin_control(self):
        twin = self.result["twin"]
        self.assertEqual((twin["survivors_only"]["n"], twin["full_cohort"]["n"]), (10, 12))
        self.assertAlmostEqual(twin["survivors_only"]["median"], 0.65, places=9)
        self.assertAlmostEqual(twin["survivors_only"]["mean"], 0.97, places=9)
        self.assertAlmostEqual(twin["full_cohort"]["median"], 0.50, places=9)
        self.assertAlmostEqual(twin["full_cohort"]["mean"], 7.72 / 12, places=6)

    def test_distribution_buckets(self):
        dist = self.result["distribution"]
        self.assertEqual(dist["full_cohort"], [1, 2, 1, 4, 4, 0])
        self.assertEqual(dist["survivors_only"], [0, 1, 1, 4, 4, 0])
        self.assertEqual(sum(dist["full_cohort"]), 12)
        self.assertEqual(sum(dist["survivors_only"]), 10)

    def test_leaderboard_order(self):
        tokens = [row["token"] for row in self.result["honest_top10"]]
        self.assertEqual(tokens, ["MOON", "ROCKET", "COMET", "NOVA", "ORBIT",
                                  "PULSE", "ATLAS", "EMBER", "DRIFT", "FADE"])
        # F 与 L 并列 +50%：按 pool id 升序排，F 在前（确定性）
        self.assertLess(tokens.index("PULSE"), tokens.index("ATLAS"))
        # 诚实榜前十与幸存者榜前十在 fixture 里是同一批（死池垫底）
        survivor = [row["token"] for row in self.result["survivor_top10"]]
        self.assertEqual(survivor, tokens)

    def test_halves_split(self):
        halves = self.result["halves"]
        self.assertAlmostEqual(halves["first"]["median"], 1.50, places=9)
        self.assertAlmostEqual(halves["first"]["mean"], 9.80 / 6, places=6)
        self.assertAlmostEqual(halves["second"]["median"], -0.40, places=9)
        self.assertAlmostEqual(halves["second"]["mean"], -2.08 / 6, places=6)

    def test_halves_split_by_launch_order_not_window(self):
        # v3 改口径：按实际上线时间排队对半切，不是按窗口中点切。
        # 1 天窗口里窗口中点等于起点，旧切法前一半永远是空的。
        halves = self.result["halves"]
        self.assertEqual(
            halves["first"]["n"] + halves["second"]["n"], 12)
        self.assertEqual((halves["first"]["n"], halves["second"]["n"]), (6, 6))

    def test_entries_full_table(self):
        # v3 全量生死表：12 支全在，按回报降序，与榜单同序。
        entries = self.result["entries"]
        self.assertEqual(len(entries), 12)
        self.assertEqual(
            [e["token"] for e in entries],
            ["MOON", "ROCKET", "COMET", "NOVA", "ORBIT", "PULSE",
             "ATLAS", "EMBER", "DRIFT", "FADE", "DUST", "GHOST"])
        self.assertEqual([e["rank"] for e in entries], list(range(1, 13)))
        # 榜单就是全表的前十
        self.assertEqual(
            [e["token"] for e in entries[:10]],
            [row["token"] for row in self.result["honest_top10"]])
        # 死池在表底：GHOST 无 d30 快照，回报 -100%，排最后
        self.assertEqual(entries[-1]["token"], "GHOST")
        self.assertFalse(entries[-1]["alive"])
        self.assertEqual(entries[-1]["return_age"], -1.0)
        # 每行带齐 v3 页面要的字段
        for e in entries:
            for key in ("pool", "token", "launchpad", "launched_at",
                        "alive", "return_age"):
                self.assertIn(key, e)

    def test_determinism(self):
        first = json.dumps(audit(load_fixture()), sort_keys=True)
        second = json.dumps(audit(load_fixture()), sort_keys=True)
        self.assertEqual(first, second)


class TestSnapshotValidation(unittest.TestCase):
    def test_fixture_validates_clean(self):
        _, warnings = load_snapshot(FIXTURE)
        self.assertEqual(warnings, [])

    def test_missing_launch_price_warns_not_fails(self):
        data = {"window": {}, "pools": [
            {"pool": "x", "token": "NOPRICE", "launched_at": "2026-11-02",
             "snapshots": {"d30": {"price_usd": 5.0, "liquidity_usd": 100,
                                   "txns_24h": 1}}}]}
        warnings = validate_snapshot(data)
        self.assertEqual(len(warnings), 1)
        result = audit(data)
        self.assertEqual(result["cohort"]["n"], 1)
        self.assertEqual(result["cohort_median"], None)

    def test_bad_structure_raises(self):
        with self.assertRaises(ValueError):
            validate_snapshot({"pools": [{"token": "NOADDR"}]})
        with self.assertRaises(ValueError):
            validate_snapshot({"pools": "not-a-list"})


class TestVolumeSurvival(unittest.TestCase):
    """2026-12-07 v1：存活改成交量口径（OHLCV 没有历史流动性/交易笔数）。

    活 = 审计年龄那天有快照，且价格 > 0，且当日成交量 >= 1000 美元。
    """

    def _pool(self, price, volume, age="d1"):
        return {"pool": "x", "token": "T", "launched_at": "2026-12-06",
                "price_launch_usd": 1.0,
                "snapshots": {age: {"price_usd": price, "liquidity_usd": None,
                                    "txns_24h": None, "volume_24h_usd": volume}}}

    def test_alive_volume_above_threshold(self):
        self.assertTrue(is_alive(self._pool(0.5, 5000), age_days=1))

    def test_dead_volume_below_threshold(self):
        # 999 美元成交量：没人真正在交易，算死
        self.assertFalse(is_alive(self._pool(0.5, 999), age_days=1))

    def test_dead_volume_exactly_threshold(self):
        # 恰好 1000 美元：达标，算活（边界含等于）
        self.assertTrue(is_alive(self._pool(0.5, 1000), age_days=1))

    def test_dead_zero_price_with_volume(self):
        # 有成交量但价格归零：死了
        self.assertFalse(is_alive(self._pool(0.0, 90000), age_days=1))

    def test_dead_missing_volume(self):
        self.assertFalse(is_alive(self._pool(0.5, None), age_days=1))

    def test_dead_missing_age_snapshot(self):
        self.assertFalse(is_alive(self._pool(0.5, 5000, age="d7"), age_days=1))

    def test_price_crash_still_alive_if_trading(self):
        # 跌 99% 但当天仍有 5 万美元成交：按口径算活着（只认成交量，不认涨跌）
        self.assertTrue(is_alive(self._pool(0.01, 50000), age_days=1))


class TestAgePlumbing(unittest.TestCase):
    """审计年龄取快照的 age_days：v1 真实快照 age_days=1，fixture 缺省 30。"""

    def _snapshot_1d(self):
        return {"window": {"start": "2026-12-06", "end": "2026-12-06",
                           "network": "solana"},
                "source": "geckoterminal", "age_days": 1,
                "pools": [
                    {"pool": "a", "token": "UP", "launched_at": "2026-12-06T01:00:00Z",
                     "price_launch_usd": 1.0,
                     "snapshots": {"d1": {"price_usd": 3.0, "liquidity_usd": None,
                                          "txns_24h": None, "volume_24h_usd": 80000}}},
                    {"pool": "b", "token": "FLAT", "launched_at": "2026-12-06T02:00:00Z",
                     "price_launch_usd": 1.0,
                     "snapshots": {"d1": {"price_usd": 1.0, "liquidity_usd": None,
                                          "txns_24h": None, "volume_24h_usd": 2000}}},
                    {"pool": "c", "token": "DEAD", "launched_at": "2026-12-06T03:00:00Z",
                     "price_launch_usd": 1.0, "snapshots": {}},
                ]}

    def test_age_1_audit(self):
        result = audit(self._snapshot_1d())
        self.assertEqual(result["method"]["age_days"], 1)
        cohort = result["cohort"]
        self.assertEqual((cohort["n"], cohort["n_alive"], cohort["n_dead"]), (3, 2, 1))
        # 回报：UP +200%，FLAT 0%，DEAD -100%（无 d1 快照）
        self.assertAlmostEqual(result["cohort_median"], 0.0, places=9)
        self.assertAlmostEqual(result["survivor_top10_mean"], 1.0, places=9)
        self.assertEqual(result["headline"]["inflation_vs_median_pp"], 100.0)

    def test_return_at_age_reads_right_day(self):
        pool = {"pool": "x", "token": "T", "price_launch_usd": 1.0,
                "snapshots": {"d1": {"price_usd": 2.0, "volume_24h_usd": 5000}}}
        self.assertAlmostEqual(return_at_age(pool, 1), 1.0, places=9)
        # 没有 d30 快照：按消失计 -100%，不是 None
        self.assertAlmostEqual(return_at_age(pool, 30), -1.0, places=9)

    def test_bad_age_days_raises(self):
        data = self._snapshot_1d()
        data["age_days"] = 0
        with self.assertRaises(ValueError):
            audit(data)

    def test_fixture_defaults_to_30(self):
        result = audit(load_fixture())
        self.assertEqual(result["method"]["age_days"], 30)
        self.assertEqual(result["method"]["min_volume_24h_usd"], 1000.0)


class TestFetchSpike(unittest.TestCase):
    """2026-12-07 spike 后：取数已实现，无 key 走 GeckoTerminal 免 key 路径。

    以下测试零网络：只验纯函数（base 选择、路径映射、无 key 返回 None）。
    真实端点调用见 hidden_files/spike_fetch_test.py（spike 当天实测通过）。
    """

    def test_no_key_returns_none(self):
        env_backup = os.environ.pop("COINGECKO_API_KEY", None)
        try:
            self.assertIsNone(get_api_key())
        finally:
            if env_backup is not None:
                os.environ["COINGECKO_API_KEY"] = env_backup

    def test_base_and_path_mapping(self):
        self.assertEqual(_base("dummy"), API_BASE)
        self.assertEqual(_base(None), GT_BASE)
        self.assertEqual(
            _onchain_path("dummy", "/networks/solana/new_pools"),
            "/onchain/networks/solana/new_pools",
        )
        self.assertEqual(
            _onchain_path(None, "/networks/solana/new_pools"),
            "/networks/solana/new_pools",
        )


if __name__ == "__main__":
    unittest.main()
