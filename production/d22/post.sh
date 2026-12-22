#!/bin/bash
# post.sh NN go|page : prepare one d22 video on the phone; never presses Post
N=$1; S=$((10#$N)); V=production/output/d22post/qm1222_$N.mp4
if [ "$2" = go ]; then
 mkdir -p production/output/d22post; ln -f production/output/2026-12-22/2026-12-22-s$S-*/final.mp4 $V
 TT_SCRATCH=.tmp TT_NO_PROMO=1 PYTHONUNBUFFERED=1 timeout 100 python3 tools/tt-phone-post.py $V script-lab/fixed/d22-$N.caption.txt --hold
 adb exec-out screencap -p | magick - -resize 330x .tmp/phone.png
else
 rm -f .tmp/tt_ai_on.png .tmp/tt_before_post.png
 adb shell input tap 792 2240; sleep 9; adb shell input tap 797 2248; sleep 6
 TT_SCRATCH=.tmp TT_NO_PROMO=1 PYTHONUNBUFFERED=1 timeout 95 python3 tools/tt-phone-post.py $V script-lab/fixed/d22-$N.caption.txt --page-only --hold
 adb exec-out screencap -p > .tmp/tt_now.png
 magick .tmp/tt_ai_on.png .tmp/tt_before_post.png .tmp/tt_now.png +append -resize 990x .tmp/phone.png
fi
