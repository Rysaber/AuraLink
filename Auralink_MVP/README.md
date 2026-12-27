# Auralink MVP

Prototipo local para enviar el audio de Windows a un iPhone usando la misma red Wi-Fi.

## Requisitos
- Windows 10/11
- Python 3.10 o superior
- iPhone y PC conectados a la misma red Wi-Fi
- Para mejor estabilidad, Wi-Fi 5 GHz

## Inicio
1. Instala Python desde https://www.python.org/downloads/ (activa "Add Python to PATH").
2. Descomprime esta carpeta.
3. Ejecuta `run.bat`.
4. La primera ejecución instala las dependencias gratuitas.
5. Permite el acceso de Python en el Firewall de Windows para redes privadas si Windows lo pregunta.
6. Abre en Safari del iPhone la dirección que aparece en la consola, por ejemplo `http://192.168.1.10:8765`.
7. Toca "Conectar y reproducir".

## Qué hace esta versión
- Captura la mezcla de salida de Windows mediante loopback WASAPI a través de SoundCard.
- Envía PCM float32, 48 kHz, estéreo por WebSocket en bloques de 20 ms.
- Reproduce en Safari usando Web Audio API.
- Descarta paquetes atrasados para evitar que el retardo crezca indefinidamente.

## Limitaciones conocidas
- Es un MVP experimental, no una aplicación terminada.
- El búfer inicial es de aproximadamente 160 ms; el retardo real dependerá del iPhone, Wi-Fi, navegador y salida de audio.
- PCM estéreo 48 kHz float32 usa aproximadamente 3.07 Mbit/s antes de la sobrecarga de red.
- Mantén Safari abierto y la pantalla activa durante las pruebas.
- No incluye todavía emparejamiento seguro, reconexión automática, selección de dispositivo ni códec Opus.
- No transmite audio protegido por algunos sistemas DRM si Windows o el controlador bloquean la captura loopback.

## Solución de problemas
- Si el servidor no inicia, revisa el mensaje de error de Python.
- Si el iPhone no abre la página, comprueba que ambos estén en la misma Wi-Fi y que el firewall permita Python en redes privadas.
- Si no se oye nada, comprueba que Windows tenga seleccionado el dispositivo de salida correcto.
- No publiques el puerto en Internet: este prototipo está pensado solo para tu red local.

## Siguiente etapa
Medir la latencia real y estabilidad. Después añadiremos Opus en modo estéreo de alta calidad y ajustaremos el búfer de reproducción.
