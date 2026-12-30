---
name: replicar-clon-de-voz
description: Úsala para instalar desde cero, en una Mac con Apple Silicon, un clon de voz local (programa propio con ventana, cola de audios, Biblioteca numerada y pruebas a ciegas, sin suscripciones), o para mantenerlo y mejorarlo sin romperlo.
---

# Replicar el clon de voz local

Esta skill trae el programa completo en `codigo/`, su manual (`MANUAL.md`) y el guion de instalación. No trae grabaciones, voces, audios, modelos, votos ni datos de nadie: cada instalación empieza vacía y la voz la graba su dueño.

Los textos listos para copiar y pegar en Claude, ChatGPT o Gemini están en `PROMPTS.md` (para instalar) y, ya instalado, dentro del programa: Fábrica, Instrucciones para tu IA (guionista y mantenimiento). `codigo/PARA_IA.md` repite el mapa y las reglas para una IA que no use skills.

Trabaja en el idioma del usuario, con frases cortas. Haz tú todo lo que puedas y déjale a la persona solo lo que nadie más puede hacer: grabar su voz, escuchar y aceptar descargas o permisos.

## De dónde sale y bajo qué condiciones

- Descarga y reporte de errores: https://github.com/titomoneysv/clon-de-voz-local
- Licencia: GPL versión 3 o posterior (archivo `LICENSE`). Se entrega sin garantía y sin soporte.
- Lee `USO_RESPONSABLE.md` y díselo al usuario antes de grabar: voz propia o con permiso escrito, y marcar los audios como voz sintética.
- Todo corre en la Mac de quien instala. El programa solo atiende en 127.0.0.1 y no envía grabaciones a ningún lado.

## Qué queda instalado

- Un programa de Mac con ventana propia que genera audios con la voz de su dueño, sin internet y sin pagar suscripción.
- Motor: Qwen3-TTS 1.7B de 8 bits sobre MLX. Whisper revisa que cada toma diga el texto. Praat mide el énfasis. Chatterbox queda instalado como segunda opción.
- Guion dirigido: emoción por frase, pausas, palabra con peso entre asteriscos, risas y suspiros grabados.
- Cola: los audios esperan turno, empiezan solos y sobreviven a un reinicio.
- Biblioteca: cada audio guardado queda con número, fecha y tema, en carpeta por serie.
- Laboratorio: pruebas a ciegas con voto en pantalla. La calidad la decide el oído del dueño.
- Medidores, aviso de disco, copia diaria del código y copia de las grabaciones cuando cambian.
- Servicio de macOS (launchd) que lo enciende al iniciar sesión y lo reinicia si se cae.

## Antes de empezar: condiciones

1. Mac con Apple Silicon. Con 8 GB funciona, lento: de 17 a 27 segundos de proceso por cada segundo de audio. Con más memoria va mejor.
2. Unos 25 GB libres: los modelos pesan cerca de 10.3 GB y el entorno 0.6 GB.
3. Herramientas de línea de comandos de Apple (`xcode-select -p` debe responder) y `uv` (`uv --version`).
4. La voz debe ser de quien instala, o de alguien que dio permiso por escrito.

Reglas que no se negocian:

- Pide el sí del usuario antes de descargar los modelos (10.3 GB) y antes de instalar el servicio.
- No crees cuentas, no aceptes términos y no gastes dinero por el usuario.
- Las grabaciones son privadas: no las subas a ningún servicio nuevo.
- No entrenes ni ajustes con audio generado por servicios de pago; sirve solo para comparar.
- Nunca reveles el orden de una prueba a ciegas antes de que el dueño vote.
- Los audios publicados se marcan como voz sintética.

## Instalación, paso a paso

Comprueba cada paso antes de seguir. Si uno falla, detente y dilo; no improvises un atajo.

**1. Copiar el programa.** Pregunta al usuario qué nombre quiere para su programa. Desde la carpeta de esta skill, o desde la carpeta descargada:

    python3 preparar.py --nombre "Voz de Ana"

Lo deja en `~/Projects/voz-tito`. No sobreescribe: si la carpeta existe, se detiene. Sin `--nombre` se llama "Mi Voz". Otra opción: `--drive "/ruta/Mi unidad/Clon de voz"` usa esa carpeta de Google Drive para el buzón y los respaldos. Sin `--drive` todo queda dentro de la carpeta del programa, en `nube/`.

