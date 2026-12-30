# Para una IA que vaya a trabajar en este programa

Lee esto completo antes de tocar nada. El uso diario está en MANUAL.md.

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
