#!/usr/bin/env python3
"""Step 2a of docs/kernel-incall.md: the three AFE pseudo-ports for in-call record / playback in mainline q6afe.
Run in the kernel tree (~/duo2k/linux, branch voice): python3 voice-step2a.py. Idempotent."""
import pathlib

L = pathlib.Path(".")
B = L / "include/dt-bindings/sound/qcom,q6dsp-lpass-ports.h"
C = L / "sound/soc/qcom/common.h"
A = L / "sound/soc/qcom/qdsp6/q6afe.c"
H = L / "sound/soc/qcom/qdsp6/q6afe.h"


def edit(p, old, new, once=True):
    t = p.read_text()
    if new in t:
        return
    if old not in t:
        raise SystemExit(f"{p}: anchor not found: {old[:60]!r}")
    p.write_text(t.replace(old, new, 1 if once else -1))


edit(B, "#define LPI_MI2S_TX_6\t\t152\n",
     "#define LPI_MI2S_TX_6\t\t152\n"
     "/* In-call record (caller / our mic) and in-call music (into the call): DSP pseudo-ports */\n"
     "#define VOICE_RECORD_RX\t\t153\n#define VOICE_RECORD_TX\t\t154\n#define VOICE_PLAYBACK_TX\t155\n")
edit(C, "#define LPASS_MAX_PORT\t\t\t(LPI_MI2S_TX_6 + 1)", "#define LPASS_MAX_PORT\t\t\t(VOICE_PLAYBACK_TX + 1)")

edit(A, "#define AFE_PARAM_ID_USB_AUDIO_CONFIG    0x000102A4\n",
     "#define AFE_PARAM_ID_USB_AUDIO_CONFIG    0x000102A4\n"
     "#define AFE_PARAM_ID_PSEUDO_PORT_CONFIG\t0x00010219\n"
     "#define AFE_API_VERSION_PSEUDO_PORT_CONFIG\t0x1\n"
     "#define AFE_PSEUDOPORT_TIMING_MODE_TIMER\t0x1\n")
edit(A, "#define AFE_PORT_ID_USB_RX                       0x7000\n",
     "#define AFE_PORT_ID_USB_RX                       0x7000\n"
     "#define AFE_PORT_ID_VOICE_RECORD_RX\t\t0x8003\t/* the far end (downlink) */\n"
     "#define AFE_PORT_ID_VOICE_RECORD_TX\t\t0x8004\t/* our microphone (uplink) */\n"
     "#define AFE_PORT_ID_VOICE_PLAYBACK_TX\t\t0x8005\t/* mixed into the uplink */\n")
edit(A, "union afe_port_config {\n",
     "struct afe_param_id_pseudo_port_cfg {\n\tu32 version;\n\tu16 bit_width;\n\tu16 num_channels;\n"
     "\tu16 data_format;\n\tu16 timing_mode;\n\tu32 sample_rate;\n\tu16 reserved;\n} __packed;\n\n"
     "union afe_port_config {\n")
edit(A, "\tstruct afe_param_id_usb_cfg usb_cfg;\n} __packed;",
     "\tstruct afe_param_id_usb_cfg usb_cfg;\n\tstruct afe_param_id_pseudo_port_cfg pseudo_cfg;\n} __packed;")
edit(A, "\t[USB_RX] = { AFE_PORT_ID_USB_RX, USB_RX, 1, 1},\n",
     "\t[USB_RX] = { AFE_PORT_ID_USB_RX, USB_RX, 1, 1},\n"
     "\t[VOICE_RECORD_RX] = { AFE_PORT_ID_VOICE_RECORD_RX, VOICE_RECORD_RX, 0, 1},\n"
     "\t[VOICE_RECORD_TX] = { AFE_PORT_ID_VOICE_RECORD_TX, VOICE_RECORD_TX, 0, 1},\n"
     "\t[VOICE_PLAYBACK_TX] = { AFE_PORT_ID_VOICE_PLAYBACK_TX, VOICE_PLAYBACK_TX, 1, 1},\n")
edit(A, "\tcase AFE_PORT_ID_USB_RX:\n\t\tcfg_type = AFE_PARAM_ID_USB_AUDIO_CONFIG;\n\t\tbreak;\n",
     "\tcase AFE_PORT_ID_USB_RX:\n\t\tcfg_type = AFE_PARAM_ID_USB_AUDIO_CONFIG;\n\t\tbreak;\n"
     "\tcase AFE_PORT_ID_VOICE_RECORD_RX ... AFE_PORT_ID_VOICE_PLAYBACK_TX:\n"
     "\t\tcfg_type = AFE_PARAM_ID_PSEUDO_PORT_CONFIG;\n\t\tbreak;\n")
edit(A, "EXPORT_SYMBOL_GPL(q6afe_usb_port_prepare);\n",
     "EXPORT_SYMBOL_GPL(q6afe_usb_port_prepare);\n\n"
     "/**\n * q6afe_pseudo_port_prepare() - Prepare an in-call record / playback pseudo-port.\n *\n"
     " * @port: Instance of afe port\n * @rate: sample rate (8000, 16000, 48000)\n * @channels: 1 or 2\n */\n"
     "void q6afe_pseudo_port_prepare(struct q6afe_port *port, u32 rate, u16 channels)\n{\n"
     "\tstruct afe_param_id_pseudo_port_cfg *c = &port->port_cfg.pseudo_cfg;\n\n"
     "\tc->version = AFE_API_VERSION_PSEUDO_PORT_CONFIG;\n\tc->bit_width = 16;\n\tc->num_channels = channels;\n"
     "\tc->data_format = 0;\t/* linear PCM */\n\tc->timing_mode = AFE_PSEUDOPORT_TIMING_MODE_TIMER;\n"
     "\tc->sample_rate = rate;\n}\nEXPORT_SYMBOL_GPL(q6afe_pseudo_port_prepare);\n")
edit(H, "void q6afe_usb_port_prepare(struct q6afe_port *port,\n\t\t\t    struct q6afe_usb_cfg *cfg);\n",
     "void q6afe_usb_port_prepare(struct q6afe_port *port,\n\t\t\t    struct q6afe_usb_cfg *cfg);\n"
     "void q6afe_pseudo_port_prepare(struct q6afe_port *port, u32 rate, u16 channels);\n")
print("step 2a applied")
