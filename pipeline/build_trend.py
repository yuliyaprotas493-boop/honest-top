"""多日趋势：把已落盘的各批审计结果拼成一张趋势表。

用法：
    python3 pipeline/build_trend.py [数据目录] [输出路径]
默认：data/ -> data/trend.json

输入：data/audit-YYYYMMDD.json（真实批次；audit-fixture.json 不算）
      与之同名的 data/snapshot-YYYYMMDD.json（用来算按 launchpad 的存活；
      快照缺失时该批的 launchpad 一栏记 null，不编数）。

输出 data/trend.json（确定性：按上线日期排序，键排序，百分点 1 位小数）：
  - cohorts：每批一行：上线日、队列支数、活/死、死币占比、全队列中位数/
    均值、幸存者前十均值、headline 虚高、腰斩占比、归零占比，以及该批
    audit/snapshot 文件名（供页面自选窗口直接取数，不用猜文件名）。
  - launchpad：每批 × 每个 launchpad 的支数、活着数、死币占比，
    以及跨批合计。非 pumpswap 的样本只有个位数，拆分只列数、不画曲线、
    不下“哪个平台更安全”的结论——样本太小，下不了。

同一批输入永远算出逐字节相同的输出。
"""

from __future__ import annotations

import json
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pipeline.audit import is_alive  # noqa: E402

AUDIT_RE = re.compile(r"^audit-(\d{8})\.json$")


def _pct(part, whole):
    return None if not whole else round(part / whole * 100, 1)


def _cohort_row(audit, date):
    h = audit["headline"]
    dist = audit["distribution"]["full_cohort"]
    n = audit["cohort"]["n"]
    return {
        "launch_date": audit["cohort"]["window"]["start"],
        "audit": "audit-%s.json" % date,
        "snapshot": "snapshot-%s.json" % date,
        "n": n,
        "n_alive": audit["cohort"]["n_alive"],
        "n_dead": audit["cohort"]["n_dead"],
        "dead_share_pct": _pct(audit["cohort"]["n_dead"], n),
        "cohort_median_pct": h["cohort_median_pct"],
        "cohort_mean_pct": h["cohort_mean_pct"],
        "survivor_top10_mean_pct": h["survivor_top10_mean_pct"],
        "inflation_vs_median_pp": h["inflation_vs_median_pp"],
        "down_half_share_pct": _pct(dist[0] + dist[1], n),
        "zero_share_pct": _pct(dist[0], n),
    }


def _launchpad_rows(snapshot):
    """按 launchpad 拆存活。返回 {launchpad: {n, n_alive, dead_share_pct}}。"""
    age_days = snapshot.get("age_days", 1)
    totals = {}
    for pool in snapshot.get("pools") or []:
        name = pool.get("launchpad") or "unknown"
        row = totals.setdefault(name, {"n": 0, "n_alive": 0})
        row["n"] += 1
        if is_alive(pool, age_days):
            row["n_alive"] += 1
    for row in totals.values():
        row["dead_share_pct"] = _pct(row["n"] - row["n_alive"], row["n"])
    return totals


def build_trend(data_dir):
    audits = []
    for name in sorted(os.listdir(data_dir)):
        m = AUDIT_RE.match(name)
        if m:
            with open(os.path.join(data_dir, name), encoding="utf-8") as fh:
                audits.append((m.group(1), json.load(fh)))
    cohorts = []
    launchpad_by_date = {}
    combined = {}
    for _date, audit in audits:
        row = _cohort_row(audit, _date)
        cohorts.append(row)
        snap_name = "snapshot-%s.json" % _date
        snap_path = os.path.join(data_dir, snap_name)
        if os.path.exists(snap_path):
            with open(snap_path, encoding="utf-8") as fh:
                snapshot = json.load(fh)
            split = _launchpad_rows(snapshot)
            launchpad_by_date[row["launch_date"]] = split
            for name, r in split.items():
                c = combined.setdefault(name, {"n": 0, "n_alive": 0})
                c["n"] += r["n"]
                c["n_alive"] += r["n_alive"]
        else:
            launchpad_by_date[row["launch_date"]] = None
    for row in combined.values():
        row["dead_share_pct"] = _pct(row["n"] - row["n_alive"], row["n"])
    cohorts.sort(key=lambda r: r["launch_date"])
    total_n = sum(c["n"] for c in cohorts)
    others = {k: v for k, v in combined.items() if k != "pumpswap"}
    others_n = sum(v["n"] for v in others.values())
    others_txt = "、".join(
        "%s %d 支" % (k, v["n"]) for k, v in sorted(others.items())
    ) or "无"
    return {
        "cohorts": cohorts,
        "launchpad_by_date": launchpad_by_date,
        "launchpad_combined": combined,
        "note": (
            "launchpad 拆分样本极小：%d 批合计 %d 支里 pumpswap 占 %d 支，"
            "其余 %d 支是%s。非 pumpswap 的死币占比没有统计意义，"
            "只列数、不比较、不画曲线。"
            % (len(cohorts), total_n, combined.get("pumpswap", {}).get("n", 0),
               others_n, others_txt)
        ),
    }


def main(argv):
    data_dir = argv[1] if len(argv) > 1 else "data"
    output_path = argv[2] if len(argv) > 2 else os.path.join(data_dir, "trend.json")
    result = build_trend(data_dir)
    with open(output_path, "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2, sort_keys=True)
        fh.write("\n")
    print(f"趋势：{len(result['cohorts'])} 批队列 -> {output_path}")
    for row in result["cohorts"]:
        print(
            f"  {row['launch_date']} 上线 {row['n']} 支，死 {row['dead_share_pct']}%，"
            f"中位数 {row['cohort_median_pct']}%，虚高 {row['inflation_vs_median_pp']} 个百分点"
        )


if __name__ == "__main__":
    main(sys.argv)
