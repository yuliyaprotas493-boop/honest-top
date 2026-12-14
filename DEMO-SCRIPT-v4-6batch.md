# Honest Top — 演示视频脚本 v4（六批版，待绽拍板）

- 旁白：英文。语速按 150 词/分钟算，全稿 414 词，约 2 分 46 秒，留 14 秒余量；语速掉到 140 词/分会到 2 分 57 秒，念的时候按 150 走。
- 画面：录屏 Honest Top 静态站（`site/`），页面窗口钉在最新一批（12-11 上线）。
- 数字全部取自 `data/trend.json` 与 `data/audit-20261212.json`（六批，2026-12-12 收数），2026-12-12 下午逐项核过；独立重算已重跑：321 PASS / 0 FAIL（六批）。
- 与五批版（`DEMO-SCRIPT-v4.md`）结构相同，只换四处：开场、双榜那段、六批表那段、可验那段的 321 项。

## 0:00–0:12 开场：先扔数字

> "The top ten Solana tokens launched yesterday gained 11,800 times their money in a single day. The typical token launched the same day lost everything."

画面：页面顶部 headline 卡片：幸存者前十均值 +1,180,095.2%，全队列中位数 -100.0%，虚高 1,180,195.2 个百分点。停 2 秒。

## 0:12–0:55 骗局在哪：双榜对照

> "Both numbers are real. The leaderboard only shows the survivors. We put the dead ones back in. On December 11th, 126 new Solana pools launched. One day later, 96 were dead — 76.2 percent. 76 had gone straight to zero. The median token in the whole cohort returned minus 100 percent. But if you delete the dead and rank only the survivors, the top ten averaged plus 1,180,095 percent. That gap — 1,180,195 percentage points — is the inflation in the headline you saw this morning."

画面：双榜对照左右并排；鼠标划过生死表，停在 UOF 那行（+11,221,676.9%）。

## 0:55–1:35 做法：出生队列，三句话

> "Here is the whole method. One: take every pool launched on a single day — a birth cohort — and never delete the dead ones. Two: judge each pool at the same age, one day after launch, alive only if that day's volume cleared 1,000 dollars. Three: report the median, not the average. The average is owned by the outliers. And we split every cohort in half by launch time — the first half builds the rule, the second half checks it. Both halves came back with the same verdict: a median of minus 100 percent."

画面：方法论三行逐条高亮；切到样本内外切分卡片（前半 63 支、后半 63 支，两半中位数都是 -100%）。

## 1:35–2:15 六批：虚高会跳，中位数不会

> "We have run this for six days now — 684 pools in total, 535 dead. The death rate moved between 66 and 86 percent. But watch the headline inflation: 12,922 points, then 70,781, then 214,965 — then it crashed to 13,690, shot up to 644,787, and yesterday it nearly doubled again, to 1,180,195. It is not a trend. It is variance. One token, UOF, gained 11,221,676 percent in a day and carried 95 percent of the entire top-ten average on its own. The median did not move. Five out of six cohorts ended at minus 100 percent. If you only read the leaderboard, every day is a new story. If you read the median, it is the same story six days running."

画面：六批趋势表逐行出现；虚高那列上下乱跳；中位数那列五批 -100%，一条平线。点自选窗口按钮，从 12-06 切到 12-11。

## 2:15–2:45 可验：数字能自己证明自己

> "Nothing here asks for trust. A second, independent script recomputes every number from the raw snapshots — 321 checks, zero failures. The tests are in the repo, the snapshots are in the repo, and the page re-renders from the latest batch every morning. Pick any cohort, copy the thread, download the report — every number in it traces back to a pool address you can look up yourself."

画面：终端跑 `verify_independent.py`，末行 "321 PASS / 0 FAIL"；切到 X 串文一键复制，再点下载报告 .txt。

## 2:45–2:58 收尾：一句话

> "Don't trust a leaderboard that deletes its losers. Honest Top — the honest ranking, dead coins included."

画面：回到页面顶部定格；右下角出仓库地址。黑屏，结束。

---

## 切换清单（绽点头换六批后，照此改，约十分钟）

- [ ] README 顶部：五批 558 支 / 死 439（78.7%）/ 归零 360（64.5%）→ 六批 684 支 / 死 535（78.2%）/ 归零 436（63.7%）；最新一批改为 12-11 上线 126 支，前十均值 +1,180,095.2%，虚高 1,180,195.2 pp
- [ ] README 趋势表加一行：| 12-11 | 126 | 76.2% | 60.3% | -100.0% | +1,180,095.2% | 1,180,195.2 pp |；标题「五批队列」→「六批队列」
- [ ] README 结论段：中位数五批 -100%；虚高区间 12,922–1,180,195 pp；UOF +11,221,676.9% 占前十均值 95.1%；对半切前半均值 +187,148.2%、后半 +1,222.4%，两半中位数都是 -100%
- [ ] README 其余五批字样：trend.json 说明、样本内外切分（六批）、独立重算 321 项全过（2026-12-12 跑）、当前页面 126 支 12-11 上线、limits 里 UOF 与「六批里五批 -100%」、launchpad 六批合计 684 支里 pumpswap 674 支（死 532，78.9%），其余 10 支：meteora-dlmm-pro 3、orca 1、raydium 4、pump-fun 2
- [ ] 测试期望更新（2026-12-12 下午实测：现 41 个里 3 个因第六批落盘而失败，都是期望值还停在五批）：test_trend 三处——队列日期加 2026-12-11、文件名映射加 audit-20261212.json、pumpswap 合计 (674, 142)；改完重跑 41 个 + Node 分享测试
- [ ] verify_independent.py 汇总句「五批核心数字」改「六批」（数字已是 321 项全过）
- [ ] 录制检查单：全片 ≤3:00；UOF +11,221,676.9%、前十均值 +1,180,095.2%、虚高 1,180,195.2pp、中位数 -100%、六批 684 支 / 死 535 支，六个数与 trend.json 一致；1080p，关键数字停留 ≥2 秒
