#!/bin/bash
# Assemble Blender mixed-cut demo: A(blender) + S3(screen) + B(blender) + S5(screen) + C(blender)
# Timeline identical to screen-recording version; narration.wav reused as-is.
set -e
cd ~/workspace/goals/muse/long-tail/honest-top
B=blender/frames
OUT=demo-video-v4-blender.mp4

# Segment durations (s): A 1157/24=48.208, S3 48.2-82.1=33.9, B 1166/24=48.583,
# S5 130.7-154.7=24.0, C 174/24=7.25. Total 161.94.
ffmpeg -y \
  -framerate 24 -i $B/segA/frame_%04d.jpg \
  -ss 48.2 -t 33.9 -i demo-video-v4.mp4 \
  -framerate 24 -i $B/segB/frame_%04d.jpg \
  -ss 130.7 -t 24.0 -i demo-video-v4.mp4 \
  -framerate 24 -i $B/segC/frame_%04d.jpg \
  -i demo-video-v4.mp4 \
  -filter_complex "\
[0:v]fps=30,format=yuv420p,tpad=stop_mode=clone:stop_duration=0.3[a];\
[1:v]fps=30,scale=1920:1080,format=yuv420p,tpad=stop_mode=clone:stop_duration=0.3[s3];\
[2:v]fps=30,format=yuv420p,tpad=stop_mode=clone:stop_duration=0.3[b];\
[3:v]fps=30,scale=1920:1080,format=yuv420p,tpad=stop_mode=clone:stop_duration=0.3[s5];\
[4:v]fps=30,format=yuv420p[c];\
[a][s3]xfade=transition=fade:duration=0.3:offset=48.208[v1];\
[v1][b]xfade=transition=fade:duration=0.3:offset=82.108[v2];\
[v2][s5]xfade=transition=fade:duration=0.3:offset=130.691[v3];\
[v3][c]xfade=transition=fade:duration=0.3:offset=154.691[vout]" \
  -map "[vout]" -map 5:a \
  -c:v libx264 -preset medium -crf 18 -pix_fmt yuv420p \
  -c:a aac -b:a 160k -shortest -movflags +faststart \
  "$OUT"
ffprobe -v error -show_entries format=duration,size -show_entries stream=width,height,codec_name -of default=noprint_wrappers=1 "$OUT"
