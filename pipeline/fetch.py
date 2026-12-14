"""取数：队列采集 + 池子 OHLCV 历史（CoinGecko API，GeckoTerminal 免 key 兜底）。

2026-12-07 spike 实测结论（写进 tech-notes.md）：
  - CoinGecko API `new_pools`：无 key 只放行第 1–2 页（约 40 支、约 1 分钟的新池），
    第 3 页起 401；`ohlcv` 与 `megafilter` 无 key 直接 401。
  - GeckoTerminal 免 key：`new_pools` 放行第 1–10 页（约 200 支、约 5 分钟的新池），
    第 11 页起 401（"max page 10"）；`ohlcv/day` 免 key 可用，但日线最多约 183 根
    bar（约 6 个月历史），`before_timestamp` 翻页无效；小时线 limit=1000 足额返回。
  - 两边是同一套数据（CoinGecko onchain 就是 GeckoTerminal 供数）：只有 base URL
    与鉴权头不同，响应结构相同。所以有 key 走 CoinGecko，无 key 自动走 GeckoTerminal，
    调用方不用改。
  - 免费档限流约 30 次/分钟：每次调用后睡 2.1 秒，429 自动退避重试。
  - 历史窗口队列（例如 11 月 1–15 日）靠 new_pools 翻页取不到：Solana 每天上万新池，
    11 月窗口在几万页之后。历史队列要走 megafilter（Analyst 独占）或 live 采集。
    v1 队列口径 12 月 8 日按这个结论定。
  - OHLCV 只有价格与成交量，没有历史流动性：存活判定用的 d30 流动性/交易笔数，
    只能 live 采集（像 Graveyard 那样定时快照）或改用成交量口径。12 月 8 日 v1 定。

key 只走 .env（见 .env.example），前端永远见不到。
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

API_BASE = "https://api.coingecko.com/api/v3"
GT_BASE = "https://api.geckoterminal.com/api/v2"

# 免费档约 30 次/分钟：留余量，每次调用后睡 2.1 秒。
THROTTLE_SECONDS = 2.1
MAX_RETRIES = 3


def load_env(path=".env"):
    """读 .env（只有 KEY=VALUE 行，不解析引号、不执行任何东西）。"""
    env = {}
    if not os.path.exists(path):
        return env
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            env[key.strip()] = value.strip().strip("\"'")
    return env


def get_api_key():
    """取 key：环境变量优先，其次 .env。没有就返回 None（走免 key 路径），不报错。"""
    return os.environ.get("COINGECKO_API_KEY") or load_env().get("COINGECKO_API_KEY") or None


def _get_json(url, api_key=None):
    """GET 一个 JSON，带节流与 429 退避。401 直接抛错说明，不重试。"""
    headers = {"Accept": "application/json"}
    if api_key:
        headers["x-cg-demo-api-key"] = api_key
    last_error = None
    for attempt in range(MAX_RETRIES):
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.load(resp)
            time.sleep(THROTTLE_SECONDS)
            return data
        except urllib.error.HTTPError as exc:
            if exc.code == 429 and attempt < MAX_RETRIES - 1:
                time.sleep(5 * (attempt + 1))
                continue
            if exc.code == 401:
                raise RuntimeError(
                    f"401：这个端点/页码需要 CoinGecko API key：{url}"
                ) from exc
            raise RuntimeError(f"HTTP {exc.code}：{url}") from exc
        except urllib.error.URLError as exc:
            last_error = exc
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"取数失败（{MAX_RETRIES} 次重试后）：{url}：{last_error}")


def _base(api_key):
    return API_BASE if api_key else GT_BASE


def _onchain_path(api_key, suffix):
    """同一端点两边路径不同：CoinGecko 是 /onchain/…，GeckoTerminal 直接是 /…。"""
    if api_key:
        return "/onchain" + suffix
    return suffix


def fetch_top_pools(api_key=None, max_pages=10):
    """取 GeckoTerminal/CoinGecko 的池子列表（按 24h 热度排序的前 N 页）。

    免 key 走 GeckoTerminal：只放行第 1–10 页（每页 20 支），第 11 页起 401。
    返回 pool 属性 dict 列表（含 address / name / pool_created_at / dex）。
    注意：这个列表按热度排，彻底归零的池子进不了前 200——用它枚举队列时，
    死币占比只能是下限（见 V1-NOTE），不是全队列真相。
    """
    base = _base(api_key)
    pools = []
    for page in range(1, max_pages + 1):
        try:
            data = _get_json(
                f"{base}{_onchain_path(api_key, '/networks/solana/pools')}?page={page}",
                api_key,
            )
        except RuntimeError as exc:
            if "401" in str(exc):
                break
            raise
        batch = data.get("data") or []
        if not batch:
            break
        for item in batch:
            attrs = item.get("attributes") or {}
            dex = ((item.get("relationships") or {}).get("dex") or {}).get("data") or {}
            pools.append({
                "address": attrs.get("address"),
                "name": attrs.get("name"),
                "pool_created_at": attrs.get("pool_created_at"),
                "dex": dex.get("id"),
            })
    return pools


def fetch_new_pools(api_key=None, max_pages=10):
    """取按创建时间倒序的新池（Solana）。返回 pool 属性 dict 列表。

    有 key 走 CoinGecko（页数上限待 Demo key 到手后实测）；
    无 key 走 GeckoTerminal，只放行第 1–10 页（约 200 支、约 5 分钟的新池），
    到 401 即停，不报错——调用方按返回的池子数自行判断窗口够不够。
    """
    base = _base(api_key)
    pools = []
    for page in range(1, max_pages + 1):
        try:
            data = _get_json(
                f"{base}{_onchain_path(api_key, '/networks/solana/new_pools' )}?page={page}", api_key
            )
        except RuntimeError as exc:
            if "401" in str(exc):
                break
            raise
        batch = data.get("data") or []
        if not batch:
            break
        pools.extend(batch)
    return pools


def fetch_pool_ohlcv(api_key=None, pool_address=None, timeframe="day", aggregate=1,
                     limit=1000):
    """取单个池子的 OHLCV 历史。返回 ohlcv_list（[时间戳, 开, 高, 低, 收, 量]）。

    免 key 走 GeckoTerminal：日线最多约 183 根 bar（约 6 个月），
    11 月 1–15 日队列的 1/3/7/30 天快照都在窗口内，够用；
    2026 年 6 月之前上线的池子早期历史取不到。
    """
    base = _base(api_key)
    data = _get_json(
        f"{base}{_onchain_path(api_key, f'/networks/solana/pools/{pool_address}/ohlcv/{timeframe}')}?aggregate={aggregate}&limit={limit}",
        api_key,
    )
    return data.get("data", {}).get("attributes", {}).get("ohlcv_list", [])


def fetch_pool_detail(api_key=None, pool_address=None):
    """取单个池子现状（当前流动性、价格、24h 交易量/笔数）。"""
    base = _base(api_key)
    data = _get_json(
        f"{base}{_onchain_path(api_key, f'/networks/solana/pools/{pool_address}')}", api_key
    )
    return (data.get("data") or {}).get("attributes", {})


def pool_to_snapshot_entry(pool_address, token, launched_at, launchpad=None,
                           api_key=None):
    """用真实 OHLCV 给一个池子建快照条目（snapshot.py 的结构）。

    上线价格 = 上线当天的日线开盘价；若上线日无 bar（免费档 183 根上限截断了
    早期历史），用最早可取到的 bar 开盘价代替，并在 launch_price_source 里写明。
    d1/d3/d7/d30 = 上线后第 N 天的日线收盘价与成交量；流动性与交易笔数的历史
    取不到（OHLCV 不含），填 None——audit 用成交量口径判存活（dN 成交量 >= 1000
    美元且价格 > 0 才算活），缺 dN 快照的池子判死、回报记 -100%。
    注意：dN 当天的日线在当天结束前是不完整的，收盘价 = 取数时最新价。
    """
    bars = fetch_pool_ohlcv(api_key, pool_address, timeframe="day", limit=1000)
    by_date = {}
    for bar in bars:
        day = datetime.fromtimestamp(bar[0], tz=timezone.utc).date()
        by_date[day] = bar
    launch_day = datetime.fromisoformat(
        launched_at.replace("Z", "+00:00")).date()

    if launch_day in by_date:
        launch_price = by_date[launch_day][1]
        launch_source = "bar_on_launch_day"
    elif by_date:
        earliest = min(by_date)
        launch_price = by_date[earliest][1]
        launch_source = f"earliest_available_bar:{earliest.isoformat()}"
    else:
        launch_price = None
        launch_source = "no_bars"

    snapshots = {}
    for age, key in ((1, "d1"), (3, "d3"), (7, "d7"), (30, "d30")):
        day = launch_day + timedelta(days=age)
        bar = by_date.get(day)
        if bar is None:
            continue
        snapshots[key] = {
            "price_usd": bar[4],
            "liquidity_usd": None,
            "txns_24h": None,
            "volume_24h_usd": bar[5],
        }

    entry = {
        "pool": pool_address,
        "token": token,
        "launched_at": launched_at,
        "price_launch_usd": launch_price,
        "launch_price_source": launch_source,
        "snapshots": snapshots,
    }
    if launchpad:
        entry["launchpad"] = launchpad
    return entry