**2. Entorno.** En `~/Projects/voz-tito`:

    uv venv --python 3.12 .venv
    uv pip install --python .venv/bin/python -r requisitos.txt

Comprobación: `.venv/bin/python -c "import mlx_audio, parselmouth, soundfile, imageio_ffmpeg"` no da error.

**3. Modelos.** Con el sí del usuario:

    .venv/bin/python descargar_modelos.py

Es reanudable. Comprobación: la última línea dice `TERMINADO, fallos: 0` y existen cinco carpetas en `modelos/`.

**4. Pruebas internas, sin generar voz.**

    .venv/bin/python guion.py && .venv/bin/python lab.py && .venv/bin/python fabrica.py

Las tres deben terminar sin error.

**5. Ventana.**

    ventana/construir.sh
    mkdir -p ~/Applications && cp -R construir/*.app ~/Applications/

La ventana lleva el nombre elegido en el paso 1. Comprobación: `codesign --verify ~/Applications/"Voz de Ana.app"`, con ese nombre.

**6. Servicio.** Con el sí del usuario:

    servicio/instalar.sh

Comprobación: responde "Servicio instalado y respondiendo" y `curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:8798/lista` da 200. Para quitarlo: `servicio/quitar.sh`.

**7. Grabar la voz.** Solo lo puede hacer el dueño. Abre el programa, sección Grabar mi voz: 4 risas, 14 frases de emoción y, si quiere, historias. Cuarto sin eco, mismo micrófono, sin leer plano. Al presionar Terminar el programa aprende solo. Comprobación: `curl -s http://127.0.0.1:8798/voces` lista las emociones. Sin emociones grabadas no se puede generar: es lo esperado.

**8. Primer audio.** Una frase corta en Crear audio. macOS puede pedir permiso de micrófono y de notificaciones la primera vez. Comprueba que suena, que Guardar en Música lo deja numerado en la Biblioteca y que Fábrica muestra el medidor.

**9. Instrucciones para su IA.** Enséñale Fábrica, Instrucciones para tu IA: con Copiar se lleva el texto del guionista a ChatGPT, Claude o Gemini.

**10. Dejar constancia.** Anota qué se comprobó y qué no. No digas "instalado" si faltó un paso.

## Mapa del programa

| Archivo | Qué hace |
|---|---|
| `app.py`, `app.html` | Servidor local (127.0.0.1:8798, valida Host y Origin) y pantalla principal. Buzón de guiones. |
| `obrero.py` | Trabajo pesado: genera tomas, las revisa con Whisper, escoge, mezcla a -16 LUFS. Continúa donde quedó. |
| `fabrica.py`, `fabrica.html` | Cola, Biblioteca numerada, medidores, salud, copias y manual en pantalla (`/fab`). |
| `lab.py`, `lab.html` | Pruebas a ciegas (`/lab`). El orden de un punto sin votar nunca sale del servidor. |
| `guion.py` | Único lector del guion dirigido. |
| `comun.py` | Reglas compartidas: cifras a palabras, palabras difíciles, voces. |
| `voz.py`, `actuar.py` | Motores, referencias por emoción y uso por comandos (`./voz`). |
| `taller.py` | Voces inventadas (VoiceDesign) o copiadas con permiso. |
| `grabador.html`, `frases.json` | Sesión de grabación guiada. |
| `nube.py` | Puente opcional con un servidor propio. Sin `~/.config/voz-tito/nube.json` no hace nada. |
| `ventana/` | Ventana nativa en Swift; se compila con `construir.sh`, sin descargas. |
| `servicio/` | Servicio de launchd: `instalar.sh` y `quitar.sh`. |
| `parejo.py`, `animado.py`, `dirigido.py` | Modos experimentales por comandos. Revisa el código antes de usarlos; `dirigido.py` necesita un ancla que no se incluye. |

Datos que crea el uso: `referencia/` (grabaciones), `voces/`, `emociones.json`, `pronunciacion.json`, `salidas/proyectos/`, `lab/`, `registros/` (cola, medidores, biblioteca, salud). Audios guardados: Música, carpeta con el nombre del programa, Fábrica de audios.

La voz del dueño se llama `tito` por dentro y aparece como "Mi voz" en pantalla. No cambies ese identificador: de él dependen las referencias. En un guion se pide con `Voz: mi voz`. La versión del paquete está en `VERSION.txt`.

## Cómo cambiar algo sin romperlo

1. Copia antes lo que vas a tocar en `registros/copia_<fecha>_<tema>/`.
2. Aplica el cambio con un script que exija que el texto original aparezca una sola vez.
3. Corre las tres pruebas internas y revisa la sintaxis de las pantallas.
4. Reinicia con `launchctl kickstart -k gui/$(id -u)/com.tito.vozdetito.servidor`, nunca con `nohup` desde una terminal ajena. Un audio en proceso sobrevive al reinicio.
5. Di qué comprobaste y qué no. Guarda el cambio en git.
6. La Mac de 8 GB no aguanta la voz junto con otro trabajo pesado. No detengas procesos que no iniciaste.

## Lo aprendido al construirlo

- La emoción se copia junto con el timbre, del mismo fragmento de referencia. Mejores referencias mejoran más que cualquier ajuste.
- Más horas de audio no mejoran la voz por sí solas: el motor copia de un fragmento corto.
- El entrenamiento con 34 minutos perdió a ciegas contra la voz sin entrenar. Entrenar es una hipótesis, no un paso obligado.
- Procesar el audio para darle "más vida" cambia el timbre: el dueño lo rechazó a ciegas.
- Frente a un servicio de pago, lo que faltaba no era timbre sino pausas (4 contra 16 por audio) y en qué palabra sube el tono. Se corrige con dirección del guion.
- El ritmo que gustó fue 1.1 por defecto.
- Los audios muy cortos no sirven para medir velocidad: pesa más cargar el modelo. El medidor solo cuenta audios de 20 segundos o más.
- Un servidor encendido con `nohup` desde la terminal de un agente muere con esa sesión. Por eso existe el servicio.
- Las plataformas de cuadernos gratuitos suelen limitar su uso a personal y no comercial: lee sus términos antes de producir ahí.
- Un canal con audios de plantilla y sin tesis propia arriesga su monetización: cada video necesita ideas y ejemplos propios.
- Antes de afirmar el estado de algo, mira la máquina. Un documento de estado no es evidencia.
- Leer el código no encuentra lo que falta en una instalación nueva; instalarla de cero y usarla, sí.

## Límites y lo que no está probado

- Ensayado en la Mac de origen, en una carpeta aparte con otra carpeta de usuario y otro nombre: `preparar.py`, entorno creado descargando los 53 paquetes de cero, pruebas internas, ventana compilada, primer uso sin voz, guardar 5 grabaciones, aprender 4 emociones y una risa, dos audios cortos (el segundo esperó en cola), Guardar en Música, Fábrica, instrucciones y respaldo. 43 de 43 comprobaciones bien el 30 dic 2026.
- Ese ensayo no cubre: una Mac distinta o un macOS distinto, la descarga real de los modelos (se comprobó que la lista existe y pesa lo mismo, y se usaron los ya bajados), instalar el servicio con otro usuario, grabar con micrófono y los clics en la ventana. Eso solo lo prueba una persona en su Mac.
- El primer fallo que encontró el ensayo: en una instalación nueva no existía la carpeta `referencia` y la primera grabación no se guardaba. Ya se crea al arrancar. Si tocas el programa, repite el ensayo antes de repartirlo.
- Las frases de grabación para serio, queja y desahogo (`s1` a `s3`) son nuevas en este paquete y no se han grabado nunca.
- Los requisitos vienen fijados a las versiones de la Mac de origen. Si una no instala, prueba la más cercana y anótalo.
- Esta copia no trae el puente para pedir audios desde otro equipo: `nube.py` es un archivo que lo deja apagado. El programa no se conecta con ninguna computadora ajena.
- El entrenamiento del modelo no se incluye.
- La calidad final depende de las grabaciones y del oído del dueño. No prometas igualar a un servicio de pago: para voz explicativa se acerca; para actuación con muchas emociones, no con 8 GB.
