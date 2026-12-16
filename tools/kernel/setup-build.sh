#!/usr/bin/env bash
# Kernel build tree for the Duo 2 voice work (docs/kernel-incall.md), in WSL Ubuntu on downstairsHP, no Docker.
# Same result as OpenDuo's scripts/build-kernel.sh: Linux v7.3.4 + OpenDuo kernel/patches, arm64 defconfig +
# kernel/config/duo2.config. Usage (in WSL): bash tools/kernel/setup-build.sh [W=~/duo2k] [JOBS=16]
#   W/OpenDuo     OpenDuo checkout (patches, config, duo2-try)
#   W/linux       branch duo2 = v7.3.4 + patches (our voice commits go on top, branch voice)
#   W/out         build output (Image, dtbs, modules)
set -euo pipefail
W=${W:-$HOME/duo2k}; JOBS=${JOBS:-16}
mkdir -p "$W" && cd "$W"
[ -d OpenDuo ] || git clone -q --depth 1 https://github.com/Andy1210/OpenDuo.git
git -C OpenDuo pull -q --ff-only || true
if [ ! -d linux ]; then
  git init -q linux
  git -C linux fetch -q --depth 1 https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git tag v7.3.4
  git -C linux checkout -q -b duo2 v7.3.4
  git -C linux -c user.name=duo2 -c user.email=duo2@localhost am -q --keep-cr "$W"/OpenDuo/kernel/patches/*.patch
fi
echo "patches applied: $(git -C linux rev-list --count v7.3.4..duo2)"
M="make -s -C $W/linux ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- O=$W/out LOCALVERSION=-${KSUFFIX:-duo2-voice}"
mkdir -p out
$M defconfig
ARCH=arm64 "$W"/linux/scripts/kconfig/merge_config.sh -m -O "$W"/out "$W"/out/.config "$W"/OpenDuo/kernel/config/duo2.config >/dev/null
$M olddefconfig
$M -j"$JOBS" Image dtbs modules
ls -la out/arch/arm64/boot/Image && echo BUILD-OK
