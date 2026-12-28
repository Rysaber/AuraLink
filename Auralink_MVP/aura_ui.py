"""Apariencia de la ventana de Auralink (solo dibujo, sin lógica de audio).

Todo se dibuja con Tkinter puro: no hay dependencias nuevas.
"""
import math
import sys
import time
import tkinter as tk
from itertools import chain
from tkinter.font import Font, families

# Paleta: negro y morado
BG = "#07060b"
SURFACE = "#110f1a"
RAISED = "#1b1729"
RAISED_HOVER = "#262039"
LINE = "#28223b"
VIOLET = "#8b5cf6"
VIOLET_LIGHT = "#b39bff"
VIOLET_DEEP = "#4c1d95"
TEXT = "#f5f3fa"
MUTED = "#948da9"
FAINT = "#5f5875"
LIVE = "#5ee6a8"
ERROR = "#ff8fa3"
ACCENT = VIOLET_LIGHT

W, H = 400, 660  # tamaño de diseño (píxeles a 100 %)
ORB_Y, ORB_HALF = 176, 112
PULSE_PERIOD = 2.16  # 24 fotogramas originales de 90 ms
PULSE_FRAMES = round(PULSE_PERIOD * 30)


def enable_dpi_awareness():
    """Evita que Windows estire (y emborrone) la ventana con escalado 125/150 %."""
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError, OSError):
            pass


# ---------------------------------------------------------------- dibujo suave

def rgb(color):
    return int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)


def mix(a, b, t):
    a, b = rgb(a), rgb(b)
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(a, b))


class Bitmap:
    """Lienzo de píxeles con bordes suavizados (distancia con signo)."""

    def __init__(self, width, height, color=BG):
        self.w, self.h = width, height
        self.px = [[rgb(color)] * width for _ in range(height)]

    def copy(self, x, y, width, height):
        part = Bitmap(0, 0)
        part.w, part.h = width, height
        part.px = [row[x:x + width] for row in self.px[y:y + height]]
        return part

    def blend(self, x, y, color, alpha):
        if alpha <= 0:
            return
        if alpha >= 1:
            self.px[y][x] = color
            return
        r, g, b = self.px[y][x]
        self.px[y][x] = (int(r + (color[0] - r) * alpha + .5),
                         int(g + (color[1] - g) * alpha + .5),
                         int(b + (color[2] - b) * alpha + .5))

    def shape(self, box, distance, fill, alpha=1.0, gradient=None):
        x0, y0 = max(0, int(box[0]) - 1), max(0, int(box[1]) - 1)
        x1, y1 = min(self.w, int(box[2]) + 2), min(self.h, int(box[3]) + 2)
        color = rgb(fill)
        for y in range(y0, y1):
            if gradient:
                t = min(1, max(0, (y - box[1]) / max(1, box[3] - box[1])))
                color = rgb(mix(fill, gradient, t))
            for x in range(x0, x1):
                cover = .5 - distance(x + .5, y + .5)
                if cover > 0:
                    self.blend(x, y, color, min(1, cover) * alpha)

    def circle(self, cx, cy, r, fill, alpha=1.0, gradient=None):
        self.shape((cx - r, cy - r, cx + r, cy + r),
                   lambda x, y: math.hypot(x - cx, y - cy) - r, fill, alpha, gradient)

    def ring(self, cx, cy, r, width, fill, alpha=1.0):
        out = r + width
        self.shape((cx - out, cy - out, cx + out, cy + out),
                   lambda x, y: abs(math.hypot(x - cx, y - cy) - r) - width / 2, fill, alpha)

    def line(self, x0, y0, x1, y1, width, fill):
        dx, dy = x1 - x0, y1 - y0
        length = dx * dx + dy * dy or 1

        def distance(x, y):
            t = max(0, min(1, ((x - x0) * dx + (y - y0) * dy) / length))
            return math.hypot(x - x0 - t * dx, y - y0 - t * dy) - width / 2

        self.shape((min(x0, x1) - width, min(y0, y1) - width,
                    max(x0, x1) + width, max(y0, y1) + width), distance, fill)

    def rrect(self, x0, y0, x1, y1, r, fill, outline=None, gradient=None, width=1):
        if outline:
            self.rrect(x0, y0, x1, y1, r, outline)
            x0, y0, x1, y1, r = x0 + width, y0 + width, x1 - width, y1 - width, r - width
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        hw, hh = (x1 - x0) / 2 - r, (y1 - y0) / 2 - r

        def distance(x, y):
            qx, qy = abs(x - cx) - hw, abs(y - cy) - hh
            return math.hypot(max(qx, 0), max(qy, 0)) + min(max(qx, qy), 0) - r

        self.shape((x0, y0, x1, y1), distance, fill, gradient=gradient)

    def glow(self, cx, cy, radius, color, strength):
        target = rgb(color)
        for y in range(max(0, int(cy - radius)), min(self.h, int(cy + radius) + 1)):
            for x in range(max(0, int(cx - radius)), min(self.w, int(cx + radius) + 1)):
                d = math.hypot(x - cx, y - cy) / radius
                if d < 1:
                    self.blend(x, y, target, strength * (1 - d) ** 2)

    def photo(self, master):
        image = tk.PhotoImage(master=master, width=self.w, height=self.h)
        image.put(" ".join(
            "{" + " ".join("#%02x%02x%02x" % p for p in row) + "}" for row in self.px))
        return image


