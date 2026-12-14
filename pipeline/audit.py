"""Honest Top — 幸存者偏差审计核心计算.

纯函数、确定性、可复现：同一份快照永远算出同一份结果。
没有网络、没有随机、没有 AI 生成。所有数字都是四则运算。

方法论（来源：知识库「回测方法论：幸存者偏差-free」，Graveyard）：
  1. 队列采集：新池一出现就记下来，死池留在数据里；
  2. 固定年龄快照：上线后 1、3、7、30 天取价格与流动性；
  3. 每个结果旁边放幸存者-only 双胞胎对照；
  4. 诚实 limits 写出来，不藏。

存活判定（写死、可复现，大白话；2026-12-07 v1 定稿）：
  OHLCV 只有价格与成交量，没有历史流动性与交易笔数，所以原定的
  “流动性 >= 1000 美元且 24h 交易 >= 10 笔”没法用历史数据判——
  改用成交量口径：审计年龄那天的日线同时满足以下两条才算活着：
    - 当日成交量 >= 1,000 美元（有真实交易；阈值与原流动性下限同量级）
    - 当日收盘价 > 0（还有价）
  否则 = 死了。没有审计年龄那天快照的池子 = 死了（池子已消失）。
  live 定时快照（能拿到历史流动性）是下一版的路，v1 不走——
  历史流动性取不到就是取不到，不编。

审计年龄：快照里的 age_days 决定（缺省 30 天，fixture/演示沿用）；
  v1 真实快照 age_days=1（昨天上线的池子，今天看 1 日回报）。
  回报、存活、榜单、分布全部按这个年龄算，数学口径本身不变：
  回报 = 审计年龄那天价格 / 上线价格 - 1；消失的池子按 -100% 计。

榜单口径：
  - 幸存者榜：只看活着的池子，按审计年龄回报排前十。
  - 诚实榜：全队列（死池也在内）按审计年龄回报排前十。
  - headline 虚高 = 幸存者前十均值 - 全队列中位数（百分点）。
"""

from __future__ import annotations

import statistics
from datetime import datetime, timezone

# ---- 写死的判定常量（方法论的一部分，不许运行时改）----
MIN_VOLUME_24H_USD = 1_000.0  # 审计年龄那天仍算"有真实交易"的成交量下限
AGE_DAYS = 30                # 缺省审计年龄：上线后第 30 天（快照可覆盖）
TOP_N = 10                   # 榜单取前十
DOWN_THRESHOLD = -0.5        # 腰斩：回报 <= -50%

# 分布桶（回报区间，左开右闭；第一桶只装恰好 -100% 的归零池）
BUCKET_LABELS = [
    "-100%（归零/死亡）",
    "-100% ~ -50%",
    "-50% ~ 0%",
    "0% ~ +100%",
    "+100% ~ +500%",
    "+500% 以上",
]


def _parse_date(value):
    """ISO 日期/时间 -> datetime（naive 按 UTC 计）。"""
    text = str(value)
    if "T" in text:
        return datetime.fromisoformat(text.replace("Z", "+00:00"))
    return datetime.fromisoformat(text).replace(tzinfo=timezone.utc)


def _age_snapshot(pool, age_days):
    """取审计年龄那天的快照（d1 / d30 等）。"""
    return (pool.get("snapshots") or {}).get(f"d{age_days}")


def is_alive(pool, age_days=AGE_DAYS):
    """审计年龄那天是否还活着（见模块 docstring 的成交量判定规则）。"""
    snap = _age_snapshot(pool, age_days)
    if not snap:
        return False
    price = snap.get("price_usd")
    volume = snap.get("volume_24h_usd")
    if price is None or price <= 0:
        return False
    if volume is None:
        return False
    return volume >= MIN_VOLUME_24H_USD


def return_at_age(pool, age_days=AGE_DAYS):
    """审计年龄那天的回报（小数，如 0.5 = +50%）。缺上线价返回 None。"""
    launch = pool.get("price_launch_usd")
    if launch is None or launch <= 0:
        return None
    snap = _age_snapshot(pool, age_days)
    if not snap:
        return -1.0
    price = snap.get("price_usd")
    if price is None or price <= 0:
        return -1.0
    return price / launch - 1.0


def return_30d(pool):
    """30 日回报（兼容旧名；审计本身用 return_at_age 按快照年龄算）。"""
    return return_at_age(pool, AGE_DAYS)


def _bucket_index(ret):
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


def _distribution(returns):
    counts = [0] * len(BUCKET_LABELS)
    for ret in returns:
        counts[_bucket_index(ret)] += 1
    return counts


def _stats(returns):
    """一组回报的中位数 / 均值（空组返回 None）。"""
    if not returns:
        return {"n": 0, "median": None, "mean": None}
    return {
        "n": len(returns),
        "median": round(statistics.median(returns), 6),
        "mean": round(statistics.mean(returns), 6),
    }


def _top_n(entries, n=TOP_N):
    """按回报降序取前 n；并列时按 pool id 升序（保证确定性）。"""
    ordered = sorted(entries, key=lambda e: (-e["return_age"], e["pool"]))
    return [
        {"rank": i + 1, "pool": e["pool"], "token": e["token"],
         "return_age": round(e["return_age"], 6),
         "alive": e["alive"]}
        for i, e in enumerate(ordered[:n])
    ]


def _pct(value):
    return None if value is None else round(value * 100, 1)


