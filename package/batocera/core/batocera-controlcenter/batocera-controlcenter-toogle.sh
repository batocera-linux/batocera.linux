#!/bin/sh
# Shows or hides the control center; "hidden" starts it in the background at boot, "hide" closes the card.

PIDFILE="/var/run/batocera-controlcenter.pid"

getCCPID() {
    X=$(cat "${PIDFILE}" 2>/dev/null)
    test -n "${X}" && test -e "/proc/${X}" && echo "${X}"
}

test "$(/usr/bin/batocera-settings-get bcc.disabled)" = "1" && exit 0

# hide: closes the card if it shows and waits for the window under it to get the focus back
if test "$1" = "hide"; then
    PIDVALUE=$(getCCPID)
    test -n "${PIDVALUE}" && test -e /var/run/batocera-controlcenter.shown || exit 0
    kill -USR2 "${PIDVALUE}"
    N=0
    while test -e /var/run/batocera-controlcenter.shown && test "${N}" -lt 20; do
        sleep 0.05
        N=$((N + 1))
    done
    sleep 0.1
    exit 0
fi

if test "$1" != "hidden"; then
    curl -sf --max-time 1 http://127.0.0.1:1234/controlcenter >/dev/null 2>&1 && exit 0
fi

PIDVALUE=$(getCCPID)
if test -n "${PIDVALUE}"; then
    if test "$1" != "hidden"; then
        kill -USR1 "${PIDVALUE}"
        exit 0
    fi

    kill "${PIDVALUE}"
    N=0
    while test -e "/proc/${PIDVALUE}" && test "${N}" -lt 30; do
        sleep 0.1
        N=$((N + 1))
    done
    kill -9 "${PIDVALUE}" 2>/dev/null
fi

export DISPLAY=$(getLocalXDisplay)
if [ -f "/etc/profile.d/wayland.sh" ]; then
    . /etc/profile.d/wayland.sh
fi
# hotkeygen has none: without it the card can't reach wayland and falls back to xwayland, sized wrong
[ -z "${XDG_RUNTIME_DIR}" ] && [ -f /etc/profile.d/xdg.sh ] && . /etc/profile.d/xdg.sh
export HOME=/userdata/system

settings_lang="$(/usr/bin/batocera-settings-get system.language)"
if test -n "${settings_lang}"; then
    export LC_ALL="${settings_lang}.UTF-8"
    export LANG="${LC_ALL}"
fi

FLAGS=
test "$1" = "hidden" && FLAGS="--controlcenter-hidden"

emulationstation --controlcenter ${FLAGS} --home /userdata/system >/dev/null 2>&1 &
echo "$!" >"${PIDFILE}"