# ---------------------------------------------------------------- código QR

def qr_matrix(text):
    """Código QR (modo bytes, corrección M, versiones 1-3). None si no cabe."""
    data = text.encode("utf-8")
    for version, (size, total, ecc) in enumerate(((21, 16, 10), (25, 28, 16), (29, 44, 26)), 1):
        if len(data) <= total - 2:
            break
    else:
        return None
    bits = "0100" + format(len(data), "08b") + "".join(format(b, "08b") for b in data)
    bits += "0" * min(4, total * 8 - len(bits))
    bits += "0" * (-len(bits) % 8)
    words = [int(bits[i:i + 8], 2) for i in range(0, len(bits), 8)]
    words += [(236, 17)[i % 2] for i in range(total - len(words))]

    def mul(a, b):
        result = 0
        while b:
            if b & 1:
                result ^= a
            a = (a << 1) ^ (0x11d if a & 0x80 else 0)
            b >>= 1
        return result

    generator, root = [1], 1
    for _ in range(ecc):
        generator = [a ^ mul(b, root) for a, b in zip(generator + [0], [0] + generator)]
        root = mul(root, 2)
    remainder = [0] * ecc
    for word in words:
        factor = word ^ remainder.pop(0)
        remainder.append(0)
        remainder = [r ^ mul(g, factor) for r, g in zip(remainder, generator[1:])]
    stream = "".join(format(w, "08b") for w in words + remainder)

    grid = [[None] * size for _ in range(size)]

    def square(cx, cy, radius, light):
        for y in range(cy - radius, cy + radius + 1):
            for x in range(cx - radius, cx + radius + 1):
                if 0 <= x < size and 0 <= y < size:
                    grid[y][x] = max(abs(x - cx), abs(y - cy)) not in light

    for cx, cy in ((3, 3), (size - 4, 3), (3, size - 4)):
        square(cx, cy, 4, (2, 4))
    if version > 1:
        square(size - 7, size - 7, 2, (1,))
    for i in range(8, size - 8):
        grid[6][i] = grid[i][6] = i % 2 == 0

    # Información de formato: nivel M, máscara 0
    fmt = 0x5412
    first = [(8, i) for i in range(6)] + [(8, 7), (8, 8), (7, 8)] + \
            [(14 - i, 8) for i in range(9, 15)]
    second = [(size - 1 - i, 8) for i in range(8)] + [(8, size - 15 + i) for i in range(8, 15)]
    for i in range(15):
        for x, y in (first[i], second[i]):
            grid[y][x] = bool(fmt >> i & 1)
    grid[size - 8][8] = True

    index, upward, column = 0, True, size - 1
    while column > 0:
        if column == 6:
            column -= 1
        for y in (range(size - 1, -1, -1) if upward else range(size)):
            for x in (column, column - 1):
                if grid[y][x] is None:
                    bit = index < len(stream) and stream[index] == "1"
                    grid[y][x] = bit ^ ((x + y) % 2 == 0)
                    index += 1
        column, upward = column - 2, not upward
    return grid


