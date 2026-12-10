#!/bin/bash
# usage: analyze.sh video.mp4  -> writes sheets + stats next to it
v=$1; d=$(dirname $v); b=$(basename $v .mp4); o=$d/analysis_$b; mkdir -p $o
dur=$(ffprobe -v error -show_entries format=duration -of csv=p=0 $v)
res=$(ffprobe -v error -select_streams v:0 -show_entries stream=width,height,r_frame_rate -of csv=p=0 $v)
ffmpeg -loglevel error -y -t 10 -i $v -vf "fps=2,scale=270:480,drawtext=text='%{pts\:hms}':x=6:y=6:fontsize=20:fontcolor=yellow:box=1:boxcolor=black@0.6,tile=10x2" -frames:v 1 $o/sheet_00-10s.jpg
ffmpeg -loglevel error -y -ss 10 -i $v -vf "fps=1,scale=216:384,drawtext=text='%{eif\:t+10\:d}s':x=6:y=6:fontsize=20:fontcolor=yellow:box=1:boxcolor=black@0.6,tile=10x3" $o/sheet_rest_%02d.jpg
cuts=$(ffmpeg -hide_banner -i $v -vf "select='gt(scene,0.3)',showinfo" -f null - 2>&1 | grep -c "pts_time")
chg=$(ffmpeg -hide_banner -i $v -vf "select='gt(scene,0.12)',showinfo" -f null - 2>&1 | grep -c "pts_time")
first=$(ffmpeg -hide_banner -i $v -vf "select='gt(scene,0.3)',showinfo" -f null - 2>&1 | grep -o "pts_time:[0-9.]*" | head -1 | cut -d: -f2)
lufs=$(ffmpeg -hide_banner -nostats -i $v -af ebur128 -f null - 2>&1 | grep -A1 "Integrated loudness" | grep -o "I: *-\?[0-9.]* LUFS" | tail -1)
lra=$(ffmpeg -hide_banner -nostats -i $v -af ebur128 -f null - 2>&1 | grep "LRA:" | tail -1 | tr -s ' ')
python3 -c "d=$dur;print(f'$b | dur {d:.1f}s | $res | cuts(>0.3) $cuts = {$cuts*60/d:.1f}/min, first cut ${first:-none}s | changes(>0.12) $chg = {$chg*60/d:.1f}/min | $lufs |$lra')" | tee $o/stats.txt
