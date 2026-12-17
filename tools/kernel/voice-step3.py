#!/usr/bin/env python3
"""Step 3 of docs/kernel-incall.md: mixer controls that turn in-call music / in-call record on and off.
  "<Path> Incall Music Switch"  0/1   play what MultiMedia -> Incall_Music sends into the call (uplink)
  "<Path> Incall Record"        0-3   0 off, 1 the caller (downlink), 2 our mic (uplink), 3 both mixed
Set before or during a call; applied when the passive CVS session is up. Run in ~/duo2k/linux. Idempotent."""
import pathlib

Q = pathlib.Path("sound/soc/qcom/qdsp6")
V, H, DAI = Q / "q6voice.c", Q / "q6voice.h", Q / "q6voice-dai.c"


def edit(p, old, new):
    t = p.read_text()
    if new in t:
        return
    if t.count(old) != 1:
        raise SystemExit(f"{p}: anchor found {t.count(old)}x: {old[:60]!r}")
    p.write_text(t.replace(old, new))


edit(V, "\tbool tx_mute, rx_mute;\n",
     "\tbool tx_mute, rx_mute;\n\tbool incall_music;\t/* in-call music into the uplink */\n"
     "\tunsigned int incall_rec;\t/* bit 0: the caller (downlink), bit 1: our mic (uplink) */\n")

# apply the wanted state right after the passive CVS session opens (step 1 hook)
edit(V, "\t\t\tp->runtime->sessions[Q6VOICE_SERVICE_CVS] = cvs;\n",
     "\t\t\tp->runtime->sessions[Q6VOICE_SERVICE_CVS] = cvs;\n"
     "\t\t\tif (p->incall_music && q6cvs_playback(cvs, true))\n"
     "\t\t\t\tdev_warn(dev, \"voice: in-call music did not start\\n\");\n"
     "\t\t\tif (p->incall_rec && q6cvs_record(cvs, p->incall_rec & 1, p->incall_rec & 2, true))\n"
     "\t\t\t\tdev_warn(dev, \"voice: in-call record did not start\\n\");\n")

FUNCS = r'''
/* the passive CVS session of a call that is up, or NULL (caller holds p->lock) */
static struct q6voice_session *q6voice_live_cvs(struct q6voice_path *p)
{
	if (!p->runtime || p->runtime->started != 3)
		return NULL;
	return p->runtime->sessions[Q6VOICE_SERVICE_CVS];
}

int q6voice_set_incall_music(struct q6voice *v, enum q6voice_path_type path, bool on)
{
	struct q6voice_path *p = &v->paths[path];
	struct q6voice_session *cvs;
	int ret = 0;

	mutex_lock(&p->lock);
	cvs = q6voice_live_cvs(p);
	if (cvs && on != p->incall_music)
		ret = q6cvs_playback(cvs, on);
	if (!ret)
		p->incall_music = on;
	mutex_unlock(&p->lock);
	return ret;
}
EXPORT_SYMBOL_GPL(q6voice_set_incall_music);

bool q6voice_get_incall_music(struct q6voice *v, enum q6voice_path_type path)
{
	return v->paths[path].incall_music;
}
EXPORT_SYMBOL_GPL(q6voice_get_incall_music);

int q6voice_set_incall_record(struct q6voice *v, enum q6voice_path_type path, unsigned int rec)
{
	struct q6voice_path *p = &v->paths[path];
	struct q6voice_session *cvs;
	int ret = 0;

	mutex_lock(&p->lock);
	cvs = q6voice_live_cvs(p);
	if (cvs && rec != p->incall_rec) {
		if (p->incall_rec)
			ret = q6cvs_record(cvs, false, false, false);
		if (!ret && rec)
			ret = q6cvs_record(cvs, rec & 1, rec & 2, true);
	}
	if (!ret)
		p->incall_rec = rec;
	mutex_unlock(&p->lock);
	return ret;
}
EXPORT_SYMBOL_GPL(q6voice_set_incall_record);

unsigned int q6voice_get_incall_record(struct q6voice *v, enum q6voice_path_type path)
{
	return v->paths[path].incall_rec;
}
EXPORT_SYMBOL_GPL(q6voice_get_incall_record);
'''
edit(V, "EXPORT_SYMBOL_GPL(q6voice_set_mute);\n", "EXPORT_SYMBOL_GPL(q6voice_set_mute);\n" + FUNCS)

