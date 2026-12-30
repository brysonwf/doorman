# A telephone exchange for test/test_sip.py. Debian 13 has no Asterisk, so this one container is Debian unstable.
FROM debian:sid
RUN apt-get update -q && DEBIAN_FRONTEND=noninteractive apt-get install -yq --no-install-recommends asterisk socat >/dev/null
COPY pjsip.conf extensions.conf /etc/asterisk/
COPY serve.sh rx.sh /
CMD ["sh", "/serve.sh"]
