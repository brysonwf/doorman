#!/usr/bin/env python3
"""Step 1 of docs/kernel-incall.md: a passive CVS session in OpenDuo's q6voice, opened when the call starts.
Run in the kernel tree (~/duo2k/linux, branch voice): python3 voice-step1.py. Idempotent (skips if applied)."""
import pathlib, sys

D = pathlib.Path("sound/soc/qcom/qdsp6")

CVS_H = """/* SPDX-License-Identifier: GPL-2.0 */
#ifndef _Q6_CVS_H
#define _Q6_CVS_H

#include "q6voice.h"

struct q6voice_session;

struct q6voice_session *q6cvs_session_create(enum q6voice_path_type path);
int q6cvs_playback(struct q6voice_session *cvs, bool start);
int q6cvs_record(struct q6voice_session *cvs, bool rx, bool tx, bool start);

#endif /*_Q6_CVS_H */
"""

CVS_FUNCS = r'''
#define VSS_ISTREAM_CMD_CREATE_PASSIVE_CONTROL_SESSION	0x00011140
#define VSS_IPLAYBACK_CMD_START				0x000112BD
#define VSS_IPLAYBACK_CMD_STOP				0x00011239
#define VSS_IPLAYBACK_PORT_ID_DEFAULT			0xFFFF	/* AFE pseudo-port 0x8005 */
#define VSS_IRECORD_CMD_START				0x000112BE
#define VSS_IRECORD_CMD_STOP				0x00011237
#define VSS_IRECORD_PORT_ID_DEFAULT			0xFFFF	/* AFE pseudo-ports 0x8003 / 0x8004 */
#define VSS_IRECORD_TAP_POINT_NONE			0x00010F78
#define VSS_IRECORD_TAP_POINT_STREAM_END		0x00010F79
#define VSS_IRECORD_MODE_TX_RX_MIXING			0x00010F7B

struct vss_istream_cmd_create_passive_control_session_cmd {
	struct apr_hdr hdr;
	char name[20];
} __packed;

struct vss_iplayback_cmd_start_cmd {
	struct apr_hdr hdr;
	u16 port_id;
} __packed;

struct vss_irecord_cmd_start_cmd {
	struct apr_hdr hdr;
	u32 rx_tap_point;
	u32 tx_tap_point;
	u16 port_id;
	u32 mode;
} __packed;

/* Same names as the MVM session (q6mvm.c): the modem owns the stream, we attach to it by name. */
static const char *q6cvs_session_name(enum q6voice_path_type path)
{
	switch (path) {
	case Q6VOICE_PATH_VOICE:
		return "default modem voice";
	case Q6VOICE_PATH_VOLTE:
		return "10C02000";
	case Q6VOICE_PATH_VOICE2:
		return "10DC1000";
	case Q6VOICE_PATH_VOICEMMODE1:
		return "11C05000";
	case Q6VOICE_PATH_VOICEMMODE2:
		return "11DC5000";
	default:
		return NULL;
	}
}

struct q6voice_session *q6cvs_session_create(enum q6voice_path_type path)
{
	struct vss_istream_cmd_create_passive_control_session_cmd cmd = {};
	const char *name = q6cvs_session_name(path);

	if (!name)
		return ERR_PTR(-EINVAL);

	cmd.hdr.pkt_size = sizeof(cmd);
	cmd.hdr.opcode = VSS_ISTREAM_CMD_CREATE_PASSIVE_CONTROL_SESSION;
	strscpy(cmd.name, name, sizeof(cmd.name));

	return q6voice_session_create(Q6VOICE_SERVICE_CVS, path, &cmd.hdr);
}
EXPORT_SYMBOL_GPL(q6cvs_session_create);

/* In-call music: what is played into AFE port 0x8005 is mixed into the uplink (the far end hears it). */
int q6cvs_playback(struct q6voice_session *cvs, bool start)
{
	struct vss_iplayback_cmd_start_cmd cmd = {};
	struct apr_pkt stop = {};

	if (!start) {
		stop.hdr.pkt_size = APR_HDR_SIZE;
		stop.hdr.opcode = VSS_IPLAYBACK_CMD_STOP;
		return q6voice_common_send(cvs, &stop.hdr);
	}
	cmd.hdr.pkt_size = sizeof(cmd);
	cmd.hdr.opcode = VSS_IPLAYBACK_CMD_START;
	cmd.port_id = VSS_IPLAYBACK_PORT_ID_DEFAULT;
	return q6voice_common_send(cvs, &cmd.hdr);
}
EXPORT_SYMBOL_GPL(q6cvs_playback);

/* In-call record: rx = the far end (downlink), tx = our microphone (uplink); both = mixed mono. */
int q6cvs_record(struct q6voice_session *cvs, bool rx, bool tx, bool start)
{
	struct vss_irecord_cmd_start_cmd cmd = {};
	struct apr_pkt stop = {};

	if (!start) {
		stop.hdr.pkt_size = APR_HDR_SIZE;
		stop.hdr.opcode = VSS_IRECORD_CMD_STOP;
		return q6voice_common_send(cvs, &stop.hdr);
	}
	cmd.hdr.pkt_size = sizeof(cmd);
	cmd.hdr.opcode = VSS_IRECORD_CMD_START;
	cmd.rx_tap_point = rx ? VSS_IRECORD_TAP_POINT_STREAM_END : VSS_IRECORD_TAP_POINT_NONE;
	cmd.tx_tap_point = tx ? VSS_IRECORD_TAP_POINT_STREAM_END : VSS_IRECORD_TAP_POINT_NONE;
	cmd.port_id = VSS_IRECORD_PORT_ID_DEFAULT;
	cmd.mode = VSS_IRECORD_MODE_TX_RX_MIXING;
	return q6voice_common_send(cvs, &cmd.hdr);
}
EXPORT_SYMBOL_GPL(q6cvs_record);
'''

HOOK = '''	ret = q6mvm_start(mvm, true);'''
HOOK_ADD = '''
	/* In-call playback / record attach to the modem's stream (docs: doorman kernel-incall.md step 1) */
	if (!ret && !p->runtime->sessions[Q6VOICE_SERVICE_CVS]) {
		struct q6voice_session *cvs = q6cvs_session_create(p->type);

		if (IS_ERR(cvs))
			dev_warn(dev, "voice: no passive CVS session (path %d): %ld\\n", p->type, PTR_ERR(cvs));
		else {
			dev_info(dev, "voice: passive CVS session open (path %d, handle %u)\\n", p->type, cvs->handle);
			p->runtime->sessions[Q6VOICE_SERVICE_CVS] = cvs;
		}
	}'''

def main():
    c = (D / "q6cvs.c").read_text()
    if "q6cvs_session_create" in c:
        print("already applied"); return
    c = c.replace('#include "q6voice-common.h"\n', '#include "q6voice-common.h"\n' + CVS_FUNCS, 1)
    (D / "q6cvs.c").write_text(c)
    (D / "q6cvs.h").write_text(CVS_H)
    v = (D / "q6voice.c").read_text()
    i = v.index(HOOK)
    j = v.index("\n", v.index("\n", i) + 1)          # after the error check line following q6mvm_start
    seg = v[i:]
    # insert right after the q6mvm_start call statement block: find the first blank line after it
    k = i + seg.index("\n\n")
    v = v[:k] + "\n" + HOOK_ADD + v[k:]
    (D / "q6voice.c").write_text(v)
    print("step 1 applied")

if __name__ == "__main__":
    sys.exit(main())
