# Widget Ping

Widget de escritorio para Linux (GNOME/Ubuntu) que muestra **en vivo** la latencia de varios hosts, con un gráfico de "humo" que se dibuja con cada respuesta, estadísticas de pérdida y mínima/media/máxima, y un aviso dentro del propio widget cuando un host deja de responder.

Está pensado para quedarse en la capa del escritorio: se ve **sobre el fondo de pantalla** y queda **detrás** de las ventanas normales, como si formara parte del escritorio. No aparece en la barra de tareas ni roba el foco.

---

## Índice

1. [Características](#características)
2. [Requisitos](#requisitos)
3. [Instalación rápida](#instalación-rápida)
4. [Instalación manual paso a paso](#instalación-manual-paso-a-paso)
5. [Arranque automático al iniciar sesión](#arranque-automático-al-iniciar-sesión)
6. [Uso y controles](#uso-y-controles)
7. [Opciones de línea de comandos](#opciones-de-línea-de-comandos)
8. [Dónde se guarda el estado](#dónde-se-guarda-el-estado)
9. [Desinstalación](#desinstalación)
10. [Solución de problemas](#solución-de-problemas)
11. [Cómo funciona](#cómo-funciona)
12. [Estructura del proyecto](#estructura-del-proyecto)

---

## Características

- Ping a **varios hosts a la vez**, cada uno en su propio hilo, sin bloquear la interfaz.
- Latencia en milisegundos con color según el estado:
  - **verde**: respuesta normal,
  - **ámbar**: latencia alta (configurable) o alguna pérdida,
  - **rojo**: el host lleva 3 pings perdidos seguidos.
- Gráfico tipo columna de humo con partículas animadas y un halo pulsante en el último dato.
- Estadísticas por host: **pérdida %**, **mín**, **media** y **máx**.
- Aviso rojo **dentro del widget** cuando un host cae.
- Notificaciones de escritorio **opcionales** (`--alerts`).
- Se puede **arrastrar** a cualquier esquina; la posición se recuerda.
- Opacidad ajustable con doble clic.
- Solo usa la biblioteca estándar de Python (`tkinter`) y el comando `ping` del sistema.
- Sin dependencias externas de Python, sin `pip`, sin servicios en segundo plano.

---

## Requisitos

### Sistema operativo

Probado en **Ubuntu / GNOME sobre Wayland y X11**. Debería funcionar en cualquier escritorio Linux que soporte ventanas tipo `_NET_WM_WINDOW_TYPE_DESKTOP` (GNOME, KDE, XFCE, etc.), aunque el comportamiento de "detrás de las ventanas" depende del gestor de ventanas.

### Paquetes necesarios

| Paquete | Para qué | Instalación |
|---|---|---|
| `python3` (3.10 o superior) | Ejecutar el widget | `sudo apt install python3` |
| `python3-tk` | Interfaz gráfica (tkinter) | `sudo apt install python3-tk` |
| `iputils-ping` | Comando `ping` | `sudo apt install iputils-ping` |
| `libnotify-bin` | Notificaciones (`notify-send`), **opcional** | `sudo apt install libnotify-bin` |

Instalación de todo en Ubuntu/Debian:

```bash
sudo apt update
sudo apt install python3 python3-tk iputils-ping libnotify-bin
```

En Fedora:

```bash
sudo dnf install python3 python3-tkinter iputils libnotify
```

En Arch:

```bash
sudo pacman -S python tk iputils libnotify
```

### Comprobación rápida

```bash
python3 -c "import tkinter; print('tkinter OK')"
command -v ping && ping -c 1 -W 1 8.8.8.8
```

Si ambos comandos responden, tienes lo necesario.

---

## Instalación rápida

```bash
git clone https://github.com/cruzangel485/ping-widget.git
cd ping-widget
bash install_ping_widget.sh
```

El instalador:

1. Comprueba que `python3`, `tkinter` y `ping` existen.
2. Da permisos de ejecución a `ping_widget.py`.
3. Crea el lanzador de aplicaciones en `~/.local/share/applications/ping-widget.desktop`.
4. Crea el arranque automático en `~/.config/autostart/ping-widget.desktop`.
5. Lanza el widget ahora mismo (salvo que uses `--no-start`).

Para que arranque solo al iniciar sesión, no hay que hacer nada más: el `.desktop` de autostart ya queda registrado.

---

## Instalación manual paso a paso

Si prefieres no usar el instalador o quieres controlar cada paso:

### 1. Descargar el proyecto

```bash
git clone https://github.com/cruzangel485/ping-widget.git
cd ping-widget
```

También puedes descargar el ZIP desde GitHub y descomprimirlo.

### 2. Dar permisos de ejecución

```bash
chmod +x ping_widget.py install_ping_widget.sh
```

### 3. Probar que arranca

```bash
python3 ping_widget.py
```

Deberías ver el widget en la esquina inferior derecha. Ciérralo con **clic derecho → Salir**.

### 4. Crear el lanzador de aplicaciones (opcional)

Crea `~/.local/share/applications/ping-widget.desktop` con este contenido, cambiando `TU_USUARIO` por tu nombre de usuario:

```ini
[Desktop Entry]
Type=Application
Name=Widget Ping
Comment=Latencia en vivo de varios hosts con gráfico y humo
Exec=/usr/bin/python3 /home/TU_USUARIO/ping-widget/ping_widget.py
Path=/home/TU_USUARIO/ping-widget
Icon=utilities-system-monitor
Terminal=false
StartupNotify=false
Categories=Network;Monitor;
```

Después:

```bash
update-desktop-database ~/.local/share/applications
```

Así aparecerá en el menú de aplicaciones y podrás abrirlo con doble clic.

### 5. Arranque automático

Crea `~/.config/autostart/ping-widget.desktop` con el mismo contenido anterior más estas dos líneas:

```ini
NoDisplay=true
X-GNOME-Autostart-enabled=true
X-GNOME-Autostart-Delay=5
```

O simplemente ejecuta:

```bash
bash install_ping_widget.sh --no-start
```

y se encargará de crear ambos archivos con las rutas correctas.

---

## Arranque automático al iniciar sesión

El instalador deja el widget registrado en `~/.config/autostart/`. GNOME lo lanzará unos segundos después de iniciar sesión (retardo de 5 s para no competir con el resto del escritorio).

### Comprobar que está registrado

```bash
cat ~/.config/autostart/ping-widget.desktop
```

Debe contener la ruta absoluta a `ping_widget.py`.

### Desactivarlo sin borrarlo

Edita el archivo y cambia:

```ini
X-GNOME-Autostart-enabled=false
```

También puedes usar la aplicación **Startup Applications** (`gnome-session-properties`) si la tienes instalada:

```bash
sudo apt install gnome-startup-applications
gnome-session-properties
```

### Añadir opciones al arranque

Si quieres que arranque con otros hosts, otro intervalo o avisos, edita la línea `Exec` del `.desktop`:

```ini
Exec=/usr/bin/python3 /home/TU_USUARIO/ping-widget/ping_widget.py --hosts 8.8.8.8,1.1.1.1 --interval 2 --alerts
```

---

## Uso y controles

| Acción | Qué hace |
|---|---|
| **Arrastrar con clic izquierdo** | Mueve el widget. La posición se guarda al soltar. |
| **Doble clic** | Alterna la opacidad entre 0,95 y 0,74. |
| **Clic derecho** | Abre el menú: reiniciar histórico, activar/desactivar avisos del sistema, salir. |

El widget se coloca por defecto en la esquina **inferior derecha**. Si lo mueves fuera de la pantalla (por ejemplo, al desconectar un monitor), se recoloca automáticamente al volver a abrirlo.

### Lectura del widget

- **Nombre del host** en la parte superior de cada fila.
- **Valor grande a la derecha**: latencia actual en ms, `timeout` si se perdió la última respuesta o `CAÍDO` si lleva 3 fallos seguidos.
- **Línea inferior**: `pérdida %  ·  mín  ·  med  ·  máx` de la ventana de muestras.
- **Gráfico**: cada respuesta dibuja una columna; las partículas suben desde la curva.
- **Barra superior**: azul cuando todo responde; roja pulsante con `● N caído(s)` cuando algo falla.

---

## Opciones de línea de comandos

```bash
python3 ping_widget.py --help
```

| Opción | Por defecto | Descripción |
|---|---|---|
| `--hosts` | `8.8.8.8,1.1.1.1` | Lista de hosts separados por coma. Acepta IPs o nombres DNS. |
| `--interval` | `1.0` | Segundos entre pings de cada host (mínimo 0,3). |
| `--warn` | `400` | Latencia en ms a partir de la cual se pinta en ámbar. |
| `--samples` | `60` | Número de muestras que se guardan para el gráfico y las estadísticas. |
| `--timeout` | `2.0` | Segundos de espera por ping. Súbelo en redes lentas o VPN. |
| `--alerts` | desactivado | Activa notificaciones de escritorio al caer/volver un host. |
| `--opacity` | `0.95` | Opacidad inicial entre 0 y 1. |

### Ejemplos

```bash
# Dos hosts públicos, ping cada segundo (por defecto)
python3 ping_widget.py

# Tu router y un DNS, con avisos del sistema
python3 ping_widget.py --hosts 198.51.100.1,1.1.1.1 --alerts

# Red lenta o VPN: más margen por ping
python3 ping_widget.py --hosts 198.51.100.10 --timeout 5 --warn 800

# Histórico más largo y menos frecuente
python3 ping_widget.py --interval 2 --samples 120
```

> Nota: `198.51.100.1` y `198.51.100.10` son ejemplos genéricos de red local. Cambia los hosts por los que quieras monitorizar.

---

## Dónde se guarda el estado

La posición del widget se guarda en:

```
~/.config/ping-widget/state.json
```

Contiene solo coordenadas:

```json
{"x": 1180, "y": 640}
```

Puedes borrarlo para volver a la posición por defecto:

```bash
rm ~/.config/ping-widget/state.json
```

No se guardan históricos ni datos de red en disco.

---

## Desinstalación

### Quitar del arranque y detenerlo

```bash
bash install_ping_widget.sh --remove
```

Borra los dos `.desktop` y detiene el proceso. El código y el estado se conservan.

### Borrado completo

```bash
bash install_ping_widget.sh --remove
rm -rf ~/ping-widget            # o la carpeta donde lo clonaste
rm -rf ~/.config/ping-widget
```

Si instalaste el lanzador a mano, borra también:

```bash
rm -f ~/.local/share/applications/ping-widget.desktop
```

---

## Solución de problemas

### El widget no aparece

- Comprueba que se está ejecutando:

  ```bash
  pgrep -af ping_widget.py
  ```

- Lánzalo desde una terminal para ver errores:

  ```bash
  python3 ping_widget.py
  ```

- En Wayland, algunas sesiones no permiten ventanas de tipo escritorio. Prueba a iniciar sesión con **X11** (GNOME clásico) o revisa las extensiones del escritorio.

### `ModuleNotFoundError: No module named 'tkinter'`

Falta el paquete de tkinter:

```bash
sudo apt install python3-tk
```

### Todo sale `timeout` o `CAÍDO`

- Verifica que `ping` funciona a mano:

  ```bash
  ping -c 3 8.8.8.8
  ```

- Si usas VPN o una red con ICMP bloqueado, prueba con hosts de tu red local o sube `--timeout`.
- Algunos cortafuegos bloquean ICMP; en ese caso el widget no puede medir esos hosts.

### No salen las notificaciones

- `--alerts` debe estar activo (menú → **Avisos del sistema: sí**).
- Instala `libnotify-bin` si falta `notify-send`:

  ```bash
  sudo apt install libnotify-bin
  ```

### El widget queda tapado por las ventanas

Es su comportamiento normal: vive en la capa del escritorio. Minimiza las ventanas o mira el escritorio. Si quieres que esté siempre encima, edita `ping_widget.py` y cambia `-type desktop` por `-topmost`.

### La posición se queda rara tras cambiar de monitor

Borra el estado y vuelve a abrirlo:

```bash
rm ~/.config/ping-widget/state.json
```

### Consume demasiada CPU

Baja la frecuencia y el número de muestras:

```bash
python3 ping_widget.py --interval 2 --samples 40
```

---

## Cómo funciona

1. Por cada host se lanza un hilo que ejecuta `ping -n -c 1 -W <timeout>` cada `--interval` segundos.
2. La latencia se extrae con una expresión regular del texto de `ping`.
3. Cada host mantiene una cola de las últimas `--samples` muestras.
4. El hilo de interfaz redibuja cada ~60 ms: filas, valores, estadísticas, gráfico y partículas.
5. El estado (`up`/`down`) se calcula con rachas: **3 fallos seguidos → caído**, **1 respuesta → recuperado**.
6. Las alertas del sistema solo se disparan en los cambios de estado y únicamente si `--alerts` está activo.

No requiere permisos de root: usa el `ping` del sistema con ICMP normal.

---

## Estructura del proyecto

```
ping-widget/
├── ping_widget.py            # el widget (Python + tkinter)
├── install_ping_widget.sh    # instalador de autostart y lanzador
├── README.md                 # este archivo
└── .gitignore
```

---

Hecho para quedarse en el escritorio y no molestar. Si algo falla, abre una *issue* con la salida de `python3 ping_widget.py` y tu versión de escritorio.

---

<div align="center">

**Telonious** · [www.rph.cu](https://www.rph.cu)

</div>
