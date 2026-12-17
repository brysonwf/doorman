#!/usr/bin/env python3
"""Step 2b of docs/kernel-incall.md: DAIs, DAPM widgets/routes and routing mixers for the in-call pseudo-ports
(VOICE_PLAYBACK_TX = into the call, VOICE_RECORD_RX = the caller, VOICE_RECORD_TX = our mic). Reuses the USB port's
dai ops (they only keep rate / channels); prepare() sends the pseudo-port config. Run in ~/duo2k/linux. Idempotent."""
import pathlib

Q = pathlib.Path("sound/soc/qcom/qdsp6")
P, D, R = Q / "q6dsp-lpass-ports.c", Q / "q6afe-dai.c", Q / "q6routing.c"


def edit(p, old, new):
    t = p.read_text()
    if new in t:
        return
    if t.count(old) != 1:
        raise SystemExit(f"{p}: anchor found {t.count(old)}x: {old[:60]!r}")
    p.write_text(t.replace(old, new))


def dai(kind, stream, did):
    return (f"\t{{\n\t\t.{kind} = {{\n\t\t\t.stream_name = \"{stream}\",\n"
            "\t\t\t.rates = SNDRV_PCM_RATE_8000 | SNDRV_PCM_RATE_16000 | SNDRV_PCM_RATE_48000,\n"
            "\t\t\t.formats = SNDRV_PCM_FMTBIT_S16_LE,\n\t\t\t.channels_min = 1,\n\t\t\t.channels_max = 2,\n"
            f"\t\t\t.rate_min = 8000,\n\t\t\t.rate_max = 48000,\n\t\t}},\n\t\t.id = {did},\n\t\t.name = \"{did}\",\n\t}},\n")


edit(P, "\t\t.id = USB_RX,\n\t\t.name = \"USB_RX\",\n\t},\n",
     "\t\t.id = USB_RX,\n\t\t.name = \"USB_RX\",\n\t},\n"
     + dai("playback", "Voice Playback TX Playback", "VOICE_PLAYBACK_TX")
     + dai("capture", "Voice Record RX Capture", "VOICE_RECORD_RX")
     + dai("capture", "Voice Record TX Capture", "VOICE_RECORD_TX"))
edit(P, "\t\tcase USB_RX:\n\t\t\tq6dsp_audio_fe_dais[i].ops = cfg->q6usb_ops;",
     "\t\tcase USB_RX:\n\t\tcase VOICE_RECORD_RX ... VOICE_PLAYBACK_TX:\t/* rate + channels only */\n"
     "\t\t\tq6dsp_audio_fe_dais[i].ops = cfg->q6usb_ops;")

edit(D, "\tcase USB_RX:\n\t\tq6afe_usb_port_prepare(dai_data->port[dai->id],\n"
        "\t\t\t\t       &dai_data->port_config[dai->id].usb_audio);\n\t\tbreak;\n",
     "\tcase USB_RX:\n\t\tq6afe_usb_port_prepare(dai_data->port[dai->id],\n"
     "\t\t\t\t       &dai_data->port_config[dai->id].usb_audio);\n\t\tbreak;\n"
     "\tcase VOICE_RECORD_RX ... VOICE_PLAYBACK_TX:\n"
     "\t\tq6afe_pseudo_port_prepare(dai_data->port[dai->id],\n"
     "\t\t\t\t\t  dai_data->port_config[dai->id].usb_audio.sample_rate,\n"
     "\t\t\t\t\t  dai_data->port_config[dai->id].usb_audio.num_channels);\n\t\tbreak;\n")
edit(D, "\t{\"USB Playback\", NULL, \"USB_RX\"},\n",
     "\t{\"USB Playback\", NULL, \"USB_RX\"},\n\n\t/* in-call music into the uplink; in-call record of the caller / our mic */\n"
     "\t{\"Voice Playback TX Playback\", NULL, \"VOICE_PLAYBACK_TX\"},\n"
     "\t{\"VOICE_RECORD_RX\", NULL, \"Voice Record RX Capture\"},\n"
     "\t{\"VOICE_RECORD_TX\", NULL, \"Voice Record TX Capture\"},\n")
