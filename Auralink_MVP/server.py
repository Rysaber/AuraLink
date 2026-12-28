import asyncio
from contextlib import suppress
import socket
import sys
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


async def on_cleanup(app):
    stop_capture.set()
    if capture_thread and capture_thread.is_alive():
        capture_thread.join(timeout=2)


app = web.Application()
app.router.add_get("/", index)
app.router.add_get("/apple-touch-icon.png", touch_icon)
app.router.add_get("/ws", stream_handler)
app.on_startup.append(on_startup)
app.on_cleanup.append(on_cleanup)

if __name__ == "__main__":
    ip = local_ip()
    print("\n========== AURALINK MVP ==========")
    print(f"En este PC: http://127.0.0.1:{PORT}")
    print(f"En tu iPhone: http://{ip}:{PORT}")
    print("Conecta ambos dispositivos a la misma red Wi-Fi.")
    print("Para detener el servidor, pulsa Ctrl + C.\n")
    web.run_app(app, host="0.0.0.0", port=PORT)
