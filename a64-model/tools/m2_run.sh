#!/bin/sh
# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
# usage: m2_run.sh WORKDIR RUNNER.py
# Ships WORKDIR/elf to the aarch64 VM on the M2 (through the Mac's transfer folder), runs RUNNER there on it,
# prints its output, and removes everything it put on the VM and the Mac. Runs one test program at a time.
set -e
W=$1; R=$2
cd "$W"; chmod +x elf/* 2>/dev/null || true; cp "$R" elf/runner.py; tar czf c.tgz elf
scp -q c.tgz m2-host:rattle-a64-xfer/
ssh m2-host 'PATH=$HOME/lima-vm/dist/bin:$PATH; cat ~/rattle-a64-xfer/c.tgz | limactl shell arm-vm bash -c "mkdir -p ~/rattle-a64-model && cd ~/rattle-a64-model && rm -rf elf && tar xzf - && python3 elf/runner.py elf; echo status \$?; grep -m1 implementer /proc/cpuinfo; rm -rf elf; echo left in VM folder: \$(ls -A ~/rattle-a64-model | wc -l)"; rm -f ~/rattle-a64-xfer/c.tgz; echo left in Mac folder: $(ls -A ~/rattle-a64-xfer | wc -l)' 2>&1 | grep -v "^$" | tail -n 70 | cut -c1-300
rm -f c.tgz