def audit(snapshot):
    """对一份快照做完整审计。输入见 data/snapshot-fixture.json 的结构。

    审计年龄取快照的 age_days（缺省 30 天）：回报、存活、榜单全部按这个年龄算。
    """
    pools = snapshot.get("pools") or []
    window = snapshot.get("window") or {}
    age_days = snapshot.get("age_days", AGE_DAYS)
    if not isinstance(age_days, int) or age_days <= 0:
        raise ValueError(f"age_days 必须是正整数，得到 {age_days!r}")

    entries = []
    for pool in pools:
        entries.append({
            "pool": pool.get("pool"),
            "token": pool.get("token"),
            "launchpad": pool.get("launchpad"),
            "launched_at": pool.get("launched_at"),
            "alive": is_alive(pool, age_days),
            "return_age": return_at_age(pool, age_days),
        })

    alive = [e for e in entries if e["alive"]]
    dead = [e for e in entries if not e["alive"]]
    with_return = [e for e in entries if e["return_age"] is not None]
    returns_all = [e["return_age"] for e in with_return]
    returns_alive = [e["return_age"] for e in alive if e["return_age"] is not None]

    survivor_top10 = _top_n([e for e in alive if e["return_age"] is not None])
    honest_top10 = _top_n(with_return)

    stats_all = _stats(returns_all)
    stats_alive = _stats(returns_alive)
    survivor_top10_mean = (
        round(statistics.mean([e["return_age"] for e in survivor_top10]), 6)
        if survivor_top10 else None
    )

    # 半程切分（样本内外切分）：按上线时间把带回报的池子排队，前一半建规则、
    # 后一半验。旧版按上线窗口的中点切：1 天窗口里窗口起止是同一天，中点
    # 等于窗口起点，前一半永远是空的——2026-12-09 的 12-08 批就是 n=0。
    # v3 起按实际上线时间的中位数切，两半都有数。
    halves = {"first": None, "second": None}
    try:
        ordered = sorted(
            (e for e in with_return if e.get("launched_at")),
            key=lambda e: (_parse_date(e["launched_at"]), e["pool"]),
        )
        mid = len(ordered) // 2
        halves = {
            "first": _stats([e["return_age"] for e in ordered[:mid]]),
            "second": _stats([e["return_age"] for e in ordered[mid:]]),
        }
    except (KeyError, TypeError, ValueError):
        pass

    # 全量生死表：每枚币一行，按回报降序（与榜单同序），供 v3 页面
    # 的自选窗口 + launchpad 筛选直接用，不再只给前十。
    # 上线价缺失的池子回报记 null、排在最后，但仍在表里（队列人数与
    # 死活照算，只是不进回报统计）。
    entries_sorted = sorted(
        entries,
        key=lambda e: (
            e["return_age"] is None,
            -(e["return_age"] or 0),
            e["pool"],
        ),
    )
    entries_out = [
        {"rank": i + 1, "pool": e["pool"], "token": e["token"],
         "launchpad": e["launchpad"], "launched_at": e["launched_at"],
         "alive": e["alive"],
         "return_age": None if e["return_age"] is None else round(e["return_age"], 6)}
        for i, e in enumerate(entries_sorted)
    ]

    inflation_median = (
        None if survivor_top10_mean is None or stats_all["median"] is None
        else round((survivor_top10_mean - stats_all["median"]) * 100, 1)
    )
    inflation_mean = (
        None if survivor_top10_mean is None or stats_all["mean"] is None
        else round((survivor_top10_mean - stats_all["mean"]) * 100, 1)
    )

    return {
        "cohort": {
            "window": window,
            "n": len(entries),
            "n_alive": len(alive),
            "n_dead": len(dead),
            "dead_share": round(len(dead) / len(entries), 6) if entries else None,
        },
        "survivor_top10": survivor_top10,
        "survivor_top10_mean": survivor_top10_mean,
        "survivor_top10_mean_pct": _pct(survivor_top10_mean),
        "honest_top10": honest_top10,
        "entries": entries_out,
        "headline": {
            "survivor_top10_mean_pct": _pct(survivor_top10_mean),
            "cohort_median_pct": _pct(stats_all["median"]),
            "cohort_mean_pct": _pct(stats_all["mean"]),
            # headline 虚高（百分点）：幸存者前十均值 - 全队列中位数
            "inflation_vs_median_pp": inflation_median,
            "inflation_vs_mean_pp": inflation_mean,
        },
        "cohort_median": stats_all["median"],
        "cohort_mean": stats_all["mean"],
        "dead_share": round(len(dead) / len(entries), 6) if entries else None,
        "down_half_share": (
            round(sum(1 for r in returns_all if r <= DOWN_THRESHOLD) / len(returns_all), 6)
            if returns_all else None
        ),
        "twin": {
            "survivors_only": stats_alive,
            "full_cohort": stats_all,
        },
        "distribution": {
            "buckets": BUCKET_LABELS,
            "full_cohort": _distribution(returns_all),
            "survivors_only": _distribution(returns_alive),
        },
        "halves": halves,
        "method": {
            "age_days": age_days,
            "min_volume_24h_usd": MIN_VOLUME_24H_USD,
            "top_n": TOP_N,
            "down_threshold": DOWN_THRESHOLD,
            "limits": [
                "队列枚举有偏：免 key 的 pools 列表只给前 200 名（按热度排），彻底归零的池子进不了榜，死币占比与 headline 虚高都是下限，不是全队列真相。",
                "审计年龄那天的日线在当天结束前不完整，收盘价 = 取数时最新价。",
                "快照稀疏：两次快照之间的死亡要到下一次快照才看见。",
                "OHLCV 的 bar 内路径不可见：bar 内先跌后涨与先涨后跌无法区分。",
                "OHLCV 没有历史流动性与交易笔数，存活只按当日成交量判：还剩成交量但价格跌没的池子仍算活着。",
                "回报以快照价格计，不含交易滑点与手续费；死池按归零计，不抹掉。",
                "上线价格缺失的池子不进回报统计，但仍计入队列人数与死活。",
            ],
        },
    }
