"""快照加载与结构校验（纯标准库，无网络）。

快照结构（见 data/snapshot-fixture.json）：
  {
    "window": {"start": "2026-11-01", "end": "2026-11-15", "network": "solana"},
    "source": "fixture" | "coingecko",
    "pools": [
      {
        "pool": "池子地址",
        "token": "代币符号",
        "launchpad": "pump.fun",
        "launched_at": "2026-11-02T10:00:00Z",
        "price_launch_usd": 1.0,          # 上线价格；缺失则不进回报统计
        "snapshots": {
          "d1":  {"price_usd": .., "liquidity_usd": .., "txns_24h": .., "volume_24h_usd": ..},
          "d3":  {...},
          "d7":  {...},
          "d30": {...}                     # 缺失 = 池子在 30 天前已消失
        }
      }
    ]
  }

校验只拦结构性错误（缺字段、类型不对、负数价格），不拦业务判断：
死池、缺快照都是合法数据，审计模块会按规则处理。
"""

from __future__ import annotations

import json

REQUIRED_POOL_FIELDS = ("pool", "token", "launched_at")
SNAPSHOT_AGES = ("d1", "d3", "d7", "d30")
SNAPSHOT_FIELDS = ("price_usd", "liquidity_usd", "txns_24h", "volume_24h_usd")


def validate_snapshot(data):
    """校验一份快照 dict。返回 (warnings: list[str])；结构错误抛 ValueError。"""
    if not isinstance(data, dict):
        raise ValueError("快照顶层必须是对象")
    pools = data.get("pools")
    if not isinstance(pools, list):
        raise ValueError("快照缺少 pools 数组")
    window = data.get("window") or {}
    if not isinstance(window, dict):
        raise ValueError("window 必须是对象")
    age_days = data.get("age_days")
    if age_days is not None and (
        not isinstance(age_days, int) or isinstance(age_days, bool) or age_days <= 0
    ):
        raise ValueError("age_days 必须是正整数")

    warnings = []
    seen = set()
    for i, pool in enumerate(pools):
        if not isinstance(pool, dict):
            raise ValueError(f"pools[{i}] 不是对象")
        for field in REQUIRED_POOL_FIELDS:
            if pool.get(field) is None:
                raise ValueError(f"pools[{i}] 缺少字段 {field}")
        if pool["pool"] in seen:
            raise ValueError(f"池子地址重复：{pool['pool']}")
        seen.add(pool["pool"])

        launch = pool.get("price_launch_usd")
        if launch is None:
            warnings.append(f"{pool['pool']} 缺上线价格，不进回报统计")
        elif not isinstance(launch, (int, float)) or launch <= 0:
            raise ValueError(f"pools[{i}] price_launch_usd 必须是正数")

        snapshots = pool.get("snapshots") or {}
        if not isinstance(snapshots, dict):
            raise ValueError(f"pools[{i}] snapshots 必须是对象")
        for age, snap in snapshots.items():
            if age not in SNAPSHOT_AGES:
                raise ValueError(f"pools[{i}] 未知快照年龄 {age}")
            if not isinstance(snap, dict):
                raise ValueError(f"pools[{i}] snapshots.{age} 不是对象")
            for field in SNAPSHOT_FIELDS:
                value = snap.get(field)
                if value is not None and (
                    not isinstance(value, (int, float)) or value < 0
                ):
                    raise ValueError(
                        f"pools[{i}] snapshots.{age}.{field} 必须是非负数"
                    )
    return warnings


def load_snapshot(path):
    """读一份快照 JSON，校验后返回 (data, warnings)。"""
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    return data, validate_snapshot(data)
