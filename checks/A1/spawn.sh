#!/bin/bash
# Process-spawn latency on this machine: 500 fork+exec of /usr/bin/true and
# 200 of `git --version`. The selftest's scale chapter is spawn-bound.
echo "uptime: $(uptime)"
s=$(perl -MTime::HiRes=time -e 'printf "%.3f", time')
for i in $(seq 500); do /usr/bin/true; done
e=$(perl -MTime::HiRes=time -e 'printf "%.3f", time')
echo "true x500: $(echo "$e - $s" | bc) s"
s=$(perl -MTime::HiRes=time -e 'printf "%.3f", time')
for i in $(seq 200); do git --version >/dev/null; done
e=$(perl -MTime::HiRes=time -e 'printf "%.3f", time')
echo "git --version x200: $(echo "$e - $s" | bc) s"
