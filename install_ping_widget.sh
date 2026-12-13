#!/usr/bin/env bash
# Instala el widget de ping en el arranque de GNOME y lo lanza ahora.
#
# Uso:
#   bash install_ping_widget.sh            # instala + inicia
#   bash install_ping_widget.sh --no-start # solo instala
#   bash install_ping_widget.sh --remove   # quita del arranque
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SCRIPT="$PROJECT_DIR/ping_widget.py"
AUTOSTART="$HOME/.config/autostart"
APPS="$HOME/.local/share/applications"

if [[ "${1:-}" == "--remove" ]]; then
    rm -f "$AUTOSTART/ping-widget.desktop" "$APPS/ping-widget.desktop"
    pkill -f "ping_widget.py" 2>/dev/null || true
    echo "Widget de ping eliminado del arranque y detenido."
    exit 0
fi

if [[ ! -f "$SCRIPT" ]]; then
    echo "ERROR: no encuentro $SCRIPT" >&2
    exit 1
fi

if ! command -v python3 >/dev/null || ! python3 -c "import tkinter" 2>/dev/null; then
    echo "ERROR: falta python3 con tkinter (sudo apt install python3-tk)" >&2
    exit 1
fi

if ! command -v ping >/dev/null; then
    echo "ERROR: falta el comando ping (sudo apt install iputils-ping)" >&2
    exit 1
fi

chmod +x "$SCRIPT"
mkdir -p "$AUTOSTART" "$APPS" "$HOME/.config/ping-widget"

write_desktop() {
    local file="$1" nodisplay="$2"
    cat > "$file" <<EOF
[Desktop Entry]
Type=Application
Name=Widget Ping
Comment=Latencia en vivo de varios hosts con gráfico y humo
Exec=/usr/bin/python3 $SCRIPT
Path=$PROJECT_DIR
Icon=utilities-system-monitor
Terminal=false
$nodisplay
StartupNotify=false
X-GNOME-Autostart-enabled=true
X-GNOME-Autostart-Delay=5
Categories=Network;Monitor;
EOF
}

write_desktop "$AUTOSTART/ping-widget.desktop" "NoDisplay=true"
write_desktop "$APPS/ping-widget.desktop" "NoDisplay=false"

if command -v update-desktop-database >/dev/null; then
    update-desktop-database "$APPS" 2>/dev/null || true
fi

echo "Instalado:"
echo "  $AUTOSTART/ping-widget.desktop"
echo "  $APPS/ping-widget.desktop"

if [[ "${1:-}" != "--no-start" ]]; then
    # Una sola instancia: no duplicar si ya está corriendo.
    if pgrep -f "ping_widget.py" >/dev/null; then
        echo "El widget ya está en ejecución."
    else
        DISPLAY="${DISPLAY:-:0}" setsid nohup \
            /usr/bin/python3 "$SCRIPT" \
            >/tmp/ping-widget.log 2>&1 &
        echo "Widget iniciado (log: /tmp/ping-widget.log)."
    fi
fi
