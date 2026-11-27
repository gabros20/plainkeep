#!/bin/sh
# Run INSIDE the VM as root: copy the review4 sources (read-only) and this folder into /root/pk.
# Nothing is ever written back into the repo from the VM; results are pulled by the Mac side.
set -e
REPO=/Users/tamas/Documents/Personal/Projects/plainkeep
mkdir -p /root/pk/lx /root/pk/sync /root/pk/transitions /root/pk/out
cp "$REPO"/proto/real/linux/*.py /root/pk/
cp "$REPO"/proto/real/linux/port/*.py /root/pk/lx/ 2>/dev/null || true
# unchanged review4 files the Linux port runs against
for f in plan8.py fixtures.py worker8.py test_mixed_kill.py mmap_proc.py; do
  cp "$REPO"/proto/review4/mutation/$f /root/pk/lx/$f.orig
done
cp "$REPO"/proto/review4/sync/wire.py /root/pk/sync/
cp "$REPO"/proto/review4/transitions/backup18.py /root/pk/transitions/
cd /root/pk/lx && for f in *.orig; do cp "$f" "${f%.orig}"; rm "$f"; done
echo synced
