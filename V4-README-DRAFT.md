# Honest Top / 诚实榜

**所有人都在晒“涨幅榜前十涨了 200%”，Honest Top 把死掉的币算回去，重排一张诚实的榜，算出 headline 数字到底虚高了多少。**

Long Tail 黑客松（CoinGecko × Superteam），Analytics, Data & Media 赛道。真实数据版（2026-12-11 收数）：五批出生队列共 558 支 Solana 新池，1 日审计——**439 支已死（78.7%），360 支直接归零（64.5%），全队列中位数 -100.0%**。只看幸存者，前十名仍能涨出天文数字：最新一批（12-10 上线，125 支）幸存者前十均值 **+644,687.5%**，headline 虚高 **644,787.5 个百分点**。

## 五批队列，一句话结论

| 上线日 | 池子 | 死 | 归零 | 中位数 | 幸存者前十均值 | headline 虚高 |
|---|---|---|---|---|---|---|
| 12-06 | 76 | 65.8% | 38.2% | -95.6% | +12,826.6% | 12,922.2 pp |
| 12-07 | 122 | 76.2% | 66.4% | -100.0% | +70,681.8% | 70,781.8 pp |
| 12-08 | 118 | 86.4% | 75.4% | -100.0% | +214,865.3% | 214,965.3 pp |
| 12-09 | 117 | 82.1% | 67.5% | -100.0% | +13,590.3% | 13,690.3 pp |
| 12-10 | 125 | 78.4% | 65.6% | -100.0% | +644,687.5% | 644,787.5 pp |

**死币占比在 65.8%–86.4% 之间摆动，中位数四批都是 -100%，但 headline 虚高在 13,690 到 644,788 个百分点之间乱跳。** 虚高不是趋势，是方差：它由前十名里最野的那几支决定。12-10 这批里，一支 AU79 一天涨了 **+5,264,755%**，占了前十均值的 81.7%；前四名都在 +3,600% 以上。同一批按上线时间对半切，前半均值 +103,827.5%，后半只有 +4.9%，两半中位数却都是 -100%。**看中位数，死法五天都一样；看 headline，每天都是新故事。** 这正是这张榜要讲的：涨幅榜的数字不是假的，是只挑了活着的来讲。

## 本地跑起来（一条命令）

```sh
cd honest-top
python3 -m http.server 8000
# 打开 http://localhost:8000/site/
```

跑测试（零网络）：

```sh
python3 -m unittest discover -s tests -v
node tests/share.test.js
```

重新算审计结果（真实批次会自动更新 `data/latest.json`，页面下次打开就读新一批）：

```sh
python3 pipeline/run_audit.py data/snapshot-20261211.json data/audit-20261211.json
python3 pipeline/build_trend.py   # 刷新多日趋势表 data/trend.json
```

重新取真实快照（GeckoTerminal 免 key，约 4 分钟）：

```sh
python3 pipeline/build_snapshot.py   # 默认取昨天上线的池子 -> data/snapshot-YYYYMMDD.json
```

独立重算验证（第二套脚本，从原始快照出发重算，与审计文件逐项对数）：

```sh
python3 pipeline/verify_independent.py   # 271 项全过（五批）
```

## 结构