edit(H, "bool q6voice_get_mute(struct q6voice *v, enum q6voice_path_type path,\n\t\t      bool capture);\n",
     "bool q6voice_get_mute(struct q6voice *v, enum q6voice_path_type path,\n\t\t      bool capture);\n"
     "int q6voice_set_incall_music(struct q6voice *v, enum q6voice_path_type path, bool on);\n"
     "bool q6voice_get_incall_music(struct q6voice *v, enum q6voice_path_type path);\n"
     "int q6voice_set_incall_record(struct q6voice *v, enum q6voice_path_type path, unsigned int rec);\n"
     "unsigned int q6voice_get_incall_record(struct q6voice *v, enum q6voice_path_type path);\n")

KCTRL = r'''
/* In-call music (0/1) and in-call record (0 off, 1 caller, 2 our mic, 3 both): shift 0 = music, 1 = record */
static int q6voice_get_incall_kctrl(struct snd_kcontrol *kcontrol,
				    struct snd_ctl_elem_value *ucontrol)
{
	struct snd_soc_component *c = snd_kcontrol_chip(kcontrol);
	struct soc_mixer_control *mc =
		(struct soc_mixer_control *)kcontrol->private_value;
	struct q6voice *v = snd_soc_component_get_drvdata(c);
	enum q6voice_path_type path = q6voice_get_path(mc->reg);

	if (path >= Q6VOICE_PATH_COUNT)
		return -EINVAL;
	ucontrol->value.integer.value[0] = mc->shift ? q6voice_get_incall_record(v, path)
						     : q6voice_get_incall_music(v, path);
	return 0;
}

static int q6voice_put_incall_kctrl(struct snd_kcontrol *kcontrol,
				    struct snd_ctl_elem_value *ucontrol)
{
	struct snd_soc_component *c = snd_kcontrol_chip(kcontrol);
	struct soc_mixer_control *mc =
		(struct soc_mixer_control *)kcontrol->private_value;
	struct q6voice *v = snd_soc_component_get_drvdata(c);
	enum q6voice_path_type path = q6voice_get_path(mc->reg);
	long val = ucontrol->value.integer.value[0];
	int ret;

	if (path >= Q6VOICE_PATH_COUNT || val < 0 || val > mc->max)
		return -EINVAL;
	if (mc->shift) {
		if (q6voice_get_incall_record(v, path) == val)
			return 0;
		ret = q6voice_set_incall_record(v, path, val);
	} else {
		if (q6voice_get_incall_music(v, path) == !!val)
			return 0;
		ret = q6voice_set_incall_music(v, path, !!val);
	}
	return ret ? ret : 1;
}

#define Q6VOICE_INCALL(name, fe)					\
	SOC_SINGLE_EXT(name " Incall Music Switch", fe, 0, 1, 0,	\
		       q6voice_get_incall_kctrl, q6voice_put_incall_kctrl), \
	SOC_SINGLE_EXT(name " Incall Record", fe, 1, 3, 0,		\
		       q6voice_get_incall_kctrl, q6voice_put_incall_kctrl)
'''
edit(DAI, "#define Q6VOICE_SWITCHES(name, fe)", KCTRL.lstrip("\n") + "\n#define Q6VOICE_SWITCHES(name, fe)")
edit(DAI, "\tQ6VOICE_SWITCHES(\"VoiceMMode2\", VOICEMMODE2),\n",
     "\tQ6VOICE_SWITCHES(\"VoiceMMode2\", VOICEMMODE2),\n\tQ6VOICE_INCALL(\"CS-Voice\", CS_VOICE),\n"
     "\tQ6VOICE_INCALL(\"VoiceMMode1\", VOICEMMODE1),\n\tQ6VOICE_INCALL(\"VoiceMMode2\", VOICEMMODE2),\n")
print("step 3 applied")
