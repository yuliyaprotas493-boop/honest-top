/* Honest Top — 分享文案：纯函数，数字全部来自审计 JSON，这里不做任何计算。
浏览器里由 app.js 调，Node 里由 tests/share.test.js 直接验。
每条 X 推文不超过 280 字；报告是确定性文本，不带生成时间。 */

(function (root) {
"use strict";

function pct1(value) {
if (value === null || value === undefined) return "—";
var sign = value > 0? "+": "";
return sign + value.toFixed(1) + "%";
}

function pp(value) {
if (value === null || value === undefined) return "—";
return value.toLocaleString("en-US");
}

function halvesSentence(audit) {
var h1 = audit.halves && audit.halves.first;
var h2 = audit.halves && audit.halves.second;
if (!h1 ||!h2 || h1.median === null || h1.median === undefined ||
h2.median === null || h2.median === undefined) {
return "样本内外切分：按上线时间对半切，前半窗口建规则、后半窗口验；" +
"本批切分数据不完整，见报告。";
}
var m1 = pct1(h1.median * 100);
var m2 = pct1(h2.median * 100);
if (h1.median === h2.median) {
return "样本内外切分：按上线时间对半，前半窗口 " + h1.n + " 支、" +
"后半窗口 " + h2.n + " 支，两半中位数都是 " + m1 + "——" +
"前半窗口看到的死法，后半窗口一模一样。";
}
return "样本内外切分：按上线时间对半，前半窗口 " + h1.n + " 支中位数 " +
m1 + "，后半窗口 " + h2.n + " 支中位数 " + m2 + "。";
}

function buildThread(audit) {
var h = audit.headline;
var w = audit.cohort.window;
var age = audit.method.age_days;
var deadPct = (audit.dead_share * 100).toFixed(1);
var zeroPct = (audit.distribution.full_cohort[0] / audit.cohort.n * 100).toFixed(1);
var twin = audit.twin;
return [
"1/ Solana 新池 " + w.start + " 上线 " + audit.cohort.n + " 支，" +
age + " 天后 " + deadPct + "% 已死，" + zeroPct + "% 直接归零。" +
"只看涨幅榜，你看不到它们。",
"2/ 幸存者前十均值 " + pct1(h.survivor_top10_mean_pct) + "，" +
"全队列中位数 " + pct1(h.cohort_median_pct) + "。" +
"同一张榜，虚高 " + pp(h.inflation_vs_median_pp) + " 个百分点。",
"3/ 双胞胎对照：只看活着的 " + twin.survivors_only.n + " 支，" +
"中位数 " + pct1(twin.survivors_only.median * 100) + "；" +
"全队列 " + twin.full_cohort.n + " 支，中位数 " +
pct1(twin.full_cohort.median * 100) + "。口径一换，世界就变了。",
"4/ " + halvesSentence(audit),
"5/ 方法：滚动 1 天窗口，审计年龄那天成交量 ≥ $1000 且价格 > 0 " +
"才算活着；死池按 -100% 计，不从分母抹掉。队列只覆盖 pools 前 200 名，" +
"死币占比与虚高都是下限。",
"6/ 数据：GeckoTerminal 公开 API，全部 Solana 链上池子。" +
"完整审计见 Honest Top。只审计过去的榜单，不预测、不给投资建议。"
];
}

function buildReport(audit) {
var h = audit.headline;
var w = audit.cohort.window;
var age = audit.method.age_days;
var twin = audit.twin;
var dist = audit.distribution;
var lines = [];
lines.push("Honest Top / 诚实榜 — 审计报告");
lines.push("上线窗口：" + w.start + " ~ " + w.end +
"（Solana 新池，network=" + (w.network || "solana") + "）");
lines.push("审计年龄：上线后第 " + age + " 天");
lines.push("");
lines.push("");
lines.push("幸存者前十均值：" + pct1(h.survivor_top10_mean_pct));
lines.push("全队列中位数：" + pct1(h.cohort_median_pct));
lines.push("全队列均值：" + pct1(h.cohort_mean_pct));
lines.push("headline 虚高（幸存者前十均值 − 全队列中位数）：" +
pp(h.inflation_vs_median_pp) + " 个百分点");
lines.push("");
lines.push("");
lines.push("池子：" + audit.cohort.n + " 支（" +
audit.cohort.n_alive + " 活 / " + audit.cohort.n_dead + " 死）");
lines.push("死币占比：" + (audit.dead_share * 100).toFixed(1) + "%");
lines.push("腰斩占比（跌超一半）：" + (audit.down_half_share * 100).toFixed(1) + "%");
lines.push("归零占比：" +
(dist.full_cohort[0] / audit.cohort.n * 100).toFixed(1) + "%");
lines.push("");
lines.push("");
lines.push("只看活着的：" + twin.survivors_only.n + " 支，中位数 " +
pct1(twin.survivors_only.median * 100) + "，均值 " +
pct1(twin.survivors_only.mean * 100));
lines.push("全队列：" + twin.full_cohort.n + " 支，中位数 " +
pct1(twin.full_cohort.median * 100) + "，均值 " +
pct1(twin.full_cohort.mean * 100));
lines.push("");
lines.push("");
dist.buckets.forEach(function (label, i) {
lines.push(label + "：" + dist.full_cohort[i] + " / " + dist.survivors_only[i]);
});
lines.push("");
lines.push("");
lines.push(halvesSentence(audit));
var h1 = audit.halves && audit.halves.first;
var h2 = audit.halves && audit.halves.second;
if (h1 && h2) {
lines.push("前半窗口：" + h1.n + " 支，中位数 " +
pct1(h1.median === null? null: h1.median * 100) + "，均值 " +
pct1(h1.mean === null? null: h1.mean * 100));
lines.push("后半窗口：" + h2.n + " 支，中位数 " +
pct1(h2.median === null? null: h2.median * 100) + "，均值 " +
pct1(h2.mean === null? null: h2.mean * 100));
}
lines.push("");
lines.push("【方法论】");
lines.push("存活判定：审计年龄那天当日成交量 ≥ 1,000 美元，并且价格 > 0，" +
"两条都满足才算活，否则算死；没有那天快照的池子算死。");
lines.push("回报：审计年龄那天价格 / 上线价格 − 1；消失的池子按 −100% 计。");
lines.push("headline 虚高：幸存者前十均值 − 全队列中位数。");
lines.push("");
lines.push("【诚实 limits（什么算不准）】");
audit.method.limits.forEach(function (l) { lines.push("· " + l);});
lines.push("");
lines.push("数据：GeckoTerminal 公开 API（免 key），全部为 Solana 链上池子数据。");
lines.push("Honest Top — Long Tail 黑客松（CoinGecko × Superteam），" +
"Analytics, Data & Media 赛道。只审计过去的榜单，不预测、不给投资建议。");
return lines.join("\n") + "\n";
}

var api = { buildThread: buildThread, buildReport: buildReport};
if (typeof module!== "undefined" && module.exports) {
module.exports = api;
} else {
root.HonestTopShare = api;
}
})(typeof window!== "undefined"? window: globalThis);