| 路径 | 作用 |
|---|---|
| `site/` | 零依赖静态站（HTML/CSS/JS）：双榜对照 + 偏差数字 + 双胞胎对照 |
| `pipeline/audit.py` | 核心审计计算：纯函数、确定性、可复现 |
| `pipeline/snapshot.py` | 快照加载与结构校验 |
| `pipeline/fetch.py` | 取数：GeckoTerminal 免 key（无 key 自动走这条路）+ CoinGecko（有 key 时） |
| `pipeline/build_snapshot.py` | 队列枚举 + 逐池取 OHLCV → 真实快照 JSON |
| `pipeline/build_trend.py` | 多日趋势：各批审计拼成趋势表 + 按 launchpad 的存活拆分 |
| `pipeline/run_audit.py` | 快照 -> 审计结果 JSON（逐字节确定）；真实批次同时写 `data/latest.json` 指针 |
| `pipeline/verify_independent.py` | 独立重算：第二套实现从原始快照重算全部核心数字，逐项对照审计文件 |
| `site/share.js` | 分享文案：X 串文 + 报告 .txt，纯函数（Node 测试直接验） |
| `data/snapshot-20261211.json` | **真实快照：125 支 12 月 10 日上线的 Solana 池子，GeckoTerminal 实取** |
| `data/audit-20261211.json` | 真实审计结果（页面渲染用；当前最新一批见 `data/latest.json`） |
| `data/trend.json` | 多日趋势表：五批队列对照 + launchpad 拆分（由 build_trend.py 生成） |
| `data/latest.json` | 最新一批指针：`{audit, snapshot}`，页面每次打开先读它 |
| `data/snapshot-fixture.json` | 合成演示快照：12 支池子，含 2 支死池，已知答案（只用于测试） |
| `data/audit-fixture.json` | 由 fixture 算出的审计结果 |
| `tests/test_audit.py` | 35 个数学测试：手算对照 + 成交量存活 + 年龄 plumbing + 全量生死表 + 样本内外切分，零网络可跑 |
| `tests/test_trend.py` | 6 个趋势测试：五批手算数字 + launchpad 拆分 + latest 指针规则 + 趋势行带文件名 |
| `tests/share.test.js` | 分享文案测试：各批真实审计 JSON 验推文长度、关键数字、报告确定性（`node tests/share.test.js`） |
| `V1-NOTE.md` | v1 真实数据笔记：核心数字、两个口径的决定、取数限制、没解决的事 |
| `V2-NOTE.md` | v2 笔记：多日趋势、launchpad 拆分结论、自动跟最新一批 |
| `V3-NOTE.md` | v3 笔记：自选窗口、全量生死表、样本内外切分修口径、X 串文与报告 |
| `V4-README-DRAFT.md` | 本文件：v4 README 草稿（五批数字，待绽审后替换 README.md） |
| `DEMO-SCRIPT-v4.md` | v4 演示视频脚本（≤3 分钟，英文旁白 + 分镜） |

## 方法论（大白话）

1. **队列采集**：滚动 1 天窗口——昨天上线的池子一出现就记下来，死池留在数据里，不删。队列按天滚动（例如 12 月 10 日取数时是 2026-12-10 上线的 125 支，取自 GeckoTerminal pools 列表前 200 名）。
2. **固定年龄快照**：每个池子在审计年龄那天取价格与成交量（v1 是上线后第 1 天）。
3. **什么算活着**：审计年龄那天当日成交量 ≥ 1,000 美元，并且价格 > 0；两条都满足才算活，否则算死；没有那天快照的池子算死。OHLCV 没有历史流动性，所以不用流动性口径（原口径见 V1-NOTE）。
4. **回报**：审计年龄那天价格 / 上线价格 - 1；消失的池子按 -100% 计。
5. **headline 虚高**：幸存者前十均值 − 全队列中位数（百分点）。
6. 每个结果旁边放**幸存者-only 双胞胎对照**；诚实 limits 写进页面，不藏。
7. **枚举偏差（最大的 limits）**：pools 列表只给按热度排的前 200 名，彻底归零的池子进不了榜，所以死币占比与 headline 虚高都是**下限**，不是全队列真相。30 天审计要等 live 采集的队列满 30 天（或 Analyst key + megafilter）。
8. **样本内外切分**：每批按实际上线时间排队对半切，前一半建规则、后一半验。五批两半的中位数全是 -100% 或 -99% 起步，死法在两半里一模一样——结论不靠某一半的运气。

方法论来源：知识库「回测方法论：幸存者偏差-free」（Graveyard：全队列采集 + 固定年龄快照 + 死池留在数据里 + 双胞胎对照 + 样本内外切分 + 诚实 limits）。

## 独立重算（v4 新做）

