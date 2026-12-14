/* v3 分享文案测试：用真实落盘的审计 JSON 验 X 串文与报告。
   每条推文 ≤ 280 字；关键数字必须原样出现；报告确定性（两次生成逐字节一致）。
   运行：cd honest-top && node tests/share.test.js */

"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { buildThread, buildReport } = require("../site/share.js");

const DATA = path.join(__dirname, "..", "data");

function loadAudit(file) {
  return JSON.parse(fs.readFileSync(path.join(DATA, file), "utf-8"));
}

function testBatch(file, expects) {
  const audit = loadAudit(file);
  const thread = buildThread(audit);
  assert.equal(thread.length, 6, `${file}: 串文应为 6 条`);
  thread.forEach((t, i) => {
    assert.ok(t.length <= 280, `${file} 第 ${i + 1} 条超 280 字：${t.length} 字`);
  });
  for (const [needle, where] of expects) {
    const hay = where === "thread" ? thread.join("\n") : buildReport(audit);
    assert.ok(hay.includes(needle), `${file}: ${where} 里找不到 ${needle}`);
  }
  const report = buildReport(audit);
  assert.equal(buildReport(audit), report, `${file}: 报告必须确定性`);
  assert.ok(report.includes("诚实 limits"), `${file}: 报告须含 limits`);
  assert.ok(report.includes("样本内外切分"), `${file}: 报告须含切分`);
  return { audit, thread, report };
}

// 12-07 上线批（2026-12-08 收数）：死 76.2%，虚高 70,781.8 个百分点
testBatch("audit-20261208.json", [
  ["76.2%", "thread"],
  ["70,781.8", "thread"],
  ["-100.0%", "thread"],
  ["样本内外切分", "thread"],
]);

// 12-08 上线批（2026-12-09 收数）：死 86.4%，虚高 214,965.3 个百分点，两半中位数都是 -100%
const { audit, thread, report } = testBatch("audit-20261209.json", [
  ["86.4%", "thread"],
  ["214,965.3", "thread"],
  ["两半中位数都是 -100.0%", "thread"],
  ["86.4%", "report"],
  ["前半窗口：59 支", "report"],
  ["后半窗口：59 支", "report"],
]);
assert.ok(report.includes("GeckoTerminal"), "报告须写数据来源");

// 切分句在两半中位数不同时不说“都一样”：12-06 批前半 -99.0%、后半 -95.4%
const dec6 = loadAudit("audit-20261207.json");
const dec6Thread = buildThread(dec6);
assert.ok(
  dec6Thread[3].includes("前半窗口 38 支中位数 -99.0%") &&
    dec6Thread[3].includes("后半窗口 38 支中位数 -95.4%"),
  "12-06 批两半中位数不同，应分别写出"
);
assert.ok(!dec6Thread[3].includes("都一样"), "12-06 批不应写“都一样”");

console.log("share.test.js: 全部通过");
console.log("— 12-08 批串文第 1 条 —");
console.log(thread[0]);
console.log("— 12-08 批串文第 4 条 —");
console.log(thread[3]);
