#!/usr/bin/env python3
"""Widget de escritorio: ping en vivo con gráfico y humo.

Pingea varios hosts cada segundo, muestra la latencia en ms, dibuja una
gráfica tipo "smoke" (columna de humo + partículas) y marca en rojo el host
que deja de responder, con el aviso dentro del propio widget.

Vive en la capa de escritorio (`_NET_WM_WINDOW_TYPE_DESKTOP`): se ve sobre el
fondo de pantalla y queda **detrás** de las ventanas normales, no encima.

Las notificaciones de escritorio están **desactivadas** por defecto; solo se
activan con `--alerts`.

Uso:
    python3 ping_widget.py
    python3 ping_widget.py --hosts 8.8.8.8,1.1.1.1 --interval 1
    python3 ping_widget.py --warn 120 --alerts
    python3 ping_widget.py --timeout 3   # red lenta / VPN

Controles:
    arrastrar  mover el widget
    clic der.  menú (reiniciar, avisos del sistema, salir)
    doble clic cambiar opacidad

Solo stdlib (tkinter) + el binario `ping` del sistema (y `notify-send` para
los avisos, ambos presentes en Ubuntu).
"""

from __future__ import annotations

import argparse
import json
import math
import os
import random
import re
import shutil
import subprocess
import threading
import time
import tkinter as tk
from collections import deque
from pathlib import Path

# ----------------------------------------------------------------- paleta
BG = "#080c11"
CARD = "#0d141d"
GRID = "#18222e"
TXT = "#dfeaf5"
DIM = "#64788d"
OK = "#2ee6a6"
WARN = "#ffc857"
DOWN = "#ff4d5e"
ACCENT = "#3aa0ff"

# ----------------------------------------------------------------- medidas
W = 300
HEADER = 24
ROW = 62
H = HEADER + ROW * 2 + 6
PAD = 14
GX0, GX1 = PAD, W - PAD
GH = 20                       # alto del área de gráfica
STATE = Path.home() / ".config" / "ping-widget" / "state.json"


def mix(c1: str, c2: str, t: float) -> str:
    """Mezcla dos colores hex (t=0 → c1, t=1 → c2)."""
    t = max(0.0, min(1.0, t))
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


def ping_once(host: str, timeout: float = 1.0) -> float | None:
    """Devuelve la latencia en ms o None si no hay respuesta."""
    try:
        out = subprocess.run(
            ["ping", "-n", "-c", "1", "-W", str(max(1, int(math.ceil(timeout)))), host],
            capture_output=True, text=True, timeout=timeout + 1.5,
        )
    except (subprocess.TimeoutExpired, OSError):
        return None
    m = re.search(r"time[=<]\s*([\d.]+)\s*ms", out.stdout)
    return float(m.group(1)) if m else None


