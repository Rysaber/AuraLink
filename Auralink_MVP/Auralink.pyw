import os
from pathlib import Path
import queue
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import messagebox
from tkinter.font import Font, families
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
BG, PANEL, TEXT, MUTED = "#0a2747", "#10365f", "#ffffff", "#b1c9e1"
ACCENT, BORDER, ERROR, LIVE = "#bad4ee", "#25537f", "#ff9fa9", "#69dfac"
URL_MARKER = "En tu iPhone: "
DEVICE_MARKER = "[Auralink] Capturando salida de Windows: "

def read_line(line):
    line = line.strip()
    if line.startswith(URL_MARKER):
        url = line[len(URL_MARKER):]
        if urlsplit(url).scheme == "http" and urlsplit(url).hostname:
            return "url", url
    if line.startswith(DEVICE_MARKER):
        return "device", line[len(DEVICE_MARKER):]
    if "[ERROR DE CAPTURA]" in line or "Traceback" in line:
        return "error", line
    return "log", line

class Panel:
    def __init__(self, root):
        self.root, self.proc, self.events = root, None, queue.Queue()
        self.url_value, self.lines, self.failed, self.device = "", [], False, ""
        root.title("Auralink | Audio local")
        root.configure(bg=BG)
        root.protocol("WM_DELETE_WINDOW", self.close)
        available = set(families(root))
        self.regular = "Segoe UI Variable Text" if "Segoe UI Variable Text" in available else "Segoe UI"
        self.semibold = "Segoe UI Variable Text Semibold"
        if self.semibold not in available:
            self.semibold = "Segoe UI Semibold"
        body = tk.Frame(root, bg=BG, padx=16, pady=12)
        body.pack(fill="both", expand=True)

        header = tk.Frame(body, bg=BG)
        header.pack(fill="x", pady=(0, 11))
        self.label(header, "A U R A L I N K", 11, TEXT, True).pack(side="left")
        self.status = self.label(header, "●  Detenido", 10, MUTED)
        self.status.pack(side="right", padx=(12, 0))

        audio = self.card(body)
        self.label(audio, "Salida de audio", 10, TEXT, True).pack(anchor="w")
        self.output = self.label(audio, "—", 12, TEXT, True)
        self.output.config(justify="left", anchor="w", wraplength=330)
        self.output.pack(fill="x", pady=(3, 0))
        audio.bind("<Configure>", lambda e: self.output.config(wraplength=max(1, e.width - 6)))
        self.label(audio, "Windows Audio", 9, MUTED).pack(anchor="w")

        connection = self.card(body)
        self.label(connection, "Dirección para Safari", 10, TEXT, True).pack(anchor="w")
        row = tk.Frame(connection, bg=PANEL)
        row.pack(fill="x", pady=(4, 0))
        self.address = tk.StringVar(value="Inicia para ver el enlace de Safari")
        self.copy_button = self.button(row, "Copiar", self.copy)
        self.copy_button.master.pack(side="right", padx=(8, 0))
        link_font = Font(root=root, family=self.regular, size=10)
        link = tk.Entry(row, textvariable=self.address, state="readonly",
                        readonlybackground=PANEL, fg=MUTED, relief="flat", bd=0,
                        font=link_font, width=1)
        link.pack(side="left", fill="x", expand=True)
        self.link_font = link_font

        actions = tk.Frame(body, bg=BG)
        actions.pack(fill="x", pady=(2, 0))
        actions.columnconfigure(0, weight=2, uniform="actions")
        actions.columnconfigure(1, weight=1, uniform="actions")
        self.start_button = self.button(actions, "▶  Iniciar", self.start, primary=True)
        self.stop_button = self.button(actions, "Detener", self.stop)
        self.start_button.master.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.stop_button.master.grid(row=0, column=1, sticky="ew")

        footer = tk.Frame(body, bg=BG)
        footer.pack(fill="x", pady=(12, 0))
        tk.Frame(footer, bg=BORDER, height=1).pack(fill="x", pady=(0, 6))
        self.label(footer, "Audio local", 9, MUTED).pack(side="left")
        tk.Button(footer, text="Detalles", command=self.details, font=(self.semibold, 10),
                  bg=BG, fg=ACCENT, activebackground=PANEL, activeforeground=TEXT,
                  bd=0, cursor="hand2").pack(side="right")
        self.controls()
        root.update_idletasks()
        status_font = Font(root=root, font=self.status["font"])
        extra = status_font.measure("●  Error de audio o servidor") - status_font.measure("●  Detenido")
        link_width = max(link_font.measure(text) for text in (
            self.address.get(), "Abre Detalles para revisar el error.", "http://255.255.255.255:8765"))
        minimum = max(380, header.winfo_reqwidth() + extra + 40,
                      row.winfo_reqwidth() - link.winfo_reqwidth() + link_width + 76)
        root.minsize(minimum, root.winfo_reqheight())
        # Match the minimum height to wrapped device names without reserving blank rows.
        self.output.bind("<Configure>", lambda e: root.minsize(minimum, root.winfo_reqheight()))
        root.after(100, self.poll)

    def label(self, parent, title, size, color, bold=False):
        family = self.semibold if bold else self.regular
        return tk.Label(parent, text=title, fg=color, bg=parent["bg"], font=(family, size))

    def rounded(self, parent, fill):
        canvas = tk.Canvas(parent, bg=parent["bg"], width=1, height=1, highlightthickness=0)
        def draw(event):
            w, h = event.width - 1, event.height - 1
            r = min(14, w // 2, h // 2)
            canvas.delete("surface")
            canvas.create_polygon(r, 1, w-r, 1, w, 1, w, r, w, h-r, w, h,
                                  w-r, h, r, h, 1, h, 1, h-r, 1, r, 1, 1,
                                  smooth=True, fill=canvas.fill, outline=canvas.edge, tags="surface")
        canvas.fill, canvas.edge = fill, BORDER
        canvas.bind("<Configure>", draw)
        return canvas

    def card(self, parent):
        surface = self.rounded(parent, PANEL)
        surface.pack(fill="x", pady=(0, 10))
        inner = tk.Frame(surface, bg=PANEL)
        inner.pack(fill="x", padx=13, pady=10)
        return inner

    def button(self, parent, title, callback, primary=False):
        base = "#0078e8" if primary else "#062341"
        surface = self.rounded(parent, base)
        button = tk.Button(surface, text=title, command=callback, relief="flat", bd=0,
                           font=(self.semibold, 10),
                           bg=base, fg=TEXT, activebackground="#0965bb" if primary else "#174a79", activeforeground=TEXT,
                           disabledforeground="#94abc2", pady=6, cursor="hand2")
        button.pack(fill="x", padx=9, pady=2)

        def paint(event=None):
            enabled = button["state"] != "disabled"
            hover = enabled and surface.winfo_containing(*surface.winfo_pointerxy()) in (surface, button)
            color = base if enabled else "#102e4b"
            if hover:
                color = "#008bff" if primary else "#174a79"
            button.configure(bg=color, cursor="hand2" if enabled else "arrow")
            surface.fill = color
            surface.edge = ACCENT if button.focus_get() == button else BORDER
            surface.itemconfigure("surface", fill=color, outline=surface.edge)

        button.refresh = paint
        for widget in (surface, button):
            for event in ("<Enter>", "<Leave>", "<FocusIn>", "<FocusOut>"):
                widget.bind(event, paint)
        surface.bind("<ButtonRelease-1>", lambda e: button.invoke())
        button.bind("<Return>", lambda e: button.invoke())
        return button

    def controls(self):
        active = self.proc is not None
        self.start_button.config(state="disabled" if active else "normal")
        self.stop_button.config(state="normal" if active else "disabled")
        self.copy_button.config(state="normal" if active and self.url_value and not self.failed else "disabled")
        for button in (self.start_button, self.stop_button, self.copy_button):
            button.refresh()

    def start(self):
        if self.proc is not None:
            return
        self.events, self.lines, self.url_value, self.device = queue.Queue(), [], "", ""
        self.failed = False
        self.status.config(text="●  Iniciando…", fg=ACCENT)
        self.output.config(text="Buscando dispositivo…")
        self.address.set("Buscando dirección local…")
        try:
            self.proc = subprocess.Popen(
                [sys.executable, "-u", str(ROOT / "server.py")],
                cwd=ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                env={**os.environ, "PYTHONIOENCODING": "utf-8"},
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except OSError as err:
            self.lines.append(str(err))
            self.status.config(text="●  No se pudo iniciar", fg=ERROR)
            self.address.set("Abre Detalles para revisar el error.")
        else:
            threading.Thread(target=self.read_output, args=(self.proc, self.events), daemon=True).start()
        self.controls()
    @staticmethod
    def read_output(proc, events):
        with proc.stdout as stream:
            for line in stream:
                events.put(("line", line))
        events.put(("exit", proc.wait()))
    def poll(self):
        try:
            for _ in range(100):
                event, value = self.events.get_nowait()
                if event == "exit":
                    self.proc = None
                    self.url_value = ""
                    self.status.config(text="●  Detenido" if value == 0 else "●  Error al iniciar",
                                       fg=MUTED if value == 0 else ERROR)
                    self.address.set("Consulta el registro en Detalles.")
                    self.output.config(text="—")
                else:
                    self.lines.append(value.rstrip())
                    self.lines = self.lines[-150:]
                    kind, item = read_line(value)
                    if kind == "device":
                        self.device = item
                        self.output.config(text=item)
                    elif kind == "url":
                        self.url_value = item
                        self.address.set(item)
                    elif kind == "error":
                        self.failed = True
                        self.status.config(text="●  Error de audio o servidor", fg=ERROR)
                    if self.device and self.url_value and not self.failed:
                        self.status.config(text="●  Capturando audio", fg=LIVE)
                self.controls()
        except queue.Empty:
            pass
        self.root.after(100, self.poll)
    def stop(self):
        proc, self.proc = self.proc, None
        self.events = queue.Queue()
        if proc is not None:
            try:
                proc.terminate()
            except OSError:
                pass
        self.url_value = ""
        self.address.set("Inicia para ver el enlace de Safari")
        self.status.config(text="●  Detenido", fg=MUTED)
        self.output.config(text="—")
        self.controls()
    def copy(self):
        if self.url_value:
            self.root.clipboard_clear()
            self.root.clipboard_append(self.url_value)
            self.status.config(text="●  Enlace copiado", fg=LIVE)
    def details(self):
        messagebox.showinfo("Detalles de Auralink",
                            "\n".join(self.lines[-12:]) or "El proceso aún no ha escrito un registro.",
                            parent=self.root)
    def close(self):
        self.stop()
        self.root.destroy()

if __name__ == "__main__":
    window = tk.Tk()
    Panel(window)
    window.mainloop()
