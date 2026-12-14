"""跑审计：快照 JSON -> 审计结果 JSON（确定性输出）。

用法：
    python3 pipeline/run_audit.py [快照路径] [输出路径]
默认：data/snapshot-fixture.json -> data/audit-fixture.json

同一份快照永远算出逐字节相同的输出（键排序 + 数字 6 位小数定死），
v4 的独立重算就拿这个文件当对照。
"""

from __future__ import annotations

import json
import re
import sys

sys.path.insert(0, __file__.rsplit("/", 2)[0])

from pipeline.audit import audit  # noqa: E402
from pipeline.snapshot import load_snapshot  # noqa: E402

# 只有真实 dated 批次（audit-YYYYMMDD.json）才更新 latest.json；
# fixture/演示输出不碰它，免得页面指到演示数据上。
DATED_AUDIT_RE = re.compile(r"^audit-(\d{8})\.json$")


def main(argv):
    snapshot_path = argv[1] if len(argv) > 1 else "data/snapshot-fixture.json"
    output_path = argv[2] if len(argv) > 2 else "data/audit-fixture.json"
    data, warnings = load_snapshot(snapshot_path)
    for warning in warnings:
        print(f"警告：{warning}", file=sys.stderr)
    result = audit(data)
    with open(output_path, "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2, sort_keys=True)
        fh.write("\n")
    import os

    if DATED_AUDIT_RE.match(os.path.basename(output_path)):
        # 每天 09:25 定时收数后，页面下次打开自动读最新一批，不用手工改路径。
        latest_path = os.path.join(os.path.dirname(output_path) or ".", "latest.json")
        with open(latest_path, "w", encoding="utf-8") as fh:
            json.dump(
                {"audit": os.path.basename(output_path),
                 "snapshot": os.path.basename(snapshot_path)},
                fh, ensure_ascii=False, indent=2, sort_keys=True,
            )
            fh.write("\n")
        print(f"最新一批指针 -> {latest_path}")
    headline = result["headline"]
    print(
        f"队列 {result['cohort']['n']} 支，活 {result['cohort']['n_alive']}，"
        f"死 {result['cohort']['n_dead']}（死币占比 "
        f"{round(result['dead_share'] * 100, 1)}%）"
    )
    print(
        f"幸存者前十均值 +{headline['survivor_top10_mean_pct']}% | "
        f"全队列中位数 +{headline['cohort_median_pct']}% | "
        f"headline 虚高 {headline['inflation_vs_median_pp']} 个百分点"
    )
    print(f"写出 {output_path}")


if __name__ == "__main__":
    main(sys.argv)
