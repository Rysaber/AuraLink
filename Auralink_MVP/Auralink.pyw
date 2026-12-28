import os
from pathlib import Path
import queue
import subprocess
import sys
import threading
import tkinter as tk
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import aura_ui
from aura_ui import ACCENT, ERROR, LIVE, MUTED

ROOT = Path(__file__).resolve().parent
URL_MARKER = "En tu iPhone: "
DEVICE_MARKER = "[Auralink] Capturando salida de Windows: "
RECEIVER_MARKER = "[Auralink] Receptores: "


def set_icon(root):
    icon = ROOT / "auralink.ico"
    try:
        # El recurso original contiene un PNG con extensión .ico.
        image = tk.PhotoImage(master=root, file=str(icon), format="png")
        sizes = [image.subsample(max(1, round(image.width() / size)))
                 for size in (16, 32, 48, 256)]
        root.iconphoto(True, *sizes)
        root.iconphoto(False, *sizes)
    except tk.TclError:
        try:
            root.iconbitmap(default=str(icon))
        except tk.TclError:
            pass

def read_line(line):
    line = line.strip()
    if line.startswith(URL_MARKER):
        url = line[len(URL_MARKER):]
        if urlsplit(url).scheme == "http" and urlsplit(url).hostname:
            return "url", url
    if line.startswith(DEVICE_MARKER):
        return "device", line[len(DEVICE_MARKER):]
    if line.startswith(RECEIVER_MARKER):
        count = line[len(RECEIVER_MARKER):]
        if count.isdecimal():
            return "receivers", int(count)
    if "[ERROR DE CAPTURA]" in line:
        return "error", line
    return "log", line

class Panel:
    def __init__(self, root):
        self.root, self.proc, self.events = root, None, queue.Queue()
        self.url_value, self.lines, self.failed, self.device = "", [], False, ""
        root.title("Auralink | Audio local")
        set_icon(root)
        root.configure(bg=aura_ui.BG)
        root.resizable(False, False)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.view = aura_ui.View(root, self.start, self.stop, self.copy, self.details)
        for name in ("status", "output", "address",
                     "start_button", "stop_button", "copy_button"):
            setattr(self, name, getattr(self.view, name))
        aura_ui.dark_title_bar(root)
        self.controls()
        root.after(100, self.poll)

    def controls(self):
        active = self.proc is not None
        if not active or self.failed:
            self.view.receiver_connected = False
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
            if getattr(sys, "frozen", False):
                server = Path(sys.executable).resolve().parent / "AuralinkServer" / "AuralinkServer.exe"
                command = [str(server)]
            else:
                command = [sys.executable, "-u", str(ROOT / "server.py")]
            self.proc = subprocess.Popen(
                command,
                cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                env={**os.environ, "PYTHONIOENCODING": "utf-8", "AURALINK_PANEL": "1"},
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
                    # Detener sustituye la cola, así que esta salida es inesperada.
                    self.proc = None
                    self.failed = True
                    self.url_value = ""
                    self.lines.append(f"El servidor terminó inesperadamente (código {value}).")
                    self.status.config(text="●  Error del servidor", fg=ERROR)
                    self.address.set("Consulta el registro en Detalles.")
                    self.output.config(text="—")
                else:
                    self.lines.append(value.rstrip())
                    self.lines = self.lines[-150:]
                    kind, item = read_line(value)
                    if kind == "log":
                        continue
                    if kind == "device":
                        self.device = item
                        self.output.config(text=item)
                    elif kind == "receivers":
                        self.view.receiver_connected = item > 0 and not self.failed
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
                proc.stdin.close()
                proc.wait(timeout=6)
            except subprocess.TimeoutExpired:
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
        aura_ui.show_details(
            self.root, self.view,
            "\n".join(self.lines[-12:]) or "El proceso aún no ha escrito un registro.")
    def close(self):
        self.stop()
        self.root.destroy()

if __name__ == "__main__":
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Auralink.Desktop")
    aura_ui.enable_dpi_awareness()
    window = tk.Tk()
    Panel(window)
    window.mainloop()
