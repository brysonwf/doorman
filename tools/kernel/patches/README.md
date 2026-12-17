# Duo 2 kernel fixes found along the way (not call audio)

Apply on top of OpenDuo's kernel (`~/duo2k/linux`, branch `voice`); each is meant to go upstream to OpenDuo.

| Patch | What | Tested |
|---|---|---|
| 0001-HID-spi-hid-Drop-IRQF_ONESHOT.patch | The touch driver asked for IRQF_ONESHOT on a hard-irq-only handler: a kernel WARNING (irq/manage.c:1510) at every boot. | 2026-12-17 duo2-try: warning gone, touch IRQ live, services up |

Seen but left alone (2026-12-17, `dmesg` on 7.3.4-duo2): 4 WARNINGs from `dsi_phy_driver_probe` re-parenting display clocks
the boot loader left running (clk.c clk_core_disable/unprepare). Both screens work; harmless, needs a clk-core look.

USB (2026-12-17): host mode already works in OpenDuo (USB stick at 480 Mb/s); external display needs the USB 3
lanes, broken on this unit. Nothing to patch.
