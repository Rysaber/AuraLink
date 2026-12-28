import asyncio
from contextlib import suppress
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

import numpy as np
import soundcard as sc
from aiohttp import web

if getattr(sys, "frozen", False):
    sys.stdout.reconfigure(line_buffering=True, write_through=True)

ROOT = Path(__file__).resolve().parent
RATE = 48_000
CHANNELS = 2
BLOCK = 960  # 20 ms at 48 kHz
PORT = 8765

clients = set()
stop_capture = threading.Event()
capture_thread = None
loop_ref = None
beta_queue = None
beta_directory = None
beta_warning = "FFmpeg no está disponible. Instálalo y reinicia Auralink para usar la beta."


def local_ip():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("192.0.2.1", 80))
        return sock.getsockname()[0]
    except OSError:
        return "IP-DE-TU-PC"
    finally:
        sock.close()


def enqueue_packet(packet):
    # Runs on the asyncio event loop.
    for queue in tuple(clients):
        if queue.full():
            try:
                queue.get_nowait()  # discard stale audio rather than build delay
            except asyncio.QueueEmpty:
                pass
        try:
            queue.put_nowait(packet)
        except asyncio.QueueFull:
            pass
    # El codificador puede atrasarse sin frenar la captura ni los receptores.
    if beta_queue is not None and not beta_queue.full():
        beta_queue.put_nowait(packet)


def capture_loop(loop):
    try:
        speaker = sc.default_speaker()
        microphone = sc.get_microphone(speaker.name, include_loopback=True)
        print(f"[Auralink] Capturando salida de Windows: {speaker.name}")
        with microphone.recorder(
            samplerate=RATE,
            channels=CHANNELS,
            blocksize=BLOCK
        ) as recorder:
            while not stop_capture.is_set():
                samples = recorder.record(numframes=BLOCK)
                samples = np.asarray(samples, dtype="<f4")
                if samples.ndim == 1:
                    samples = np.column_stack((samples, samples))
                if samples.shape[1] > CHANNELS:
                    samples = samples[:, :CHANNELS]
                elif samples.shape[1] == 1:
                    samples = np.repeat(samples, 2, axis=1)
                packet = np.ascontiguousarray(samples).tobytes()
                loop.call_soon_threadsafe(enqueue_packet, packet)
    except Exception as exc:
        print("\n[ERROR DE CAPTURA] No se pudo capturar el audio.")
        print(f"Detalle: {exc}")
        print("Comprueba que Windows tenga un dispositivo de salida predeterminado.")


async def index(_request):
    return web.FileResponse(ROOT / "receiver" / "index.html")


async def touch_icon(_request):
    return web.FileResponse(ROOT / "receiver" / "apple-touch-icon.png")


