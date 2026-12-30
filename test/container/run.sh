#!/bin/sh
# All of Doorman's tests in Debian 13, nothing installed on this computer:  sh test/container/run.sh [test_texts test_sip ...]
# The first time it makes two docker images (about 1 GB). Their network leads nowhere; containers and network are gone afterwards.
set -eu
here=$(cd "$(dirname "$0")" && pwd); app=$(cd "$here/../.." && pwd)
docker build -q -t doorman-test "$here" >/dev/null 2>&1
[ $# -gt 0 ] || set -- $(cd "$app/test" && ls test_*.py | sed 's/\.py$//' | grep -v "^test_plasma$")      # that one: workflow `plasma`
pbx=
trap '[ -z "$pbx" ] || { docker rm -f "$pbx"; docker network rm "doorman-test-$$"; } >/dev/null' EXIT
net=none
case " $* " in *" test_sip "*)
	docker build -q -t doorman-pbx "$here/pbx" >/dev/null 2>&1
	docker network create --internal "doorman-test-$$" >/dev/null                                      # baresip wants more than 127.0.0.1
	pbx=$(docker run -d --rm --network "doorman-test-$$" doorman-pbx); net=container:$pbx
esac
# This computer's monitors are hidden: with one plugged in Doorman never darkens the screen at the ear
docker run --rm --init --network "$net" --tmpfs /sys/class/drm -v "$app:/src:ro" doorman-test sh -c '
	cp -r /src /w; chown -R tester /w; cd /w; bad=0
	for t in "$@"; do
		printf "%-16s" "$t"
		if su tester -c "cd /w; export XDG_RUNTIME_DIR=\$(mktemp -d) PYTHONDONTWRITEBYTECODE=1 DOORMAN_SIP_ENDPOINT=1002 \
			DOORMAN_SIP_ACCOUNT=\"<sip:1002@\$(hostname -i)>;auth_pass=test\"; timeout 600 python3 test/$t.py" > "/tmp/$t" 2>&1
		then grep -E "^(Ran|OK)" "/tmp/$t" | paste -sd" "; else bad=1; echo FAILED; tail -30 "/tmp/$t"; fi
	done; exit $bad' sh "$@"
