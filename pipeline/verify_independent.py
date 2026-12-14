#!/usr/bin/env python3
"""Honest Top — 独立重算验证（v4）。

第二套脚本：从原始快照（data/snapshot-*.json）出发独立重算核心数字，
最后一步才拿 data/audit-*.json / data/trend.json 做对照。

独立性保证：
  - 不 import pipeline 的任何模块（audit / snapshot / build_trend 全不碰）；
  - 不读 audit-*.json 里的数字当输入，只在对照阶段逐项比对；
  - 中位数/均值手工算（排序取中、求和除 n），不用 statistics；
  - 只读 data/ 与 site/，绝不写回任何审计 JSON、快照 JSON、页面文件。

方法论口径（与 v1 定稿一致，见 pipeline/audit.py 模块 docstring
与知识库「回测方法论：幸存者偏差-free」）：
  - 审计年龄 = 快照 age_days（真实批次均为 1 天）；
  - 活着：审计年龄那天快照存在、收盘价 > 0、当日成交量 >= 1000 美元；
  - 回报 = 审计年龄那天价格 / 上线价格 - 1；上线价缺失 -> 不进回报统计；
    无当日快照或当日价格 <= 0 -> 按 -100% 计；
  - 幸存者前十：只看活着的、按回报降序（并列按 pool 升序）取 10 支；
  - headline 虚高（百分点）= 幸存者前十均值 - 全队列中位数；
  - 样本内外切分：带回报的池子按实际上线时间排队（并列按 pool 升序），
    前一半建规则、后一半验；
  - 归零占比 = 回报恰好 -100% 的支数 / 队列总支数；
  - 腰斩占比（趋势表口径）= 回报 <= -50% 的支数 / 队列总支数。

用法：
    cd honest-top && python3 pipeline/verify_independent.py
退出码：全部 PASS 为 0，任一项 FAIL 为 1。
"""

from __future__ import annotations

import json
import os
import sys
from collections import Counter
from datetime import datetime, timezone

BASE = os.path.join(os.path.dirname(__file__), "..")
DATA = os.path.join(BASE, "data")

MIN_VOLUME_24H_USD = 1_000.0
TOP_N = 10
DOWN_THRESHOLD = -0.5

BUCKETS = [
    "-100%（归零/死亡）",
    "-100% ~ -50%",
    "-50% ~ 0%",
    "0% ~ +100%",
    "+100% ~ +500%",
    "+500% 以上",
]

CHECKS = []  # (name, ok, detail)


def check(name, ok, detail=""):
    CHECKS.append((name, bool(ok), detail))
    mark = "PASS" if ok else "FAIL"
    print(f"[{mark}] {name}" + (f" — {detail}" if detail else ""))
    return ok


