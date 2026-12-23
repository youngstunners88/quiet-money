#!/bin/bash
# load.sh push NN : copy a finished video to the phone. load.sh open : open TikTok's gallery (screenshots in .tmp/phone3.png; newest file is the first tile, tap 185 808)
if [ "$1" = push ]; then
 S=$((10#$2)); F=d22post_qm1222_$2.mp4; mkdir -p production/output/d22post
 ln -f production/output/2026-12-22/2026-12-22-s$S-*/final.mp4 production/output/d22post/qm1222_$2.mp4
 adb push -q production/output/d22post/qm1222_$2.mp4 /sdcard/Download/QuietMoney/$F
 adb shell "touch /sdcard/Download/QuietMoney/$F; am broadcast -a android.intent.action.MEDIA_SCANNER_SCAN_FILE -d file:///sdcard/Download/QuietMoney/$F" >/dev/null
else
 adb shell am force-stop com.ss.android.ugc.trill; adb shell monkey -p com.ss.android.ugc.trill 1 >/dev/null 2>&1; sleep 10
 adb shell input tap 972 2262; sleep 5; adb exec-out screencap -p | magick - -resize 330x .tmp/a.png
 adb shell input tap 540 2262; sleep 6; adb exec-out screencap -p | magick - -resize 330x .tmp/b.png
 adb shell input tap 113 2172; sleep 5; adb exec-out screencap -p | magick - -resize 330x .tmp/c.png
 magick .tmp/a.png .tmp/b.png .tmp/c.png +append .tmp/phone3.png
fi