async def encode_hls():
    global beta_queue, beta_directory, beta_warning
    ffmpeg = shutil.which(os.environ.get("AURALINK_FFMPEG", "ffmpeg"))
    if not ffmpeg:
        print(f"[Auralink] Pantalla apagada (beta) · {beta_warning}", flush=True)
        return

    try:
        with tempfile.TemporaryDirectory(prefix="auralink-hls-") as directory:
            process = await asyncio.create_subprocess_exec(
                ffmpeg, "-hide_banner", "-loglevel", "error",
                "-f", "f32le", "-ar", str(RATE), "-ac", str(CHANNELS), "-i", "pipe:0",
                "-c:a", "aac", "-b:a", "128k", "-f", "hls",
                "-hls_time", "1", "-hls_list_size", "6",
                "-hls_flags", "delete_segments+temp_file",
                "-hls_segment_filename", "audio%d.ts", "live.m3u8",
                cwd=directory, stdin=asyncio.subprocess.PIPE,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            try:
                beta_queue = asyncio.Queue(maxsize=50)
                beta_directory = Path(directory)
                while True:
                    packet = await beta_queue.get()
                    process.stdin.write(packet)
                    await process.stdin.drain()
            finally:
                beta_queue = beta_directory = None
                with suppress(ProcessLookupError):
                    process.kill()
                await process.wait()
    except OSError as exc:
        beta_warning = "Falló FFmpeg. Revisa la instalación y reinicia Auralink."
        print(f"[Auralink] Pantalla apagada (beta) · {beta_warning} {exc}", flush=True)


async def hls_status(_request):
    # Esperar tres segmentos completos antes de iniciar el reproductor.
    ready = False
    if beta_directory is not None:
        with suppress(FileNotFoundError):
            playlist = (beta_directory / "live.m3u8").read_bytes()
            ready = playlist.count(b"#EXTINF:") >= 3
    return web.json_response(
        {"ready": ready, "warning": beta_warning if beta_directory is None else None},
        headers={"Cache-Control": "no-store"},
    )


async def hls_file(request):
    directory = beta_directory
    if directory is None:
        raise web.HTTPServiceUnavailable()
    name = request.match_info["name"]
    try:
        data = (directory / name).read_bytes()
    except FileNotFoundError:
        raise web.HTTPNotFound()
    return web.Response(
        body=data,
        content_type="application/vnd.apple.mpegurl" if name == "live.m3u8" else "video/mp2t",
        headers={"Cache-Control": "no-store"},
    )


async def send_audio(ws, queue):
    try:
        while not ws.closed:
            packet = await queue.get()
            await ws.send_bytes(packet)
    except ConnectionResetError:
        pass
    finally:
        await ws.close()


async def stream_handler(request):
    ws = web.WebSocketResponse(heartbeat=20)
    await ws.prepare(request)
    queue = asyncio.Queue(maxsize=5)
    clients.add(queue)
    print(f"[Auralink] Receptores: {len(clients)}", flush=True)
    sender = asyncio.create_task(send_audio(ws, queue))
    try:
        # Procesar cierre y pong incluso si no llegan paquetes de audio.
        async for _ in ws:
            pass
    finally:
        clients.discard(queue)
        print(f"[Auralink] Receptores: {len(clients)}", flush=True)
        sender.cancel()
        with suppress(asyncio.CancelledError):
            await sender
    return ws


async def on_startup(app):
    global capture_thread, loop_ref
    loop_ref = asyncio.get_running_loop()
    stop_capture.clear()
    capture_thread = threading.Thread(
        target=capture_loop, args=(loop_ref,), daemon=True
    )
    capture_thread.start()
    app["encoder"] = asyncio.create_task(encode_hls())
    if os.environ.get("AURALINK_PANEL"):
        # La ventana cierra la tubería al detener el servidor.
        def wait_for_stop():
            sys.stdin.buffer.read()
            loop_ref.call_soon_threadsafe(stop_server)

        threading.Thread(target=wait_for_stop, daemon=True).start()


def stop_server():
    raise web.GracefulExit()


async def on_cleanup(app):
    stop_capture.set()
    app["encoder"].cancel()
    with suppress(asyncio.CancelledError):
        await app["encoder"]
    if capture_thread and capture_thread.is_alive():
        capture_thread.join(timeout=2)


app = web.Application()
app.router.add_get("/", index)
app.router.add_get("/apple-touch-icon.png", touch_icon)
app.router.add_get("/ws", stream_handler)
app.router.add_get("/hls/status", hls_status)
app.router.add_get(r"/hls/{name:live\.m3u8|audio[0-9]+\.ts}", hls_file)
app.on_startup.append(on_startup)
app.on_cleanup.append(on_cleanup)

if __name__ == "__main__":
    ip = local_ip()
    print("\n========== AURALINK MVP ==========")
    print(f"En este PC: http://127.0.0.1:{PORT}")
    print(f"En tu iPhone: http://{ip}:{PORT}")
    print("Conecta ambos dispositivos a la misma red Wi-Fi.")
    print("Para detener el servidor, pulsa Ctrl + C.\n")
    web.run_app(app, host="0.0.0.0", port=PORT, shutdown_timeout=2)