def load_json(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _parse_time(text):
    text = str(text)
    if "T" in text:
        return datetime.fromisoformat(text.replace("Z", "+00:00"))
    return datetime.fromisoformat(text).replace(tzinfo=timezone.utc)


def _median(values):
    """手工中位数：排序后取中间（偶数个取中间两数均值）。"""
    if not values:
        return None
    ordered = sorted(values)
    n = len(ordered)
    mid = n // 2
    if n % 2:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2.0


def _mean(values):
    if not values:
        return None
    return sum(values) / len(values)


def _round6(x):
    return None if x is None else round(x, 6)


def _pct(x):
    """小数 -> 百分比，1 位小数（与审计 JSON 的 headline 口径一致）。"""
    return None if x is None else round(x * 100, 1)


def _pct_share(part, whole):
    return None if not whole else round(part / whole * 100, 1)


def _bucket(ret):
    if ret == -1.0:
        return 0
    if -1.0 < ret <= -0.5:
        return 1
    if -0.5 < ret <= 0.0:
        return 2
    if 0.0 < ret <= 1.0:
        return 3
    if 1.0 < ret <= 5.0:
        return 4
    return 5


def recompute(snapshot):
    """从一份快照独立重算全部核心数字。返回 (重算结果, 明细)。"""
    pools = snapshot.get("pools") or []
    age = snapshot.get("age_days", 30)
    if not isinstance(age, int) or age <= 0:
        raise ValueError(f"age_days 非正整数：{age!r}")

    rows = []
    for pool in pools:
        snap = (pool.get("snapshots") or {}).get(f"d{age}")
        launch = pool.get("price_launch_usd")
        # 存活：当日快照存在、价格 > 0、成交量 >= 1000
        alive = False
        if snap:
            price = snap.get("price_usd")
            vol = snap.get("volume_24h_usd")
            alive = (
                price is not None and price > 0
                and vol is not None and vol >= MIN_VOLUME_24H_USD
            )
        # 回报：上线价缺失 -> None；无当日快照或价格 <= 0 -> -100%
        if launch is None or launch <= 0:
            ret = None
        elif not snap:
            ret = -1.0
        else:
            price = snap.get("price_usd")
            ret = -1.0 if (price is None or price <= 0) else price / launch - 1.0
        rows.append({
            "pool": pool.get("pool"),
            "token": pool.get("token"),
            "launchpad": pool.get("launchpad"),
            "launched_at": pool.get("launched_at"),
            "alive": alive,
            "return_age": ret,
        })

    n = len(rows)
    n_alive = sum(1 for r in rows if r["alive"])
    n_dead = n - n_alive
    with_ret = [r for r in rows if r["return_age"] is not None]
    rets = [r["return_age"] for r in with_ret]
    rets_alive = [r["return_age"] for r in rows if r["alive"] and r["return_age"] is not None]

    med = _round6(_median(rets))
    mean = _round6(_mean(rets))
    med_alive = _round6(_median(rets_alive))
    mean_alive = _round6(_mean(rets_alive))

    # 幸存者前十：活着的按回报降序，并列 pool 升序
    alive_sorted = sorted(
        [r for r in rows if r["alive"] and r["return_age"] is not None],
        key=lambda r: (-r["return_age"], r["pool"]),
    )
    top10 = alive_sorted[:TOP_N]
    top10_mean = _round6(_mean([r["return_age"] for r in top10])) if top10 else None

    # 诚实前十：全队列按回报降序
    honest_sorted = sorted(
        with_ret, key=lambda r: (-r["return_age"], r["pool"])
    )
    honest_top10 = honest_sorted[:TOP_N]

    # 分布桶
    dist_all = [0] * len(BUCKETS)
    for r in rets:
        dist_all[_bucket(r)] += 1
    dist_alive = [0] * len(BUCKETS)
    for r in rets_alive:
        dist_alive[_bucket(r)] += 1

    # 样本内外切分：按实际上线时间排队对半
    ordered = sorted(
        (r for r in with_ret if r.get("launched_at")),
        key=lambda r: (_parse_time(r["launched_at"]), r["pool"]),
    )
    mid = len(ordered) // 2
    first = [r["return_age"] for r in ordered[:mid]]
    second = [r["return_age"] for r in ordered[mid:]]
    halves = {
        "first": {"n": len(first), "median": _round6(_median(first)), "mean": _round6(_mean(first))},
        "second": {"n": len(second), "median": _round6(_median(second)), "mean": _round6(_mean(second))},
    }

    # 全量生死表：回报降序，None 排最后，并列 pool 升序
    entries_sorted = sorted(
        rows,
        key=lambda r: (r["return_age"] is None, -(r["return_age"] or 0), r["pool"]),
    )

    result = {
        "n": n,
        "n_alive": n_alive,
        "n_dead": n_dead,
        "dead_share": _round6(n_dead / n) if n else None,
        "dead_share_pct": _pct_share(n_dead, n),
        "zero_share_pct": _pct_share(dist_all[0], n),
        "down_half_share_pct_trend": _pct_share(dist_all[0] + dist_all[1], n),
        "down_half_share": _round6(
            sum(1 for r in rets if r <= DOWN_THRESHOLD) / len(rets)) if rets else None,
        "cohort_median": med,
        "cohort_mean": mean,
        "cohort_median_pct": _pct(med),
        "cohort_mean_pct": _pct(mean),
        "survivor_top10_mean": top10_mean,
        "survivor_top10_mean_pct": _pct(top10_mean),
        "inflation_vs_median_pp": (
            None if top10_mean is None or med is None
            else round((top10_mean - med) * 100, 1)),
        "inflation_vs_mean_pp": (
            None if top10_mean is None or mean is None
            else round((top10_mean - mean) * 100, 1)),
        "twin_survivors": {"n": len(rets_alive), "median": med_alive, "mean": mean_alive},
        "twin_full": {"n": len(rets), "median": med, "mean": mean},
        "distribution_full": dist_all,
        "distribution_survivors": dist_alive,
        "halves": halves,
        "top10": [
            {"rank": i + 1, "pool": r["pool"], "token": r["token"],
             "return_age": _round6(r["return_age"]), "alive": r["alive"]}
            for i, r in enumerate(top10)
        ],
        "honest_top10": [
            {"rank": i + 1, "pool": r["pool"], "token": r["token"],
             "return_age": _round6(r["return_age"]), "alive": r["alive"]}
            for i, r in enumerate(honest_top10)
        ],
        "entries": [
            {"rank": i + 1, "pool": r["pool"], "token": r["token"],
             "launchpad": r["launchpad"], "launched_at": r["launched_at"],
             "alive": r["alive"],
             "return_age": None if r["return_age"] is None else _round6(r["return_age"])}
            for i, r in enumerate(entries_sorted)
        ],
    }
    return result, rows


def _eq(a, b):
    if a is None or b is None:
        return a is b
    if isinstance(a, float) or isinstance(b, float):
        return abs(float(a) - float(b)) < 1e-9
    return a == b


def verify_batch(snap_name, audit_name):
    """验一批：快照重算 vs 审计文件逐项对照。"""
    snap = load_json(os.path.join(DATA, snap_name))
    audit = load_json(os.path.join(DATA, audit_name))
    launch_date = (snap.get("window") or {}).get("start", "?")
    print(f"\n== {launch_date} 上线 · {snap_name} vs {audit_name} ==")
    rec, rows = recompute(snap)

    def cmp(label, mine, theirs, fmt="{!r}"):
        ok = _eq(mine, theirs)
        detail = f"重算={fmt.format(mine)} 审计={fmt.format(theirs)}"
        return check(f"{launch_date} {label}", ok, detail)

    cmp("队列 n", rec["n"], audit["cohort"]["n"])
    cmp("活着 n_alive", rec["n_alive"], audit["cohort"]["n_alive"])
    cmp("死亡 n_dead", rec["n_dead"], audit["cohort"]["n_dead"])
    cmp("死亡率 dead_share", rec["dead_share"], audit["cohort"]["dead_share"])
    cmp("死亡率（顶层）", rec["dead_share"], audit["dead_share"])
    cmp("归零率 zero_share_pct（桶0/n）",
        rec["zero_share_pct"], _pct_share(audit["distribution"]["full_cohort"][0], audit["cohort"]["n"]))
    cmp("中位数回报 cohort_median", rec["cohort_median"], audit["cohort_median"])
    cmp("均值回报 cohort_mean", rec["cohort_mean"], audit["cohort_mean"])
    cmp("中位数回报 %", rec["cohort_median_pct"], audit["headline"]["cohort_median_pct"])
    cmp("均值回报 %", rec["cohort_mean_pct"], audit["headline"]["cohort_mean_pct"])
    cmp("幸存者前十均值 survivor_top10_mean",
        rec["survivor_top10_mean"], audit["survivor_top10_mean"])
    cmp("幸存者前十均值 %", rec["survivor_top10_mean_pct"],
        audit["survivor_top10_mean_pct"])
    cmp("虚高（对中位数）inflation_vs_median_pp",
        rec["inflation_vs_median_pp"], audit["headline"]["inflation_vs_median_pp"])
    cmp("虚高（对均值）inflation_vs_mean_pp",
        rec["inflation_vs_mean_pp"], audit["headline"]["inflation_vs_mean_pp"])
    cmp("腰斩占比 down_half_share", rec["down_half_share"], audit["down_half_share"])
    cmp("双胞胎·幸存者 n", rec["twin_survivors"]["n"], audit["twin"]["survivors_only"]["n"])
    cmp("双胞胎·幸存者 median", rec["twin_survivors"]["median"],
        audit["twin"]["survivors_only"]["median"])
    cmp("双胞胎·幸存者 mean", rec["twin_survivors"]["mean"],
        audit["twin"]["survivors_only"]["mean"])
    cmp("双胞胎·全队列 n", rec["twin_full"]["n"], audit["twin"]["full_cohort"]["n"])
    cmp("双胞胎·全队列 median", rec["twin_full"]["median"],
        audit["twin"]["full_cohort"]["median"])
    cmp("双胞胎·全队列 mean", rec["twin_full"]["mean"],
        audit["twin"]["full_cohort"]["mean"])
    cmp("分布桶·全队列", rec["distribution_full"], audit["distribution"]["full_cohort"])
    cmp("分布桶·幸存者", rec["distribution_survivors"],
        audit["distribution"]["survivors_only"])
    cmp("切分·前半 n", rec["halves"]["first"]["n"], audit["halves"]["first"]["n"])
    cmp("切分·前半 median", rec["halves"]["first"]["median"],
        audit["halves"]["first"]["median"])
    cmp("切分·前半 mean", rec["halves"]["first"]["mean"], audit["halves"]["first"]["mean"])
    cmp("切分·后半 n", rec["halves"]["second"]["n"], audit["halves"]["second"]["n"])
    cmp("切分·后半 median", rec["halves"]["second"]["median"],
        audit["halves"]["second"]["median"])
    cmp("切分·后半 mean", rec["halves"]["second"]["mean"],
        audit["halves"]["second"]["mean"])
    cmp("幸存者前十·整表", rec["top10"], audit["survivor_top10"])
    cmp("诚实前十·整表", rec["honest_top10"], audit["honest_top10"])
    cmp("全量生死表·整表（%d 行）" % len(rec["entries"]),
        rec["entries"], audit["entries"])

    # 切分是否真是对半（v3 关键改动）
    n_half = rec["halves"]["first"]["n"] + rec["halves"]["second"]["n"]
    check(f"{launch_date} 切分对半（两半 n 相等或差 1）",
          abs(rec["halves"]["first"]["n"] - rec["halves"]["second"]["n"]) <= 1
          and n_half == len([r for r in rows if r["return_age"] is not None]),
          f"{rec['halves']['first']['n']}/{rec['halves']['second']['n']}")
    # 上线价缺失的池子数（不进回报统计，但计入队列）
    n_no_launch = sum(1 for r in rows if r["return_age"] is None)
    print(f"    （上线价缺失 {n_no_launch} 支，不进回报统计）")
    return rec, rows


def verify_trend(recomputed):
    """验 trend.json：每批一行 + launchpad 拆分，全部用重算数字对照。"""
    print("\n== trend.json 对照 ==")
    trend = load_json(os.path.join(DATA, "trend.json"))
    by_date = {row["launch_date"]: row for row in trend["cohorts"]}
    check("trend 批数 = 审计批数", len(trend["cohorts"]) == len(recomputed),
          f"trend {len(trend['cohorts'])} 批 vs 重算 {len(recomputed)} 批")
    for date, rec in sorted(recomputed.items()):
        row = by_date.get(date)
        check(f"trend {date} 行存在", row is not None)
        if row is None:
            continue
        for label, mine, theirs in [
            ("n", rec["n"], row["n"]),
            ("n_alive", rec["n_alive"], row["n_alive"]),
            ("n_dead", rec["n_dead"], row["n_dead"]),
            ("dead_share_pct", rec["dead_share_pct"], row["dead_share_pct"]),
            ("cohort_median_pct", rec["cohort_median_pct"], row["cohort_median_pct"]),
            ("cohort_mean_pct", rec["cohort_mean_pct"], row["cohort_mean_pct"]),
            ("survivor_top10_mean_pct", rec["survivor_top10_mean_pct"],
             row["survivor_top10_mean_pct"]),
            ("inflation_vs_median_pp", rec["inflation_vs_median_pp"],
             row["inflation_vs_median_pp"]),
            ("down_half_share_pct", rec["down_half_share_pct_trend"],
             row["down_half_share_pct"]),
            ("zero_share_pct", rec["zero_share_pct"], row["zero_share_pct"]),
        ]:
            check(f"trend {date} {label}", _eq(mine, theirs),
                  f"重算={mine!r} trend={theirs!r}")

    # launchpad 拆分：直接从快照重算（存活口径同上）
    for date, rows in sorted(
            {d: r for d, (_, r) in recomputed_rows.items()}.items()):
        split = {}
        for r in rows:
            name = r["launchpad"] or "unknown"
            s = split.setdefault(name, {"n": 0, "n_alive": 0})
            s["n"] += 1
            if r["alive"]:
                s["n_alive"] += 1
        trend_split = (trend.get("launchpad_by_date") or {}).get(date)
        check(f"trend {date} launchpad 拆分存在", trend_split is not None)
        if trend_split is None:
            continue
        check(f"trend {date} launchpad 平台集合",
              set(split) == set(trend_split),
              f"重算={sorted(split)} trend={sorted(trend_split)}")
        for name, s in sorted(split.items()):
            t = trend_split.get(name) or {}
            check(f"trend {date} {name} n/n_alive/dead_share",
                  s["n"] == t.get("n") and s["n_alive"] == t.get("n_alive")
                  and _eq(_pct_share(s["n"] - s["n_alive"], s["n"]), t.get("dead_share_pct")),
                  f"重算={s} trend={t}")
    combined = {}
    for rows in recomputed_rows.values():
        for r in rows[1]:
            name = r["launchpad"] or "unknown"
            c = combined.setdefault(name, {"n": 0, "n_alive": 0})
            c["n"] += 1
            if r["alive"]:
                c["n_alive"] += 1
    trend_comb = trend.get("launchpad_combined") or {}
    check("trend launchpad 合计平台集合", set(combined) == set(trend_comb),
          f"重算={sorted(combined)} trend={sorted(trend_comb)}")
    for name, c in sorted(combined.items()):
        t = trend_comb.get(name) or {}
        check(f"trend 合计 {name}",
              c["n"] == t.get("n") and c["n_alive"] == t.get("n_alive")
              and _eq(_pct_share(c["n"] - c["n_alive"], c["n"]), t.get("dead_share_pct")),
              f"重算={c} trend={t}")


def verify_same_name(rows_by_date):
    """验同名代币：12-08 批 UBF 4 个、QRL 7 个、STRN 7 个，且同名者池子地址前 4 位互不相同。"""
    print("\n== 同名代币区分（12-08 上线批） ==")
    rows = rows_by_date.get("2026-12-08")
    check("12-08 批快照存在", rows is not None)
    if rows is None:
        return
    counts = Counter(r["token"] for r in rows)
    for token, expect in [("UBF", 4), ("QRL", 7), ("STRN", 7)]:
        check(f"12-08 批 {token} 数量", counts.get(token) == expect,
              f"重算={counts.get(token)} 期望={expect}")
    # 同名代币的池子地址前 4 位必须互不相同，否则后缀区分不了
    for token in sorted({t for t, c in counts.items() if c > 1}):
        prefixes = [r["pool"][:4] for r in rows if r["token"] == token]
        check(f"12-08 批同名 {token}（{len(prefixes)} 个）池子前 4 位互不相同",
              len(set(prefixes)) == len(prefixes),
              f"前缀={prefixes}")
    dup_names = {t: c for t, c in counts.items() if c > 1}
    print(f"    12-08 批同名代币共 {len(dup_names)} 种：{dict(sorted(dup_names.items()))}")


def main():
    print("Honest Top 独立重算验证 v4")
    print("输入：data/snapshot-*.json（只读）｜对照：data/audit-*.json、data/trend.json")
    snap_files = sorted(
        f for f in os.listdir(DATA)
        if f.startswith("snapshot-") and f.endswith(".json")
        and f != "snapshot-fixture.json"
    )
    if not snap_files:
        print("FAIL：data/ 下没有真实快照")
        return 1
    recomputed = {}
    global recomputed_rows
    recomputed_rows = {}
    for snap_name in snap_files:
        date = snap_name[len("snapshot-"):-len(".json")]
        audit_name = "audit-%s.json" % date
        if not os.path.exists(os.path.join(DATA, audit_name)):
            check(f"{snap_name} 对应审计文件存在", False, f"缺 {audit_name}")
            continue
        rec, rows = verify_batch(snap_name, audit_name)
        launch_date = (load_json(os.path.join(DATA, snap_name)).get("window") or {}).get("start")
        recomputed[launch_date] = rec
        recomputed_rows[launch_date] = (rec, rows)

    rows_by_date = {d: rows for d, (_, rows) in recomputed_rows.items()}
    verify_trend(recomputed)
    verify_same_name(rows_by_date)

    n_fail = sum(1 for _, ok, _ in CHECKS if not ok)
    n_pass = len(CHECKS) - n_fail
    print(f"\n==== 汇总：{n_pass} PASS / {n_fail} FAIL，共 {len(CHECKS)} 项 ====")
    if n_fail:
        print("未通过项：")
        for name, ok, detail in CHECKS:
            if not ok:
                print(f"  FAIL {name} — {detail}")
        return 1
    print(f"全部通过：{len(recomputed)} 批核心数字均由第二套脚本从原始快照独立算出、与审计文件逐项一致。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
