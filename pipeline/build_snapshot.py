"""建真实快照：GeckoTerminal 免 key 路取 Solana 池子，落盘 data/snapshot-YYYYMMDD.json。

用法（在 honest-top 目录下）：
    python3 pipeline/build_snapshot.py [--date YYYY-MM-DD] [--out data/snapshot-20261207.json]

队列口径（v1 定稿，理由见 V1-NOTE.md）：
  - 窗口：滚动 1 天——取昨天（默认 UTC 昨天，2026-12-06）上线的池子，
    审计年龄 1 天（age_days=1）。30 天窗口靠 new_pools 翻页取不到
    （只放行最近几分钟的新池），pools 列表前 200 里 11 月的池子只剩 1 支；
    30 天审计要等 live 采集的队列满 30 天（或 Analyst megafilter）。
  - 枚举：pools 列表第 1–10 页（200 支，按热度排），按 pool_created_at
    筛出目标日期上线的池子。彻底归零的池子进不了前 200，所以死币占比
    是下限——快照 meta 里写明，不藏。
  - 每个池子取日线 OHLCV（limit=5 足够）：上线价 = 上线日 bar 开盘价，
    d1 = 次日 bar 收盘价（当天未结束时 = 最新价）与成交量。
  - 不造假数据：取不到的字段填 None；没有 bar 的池子仍留在队列里
    （回报不进统计、死活判死）。

取数成本：10 次列表 + 每池 1 次 OHLCV，2.1 秒节流，77 支池子约 3 分钟。
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, __file__.rsplit("/", 2)[0])

from pipeline.fetch import fetch_pool_ohlcv, fetch_top_pools, pool_to_snapshot_entry  # noqa: E402


def build(target_date, out_path):
    pools = fetch_top_pools(api_key=None, max_pages=10)
    print(f"pools 列表取到 {len(pools)} 支（10 页）")
    seen = {}
    for pool in pools:
        if pool.get("address"):
            seen[pool["address"]] = pool
    cohort = [p for p in seen.values()
              if (p.get("pool_created_at") or "")[:10] == target_date]
    print(f"其中 {target_date} 上线：{len(cohort)} 支")
    if not cohort:
        raise SystemExit(f"队列为空：{target_date} 在 pools 列表前 10 页里一支都没有")

    entries = []
    for pool in sorted(cohort, key=lambda p: p["address"]):
        name = pool.get("name") or ""
        token = name.split(" / ")[0].strip() if " / " in name else (name or pool["address"][:8])
        entry = pool_to_snapshot_entry(
            pool["address"], token, pool["pool_created_at"],
            launchpad=pool.get("dex"), api_key=None,
        )
        entries.append(entry)
        d1 = entry["snapshots"].get("d1")
        print(f"  {token} {pool['address'][:8]}… "
              f"launch={entry['price_launch_usd']} d1={d1}")

    snapshot = {
        "window": {"start": target_date, "end": target_date, "network": "solana"},
        "source": "geckoterminal",
        "age_days": 1,
        "fetched_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "enumeration": (
            "GeckoTerminal pools 列表第 1-10 页（200 支，按热度排），按 pool_created_at "
            f"筛出 {target_date} 上线的池子。new_pools 只放行最近几分钟的新池，"
            "11 月窗口靠翻页取不到；彻底归零的池子进不了前 200，死币占比是下限。"
        ),
        "pools": entries,
    }
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(snapshot, fh, ensure_ascii=False, indent=2, sort_keys=True)
        fh.write("\n")
    print(f"写出 {out_path}：{len(entries)} 支池子")
    return snapshot


def main(argv):
    parser = argparse.ArgumentParser(description="建 GeckoTerminal 真实快照")
    parser.add_argument("--date", default=None,
                        help="目标上线日期 YYYY-MM-DD（默认 UTC 昨天）")
    parser.add_argument("--out", default=None,
                        help="输出路径（默认 data/snapshot-YYYYMMDD.json，取数当天）")
    args = parser.parse_args(argv)
    today = datetime.now(timezone.utc).date()
    target = args.date or (today - timedelta(days=1)).isoformat()
    out = args.out or f"data/snapshot-{today.strftime('%Y%m%d')}.json"
    build(target, out)


if __name__ == "__main__":
    main(sys.argv[1:])
