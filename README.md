# Clon de voz local para Mac

Programa para clonar tu propia voz y hacer audios en tu Mac, sin suscripción y sin créditos. Lo armó Tito Money para su canal y lo comparte tal como lo usa.

Canal: https://www.youtube.com/@titomoneysv

Todo se instala y funciona en tu computadora. No se conecta con la computadora de nadie más y tus grabaciones no salen de tu equipo.

![Pantalla de la Fábrica de audios](imagenes/fabrica.png)

## Qué hace

- Grabas tu voz una vez: risas, emociones y, si quieres, historias.
- Pegas un guion y el programa lo dice con tu voz. Puedes marcar la emoción de cada frase, las pausas y la palabra que debe pesar.
- Genera varias tomas por frase, revisa que cada una diga el texto y te deja escoger.
- Si pides varios audios, hacen cola y salen solos, uno tras otro.
- Guarda cada audio con número, fecha y tema.
- Trae pruebas a ciegas para decidir de oído qué suena mejor.
- Trae textos listos para que ChatGPT, Claude o Gemini te escriban guiones en su formato.

## Qué necesitas

- Una Mac con chip de Apple (M1 o más nuevo). No funciona en Windows ni en Mac con procesador Intel.
- 8 GB de memoria como mínimo. Con 8 GB es lento: de 17 a 27 segundos de proceso por cada segundo de audio.
- Unos 25 GB libres. Los modelos pesan cerca de 10 GB.
- Un micrófono y un cuarto callado.
- Un asistente de IA que te ayude a instalarlo. Sin eso también se puede, siguiendo `SKILL.md` paso a paso en la Terminal.

## Cómo instalarlo

El camino más fácil es con un agente que trabaje en la Terminal de tu Mac (Claude Code, Codex, Cursor u otro). Copia y pega esto:

    Instala en esta Mac el programa de https://github.com/titomoneysv/clon-de-voz-local
    Descárgalo en mi carpeta Descargas, lee completo su archivo SKILL.md y sigue la instalación paso a paso.
    Pregúntame qué nombre quiero ponerle al programa.
    La voz que voy a grabar es la mía.
    Comprueba cada paso antes de seguir; si uno falla, detente y dime qué pasó, sin improvisar un atajo.
    Pídeme permiso antes de descargar los modelos (unos 10 GB) y antes de instalar el servicio.
    No crees cuentas, no aceptes términos y no gastes dinero por mí.
    Al final dime qué quedó comprobado, qué no, y qué me toca hacer a mí.

Si usas Claude con skills, o un chat que no tiene acceso a tu Mac, los textos para esos casos están en [PROMPTS.md](PROMPTS.md).

Después de instalar, lo único que te toca a ti es grabar tu voz y escuchar.

![Pantalla para grabar tu voz](imagenes/grabar.png)

## Lo que no hace bien

- Es lento. Un video largo se deja trabajando de noche.
- No queda idéntico a ti. Para explicar se acerca mucho; para actuar con muchas emociones, menos.
- A veces cambia o se come una palabra. Hay que escuchar todo antes de publicar.
- Si quieres algo rápido y sin instalar nada, una aplicación de pago te conviene más.

## Qué archivos trae

| Archivo | Para qué |
|---|---|
| `SKILL.md` | Guía de instalación paso a paso y mapa del programa. La sigue tu IA o la sigues tú. |
| `PROMPTS.md` | Textos listos para copiar y pegar en tu IA. |
| `MANUAL.md` | Manual de uso. También queda dentro del programa. |
| `USO_RESPONSABLE.md` | Reglas de uso, garantía y licencias de las piezas. |
| `preparar.py` y `codigo/` | El programa. |
| `replicar-clon-de-voz.skill` | Lo mismo, empacado como skill para Claude. |

No trae voces, grabaciones ni modelos. Los modelos se descargan de sus autores durante la instalación.

## Uso responsable

Clona tu propia voz. Para la voz de otra persona necesitas su permiso por escrito. Marca tus audios como voz sintética al publicarlos. El detalle está en [USO_RESPONSABLE.md](USO_RESPONSABLE.md).

## Estado y soporte

- Probado en una sola Mac, la del autor: M1 con 8 GB. Además pasa un ensayo automático de instalación nueva, de la descarga al primer audio.
- En otras Mac puede fallar algún paso. Si te pasa, abre un reporte en la pestaña Issues con el mensaje completo del error.
- No hay soporte garantizado. Se entrega tal como está.

## Licencia

Copyright (C) 2026 Tito Money.

Este programa es software libre: puedes redistribuirlo y modificarlo bajo los términos de la Licencia Pública General de GNU, versión 3 o cualquier versión posterior. Se distribuye sin ninguna garantía. El texto completo está en [LICENSE](LICENSE).
