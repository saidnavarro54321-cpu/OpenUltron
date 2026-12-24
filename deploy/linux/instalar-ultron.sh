#!/usr/bin/env bash
# Instala o actualiza Ultron en Ubuntu/Debian. Se puede correr las veces que haga falta.
# No borra nada ni toca tu configuracion si ya existe.
# Se corre con tu usuario normal; pide tu clave solo para los paquetes del sistema.

principal() {
    set -Eeuo pipefail
    local repo=${ULTRON_REPO:-https://github.com/saidnavarro54321-cpu/OpenUltron.git}
    local rama=${ULTRON_RAMA:-claude/confident-cori-ka4txr}
    local destino=$HOME/OpenUltron
    local modelo=qwen3.5:2b
    local extras=$HOME/.local/share/ultron   # uv y Node propios, sin tocar los del sistema
    local node=v26.15.1
    trap 'se_detuvo' ERR

    [ "$(id -u)" -ne 0 ] || fallo "No uses sudo: corre esto con tu usuario normal."
    command -v apt-get >/dev/null || fallo "Este instalador es para Ubuntu o Debian."
    systemctl --user show-environment >/dev/null 2>&1 ||
        fallo "Abre una terminal dentro del escritorio de Ubuntu y pega la linea ahi."
    local plataforma suma
    case $(uname -m) in
        x86_64) plataforma=linux-x64
            suma=382e7f8a496c242fcfa2063d23d7904cb5b0629a6cb059e26548f047511e41ae ;;
        aarch64) plataforma=linux-arm64
            suma=47740c479c839dec174bfffccda8207540211c4d33031759fa168472f2fa6420 ;;
        *) fallo "Procesador no compatible: $(uname -m)" ;;
    esac

    paso "Instalando paquetes del sistema (pide tu clave de Linux)"
    sudo apt-get update -q
    sudo apt-get install -y git curl ca-certificates xz-utils zstd python3-venv \
        libportaudio2 libglib2.0-bin xdg-utils libnotify-bin \
        playerctl pulseaudio-utils xclip wl-clipboard brightnessctl

    mkdir -p "$extras"
    if [ ! -x "$extras/uv/bin/uv" ]; then
        paso "Instalando uv"
        python3 -m venv "$extras/uv"
        "$extras/uv/bin/pip" install -q uv
    fi
    if [ ! -x "$extras/node-$node/bin/node" ]; then
        paso "Instalando Node $node"
        local tmp
        tmp=$(mktemp -d "$extras/bajada.XXXX")
        curl -fL --retry 3 -o "$tmp/node.tar.xz" \
            "https://nodejs.org/dist/$node/node-$node-$plataforma.tar.xz"
        echo "$suma  $tmp/node.tar.xz" | sha256sum -c --quiet
        tar -xJf "$tmp/node.tar.xz" -C "$tmp"
        mv "$tmp/node-$node-$plataforma" "$extras/node-$node"
        rm -r "$tmp"
    fi
    export PATH=$extras/uv/bin:$extras/node-$node/bin:$PATH

    paso "Descargando Ultron en $destino"
    if [ -d "$destino/.git" ]; then
        cd "$destino"
        git fetch "$repo" "$rama"
        git checkout "$rama"
        git merge --ff-only FETCH_HEAD
    else
        git clone -b "$rama" "$repo" "$destino"
        cd "$destino"
    fi

    paso "Instalando Ultron (varios minutos)"
    # Sin la palabra de activacion (openwakeword no existe para Python 3.13 en Linux)
    # ni la voz sin internet, que bajaria 3 GB para tarjetas NVIDIA.
    uv sync --locked --python 3.13 --extra desktop --extra ultron-desktop --extra browser \
        --no-install-package openwakeword --no-install-package tflite-runtime
    cd frontend
    npm ci --no-audit --no-fund
    npm run build   # deja el panel dentro del servidor
    cd "$destino"
    .venv/bin/playwright install --with-deps chromium ||
        nota "No se instalo el navegador propio de Ultron. Lo demas funciona igual."

    if ! command -v ollama >/dev/null; then
        paso "Instalando Ollama"
        curl -fsSL https://ollama.com/install.sh | sh
    fi
    paso "Descargando el modelo local $modelo (la parte mas lenta)"
    local listo=
    for _ in $(seq 30); do
        if ollama list >/dev/null 2>&1; then listo=1; break; fi
        sleep 2
    done
    [ -n "$listo" ] || fallo "Ollama no responde. Reinicia el equipo y vuelve a pegar la linea."
    ollama pull "$modelo"

    if [ -f "$HOME/.openjarvis/config.toml" ]; then
        echo "Ya habia configuracion: se deja como esta."
    else
        paso "Configurando"
        .venv/bin/ultron init --engine ollama --no-download --no-analytics
    fi

    paso "Creando el acceso en el menu y el arranque automatico"
    local servicio=$HOME/.config/systemd/user/ultron.service
    local menu=$HOME/.local/share/applications/ultron.desktop
    local inicio=$HOME/.config/autostart/ultron.desktop
    mkdir -p "$(dirname "$servicio")" "$(dirname "$menu")" "$(dirname "$inicio")"
    sed "s|@DESTINO@|$destino|" deploy/linux/ultron.service > "$servicio"
    acceso "" > "$menu"
    # Si lo quitaste del inicio de sesion, se queda quitado.
    [ -f "$inicio" ] || acceso " --fondo" > "$inicio"
    systemctl --user daemon-reload
    systemctl --user restart ultron.service

    printf '\n\033[32mLISTO. Abre "Ultron" desde el menu de aplicaciones.\033[0m\n'
}

acceso() {
    cat <<FIN
[Desktop Entry]
Type=Application
Name=Ultron
Comment=Asistente local
Exec=bash "$destino/deploy/linux/abrir-ultron.sh"$1
Icon=audio-input-microphone
Categories=Utility;
FIN
}

paso() { printf '\n\033[36m== %s\033[0m\n' "$1"; }
nota() { printf '\033[33m%s\033[0m\n' "$1"; }
fallo() {
    trap - ERR
    printf '\n\033[31mSE DETUVO: %s\033[0m\n' "$1" >&2
    exit 1
}
se_detuvo() {
    fallo "fallo el paso de arriba. Toma una foto de esta ventana y mandasela a Claude."
}

principal "$@"
