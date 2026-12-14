# Honest Top — 演示视频脚本 v4（≤3 分钟）

- 旁白：英文（评委是 CoinGecko × Superteam 国际评审）。语速按 150 词/分钟算，全稿约 400 词，约 2 分 40 秒，留 20 秒余量。
- 画面：录屏 Honest Top 静态站（`site/`），不要另外做动画；每段画面都写在旁白下面。
- 数字全部取自 `data/trend.json` 与 `data/audit-20261211.json`（五批，2026-12-11 收数），不要口播文件里没有的数字。
- 明天（12-12）09:25 收第六批后，先核对再决定口径：要把第六批折进来，不止换两句，一共四处——开场、五批表那句（变六批表）、2:15 那句“五天 / 558 支 / 439 死”、2:15 的“271 项”与终端画面（重跑 verify_independent 后的新数字）；要保持五批口径，录屏时把页面窗口钉在 12-10 那批，结构不动。

## 0:00–0:12 开场：先扔数字（约 35 词）

> "The top ten Solana tokens launched yesterday gained 6,446 times their money in a single day. The typical token launched the same day lost everything."

画面：页面顶部 headline 卡片：幸存者前十均值 +644,687.5%，全队列中位数 -100.0%，虚高 644,787.5 个百分点。停 2 秒，让数字自己站住。

## 0:12–0:55 骗局在哪：双榜对照（约 85 词）

> "Both numbers are real. The leaderboard only shows the survivors. We put the dead ones back in. On December 10th, 125 new Solana pools launched. One day later, 98 were dead — 78.4 percent. 82 had gone straight to zero. The median token in the whole cohort returned minus 100 percent. But if you delete the dead and rank only the survivors, the top ten averaged plus 644,687 percent. That gap — 644,787 percentage points — is the inflation in the headline you saw this morning."

画面：双榜对照左右并排——左边幸存者榜（前十全绿），右边全队列榜（大片归零）；鼠标划过生死表，停在 AU79 那行。

## 0:55–1:35 做法：出生队列，三句话（约 90 词）

> "Here is the whole method. One: take every pool launched on a single day — a birth cohort — and never delete the dead ones. Two: judge each pool at the same age, one day after launch, alive only if that day's volume cleared 1,000 dollars. Three: report the median, not the average. The average is owned by the outliers. And we split every cohort in half by launch time — the first half builds the rule, the second half checks it. Both halves came back with the same verdict: a median of minus 100 percent."

画面：方法论三行逐条高亮；切到样本内外切分卡片（前半 62 支、后半 63 支，两半中位数都是 -100%）。

## 1:35–2:15 五批：虚高会跳，中位数不会（约 95 词）

> "We have run this for five days now — 558 pools in total, 439 dead. The death rate moved between 66 and 86 percent. But watch the headline inflation: 12,922 points, then 70,781, then 214,965 — then it crashed to 13,690, then shot up to 644,787. It is not a trend. It is variance. One token, AU79, gained 5,264,755 percent in a day and carried 82 percent of the entire top-ten average on its own. The median did not move. Four out of five cohorts ended at minus 100 percent. If you only read the leaderboard, every day is a new story. If you read the median, it is the same story five days running."

画面：五批趋势表逐行出现；虚高那列做折线，上下乱跳；中位数那列全是 -100%，一条平线。点一下自选窗口按钮，从 12-06 切到 12-10，整页数字跟着换。

## 2:15–2:45 可验：数字能自己证明自己（约 70 词）

> "Nothing here asks for trust. A second, independent script recomputes every number from the raw snapshots — 271 checks, zero failures. The tests are in the repo, the snapshots are in the repo, and the page re-renders from the latest batch every morning. Pick any cohort, copy the thread, download the report — every number in it traces back to a pool address you can look up yourself."

画面：终端跑 `verify_independent.py`，末行 "271 PASS / 0 FAIL"；切到 X 串文一键复制，再点下载报告 .txt。

## 2:45–2:58 收尾：一句话（约 25 词）

> "Don't trust a leaderboard that deletes its losers. Honest Top — the honest ranking, dead coins included."

画面：回到页面顶部，Honest Top 标题 + 副标题定格；右下角出仓库地址。黑屏，结束。

---

## 录制检查单（录完逐项打勾）

- [ ] 全片 ≤3:00（含片头片尾），旁白无口播错误数字
- [ ] AU79 +5,264,755%、前十均值 +644,687.5%、虚高 644,787.5pp、中位数 -100%、五批 558 支 / 死 439 支，六个数与 trend.json 一致
- [ ] 第六批（12-12 09:25）收数后复核：折进来要换四处（开场、五批表、2:15 的五天/558/439、2:15 的 271 项与终端画面）；保持五批口径则录屏时把窗口钉在 12-10 那批
- [ ] 录屏 1080p，鼠标移动慢，关键数字停留 ≥2 秒
- [ ] 片尾仓库地址可点、字幕无错别字
