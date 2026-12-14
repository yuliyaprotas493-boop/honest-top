#!/usr/bin/env python3
"""Render driver: segments A/B/C, resumable (skips existing frames), logs progress."""
import os, subprocess, sys, time, glob

BASE = os.path.expanduser("~/workspace/goals/muse/long-tail/honest-top/blender")
BL = os.path.expanduser("~/workspace/forma-trial/blender/blender-5.2.5-stable+v52.5f2fd03c4701-linux.x86_64-release/blender")
LOG = os.path.expanduser("~/workspace/goals/muse/long-tail/honest-top/BLENDER-RENDER-LOG.md")
SEGS = [("A", 1, 1157), ("B", 1, 1166), ("C", 1, 174)]

def log(msg):
    line = f"- {time.strftime('%m-%d %H:%M:%S')} {msg}"
    print(line, flush=True)
    with open(LOG, "a") as f:
        f.write(line + "\n")

def missing_ranges(seg, f0, f1):
    outdir = os.path.join(BASE, "frames", f"seg{seg}")
    os.makedirs(outdir, exist_ok=True)
    have = set()
    for p in glob.glob(os.path.join(outdir, "frame_*.jpg")):
        try:
            have.add(int(os.path.basename(p)[6:10]))
        except ValueError:
            pass
    ranges, start = [], None
    for f in range(f0, f1 + 2):
        if f <= f1 and f not in have:
            if start is None:
                start = f
        elif start is not None:
            ranges.append((start, f - 1))
            start = None
    return ranges, len(have & set(range(f0, f1 + 1)))

def main():
    total = sum(f1 - f0 + 1 for _, f0, f1 in SEGS)
    log(f"渲染启动：三段共 {total} 帧，Eevee 1080p TAA1 自发光+辉光 JPEG")
    t_start = time.time()
    done0 = 0
    for seg, f0, f1 in SEGS:
        ranges, have = missing_ranges(seg, f0, f1)
        done0 += have
        log(f"段{seg}：{f1-f0+1} 帧，已有 {have}，待渲区间 {ranges}")
    remaining = total - done0
    log(f"待渲 {remaining} 帧，按 6.5 秒/帧估约 {remaining*6.5/3600:.1f} 小时")
    for seg, f0, f1 in SEGS:
        while True:
            ranges, have = missing_ranges(seg, f0, f1)
            if not ranges:
                log(f"段{seg} 完成（{f1-f0+1} 帧齐）")
                break
            a, b = ranges[0]
            outdir = os.path.join(BASE, "frames", f"seg{seg}")
            log(f"段{seg} 渲染帧 {a}-{b}（{b-a+1} 帧）…")
            t0 = time.time()
            r = subprocess.run(
                ["xvfb-run", "-a", BL, "-b", "--python", os.path.join(BASE, "scene.py"),
                 "--", seg, str(a), str(b), outdir],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            tail = [ln for ln in r.stdout.splitlines() if "RENDER DONE" in ln or "Error" in ln]
            ranges2, have2 = missing_ranges(seg, f0, f1)
            got = have2 - have
            dt = time.time() - t0
            log(f"段{seg} 区间 {a}-{b} 结束：exit={r.returncode}，新出 {got} 帧，耗时 {dt/60:.1f} 分钟"
                + (f"，{dt/got:.1f} 秒/帧" if got else "") + f"；{tail[-1] if tail else 'no render line'}")
            if got == 0:
                log(f"段{seg} 无进展，停手。Blender 输出尾部：\n```\n" + "\n".join(r.stdout.splitlines()[-25:]) + "\n```")
                sys.exit(1)
    log(f"全部渲染完成，总耗时 {(time.time()-t_start)/3600:.2f} 小时")

if __name__ == "__main__":
    main()