edit(D, "\tSND_SOC_DAPM_AIF_IN(\"USB_RX\", NULL, 0, SND_SOC_NOPM, 0, 0),\n",
     "\tSND_SOC_DAPM_AIF_IN(\"USB_RX\", NULL, 0, SND_SOC_NOPM, 0, 0),\n"
     "\tSND_SOC_DAPM_AIF_IN(\"VOICE_PLAYBACK_TX\", NULL, 0, SND_SOC_NOPM, 0, 0),\n"
     "\tSND_SOC_DAPM_AIF_OUT(\"VOICE_RECORD_RX\", NULL, 0, SND_SOC_NOPM, 0, 0),\n"
     "\tSND_SOC_DAPM_AIF_OUT(\"VOICE_RECORD_TX\", NULL, 0, SND_SOC_NOPM, 0, 0),\n")

edit(R, "\tSOC_SINGLE_EXT(\"LPI_MI2S_TX_6\", LPI_MI2S_TX_6,\t\t\t\\\n\t\tid, 1, 0, msm_routing_get_audio_mixer,\t\t\t\\\n"
        "\t\tmsm_routing_put_audio_mixer),\n",
     "\tSOC_SINGLE_EXT(\"LPI_MI2S_TX_6\", LPI_MI2S_TX_6,\t\t\t\\\n\t\tid, 1, 0, msm_routing_get_audio_mixer,\t\t\t\\\n"
     "\t\tmsm_routing_put_audio_mixer),\t\t\t\t\\\n"
     "\tSOC_SINGLE_EXT(\"VOC_REC_DL\", VOICE_RECORD_RX,\t\t\t\\\n\t\tid, 1, 0, msm_routing_get_audio_mixer,\t\t\t\\\n"
     "\t\tmsm_routing_put_audio_mixer),\t\t\t\t\\\n"
     "\tSOC_SINGLE_EXT(\"VOC_REC_UL\", VOICE_RECORD_TX,\t\t\t\\\n\t\tid, 1, 0, msm_routing_get_audio_mixer,\t\t\t\\\n"
     "\t\tmsm_routing_put_audio_mixer),\n")
edit(R, "\t{ mix_name, \"LPI_MI2S_TX_6\", \"LPI_MI2S_TX_6\" }\n",
     "\t{ mix_name, \"LPI_MI2S_TX_6\", \"LPI_MI2S_TX_6\" },\t\t\\\n"
     "\t{ mix_name, \"VOC_REC_DL\", \"VOICE_RECORD_RX\" },\t\t\\\n"
     "\t{ mix_name, \"VOC_REC_UL\", \"VOICE_RECORD_TX\" }\n")
edit(R, "static const struct snd_kcontrol_new usb_rx_mixer_controls[] = {\n\tQ6ROUTING_RX_MIXERS(USB_RX) };\n",
     "static const struct snd_kcontrol_new usb_rx_mixer_controls[] = {\n\tQ6ROUTING_RX_MIXERS(USB_RX) };\n\n"
     "static const struct snd_kcontrol_new incall_music_mixer_controls[] = {\n\tQ6ROUTING_RX_MIXERS(VOICE_PLAYBACK_TX) };\n")
edit(R, "\tSND_SOC_DAPM_MIXER(\"USB_RX Audio Mixer\", SND_SOC_NOPM, 0, 0,\n\t\t\t   usb_rx_mixer_controls,\n"
        "\t\t\t   ARRAY_SIZE(usb_rx_mixer_controls)),\n",
     "\tSND_SOC_DAPM_MIXER(\"USB_RX Audio Mixer\", SND_SOC_NOPM, 0, 0,\n\t\t\t   usb_rx_mixer_controls,\n"
     "\t\t\t   ARRAY_SIZE(usb_rx_mixer_controls)),\n"
     "\tSND_SOC_DAPM_MIXER(\"Incall_Music Audio Mixer\", SND_SOC_NOPM, 0, 0,\n\t\t\t   incall_music_mixer_controls,\n"
     "\t\t\t   ARRAY_SIZE(incall_music_mixer_controls)),\n")
edit(R, "\tQ6ROUTING_RX_DAPM_ROUTE(\"USB_RX Audio Mixer\", \"USB_RX\"),\n",
     "\tQ6ROUTING_RX_DAPM_ROUTE(\"USB_RX Audio Mixer\", \"USB_RX\"),\n"
     "\tQ6ROUTING_RX_DAPM_ROUTE(\"Incall_Music Audio Mixer\", \"VOICE_PLAYBACK_TX\"),\n")
print("step 2b applied")