`pipeline/verify_independent.py` 是第二套实现，不复用 `audit.py` 的代码：直接读 `data/snapshot-*.json` 原始快照，重算每批的队列人数、死活、死亡率、归零率、中位数、均值、幸存者前十均值、虚高（对中位数/对均值）、腰斩占比、双胞胎对照、分布桶、样本内外切分，再逐项对照 `data/audit-*.json` 与 `data/trend.json`。**2026-12-11 跑：271 项全过，0 失败，五批全覆盖。** 测试套件同步更新到五批：41 个 Python 测试 + Node 分享测试全过。

## How CoinGecko API is used

全部计算来自 GeckoTerminal 公开数据（CoinGecko onchain 同源，network=solana），**免 key**：
- 队列：`GET /networks/solana/pools?page=1..10`（按热度排的前 200 支，按 `pool_created_at` 筛出目标日期上线的池子；`new_pools` 只放行最近几分钟的新池，11 月窗口靠翻页取不到，见 V1-NOTE）
- 快照：`GET /networks/solana/pools/{pool}/ohlcv/day?aggregate=1&limit=5`（每个池子上线日与审计年龄那天的价格与成交量；日线最多约 183 根 bar，约 6 个月历史）
- 交叉验证：`GET /networks/solana/pools/{pool}`（UBF 的价格与成交量与 OHLCV 逐位一致，见 V1-NOTE）

当前页面展示真实快照（125 支，12 月 10 日上线），演示 fixture 只留给测试用。key 只走 `.env`（见 `.env.example`），前端永远见不到；提交前 grep 全仓库验无密钥。

## How Solana is used

全部数据都是 Solana 链上池子数据（CoinGecko onchain API，network=solana）；另用 Solana RPC（`getAccountInfo`）抽查几个死池的链上状态作交叉验证。产品不做交易、不签名、不碰用户钱包，只读公开数据。

## 诚实 limits（什么算不准）

- 队列枚举有偏：免 key 的 pools 列表只给前 200 名（按热度排），彻底归零的池子进不了榜，死币占比与 headline 虚高都是下限。
- 审计年龄那天的日线在当天结束前不完整，收盘价 = 取数时最新价。
- 快照稀疏：两次快照之间的死亡要到下一次快照才看见。
- OHLCV 的 bar 内路径不可见：bar 内先跌后涨与先涨后跌无法区分。
- OHLCV 没有历史流动性与交易笔数，存活只按当日成交量判：还剩成交量但价格跌没的池子仍算活着。
- 上线价取上线日第一根日线的开盘价（当日第一笔交易价），对 bonding curve 新池会放大头部涨幅。
- 回报以快照价格计，不含交易滑点与手续费；死池按归零计，不抹掉。
- 上线价格缺失的池子不进回报统计，但仍计入队列人数与死活。
- **headline 虚高本身不稳定**：它由幸存者前十里最野的几支决定，一支 +5,264,755% 的币就能把它顶上天。读这张榜请同时看中位数——五批里四批中位数都是 -100%，这个数字五天没动过。
- launchpad 拆分样本极小：五批合计 558 支里 pumpswap 占 552 支（死 79.5%），其余 6 支是 meteora-dlmm-pro 3 支、orca 1 支、raydium 2 支。非 pumpswap 的死币占比没有统计意义，只列数、不比较、不画曲线。

## 路线（v1→v4，见 plan.md）

- v1（12 月 7–8 日）：数据管线 + 队列快照 + 数学测试 ← **已完成（真实数据版，见 V1-NOTE.md）**
- v2（12 月 9–10 日）：审计计算 + 仪表盘 ← **已完成（见 V2-NOTE.md）**
- v3（12 月 11 日）：任意窗口审计 + 可分享报告 ← **已完成（提前两天，见 V3-NOTE.md）**
- v4（12 月 12–13 日）：独立重算验证 + README + 演示视频（≤3 分钟）← **独立重算已完成（271 项全过），README 与演示脚本见本文件与 DEMO-SCRIPT-v4.md，待审**
- 提交：12 月 15 日白天（截止 12 月 16 日 07:59 北京时间）
