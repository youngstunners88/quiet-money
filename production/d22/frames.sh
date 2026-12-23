#!/bin/bash
# frames.sh SLOT : 24 frames of a finished video in one sheet -> .tmp/vNN.jpg
f=$(ls production/output/2026-12-2[23]/*-s$1-*/final.mp4) && d=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$f") || { echo "not finished"; exit 1; }
ffmpeg -loglevel error -y -i "$f" -vf "fps=24/$d,scale=216:-1,tile=12x2" -frames:v 1 .tmp/v$1.jpg && echo ".tmp/v$1.jpg $d"
