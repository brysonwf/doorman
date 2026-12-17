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