# ---------------------------------------------------------------- controles

class Button:
    """Zona pulsable del lienzo. Ofrece config/refresh como un tk.Button."""

    def __init__(self, view, command):
        self.view, self.command, self.state = view, command, "normal"

    def config(self, state=None):
        if state:
            self.state = state

    def __getitem__(self, key):
        return self.state

    def invoke(self):
        if self.state != "disabled":
            self.command()

    def refresh(self):
        self.view.redraw()


class TextSlot:
    """Texto del lienzo que acepta config(text=..., fg=...)."""

    def __init__(self, view, text, color, on_change):
        self.view, self.text, self.color, self.on_change = view, text, color, on_change

    def config(self, text=None, fg=None):
        if text is not None:
            self.text = text
        if fg is not None:
            self.color = fg
        self.on_change()


class View:
    def __init__(self, root, start, stop, copy, details):
        self.root = root
        self.scale = max(1.0, root.winfo_fpixels("1i") / 96)
        available = set(families(root))
        self.regular = next((f for f in ("Segoe UI Variable Text", "Segoe UI", "Inter")
                             if f in available), "TkDefaultFont")
        self.display = next((f for f in ("Segoe UI Variable Display Semib", "Segoe UI Semibold",
                                         "Inter Semi Bold") if f in available), self.regular)
        self.fonts = {}
        self.canvas = tk.Canvas(root, width=self.s(W), height=self.s(H), bg=BG,
                                highlightthickness=0, takefocus=1)
        self.canvas.pack()

        self.start_button = Button(self, start)
        self.stop_button = Button(self, stop)
        self.copy_button = Button(self, copy)
        self.details_button = Button(self, details)
        self.address = tk.StringVar(master=root, value="Inicia para ver el enlace de Safari")
        self.status = TextSlot(self, "●  Detenido", MUTED, self.redraw)
        self.output = TextSlot(self, "—", TEXT, self.redraw)
        self.address.trace_add("write", lambda *_: self.redraw())

        self.hover = self.focus = None
        self.frame, self.ready = 0, False
        self.pulse_after = None
        self.receiver_connected = False
        self.active_seconds = 0
        self.orb_item = self.orb_key = None
        self.canvas.bind("<Destroy>", self.stop_pulse, add="+")
        self.orbs, self.bases, self.images = {}, {}, {}
        self.annulus = None
        self.build_background()
        self.ready = True
        self.redraw()

        self.canvas.bind("<Motion>", self.on_motion)
        self.canvas.bind("<Leave>", lambda e: self.set_hover(None))
        self.canvas.bind("<ButtonRelease-1>", self.on_click)
        self.canvas.bind("<Tab>", lambda e: self.move_focus(1))
        self.canvas.bind("<Shift-Tab>", lambda e: self.move_focus(-1))
        if root.tk.call("tk", "windowingsystem") == "x11":
            self.canvas.bind("<ISO_Left_Tab>", lambda e: self.move_focus(-1))
        self.canvas.bind("<Return>", self.on_key)
        self.canvas.bind("<space>", self.on_key)
        self.canvas.bind("<FocusOut>", lambda e: self.clear_focus())
        self.canvas.focus_set()

    # -- utilidades
    def s(self, value):
        return round(value * self.scale)

    def font(self, size, strong=False):
        key = size, strong
        if key not in self.fonts:
            weight = "bold" if strong and self.display == self.regular else "normal"
            self.fonts[key] = Font(root=self.root, family=self.display if strong else self.regular,
                                   size=-self.s(size), weight=weight)
        return self.fonts[key]

    def text(self, x, y, value, size, color, strong=False, anchor="w", tags="ui"):
        self.canvas.create_text(self.s(x), self.s(y), text=value, fill=color, anchor=anchor,
                                font=self.font(size, strong), tags=tags)

    def fit(self, value, size, width, strong=False):
        font, limit = self.font(size, strong), self.s(width)
        if font.measure(value) <= limit:
            return value
        while value and font.measure(value + "…") > limit:
            value = value[:-1]
        return value.rstrip() + "…"

    def image(self, key, x, y, width, height, paint):
        """Superficie suavizada, recortada del fondo y guardada en caché."""
        if key not in self.images:
            part = self.background.copy(self.s(x), self.s(y), self.s(width), self.s(height))
            paint(part, self.s)
            self.images[key] = part.photo(self.root)
        self.canvas.create_image(self.s(x), self.s(y), image=self.images[key],
                                 anchor="nw", tags="ui")

    # -- fondo fijo
    def build_background(self):
        s = self.s
        bitmap = Bitmap(s(W), s(H))
        bitmap.glow(s(W / 2), s(ORB_Y), s(235), VIOLET_DEEP, .55)
        for top, bottom in ((348, 510), (524, 596)):
            bitmap.rrect(s(20), s(top), s(W - 20), s(bottom), s(20), SURFACE,
                         outline=LINE, width=max(1, s(1)))
        # Marca: dos anillos enlazados
        bitmap.ring(s(30), s(33), s(7), max(1.5, 2.2 * self.scale), VIOLET)
        bitmap.ring(s(39), s(33), s(7), max(1.5, 2.2 * self.scale), VIOLET_LIGHT)
        # Icono de altavoz
        bitmap.rrect(s(36), s(540), s(80), s(584), s(13), RAISED)
        bitmap.rrect(s(48), s(538 + 18), s(55), s(538 + 30), s(1.5), VIOLET_LIGHT)
        bitmap.shape((s(52), s(550), s(62), s(574)),
                     lambda x, y: max(x - s(61), s(53) - x,
                                      abs(y - s(562)) - (s(6) + (x - s(53)) * .7)),
                     VIOLET_LIGHT)
        for radius in (7, 12):
            bitmap.shape((s(60), s(562 - radius - 2), s(64 + radius), s(562 + radius + 2)),
                         lambda x, y, r=s(radius): max(
                             abs(math.hypot(x - s(60), y - s(562)) - r) - s(1),
                             abs(y - s(562)) - (x - s(60)) * 1.1),
                         VIOLET_LIGHT)
        self.background = bitmap
        self.canvas.create_image(0, 0, image=self.keep("bg", bitmap), anchor="nw")

    def keep(self, key, bitmap):
        self.images[key] = bitmap.photo(self.root)
        return self.images[key]

    # -- botón central (el "aura")
    def orb_image(self, mode, frame):
        key = mode, frame
        if key not in self.orbs:
            part = self.orb_base(mode)
            if mode.startswith("on"):
                part = self.add_waves(part, frame)
                # PPM binario evita convertir cada píxel del pulso a texto hexadecimal.
                header = f"P6\n{part.w} {part.h}\n255\n".encode("ascii")
                pixels = b"".join(bytes(chain.from_iterable(row)) for row in part.px)
                self.orbs[key] = tk.PhotoImage(master=self.root, data=header + pixels, format="PPM")
            else:
                self.orbs[key] = part.photo(self.root)
        return self.orbs[key]

    def orb_base(self, mode):
        """Resplandor y botón; se calcula una vez por estado."""
        if mode not in self.bases:
            s, half = self.s, self.s(ORB_HALF)
            part = self.background.copy(s(W / 2) - half, s(ORB_Y) - half, half * 2, half * 2)
            c, on = half, mode.startswith("on")
            hover = mode.endswith("hover")
            if not on:
                for radius, alpha in ((80, .28), (94, .16), (108, .08)):
                    part.ring(c, c, s(radius), max(1, self.scale), VIOLET_LIGHT, alpha)
            part.glow(c, c, s(96), VIOLET, .75 if on else .45 if hover else .28)
            top, bottom = ("#a87dff", "#5b21b6") if on else ("#8b5cf6", "#3b1680")
            if hover:
                top, bottom = mix(top, "#ffffff", .14), mix(bottom, "#ffffff", .1)
            part.circle(c, c, s(65), "#c4b0ff", gradient=VIOLET_DEEP)
            part.circle(c, c, s(65) - 1.5 * self.scale, top, gradient=bottom)
            if on:
                part.rrect(c - s(17), c - s(17), c + s(17), c + s(17), s(8), TEXT)
            else:  # símbolo de encendido
                r, w = s(21), 5 * self.scale
                part.shape((c - r - w, c - r - w, c + r + w, c + r + w),
                           lambda x, y: max(abs(math.hypot(x - c, y - c - s(2)) - r) - w / 2,
                                            min(s(10) - abs(x - c), (c - s(4)) - y)), TEXT)
                for end in (-1, 1):
                    part.circle(c + end * r * .48, c + s(2) - r * .88, w / 2, TEXT)
                part.line(c, c - s(24), c, c - s(2), w, TEXT)
            self.bases[mode] = part
        return self.bases[mode]

    def add_waves(self, base, frame):
        """Ondas que se expanden. Usa la simetría: calcula un cuarto y lo refleja."""
        half = base.w // 2
        if self.annulus is None:
            low, high = self.s(67), self.s(ORB_HALF) - 1
            self.annulus = [(x, y, math.hypot(x + .5, y + .5))
                            for y in range(half) for x in range(half)
                            if low <= math.hypot(x + .5, y + .5) <= high]
        waves = []
        for k in range(3):
            t = (k + frame / PULSE_FRAMES) / 3
            waves.append(((68 + 42 * t) * self.scale, .6 * (1 - t)))
        part = base.copy(0, 0, base.w, base.h)
        color, edge = rgb(VIOLET_LIGHT), .5 + .8 * self.scale
        for x, y, d in self.annulus:
            for radius, strength in waves:
                cover = edge - abs(d - radius)
                if cover > 0:
                    alpha = min(1, cover) * strength
                    for px in (half + x, half - 1 - x):
                        for py in (half + y, half - 1 - y):
                            part.blend(px, py, color, alpha)
                    break
        return part

    def orb_mode(self):
        on = self.stop_button.state != "disabled"
        return ("on" if on else "off") + ("-hover" if self.hover == "orb" else "")

    def draw_orb(self):
        key = self.orb_mode(), self.frame
        if key == self.orb_key:
            return
        image = self.orb_image(*key)
        if self.orb_item is None:
            self.orb_item = self.canvas.create_image(
                self.s(W / 2), self.s(ORB_Y), image=image, tags="orb")
        else:
            self.canvas.itemconfigure(self.orb_item, image=image)
        self.orb_key = key

    def stop_pulse(self, event=None):
        if self.pulse_after is not None:
            self.root.after_cancel(self.pulse_after)
            self.pulse_after = None
        self.frame = 0
        self.active_seconds = 0

    def elapsed_text(self):
        hours, rest = divmod(self.active_seconds, 3600)
        return f"{hours:02}:{rest // 60:02}:{rest % 60:02}"

    def animate(self):
        self.pulse_after = None
        if self.stop_button.state == "disabled":
            self.frame = 0
            self.draw_orb()
            return
        interval = PULSE_PERIOD / PULSE_FRAMES
        elapsed = time.monotonic() - self.pulse_start
        if int(elapsed) != self.active_seconds:
            self.active_seconds = int(elapsed)
            self.canvas.itemconfigure("elapsed", text=self.elapsed_text())
        tick = int(elapsed / interval)
        self.frame = tick % PULSE_FRAMES
        self.draw_orb()
        # Descontar el tiempo de dibujo y saltar fotogramas atrasados.
        deadline = self.pulse_start + (tick + 1) * interval
        delay = max(1, math.ceil((deadline - time.monotonic()) * 1000))
        self.pulse_after = self.root.after(delay, self.animate)

    # -- contenido que cambia
    def redraw(self):
        if not self.ready:
            return
        self.canvas.delete("ui", "focus")
        on = self.stop_button.state != "disabled"
        status = self.status.text.lstrip("● ").strip()
        tone = self.status.color

        self.text(54, 33, "Auralink", 19, TEXT, True)
        pill = self.fit(status, 12, 180)
        width = self.font(12).measure(pill) / self.scale + 34
        left = W - 20 - width
        self.image(("pill", round(width)), int(left), 20, math.ceil(width), 27,
                   lambda b, s: b.rrect(0, 0, b.w, b.h, b.h / 2, RAISED, outline=LINE))
        self.image(("dot", tone, round(width)), int(left) + 11, 29, 9, 9,
                   lambda b, s: b.circle(b.w / 2, b.h / 2, s(3.5), tone))
        self.text(left + 24, 33, pill, 12, tone)

        if not on:
            self.stop_pulse()
        self.draw_orb()
        if self.focus == "orb":
            self.outline(W / 2 - 72, ORB_Y - 72, W / 2 + 72, ORB_Y + 72, 72, "orb")
        if self.status.color == ERROR:
            title, hint = "Algo salió mal", "Revisa los detalles abajo"
        elif on:
            title = "Transmitiendo" if status != "Iniciando…" else "Iniciando…"
            hint = "Toca el botón para detener"
        else:
            title, hint = "Listo para transmitir", "Toca el botón para iniciar"
        self.text(W / 2, 300, title, 22, TEXT, True, "center")
        self.text(W / 2, 325, hint, 13, MUTED, anchor="center")

        self.draw_connection()

        device = "Se detecta al iniciar" if self.output.text == "—" else self.output.text
        color = FAINT if self.output.text == "—" else TEXT
        if self.font(14, True).measure(device) <= self.s(W - 130):
            self.text(94, 551, "Salida de audio de Windows", 12, MUTED)
            self.text(94, 572, device, 14, color, True)
        else:  # nombres largos: completos en dos líneas
            self.text(94, 540, "Salida de audio de Windows", 12, MUTED)
            self.canvas.create_text(self.s(94), self.s(551), text=device, fill=color,
                                    anchor="nw", width=self.s(W - 126),
                                    font=self.font(13, True), tags="ui")

        connected = on and self.receiver_connected
        self.text(24, 629, "Receptor conectado" if connected else "Sin receptor",
                  12, LIVE if connected else MUTED)
        if on:
            self.text(W / 2, 629, self.elapsed_text(), 12, MUTED,
                      anchor="center", tags=("ui", "elapsed"))
        hot = self.hover == "details"
        self.text(W - 24, 629, "Detalles", 13, TEXT if hot else VIOLET_LIGHT, True, "e")
        if self.focus == "details":
            self.outline(W - 88, 615, W - 16, 644, 14, "details")

        if on and self.pulse_after is None:
            self.pulse_start = time.monotonic()
            self.animate()

    def draw_connection(self):
        address = self.address.get()
        url = address if address.startswith("http://") else ""
        matrix = qr_matrix(url) if url else None

        def paint(bitmap, s):
            bitmap.rrect(0, 0, bitmap.w, bitmap.h, s(14), "#ffffff" if matrix else RAISED,
                         outline=None if matrix else LINE)
            if matrix:
                module = max(1, (bitmap.w - s(10)) // len(matrix))
                origin = (bitmap.w - module * len(matrix)) // 2
                for y, row in enumerate(matrix):
                    for x, dark in enumerate(row):
                        if dark:
                            color = rgb("#160b2e")
                            for py in range(origin + y * module, origin + (y + 1) * module):
                                bitmap.px[py][origin + x * module:origin + (x + 1) * module] = \
                                    [color] * module
            else:  # marco de escáner vacío
                a, b, length = s(30), bitmap.w - s(30), s(16)
                for x, dx in ((a, 1), (b, -1)):
                    for y, dy in ((a, 1), (b, -1)):
                        bitmap.line(x, y, x + dx * length, y, s(3), FAINT)
                        bitmap.line(x, y, x, y + dy * length, s(3), FAINT)

        self.image(("qr", url), 34, 362, 134, 134, paint)

        self.text(184, 377, "Abre en tu dispositivo", 15, TEXT, True)
        hint = "Escanea con la cámara" if url else "Aquí aparecerá el código"
        self.text(184, 399, hint, 12, MUTED)
        if url:
            self.text(184, 430, self.fit(url, 13, W - 214, True), 13, VIOLET_LIGHT, True)
        else:
            self.canvas.create_text(self.s(184), self.s(415), text=address, fill=MUTED,
                                    anchor="nw", width=self.s(W - 220), font=self.font(12),
                                    tags="ui")

        enabled = self.copy_button.state != "disabled"
        hover = enabled and self.hover == "copy"
        fill = "#9d74ff" if hover else VIOLET if enabled else RAISED
        self.image(("copy", fill), 184, 456, 180, 38,
                   lambda b, s: b.rrect(0, 0, b.w, b.h, s(12), fill))
        self.text(274, 475, "Copiar enlace", 13, "#ffffff" if enabled else FAINT, True, "center")
        if self.focus == "copy":
            self.outline(181, 453, 367, 497, 15, "copy")

    def outline(self, x0, y0, x1, y1, r, name):
        x0, y0, x1, y1, r = map(self.s, (x0, y0, x1, y1, r))
        points = [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1,
                  x1 - r, y1, x0 + r, y1, x0, y1, x0, y1 - r, x0, y0 + r, x0, y0]
        self.canvas.create_polygon(points, smooth=True, fill="", outline=TEXT, width=self.s(1.5),
                                   tags=("focus", "orb" if name == "orb" else "ui"))

    # -- ratón y teclado
    def target(self, name):
        if name == "orb":
            return self.stop_button if self.stop_button.state != "disabled" else self.start_button
        return {"copy": self.copy_button, "details": self.details_button}[name]

    def hit(self, x, y):
        x, y = x / self.scale, y / self.scale
        if math.hypot(x - W / 2, y - ORB_Y) <= 68:
            return "orb"
        if 184 <= x <= 364 and 456 <= y <= 494 and self.copy_button.state != "disabled":
            return "copy"
        if W - 88 <= x <= W - 16 and 615 <= y <= 644:
            return "details"
        return None

    def set_hover(self, name):
        if name != self.hover:
            self.hover = name
            self.canvas.config(cursor="hand2" if name else "")
            self.redraw()

    def on_motion(self, event):
        self.set_hover(self.hit(event.x, event.y))

    def on_click(self, event):
        self.canvas.focus_set()
        name = self.hit(event.x, event.y)
        if name:
            self.target(name).invoke()

    def move_focus(self, step):
        names = [n for n in ("orb", "copy", "details") if self.target(n).state != "disabled"]
        if self.focus in names:
            self.focus = names[(names.index(self.focus) + step) % len(names)]
        else:
            self.focus = names[0 if step > 0 else -1]
        self.redraw()
        return "break"

    def clear_focus(self):
        if self.focus:
            self.focus = None
            self.redraw()

    def on_key(self, _event):
        if self.focus:
            self.target(self.focus).invoke()


def show_details(root, view, message):
    """Ventana de detalles con el mismo estilo oscuro."""
    window = tk.Toplevel(root, bg=BG, padx=view.s(18), pady=view.s(16))
    window.title("Detalles de Auralink")
    window.transient(root)
    window.resizable(False, False)
    dark_title_bar(window)
    tk.Label(window, text="Detalles de Auralink", bg=BG, fg=TEXT,
             font=view.font(17, True)).pack(anchor="w", pady=(0, view.s(10)))
    tk.Label(window, text=message, bg=SURFACE, fg=MUTED, font=view.font(12), justify="left",
             anchor="w", wraplength=view.s(440), padx=view.s(14), pady=view.s(12)).pack(fill="x")
    close = tk.Button(window, text="Cerrar", command=window.destroy, font=view.font(13, True),
                      bg=VIOLET, fg="#ffffff", activebackground="#9d74ff",
                      activeforeground="#ffffff", relief="flat", bd=0, padx=view.s(20),
                      pady=view.s(4), cursor="hand2", highlightthickness=1,
                      highlightbackground=BG, highlightcolor=TEXT)
    close.pack(anchor="e", pady=(view.s(14), 0))
    window.bind("<Return>", lambda e: window.destroy())
    window.bind("<Escape>", lambda e: window.destroy())
    window.grab_set()
    close.focus_set()


def dark_title_bar(window):
    """Barra de título oscura en Windows 10/11."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        window.update_idletasks()
        handle = ctypes.windll.user32.GetParent(window.winfo_id())
        value = ctypes.c_int(1)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            handle, 20, ctypes.byref(value), ctypes.sizeof(value))
    except (AttributeError, OSError):
        pass
