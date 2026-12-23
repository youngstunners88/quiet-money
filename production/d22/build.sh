#!/bin/bash
# one video at a time (7.7 GB machine): clips, then render + gauntlet + pack.   build.sh [-f] SLOT...   (-f: clips exist, finish only)
f=; [ "$1" = -f ] && { f=1; shift; }
for s in "$@"; do
  if [ -z "$f" ]; then case $s in 2|4|7|9|14) python3 production/d22/drawn.py $s;; *) PYTHONPATH=. .venv/bin/python production/d22/motion.py $s;; esac || { echo "$s CLIPS FAILED"; continue; }; fi
  PYTHONPATH=. .venv/bin/python production/d22/finish.py $s 2>&1 | tail -3
  date +"%T done $s"
done
