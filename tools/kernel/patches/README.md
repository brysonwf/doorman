# Duo 2 kernel fixes found along the way (not call audio)

Apply on top of OpenDuo's kernel (`~/duo2k/linux`, branch `voice`); each is meant to go upstream to OpenDuo.
Bryson 2026-12-17: "if we want to submit any fixes to openduo we can" (github.com/Andy1210/OpenDuo; patches go in
kernel/patches/ + SERIES.md there). Still show Bryson the PR draft before opening it (workspace draft-first rule).

| Patch | What | Tested |
|---|---|---|
| 0001-HID-spi-hid-Drop-IRQF_ONESHOT.patch | The touch driver asked for IRQF_ONESHOT on a hard-irq-only handler: a kernel WARNING (irq/manage.c:1510) at every boot. | 2026-12-17 duo2-try: warning gone, touch IRQ live, services up |
| 0002-arm64-dts-surface-duo2-Add-the-NFC-controller.patch | NXP SN1xx on i2c15 @0x28 with mainline nxp-nci. | 2026-12-17: nfc0 appears, DEV_UP (NCI init) OK, but polling finds no card (6->8 IRQs = command replies only). Next: the SN1xx core/RF config from Android's libnfc-nxp.conf (CLKREQ gpio63, clock source) |
| 0003-config-duo2-nfqueue-for-opensnitch.txt | Kernel config: nfqueue for OpenSnitch (Porchlight). | 2026-12-17: modules copied into the test kernel, OpenSnitch + Porchlight connected. Lost on the stock kernel until OpenDuo takes it. |

Seen but left alone (2026-12-17, `dmesg` on 7.3.4-duo2): 4 WARNINGs from `dsi_phy_driver_probe` re-parenting display clocks
the boot loader left running (clk.c clk_core_disable/unprepare). Both screens work; harmless, needs a clk-core look.

USB (2026-12-17): host mode already works in OpenDuo (USB stick at 480 Mb/s); external display needs the USB 3
lanes, broken on this unit. Nothing to patch.

## Work in progress (wip/, 2026-12-17)
- NFC: nxp-nci sends an optional vendor config (nxp-nci/config.bin, built from Android's own NCI log by
  brysonslife/duo2-drivers/nfc-log2bin.py) + completes the 2F xx responses; trace module option. All commands accepted; no
  card seen yet in Linux (Android reads the same card on the same phone).
- DisplayPort: mdss_dp on (4 lanes, up to HBR3), orientation GPIO 81, and a DP bring-up DTB (bringup-j + the PHY <->
  connector link it deletes + mode-switch). Display still works; DP-1 exists; orientation detected. BLOCKER: the ADSP
  reports the dock with 0 alt modes and sends no DP altmode notification to pmic_glink_altmode (stock uses Qualcomm's
  altmode-glink on SM8350). Stock altmode-glink (msm-5..4, surfaceduo2/11/2023.501.541) uses the SAME protocol as mainline
  (owner 0x800C, write 0x15, notify 0x16 | svid<<16, PAN_EN 0x10, 32-byte notify). With pmic_glink_altmode altmode_trace=1
  (live module swap works; /etc/modprobe.d/duo2-altmode-trace.conf) the firmware ACKs PAN_EN but sent no notify while the
  dock stayed plugged. A typec data_role swap (echo host > /sys/class/typec/port0/data_role) re-triggers it: the ADSP then
  sends DP notifications (opcode ff010016, 32 bytes: port 0, orientation 1, mux 03 = USB3+DP, vid 045e, svid ff01,
  pin assignment D = 2 lanes, HPD toggling 0x04/0x44). They do not reach DRM only because the live rmmod/insmod of
  pmic_glink_altmode replaced the HPD bridge the DP chain bound at boot. NEXT: a clean boot of the DP DTB with the
  tracing module (needs the PC cable for fastboot), then dock + role swap -> expect DP-1 connected.
  **Detected 2026-12-17 (NOT a picture: Bryson 2026-12-18 "I only saw Android"):** after a clean boot the altmode HPD reaches msm_dp, but AUX timed out (-110) until GPIO 26 (the
  stock qcom,aux-en-gpio: the SBU->AUX switch enable) went high. Then DP-1 connected, EDID read (3840x2160 down) and
  duo-wc drove an LG HDR 4K as an external desktop at 2560x1440 60 Hz (2 lanes, pin assignment D). Patch:
  wip/0001-...-Enable-the-DP-AUX-switch-GPIO-26 (a gpio-hog in the DP DTB). Next: 4 lanes (pin C) for 4K60; send upstream.
  **2026-12-18:** link training fixed (a 2 ms wait after each drive-setting write; kernel param
  msm.dp_train_step_delay_us), but the monitor still gets NO picture although the whole display pipeline runs
  without errors. Linux video out has never shown an image yet. Details: brysonslife duo2-drivers/README.md.

## Video out over USB-C DP (wip/dp/, 2026-12-18) - working on kernel 7.3.4-duo2-duo2-voice6
Series on top of OpenDuo's kernel (branch `voice` in ~/duo2k/linux). The LG 42" OLED (USB-C) shows the desktop at
2560x1440@60 with 0 display errors after a clean plug-in. The two fixes that made failures recoverable:
- 0011 phy: qcom-qmp-combo: the DP PLL lock result was dropped; a PHY that did not lock left
  `disp_cc_mdss_dp_link_clk` "stuck at off" for every later try until reboot. Now checked and retried.
- 0012 drm/msm/dp: a failed link training left the monitor's CRTC scanning into a dead link (endless vblank timeouts,
  later wedged DSI panels). Now reported as link-status BAD + hotplug so the compositor sets the mode again.
The rest are bring-up and test switches (2-lane DTB `dp2l` = the one in use; HBR cap, LTTPR, single-LM, mixer
preference: test-only module params). Lesson: most EQ ("link training #2") failures were a half-seated plug.
Still to check before an OpenDuo PR: replug, monitor sleep/wake, reboot (Bryson: complete work before any PR).
