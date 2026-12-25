#!/usr/bin/env bash
# Enciende Ultron y abre su panel. Con --fondo solo lo enciende (inicio de sesion).
set -u
panel=http://127.0.0.1:8000/ultron

aviso() {
    echo "$1" >&2
    if command -v notify-send >/dev/null; then notify-send Ultron "$1"; fi
}

# Ultron corre como servicio: necesita saber cual es tu pantalla para abrir apps.
variables=()
for v in DISPLAY WAYLAND_DISPLAY XAUTHORITY XDG_CURRENT_DESKTOP XDG_DATA_DIRS; do
    [ -n "${!v:-}" ] && variables+=("$v")
done
nueva=${DISPLAY:-}${WAYLAND_DISPLAY:-}
antes=$(systemctl --user show-environment | sed -n 's/^\(DISPLAY\|WAYLAND_DISPLAY\)=//p' | tr -d '\n')
[ ${#variables[@]} -gt 0 ] && systemctl --user import-environment "${variables[@]}"

if [ "${1:-}" = --fondo ] || { [ -n "$nueva" ] && [ -z "$antes" ]; }; then
    systemctl --user restart ultron.service
else
    systemctl --user start ultron.service
fi

[ "${1:-}" = --fondo ] && exit 0
for _ in $(seq 60); do
    if curl -fs -o /dev/null http://127.0.0.1:8000/health; then
        exec xdg-open "$panel"
    fi
    sleep 1
done
aviso "Ultron no arranco. Mira el motivo con: journalctl --user -u ultron -n 50"
exit 1