def notify(title: str, body: str, urgent: bool = True) -> None:
    if not shutil.which("notify-send"):
        return
    subprocess.Popen(
        ["notify-send", "-a", "Ping Widget", "-u", "critical" if urgent else "normal",
         "-i", "network-error" if urgent else "network-transmit-receive", title, body],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


# ----------------------------------------------------------------- monitor
class HostMon:
    def __init__(self, name: str, interval: float, samples: int,
                 timeout: float = 2.0) -> None:
        self.name = name
        self.interval = interval
        self.timeout = timeout
        self.samples: deque[float | None] = deque(maxlen=samples)
        self.lock = threading.Lock()
        self.last: float | None = None
        self.state = "unknown"        # unknown | up | down
        self.notified = "unknown"
        self.down_streak = 0
        self.up_streak = 0
        self.stop = False

    def run(self) -> None:
        while not self.stop:
            t0 = time.monotonic()
            ms = ping_once(self.name, self.timeout)
            with self.lock:
                self.samples.append(ms)
                self.last = ms
                if ms is None:
                    self.down_streak += 1
                    self.up_streak = 0
                else:
                    self.up_streak += 1
                    self.down_streak = 0
                if self.down_streak >= 3:
                    self.state = "down"
                elif self.up_streak >= 2 and self.state != "down":
                    self.state = "up"
                elif self.up_streak >= 1 and self.state == "down":
                    self.state = "up"
            time.sleep(max(0.2, self.interval - (time.monotonic() - t0)))

    def snapshot(self):
        with self.lock:
            data = list(self.samples)
            return data, self.last, self.state

    def reset(self) -> None:
        with self.lock:
            self.samples.clear()
            self.last = None
            self.down_streak = self.up_streak = 0


# ----------------------------------------------------------------- widget
class PingWidget:
    def __init__(self, root: tk.Tk, hosts: list[str], interval: float,
                 warn: float, samples: int, alerts: bool, opacity: float,
                 timeout: float = 2.0) -> None:
        self.root = root
        self.warn = warn
        self.alerts = alerts
        self.opacity = opacity
        self.hosts = [HostMon(h, interval, samples, timeout) for h in hosts]
        self.samples = samples
        self.interval = interval
        self.drag = (0, 0)
        self.parts: dict[str, list[dict]] = {h.name: [] for h in self.hosts}
        self.last_frame = time.monotonic()

        root.overrideredirect(False)
        # capa de escritorio: debajo de las ventanas normales, sobre el fondo
        try:
            root.wm_attributes("-type", "desktop")
        except tk.TclError:
            root.overrideredirect(True)
        root.attributes("-alpha", opacity)
        root.configure(bg=BG)

        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        x, y = self._load_pos()
        if x is None:
            x, y = sw - W - 26, sh - H - 34
        x = max(0, min(x, sw - W))
        y = max(0, min(y, sh - H))
        root.geometry(f"{W}x{H}+{x}+{y}")

        self.c = tk.Canvas(root, width=W, height=H, bg=BG, highlightthickness=0)
        self.c.pack(fill="both", expand=True)

        self.f_mono = "DejaVu Sans Mono"
        self.f_sans = "DejaVu Sans"
        self._build_static()
        self._bind()

        self.menu = tk.Menu(root, tearoff=0, bg=CARD, fg=TXT,
                            activebackground=ACCENT, activeforeground="#000",
                            bd=0, font=(self.f_sans, 9))
        self.menu.add_command(label="Reiniciar histórico", command=self.reset)
        self.menu.add_command(label="Avisos del sistema: " + ("sí" if alerts else "no"),
                              command=self.toggle_alerts)
        self.menu.add_separator()
        self.menu.add_command(label="Salir", command=self.quit)

        for h in self.hosts:
            threading.Thread(target=h.run, daemon=True).start()

        self.root.after(80, self.tick)

    # ---------------------------------------------------------- pintura
    def _build_static(self) -> None:
        c = self.c
        c.create_rectangle(0, 0, W, H, fill=BG, outline="")
        c.create_rectangle(0, 0, W - 1, H - 1, outline="#1b2634")
        c.create_text(PAD, HEADER / 2 + 1, text="◉  PING", anchor="w",
                      fill=mix(TXT, ACCENT, 0.55), font=(self.f_sans, 7, "bold"))
        for i in range(2):
            y = HEADER + i * ROW
            if i:
                c.create_line(PAD, y - 1, W - PAD, y - 1, fill="#141d28")
            # rejilla suave del área de gráfica
            gy0 = y + 19
            for k in (0.0, 0.5, 1.0):
                yy = gy0 + GH * k
                c.create_line(GX0, yy, GX1, yy, fill=mix(CARD, GRID, 0.42), dash=(1, 5))

    def _bind(self) -> None:
        c = self.c
        c.bind("<ButtonPress-1>", self.press)
        c.bind("<B1-Motion>", self.drag_move)
        c.bind("<ButtonRelease-1>", self.drag_end)
        c.bind("<Button-3>", self.popup)
        c.bind("<Double-Button-1>", self.toggle_alpha)

    def press(self, e) -> None:
        self.drag = (e.x_root - self.root.winfo_x(), e.y_root - self.root.winfo_y())

    def drag_move(self, e) -> None:
        dx, dy = self.drag
        self.root.geometry(f"+{e.x_root - dx}+{e.y_root - dy}")

    def drag_end(self, _e) -> None:
        self._save_pos(self.root.winfo_x(), self.root.winfo_y())

    def popup(self, e) -> None:
        try:
            self.menu.tk_popup(e.x_root, e.y_root)
        finally:
            self.menu.grab_release()

    def toggle_alpha(self, _e) -> None:
        self.opacity = 0.74 if self.opacity > 0.85 else 0.95
        self.root.attributes("-alpha", self.opacity)

    def toggle_alerts(self) -> None:
        self.alerts = not self.alerts
        self.menu.entryconfigure(1, label="Avisos del sistema: " + ("sí" if self.alerts else "no"))

    def reset(self) -> None:
        for h in self.hosts:
            h.reset()
            self.parts[h.name].clear()

    def quit(self) -> None:
        for h in self.hosts:
            h.stop = True
        self.root.destroy()

    # ---------------------------------------------------------- bucle
    def tick(self) -> None:
        now = time.monotonic()
        dt = min(0.25, now - self.last_frame)
        self.last_frame = now

        self.c.delete("dyn")
        for i, h in enumerate(self.hosts):
            self._draw_row(i, h, now, dt)
        self._draw_header(now)
        self._check_alerts()
        self.root.after(60, self.tick)

    def _draw_header(self, now: float) -> None:
        downs = sum(1 for h in self.hosts if h.snapshot()[2] == "down")
        if downs:
            pulse = 0.5 + 0.5 * math.sin(now * 5.0)
            bar = mix(BG, DOWN, 0.62 + 0.28 * pulse)
            txt = f"● {downs} caído" + ("s" if downs > 1 else "")
            col = mix(DOWN, "#ffffff", 0.20 * pulse)
        else:
            bar, txt, col = mix(BG, ACCENT, 0.75), f"{self.interval:g}s · {self.samples}", DIM
        self.c.create_rectangle(0, 0, W, 2, fill=bar, outline="", tags="dyn")
        self.c.create_text(W - PAD, HEADER / 2 + 1, text=txt, anchor="e",
                           fill=col, font=(self.f_sans, 7, "bold"), tags="dyn")

    def _check_alerts(self) -> None:
        for h in self.hosts:
            with h.lock:
                st, notif = h.state, h.notified
            if st == notif:
                continue
            h.notified = st
            if not self.alerts:
                continue
            if st == "down":
                notify(f"{h.name} no responde", "3 pings perdidos seguidos · revisa la ruta o el servicio.")
            elif st == "up" and notif == "down":
                notify(f"{h.name} vuelve a responder", "Conectividad restablecida.", urgent=False)

    def _draw_row(self, i: int, h: HostMon, now: float, dt: float) -> None:
        c = self.c
        y = HEADER + i * ROW
        data, last, state = h.snapshot()
        alive = [v for v in data if v is not None]
        loss = (sum(1 for v in data if v is None) / len(data) * 100) if data else 0.0

        if state == "down" or (data and last is None and state != "up"):
            color = DOWN
        elif last is not None and (last > self.warn or loss > 0):
            color = WARN
        else:
            color = OK

        # nombre del host
        c.create_text(PAD, y + 7, text=h.name, anchor="w", fill=DIM,
                      font=(self.f_mono, 7, "bold"), tags="dyn")

        # valor grande
        if state == "down":
            val, vcol = "CAÍDO", DOWN
        elif last is None:
            val, vcol = ("timeout" if data else "…"), WARN
        else:
            val, vcol = f"{last:.0f} ms", color
        c.create_text(W - PAD, y + 6, text=val, anchor="ne", fill=vcol,
                      font=(self.f_mono, 11, "bold"), tags="dyn")

        # estadísticas
        if alive:
            mn, mx = min(alive), max(alive)
            stats = (f"pérdida {loss:.0f}%  ·  mín {mn:.0f}  ·  "
                     f"med {sum(alive)/len(alive):.0f}  ·  máx {mx:.0f}")
        else:
            stats = "sin respuesta ICMP" if data else "sin datos todavía"
        c.create_text(PAD, y + 50, text=stats, anchor="w", fill=mix(DIM, BG, 0.12),
                      font=(self.f_sans, 7), tags="dyn")

        # ---- área de gráfica
        gy0, gy1 = y + 19, y + 19 + GH
        pts = data[-self.samples:]
        n = len(pts)
        if n == 0:
            return
        step = (GX1 - GX0) / max(1, self.samples - 1)
        vals = [v for v in pts if v is not None]
        vmax = max(40.0, max(vals) if vals else 0.0) * 1.2
        x0 = GX1 - step * (n - 1)          # alineado a la derecha

        def py(v: float) -> float:
            return gy1 - (min(v, vmax) / vmax) * (GH - 4) - 2

        coords = []
        for j, v in enumerate(pts):
            x = x0 + j * step
            if v is None:
                if len(coords) > 1:
                    c.create_line(*coords, fill=color, width=2, capstyle="round",
                                  joinstyle="round", smooth=True, tags="dyn")
                    coords = []
                continue
            coords.append((x, py(v)))
            # columna de humo (tres capas para dar densidad)
            c.create_rectangle(x - step / 2, py(v), x + step / 2, gy1,
                               fill=mix(CARD, color, 0.06), outline="", tags="dyn")
            c.create_rectangle(x - step / 2, py(v), x + step / 2, gy0 + GH * 0.55,
                               fill=mix(CARD, color, 0.11), outline="", tags="dyn")
            c.create_rectangle(x - step / 2, py(v), x + step / 2, py(v) + GH * 0.25,
                               fill=mix(CARD, color, 0.16), outline="", tags="dyn")
        if len(coords) > 1:
            c.create_line(*[q for p in coords for q in p], fill=color, width=2,
                          capstyle="round", joinstyle="round", smooth=True, tags="dyn")

        # partículas de humo que suben desde la curva
        parts = self.parts[h.name]
        live = [p for p in parts if p["life"] > 0]
        if len(live) < 32 and coords:
            for _ in range(2):
                sx, sy = random.choice(coords)
                live.append({
                    "x": sx + random.uniform(-step / 2, step / 2),
                    "y": sy + random.uniform(-1, 3),
                    "vx": random.uniform(-6, 6),
                    "vy": random.uniform(8, 20),
                    "r": random.uniform(0.7, 2.0),
                    "life": random.uniform(1.1, 2.4),
                    "max": 2.4,
                })
        for p in live:
            p["x"] += p["vx"] * dt
            p["y"] -= p["vy"] * dt
            p["life"] -= dt
            a = max(0.0, p["life"] / p["max"])
            if a <= 0:
                continue
            col = mix(CARD, color, 0.08 + 0.34 * a)
            r = p["r"] * (0.6 + 0.6 * (1 - a))
            c.create_oval(p["x"] - r, p["y"] - r, p["x"] + r, p["y"] + r,
                          fill=col, outline="", tags="dyn")
        self.parts[h.name] = [p for p in live if p["life"] > 0]

        # último punto con halo
        if last is not None:
            lx, ly = coords[-1]
            pulse = 0.5 + 0.5 * math.sin(now * 3.2)
            c.create_oval(lx - 4 - pulse * 1.5, ly - 4 - pulse * 1.5,
                          lx + 4 + pulse * 1.5, ly + 4 + pulse * 1.5,
                          outline=mix(CARD, color, 0.35), width=1, tags="dyn")
            c.create_oval(lx - 1.8, ly - 1.8, lx + 1.8, ly + 1.8,
                          fill=mix(color, "#ffffff", 0.45), outline="", tags="dyn")
        elif state == "down":
            pulse = 0.35 + 0.35 * math.sin(now * 5)
            c.create_line(GX0, gy1 - 2, GX1, gy1 - 2, fill=DOWN, width=2,
                          dash=(4, 3) if pulse > 0.5 else (2, 5), tags="dyn")

    # ---------------------------------------------------------- estado
    def _load_pos(self):
        try:
            d = json.loads(STATE.read_text())
            return int(d["x"]), int(d["y"])
        except Exception:
            return None, None

    def _save_pos(self, x: int, y: int) -> None:
        try:
            STATE.parent.mkdir(parents=True, exist_ok=True)
            STATE.write_text(json.dumps({"x": x, "y": y}))
        except OSError:
            pass


def main() -> int:
    ap = argparse.ArgumentParser(description="Widget de ping con gráfico y humo")
    ap.add_argument("--hosts", default="8.8.8.8,1.1.1.1")
    ap.add_argument("--interval", type=float, default=1.0)
    ap.add_argument("--warn", type=float, default=400.0,
                    help="ms a partir de los cuales se pinta en ámbar")
    ap.add_argument("--samples", type=int, default=60)
    ap.add_argument("--timeout", type=float, default=2.0,
                    help="segundos de espera por ping (redes lentas/VPN)")
    ap.add_argument("--alerts", action="store_true",
                    help="activar notificaciones de escritorio (por defecto: solo el widget)")
    ap.add_argument("--opacity", type=float, default=0.95)
    args = ap.parse_args()

    hosts = [h.strip() for h in args.hosts.split(",") if h.strip()]
    if not hosts:
        print("ERROR: sin hosts")
        return 2

    root = tk.Tk()
    PingWidget(root, hosts, max(0.3, args.interval), args.warn,
               max(10, args.samples), args.alerts, args.opacity,
               max(1.0, args.timeout))
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
