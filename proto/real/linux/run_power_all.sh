#!/bin/sh
# Run INSIDE the VM: every scenario x variant on one fs (argument), sequentially. Prints one JSON line each.
fs=$1; shift
case $fs in btrfs) P=250; S=60;; *) P=400; S=100;; esac
cd /root/pk
for sv in custody:plain custody:dirsync custody:noexch custody:noexch-dirsync plan:plain plan:dirsync \
          files:plain files:dirsync segment:full segment:nodir segment:nofsync backup:plain backup:durable; do
  python3 -B run_power.py $fs ${sv%%:*} ${sv#*:} --prefix $P --subset $S --jobs 3
done
