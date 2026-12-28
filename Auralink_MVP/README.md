# Auralink

**Tu dispositivo como altavoz de tu PC.**

Auralink envía el audio de Windows al navegador de otro dispositivo por la red local. Nació porque mi PC no tenía Bluetooth y quería escuchar su audio en mi altavoz. Ahora el PC manda el sonido al teléfono por la red, y el teléfono puede enviarlo al altavoz por Bluetooth.

**Windows → red local → navegador → altavoz del dispositivo o radio Bluetooth**

La transmisión es local: Auralink no requiere una cuenta ni una suscripción.

## Instalar y usar

1. Abre [Releases](https://github.com/Rysaber/AuraLink/releases) y descarga **`Auralink-Setup.exe`** desde **Assets** de la versión **v0.2.0**. Si el repositorio es privado, necesitas acceso para descargarlo.
2. Ejecuta el instalador y abre **Auralink** desde el menú Inicio. Para usar la versión instalada no necesitas Python, VS Code ni una consola.
3. Conecta el PC y el dispositivo receptor a la **misma red local**. El PC puede estar por Ethernet y el receptor por Wi-Fi, siempre que estén en la misma red de casa.
4. En Windows, pulsa **Iniciar**. Escanea el **QR** con el otro dispositivo o copia la dirección y ábrela en su navegador.
5. Toca **Conectar y reproducir** y pon algo a sonar en Windows. La ventana del PC mostrará **Receptor conectado**. Si quieres usar un radio Bluetooth, emparéjalo con el dispositivo receptor.
6. Cuando termines, pulsa **Detener** en la ventana de Windows.

> **SmartScreen:** el instalador de esta versión no está firmado. Windows puede mostrar «Editor desconocido». Descárgalo solo de la Release oficial del repositorio y no desactives las protecciones de Windows.

## Qué incluye la v0.2.0

- Ventana de Windows con icono propio, animación más suave, temporizador de captura y estado del receptor.
- Conexión por QR o enlace, con el nombre de la salida de audio de Windows a la vista.
- Receptor web con control de volumen y ondas que reaccionan al audio.
- Audio **PCM estéreo a 48 kHz**, sin compresión con pérdida en el tramo de Windows al navegador. El tramo Bluetooth es independiente.
- Corrección del aviso de error que podía aparecer al cortarse una conexión, aunque el audio siguiera funcionando.

## Compatibilidad y límites

- Probado con **Windows 11 y Safari en iPhone**. Otros receptores, como Chrome en Android, se pueden probar con el mismo enlace, pero no están validados aquí.
- Mantén abierta la página mientras escuchas. La reproducción puede pausarse al bloquear el teléfono o poner el navegador en segundo plano.
- La red, el búfer y el Bluetooth pueden añadir retraso. El resultado puede variar según el equipo y la conexión.
- El servidor no pide un código de conexión. **Úsalo solo en una red privada de confianza y no expongas el puerto a Internet.**

## Si algo falla

| Si ves esto | Prueba esto |
| --- | --- |
| El dispositivo no abre la página | Confirma que esté en la misma red y usa el QR o la dirección que muestra Auralink, no `localhost`. Si Windows pregunta por el firewall, permite el acceso solo en redes privadas de confianza. |
| La página abre, pero no suena | Toca **Conectar y reproducir** y comprueba que Windows esté emitiendo audio por la salida que muestra Auralink. Si cambiaste de audífonos o altavoces, detén e inicia la transmisión. |
| Windows muestra **Sin receptor** | Abrir la página no inicia la transmisión al navegador. Pulsa **Conectar y reproducir** en el dispositivo. |
| Auralink no inicia | Cierra cualquier otra copia de Auralink, incluida la consola de `run.bat`, y revisa **Detalles**. |

**Para desinstalar:** en Windows, abre **Configuración → Aplicaciones → Aplicaciones instaladas → Auralink → Desinstalar**.

## Ejecutar desde el código

Esta sección es para desarrollo, no para quienes instalaron el Setup. Desde la raíz del repositorio, con Python instalado en Windows:

```powershell
cd .\Auralink_MVP
py -m pip install -r requirements.txt
py .\Auralink.pyw
```

Si necesitas reconstruir el instalador, instala PyInstaller en ese mismo entorno y compila los dos archivos `.spec` en este orden, desde `Auralink_MVP` y con la app cerrada:

```powershell
py -m pip install pyinstaller
py -m PyInstaller --noconfirm --clean Auralink.spec
py -m PyInstaller --noconfirm --clean --distpath .\dist\Auralink AuralinkServer.spec
```

Prueba `dist\Auralink\Auralink.exe`. Luego abre [auralink.iss](Auralink_MVP/auralink.iss) en Inno Setup y compila para generar `installer\Auralink-Setup.exe`.

- [Ventana de Windows](Auralink_MVP/Auralink.pyw) y [diseño de la interfaz](Auralink_MVP/aura_ui.py): Python y Tkinter.
- [Servidor de audio](Auralink_MVP/server.py): captura de Windows y transmisión por WebSocket.
- [Receptor web](Auralink_MVP/receiver/index.html): reproducción, volumen y visualizador.

## Sugerencias

Si tienes una idea o encuentras un problema, escríbeme a **[rysaberr@gmail.com](mailto:rysaberr@gmail.com)** con el asunto **Auralink**. Si es un fallo, cuéntame qué versión usaste, qué dispositivo conectaste y qué pasó.

**Proyecto personal de Rysaber.**
