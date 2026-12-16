#!/bin/bash
# Stand-in for `docker run ... -v R:/work duo2-build bash -c CMD` (OpenDuo's build container) on a host that
# already has the cross toolchain: runs CMD directly with /work mapped to R. Only for OpenDuo's scripts.
R=""; CMD=""
while [ $# -gt 0 ]; do
  case "$1" in
    -v) R=${2%%:/work}; shift 2;;
    -c) CMD=$2; shift 2;;
    *) shift;;
  esac
done
[ -n "$R" ] && [ -n "$CMD" ] || { echo "docker shim: need -v R:/work and bash -c" >&2; exit 2; }
exec bash -c "${CMD//\/work/$R}"
# Install (WSL): cp tools/kernel/docker-shim.sh ~/bin/docker && chmod +x ~/bin/docker
# Deploy a build to the Duo once (falls back by itself): cd ~/duo2k/OpenDuo && PATH=~/bin:$PATH \
#   DUO2_KSRC=../linux DUO2_KOUT=../out bash scripts/duo2-try --no-reboot   (local.env: DUO2_HOST=duo2admin@<phone>)
# then reboot the phone and boot it into OpenDuo (surface-duo-windows boot-debian.sh).
