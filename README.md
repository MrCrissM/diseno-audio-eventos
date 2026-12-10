# diseno-audio-eventos

Herramienta en Python (sin dependencias) para disenar y validar proyectos de audio, amplificacion e instrumentacion de **conciertos** y **conferencias**.

Un proyecto es un archivo JSON (ver `templates/`). La herramienta valida el diseno con reglas del sector, resuelve los equipos contra un **catalogo** y genera la documentacion tecnica, el cableado y la lista de material.

## Uso

```bash
cd src
python -m audiodesign new concierto mi_evento.json     # o: conferencia
python -m audiodesign check mi_evento.json             # reglas: OK / AVISO / ERROR
python -m audiodesign delays mi_evento.json            # retardos torres, fills, subs
python -m audiodesign report mi_evento.json -o salida  # informe, cableado, BOM, input list, patch, stage plot
```

Calculadoras rapidas:

```bash
python -m audiodesign calc spl --sens 98 --watts 600 --dist 30 --n 8
python -m audiodesign calc potencia --spl 100 --sens 98 --dist 30 --headroom 8 --n 8
python -m audiodesign calc delay --dist 60 --temp 22
python -m audiodesign calc pagnag --d0 6 --d1 4 --d2 3 --d3 2 --d4 0.4 --nom 3
python -m audiodesign calc rt60 --volumen 600 --absorcion 130
```

## Catalogo de equipos

14 categorias en `src/audiodesign/data/*.json`: microfonos, DI, inalambricos, consolas, stageboxes, procesadores, altavoces, amplificadores, IEM, cables, conectores, redes, stands y energia.

En el proyecto se referencia un equipo por su id y se heredan sus datos; **lo que el proyecto escribe siempre gana**:

```json
"consola":        {"ref": "yamaha-cl5"},
"amplificadores": [{"id": "AMP-MAIN", "ref": "crown-xti-4002", "cantidad": 2}],
"altavoces":      [{"id": "MAIN-L", "ref": "jbl-srx835p", "cantidad": 4}],
"entradas":       [{"ch": 1, "fuente": "Voz", "microfono_ref": "shure-sm58"},
                   {"ch": 2, "fuente": "Bajo", "di_ref": "radial-jdi"}]
```

```bash
python -m audiodesign catalogo listar [categoria]
python -m audiodesign catalogo buscar sm58 [-c microfonos]
python -m audiodesign catalogo ver microfonos shure-sm58
python -m audiodesign catalogo validar
python -m audiodesign catalogo estado
python -m audiodesign catalogo importar microfonos nuevos.csv --fuente-url https://... --fecha 2026-02-12 [--actualizar] [--simular]
```

### Fiabilidad de los datos

Los datos del catalogo son **orientativos** y no sustituyen a la hoja de datos del fabricante. Cada item tiene un estado:

| Estado | Significado |
|---|---|
| `verificado` | tiene `fuente_url` y `fecha_verificacion` |
| `a_verificar` | marcado con `"verificar": true`: cifra recordada, contrastar antes de especificar |
| `orientativo` | resto (clases genericas de diseno y datos de uso comun) |

Para verificar equipos se importa un CSV/JSON con los datos de la hoja del fabricante indicando `--fuente-url` y `--fecha`, con `--actualizar` para sobrescribir. `catalogo estado` muestra cuantos quedan por verificar.

## Proyectos con topologia propia

Ademas de las secciones basicas (`meta`, `recinto`, `consola`, `stagebox`, `entradas`, `amplificadores`, `altavoces`, `energia`), un proyecto puede declarar:

| Campo | Para que sirve |
|---|---|
| `dsp: false` | no hay procesador de sistema: las cajas salen de las salidas del stagebox |
| `consolas_extra` | consolas adicionales (p. ej. una X32 Compact para transmision), con `ref` del catalogo |
| `stageboxes_extra` | stageboxes adicionales en cascada (p. ej. SD8 para bateria); las entradas se asignan con `"stagebox": "SD8"` y `stagebox_in` |
| `altavoces[].alimentado_desde` | id de la caja anterior: se conecta por el THRU XLR en serie |
| `altavoces[].autoamplificado` | caja activa (se hereda del catalogo); su consumo cuenta en la regla de energia |
| `iem` con `"tipo": "cableado"` | retornos por amplificador de auriculares: `amplificador`, `amplificador_ref`, `cantidad_amplificadores`, `amplificadores_individuales`, `mezclas`; avisa si faltan canales |
| `ups` | lista de UPS (con `ref` del catalogo) |
| `accesorios` | material suelto que debe aparecer en la BOM (`modelo`, `cantidad`, `notas`), p. ej. una fuente de alimentacion |
| `recinto.ancho_m`, `recinto.fondo_m` | dimensiones del local; avisa si la esquina mas lejana excede la distancia declarada y no hay out fills |
| `recinto.distancia_min_audiencia_m` | audiencia cercana a las cajas: avisa con el SPL maximo del fabricante |
| `recinto.escenario`, `pulpito_m`, `zona_musicos`, `foh_m` | geometria para la planta: `escenario` y `zona_musicos` como `{x_m, y_m, ancho_m, fondo_m}`; `pulpito_m` y `foh_m` como `[x, y]` en metros (origen en la esquina de la pared del escenario, x de izquierda a derecha vista desde FOH) |
| `altavoces[].pos_m` | posicion `[x, y]` en metros de cada caja en la planta |
| `altavoces[].distancia_a_principal_m` | para out/side/front fills y torres: alimenta `delays` y avisa si la caja esta en cadena THRU y no puede retrasarse sola |
| `enlaces` | conexiones manuales: `origen`, `destino`, `cable` (id del catalogo), `longitud_m`, `vista` (`senal`/`red`/`potencia`), `fisico` |
| `pendientes` | lista de datos por confirmar; se imprime al final del informe |

Con `red_audio.protocolo = "AES50"` se comprueba que las entradas de todas las stageboxes en cascada no superen los 48 canales del enlace. Sin DSP, tambien se cuentan las salidas del stagebox (cadenas de cajas activas, entradas de ampli y mezclas IEM) frente a las que ofrece su modelo. La cobertura de los main suma todas las cajas `main` con el SPL maximo del fabricante cuando el catalogo lo incluye.

Ejemplo completo: `proyectos/amplificacion_rukakura/amplificacion_rukakura.json`, con todas sus salidas (informe, dashboard, vídeo...) en la misma carpeta `proyectos/amplificacion_rukakura/`.

## Dashboard interactivo

```bash
python -m audiodesign dashboard proyectos/amplificacion_rukakura/amplificacion_rukakura.json -o proyectos/amplificacion_rukakura --abrir
```

Genera `dashboard.html` (tambien lo incluye `report`): **un solo archivo, sin internet ni instalacion, con todo el proyecto dentro**. Menu lateral agrupado, buscador global (`Ctrl K` o `/`: canales, altavoces, hallazgos y vistas), modo claro y oscuro (sigue al sistema), y se adapta al movil (menu desplegable, gestos de zoom en los planos).

| Vista | Que contiene |
|---|---|
| Resumen | estado del diseno (errores y avisos), capacidad de salidas, IEM, AES50 y consola como medidores, lo mas importante y las cifras del sistema |
| **Recorrido 3D** | la sala en 3D dentro del propio dashboard (ver abajo) |
| Hallazgos, Pendientes | filtro por nivel y busqueda |
| Planta, Escenario (detalle), Stage plot, Diagrama de bloques, Conexionado, Red, Electrica | diagramas con zoom, desplazamiento y gestos tactiles; en la planta, un clic en una caja muestra su ficha y el boton **Ver en 3D** la enseña en el visor |
| Tablas | input list, patch, altavoces, retardos, cables y BOM en pestanas, con buscador, orden por columna y **descarga en CSV** de lo filtrado |
| Equipos | estado de los datos de cada equipo (verificado / a verificar / orientativo) con su fuente |
| **Informe completo** | el informe entero (resumen, hallazgos, planos, tablas, BOM, estado de los datos y pendientes) como documento, con indice lateral; **Imprimir** lo guarda como PDF |
| Videos y descargas | los MP4 narrados y los archivos (informe, stage plot, BOM) si estan junto al dashboard |

### Recorrido 3D interactivo

Se abre con la primera visita a la vista (no consume nada antes). Funciona con raton, tacto y teclado:

- **Explorar**: arrastrar para girar, rueda o pellizco para acercar, clic derecho para desplazar. Clic (o toque) sobre un altavoz, la consola, el escenario, las UPS, etc. abre su ficha con los datos del proyecto y su estado de verificacion; **Centrar la camara** y **Ver en la planta** llevan al equipo.
- **Vistas** predefinidas (aerea, escenario, musicos, pulpito, consola FOH, red...), lista de **equipos** y **capas** (etiquetas, publico, paredes, cables THRU, enlace de red).
- **Recorrido guiado**: reproduce la camara con subtitulos por capitulos; se puede saltar de capitulo, mover la barra de tiempo, soltar la camara en cualquier momento (**Volver a la camara guiada**) y activar **Leer en voz alta** (voz del navegador).

Necesita Node.js y `tools/video` instalado (`npm install`) para empaquetar three.js al generar el dashboard; sin ellos el dashboard se genera igual, sin esa vista. `--sin-3d` lo omite a proposito (el archivo pasa de ~0,9 MB a ~0,3 MB). Si el navegador no tiene WebGL, la vista lo explica y el resto sigue funcionando.

El JavaScript vive en `src/audiodesign/assets/` (`dashboard.js`, `tour3d.js` y `world3d.js`, la escena que comparten el visor y el video). La prueba en navegador real (Chromium con WebGL) es `tests/js/dashboard_e2e.mjs`; ver `tests/js/README.md`.

## Editar los datos desde el dashboard (modo editor)

```bash
python -m audiodesign editar proyectos/amplificacion_rukakura/amplificacion_rukakura.json
```

Tambien puedes hacer doble clic en `Editar.bat` (Windows): abre el editor sobre el proyecto de `proyectos/` y el navegador. Se abre en solo lectura: el boton **Editar** de la barra superior activa la edicion. **Solo funciona en tu equipo**: el servidor escucha unicamente en `127.0.0.1` y exige una clave que va en el enlace que muestra la terminal. Se cierra con `Ctrl+C`.

| Donde | Que se puede cambiar |
|---|---|
| Tablas > Input list y Patch list | fuente, microfono o DI (con sugerencias del catalogo), tipo, 48 V, stagebox, entrada y notas; **Agregar canal** y **Quitar** |
| Tablas > Altavoces | id, funcion, modelo, cantidad, cadena THRU y **posicion X/Y**; **Agregar altavoz**, **Quitar** y **Mas datos** (modelo del catalogo, distancia, cable, notas, cifras si no hay catalogo) |
| Tablas > Retardos y Cables | distancia de cada caja y longitud de cada cable (se guarda en el campo de donde sale esa longitud) |
| Datos del proyecto | nombre, version, fecha, audiencia, medidas del local, posiciones del escenario, pulpito, consola y musicos, nombres de consola y stagebox, red y retornos, descripcion |
| Pendientes | editar, **Agregar pendiente** y **Resuelto** |
| Equipamiento | agregar, cambiar y quitar amplificadores, consolas y stageboxes adicionales, UPS, accesorios y conexiones manuales |
| Titulos, nombres y descripciones | **doble clic** sobre cualquier titulo, apartado del menu o del informe, nombre del proyecto o descripcion; el original se puede restaurar |
| Diagramas | en la planta, **arrastra** altavoces, escenario, zona de musicos, pulpito y consola; en los diagramas de conexionado, **clic en un cable** (tipo, longitud, unidades, nota, ocultar) o **en un bloque** (nombre o modelo del equipo) |
| Planta y recorrido 3D | la ficha de cada equipo tiene **Editar** / **Editar datos**; para consola, escenario o pulpito lleva a sus medidas |

- Los cambios se acumulan y se guardan juntos con **Guardar** (`Ctrl S`); cada casilla cambiada se marca. **Descartar** vuelve a lo guardado.
- Al guardar, el proyecto se valida (tipos, canales o ids duplicados, cadena THRU sin lazos, que los calculos sigan funcionando) y, si algo falla, se explica el motivo y no se guarda nada.
- Se actualiza todo a la vez porque tablas, planos, informe, 3D y comprobaciones se calculan del mismo JSON. **Deshacer** revierte el ultimo cambio guardado (hasta 50 en la sesion).
- Solo se escribe en el JSON lo que cambias: los datos del catalogo no se copian dentro y, por eso, las cifras de un modelo del catalogo (SPL, potencia) no se editan a mano; se cambia el modelo del catalogo. El formato del archivo (sangria y saltos de linea) se conserva y la primera vez se guarda una copia en `<proyecto>.json.bak`.
- **Editando / Solo lectura** (barra superior) deja ver el dashboard tal como lo vera quien lo reciba.
- **Publicar** regenera los documentos y el sitio y hace `git commit` y `git push` (hace falta que la carpeta sea un repositorio con `origin`); GitHub Pages actualiza la web en 1 o 2 minutos. Los videos MP4 no se regeneran solos: se vuelven a crear con `video` (el dialogo avisa si estan desactualizados).

Opciones: `--puerto`, `--sitio` (carpeta del sitio, por defecto `docs_site`), `--sin-3d` y `--no-abrir`. Las cifras y los nombres que no estan en estas pantallas (amplificadores, UPS, enlaces manuales) se siguen editando en el JSON.

### Boton Editar en la web publicada

La web publicada tiene el mismo boton **Editar**, pero solo el propietario del repositorio puede usarlo. Al pulsarlo pide un token de GitHub; la pagina comprueba que es del propietario y que puede escribir, y solo entonces activa la edicion. Quien no tiene ese token solo ve la web.

1. En GitHub: Settings > Developer settings > Fine-grained tokens > solo este repositorio > permiso **Contents: Read and write**.
2. En la web publicada pulsa **Editar**, pega el token (opcionalmente "Recordar en este equipo") y edita igual que en el editor local.
3. **Guardar** envia los cambios como un archivo en `.ediciones/` del repositorio. El workflow `Aplicar ediciones` (`.github/workflows/ediciones.yml`) los aplica al proyecto, regenera documentos y sitio y publica en 2 o 3 minutos. Recarga la pagina entonces.

La proteccion real esta en GitHub, no en la pagina: el workflow solo corre si el cambio lo subio el propietario (`github.actor == github.repository_owner`), y sin permiso de escritura nadie puede subir nada. Los lotes invalidos no se aplican: quedan en `.ediciones/rechazadas/` con el motivo. Cierra la sesion con **Salir**. Los videos MP4 no se regeneran solos.

Para actualizar la web con esta funcion la primera vez: `python -m audiodesign publicar proyectos/amplificacion_rukakura/amplificacion_rukakura.json` y subir `docs_site/`.

## Video explicativo (con narración)

```bash
python -m audiodesign video proyectos/amplificacion_rukakura/amplificacion_rukakura.json -o proyectos/amplificacion_rukakura                 # MP4 1920x1080 con voz
python -m audiodesign video proyectos/amplificacion_rukakura/amplificacion_rukakura.json -o proyectos/amplificacion_rukakura --sin-voz       # sin narración (64 s)
python -m audiodesign video x --listar-voces                                          # voces disponibles (todos los motores)
python -m audiodesign video proyectos/amplificacion_rukakura/amplificacion_rukakura.json -o proyectos/amplificacion_rukakura --voz em_alex     # otra voz
python -m audiodesign video proyectos/amplificacion_rukakura/amplificacion_rukakura.json -o proyectos/amplificacion_rukakura --motor windows --voz Laura --ritmo 1.15
python -m audiodesign video proyectos/amplificacion_rukakura/amplificacion_rukakura.json -o proyectos/amplificacion_rukakura --solo-html       # solo video.html (sin voz)
python -m audiodesign video proyectos/amplificacion_rukakura/amplificacion_rukakura.json -o proyectos/amplificacion_rukakura --escala 1 --fotogramas 5,20,40   # PNG sueltos
```

Genera un video a partir de los datos del proyecto: portada, planta del local, escenario en detalle (zona de músicos, púlpito, cajas y cadena THRU), conexionado de señal que se dibuja capa a capa, red de audio y alimentación, capacidad del sistema y resumen de hallazgos y pendientes. Los subtítulos y la locución se redactan desde los datos (canales, protocolo, mezclas...), así que al cambiar el JSON el video se regenera. La planta y el detalle muestran siempre el aviso de posiciones estimadas.

**Narración local, con dos motores.** Nada se envía a la nube ni hace falta cuenta.

| Motor | Voces | Calidad | Instalación |
|---|---|---|---|
| `kokoro` (por defecto si está instalado) | `ef_dora` (mujer), `em_alex`, `em_santa` (hombres) | neuronal: bastante más natural | `python tools/tts/instalar.py` (≈120 MB: entorno aislado, `kokoro-onnx` y el modelo, desde PyPI y GitHub) |
| `windows` | Laura, Helena, Pablo | sintética, del motor clásico de Windows | ya viene con el sistema |

**Licencias:** `kokoro-onnx` es MIT (verificado en su repositorio). Sus dependencias `phonemizer` (verificado) y el espeak-ng que incluye `espeakng-loader` (no verificado) son GPL-3.0: se ejecutan como una herramienta aparte, en un proceso y entorno propios, y el audio generado no queda afectado; la licencia solo importaría si redistribuyeras `tools/tts`. La licencia del modelo Kokoro (Apache-2.0 según recuerdo) no pude confirmarla porque Hugging Face está bloqueado: revísala antes de un uso comercial. Se instala en `tools/tts/.venv`, sin tocar el Python del sistema. No se usa Piper ni voces de Hugging Face porque el proxy corporativo las bloquea. Si Kokoro no está instalado se usa Windows; con `--motor` o `--voz` explícitos no hay cambio silencioso: si no están disponibles el comando falla y lo explica. El ritmo por defecto es 1,0 con Kokoro y 1,15 con Windows.

Cada frase se sintetiza por separado, se recorta su silencio y se normaliza su volumen. Después cada escena se alarga lo que dure su locución (la animación se estira hasta 1,8 veces para que los subtítulos sigan a lo que se dibuja), de modo que con voz el video dura más que sin ella (unos 130 s frente a 64 s). Los audios sintetizados se guardan en caché en `narracion/`, así que repetir un render con la misma voz es mucho más rápido. También se guardan `narracion.wav` y `guion_narracion.txt` (qué se dice y en qué segundo). Si no hay ninguna voz disponible el video se genera sin narración y avisa.

En la locución las siglas se dicen con palabras claras cuando es posible («salida de paso», «sistemas de alimentación ininterrumpida») y se deletrean cuando no («equis 32», «a e ese 50»). La voz suena mejor con tildes: los textos del video las restituyen en palabras conocidas de los datos (`señal`, `púlpito`, `batería`...), pero las etiquetas dentro de los diagramas siguen como están en el JSON.

`video.html` es la misma pieza para verla en el navegador, con controles y barra de tiempo; no reproduce la voz.

**Requisitos del render a MP4:** Node.js, `ffmpeg` (`winget install Gyan.FFmpeg`), las dependencias de `tools/video` (`cd tools/video && npm install`, instala solo `playwright-core`) y, para la voz neuronal, `python tools/tts/instalar.py`. La voz de Windows además necesita Windows PowerShell. Usa el Chromium que ya tenga Playwright en `ms-playwright`. Cada fotograma es una función pura del tiempo, así que el resultado visual es idéntico en cada ejecución.

Para que aparezcan los grupos de músicos, marca los canales con `entradas[].grupo` (por ejemplo `Voces`, `Guitarras`, `Bateria`; `Oradores` se excluye de la zona de músicos). Las cajas se colocan con `altavoces[].pos_m` y la geometría con `recinto.escenario`, `zona_musicos`, `pulpito_m` y `foh_m`.

## Recorrido 3D

```bash
python -m audiodesign video proyectos/amplificacion_rukakura/amplificacion_rukakura.json -o proyectos/amplificacion_rukakura --3d              # video_3d.mp4 con voz
python -m audiodesign video proyectos/amplificacion_rukakura/amplificacion_rukakura.json -o proyectos/amplificacion_rukakura --3d --sin-voz
python -m audiodesign video proyectos/amplificacion_rukakura/amplificacion_rukakura.json -o proyectos/amplificacion_rukakura --3d --solo-html   # video_3d.html para verlo en el navegador
python -m audiodesign video proyectos/amplificacion_rukakura/amplificacion_rukakura.json -o salida --3d --escala 1 --fotogramas 5,27,47      # PNG sueltos para revisar
python -m audiodesign video proyectos/amplificacion_rukakura/amplificacion_rukakura.json -o proyectos/amplificacion_rukakura --3d --gpu      # usa la GPU del equipo
```

Segundo vídeo, aparte del 2D: una cámara recorre la sala en 3D al ritmo de la narración. Cada frase de la locución lleva un plano: vista aérea del local, escenario y músicos, púlpito, las cajas (con su potencia, nivel máximo y la cadena THRU dibujándose caja a caja), los extremos, la consola, el enlace de red y los UPS. El equipo que se explica se resalta con una etiqueta. Se genera `video_3d.mp4`, `video_3d.html`, `guion_narracion_3d.txt` y `narracion_3d.wav`; el vídeo 2D no se toca.

Todo sale de los datos del proyecto: la sala (`recinto.ancho_m`, `fondo_m`), el escenario, el púlpito, la consola, las cajas (`altavoces[].pos_m`), los grupos de músicos (`entradas[].grupo`) y las cifras de cada equipo del catálogo. Si cambias el JSON, el recorrido y la locución cambian con él.

**Lo que es estimado, y el vídeo lo dice:** los equipos son formas simples, no modelos reales. Las medidas de las cajas salen del fabricante cuando el catálogo las tiene (EON510, EON615 y EON612) y son estimadas en el resto; la altura del techo y las de las cajas sobre su pie son valores típicos; la audiencia son 1000 fichas repartidas por la sala y los músicos son figuras agrupadas por canal, no posiciones individuales.

**Cómo funciona.** `three.js` dibuja la escena en el Chromium de Playwright, con WebGL por software (SwiftShader) o con la GPU (`--gpu`). Igual que en el vídeo 2D, cada fotograma es una función pura del tiempo. `esbuild` empaqueta `three.js` en un solo archivo (`tools/video/dist/`, se genera solo). Requiere lo mismo que el vídeo 2D más `three` y `esbuild`, que ya van en `tools/video/package.json` (`cd tools/video && npm install`). La voz es la misma (`--voz`, `--motor`, `--ritmo`) y la locución dice potencias, niveles y pesos con unidades («500 vatios», «127 decibelios»).

## Publicar online gratis (GitHub Pages)

```bash
cd src
python -m audiodesign publicar ../proyectos/amplificacion_rukakura/amplificacion_rukakura.json -o ../docs_site            # dashboard + MP4 (~55 MB)
python -m audiodesign publicar ../proyectos/amplificacion_rukakura/amplificacion_rukakura.json -o ../docs_site --sin-mp4  # solo el dashboard (~1,5 MB)
```

Genera `docs_site/` con `index.html` (**el dashboard completo es la portada**: informe, recorrido 3D interactivo, planos y tablas), `informe.html` (documento independiente), el stage plot, el BOM y los MP4 si ya existen (el comando no los renderiza: usa `video` antes). `dashboard.html` queda como redireccion para los enlaces antiguos. Con `--sin-3d` no se incluye el recorrido 3D (no necesita Node.js). Todo es estatico, sin servidor ni cuenta de pago. Al cambiar el JSON, vuelve a ejecutar el comando.

Pasos, una sola vez:
1. Crear un repositorio **publico** en GitHub (los privados no tienen Pages en el plan gratuito) y subir el proyecto: `git init`, `git add .`, `git commit`, `git remote add origin ...`, `git push -u origin main`.
2. En el repositorio: Settings > Pages > Source: **GitHub Actions**. El workflow `.github/workflows/pages.yml` publica la carpeta `docs_site/` en cada push que la modifique.
3. El enlace queda en `https://<usuario>.github.io/<repositorio>/`.

Limites gratuitos: sitio de hasta 1 GB, unos 100 GB de trafico al mes, archivos de hasta 100 MB en git. Es publico para cualquiera con el enlace: no subas datos confidenciales (nombres de clientes, precios, ubicaciones). Si necesitas privacidad, una alternativa gratuita es Cloudflare Pages con Cloudflare Access.

## Salidas de `report`
- **`dashboard.html`**: todo el proyecto en una vista interactiva, con informe completo y recorrido 3D (ver arriba).
- `video.html` / `video.mp4` (+ `narracion.wav`, `guion_narracion.txt`): solo con el comando `video` (ver arriba).
- `video_3d.html` / `video_3d.mp4` (+ `narracion_3d.wav`, `guion_narracion_3d.txt`): con `video --3d`.
- **`informe.html`**: informe completo en un solo archivo, sin internet ni JavaScript (se abre con doble clic): resumen, hallazgos, planta del local, diagrama de bloques, conexionado de senal, red, electrica, stage plot, retardos, tablas, BOM, estado de los datos de cada equipo y pendientes. Los diagramas se dibujan como SVG propio.
- `informe.md`: hallazgos, diagrama de bloques, cableado, red, electrica, retardos, input list, patch list, lista de cables.
- `cableado_senal.md`, `cableado_red.md`, `cableado_potencia.md`: diagramas Mermaid por vista.
- `lista_cables.md`: cada tramo con cable, conectores, longitud y avisos (p. ej. longitud sobre el maximo recomendado).
- `bom.csv`: lista de material (micros, DI, soportes, consola, stagebox, amplis, altavoces y cables con metros totales).
- `input_list.md`, `patch_list.md`, `diagrama_bloques.md`, `stage_plot.svg`.

## Estructura
- `src/audiodesign/acoustics.py`: formulas (SPL, delay, PAG/NAG, RT60, 70V, cable, energia).
- `src/audiodesign/rules.py`: reglas de diseno por tipo de evento.
- `src/audiodesign/model.py`: carga y validacion del JSON.
- `src/audiodesign/catalog.py`: catalogo (carga, busqueda, validacion, referencias, importacion).
- `src/audiodesign/cabling.py`: conexiones, diagramas de cableado y BOM.
- `src/audiodesign/reports.py`: generacion de documentos.
- `src/audiodesign/video3d.py`, `video3d_script.py`: guion y camara del recorrido 3D; `assets/world3d.js` (escena compartida), `scene3d.js` (video) y `tour3d.js` (visor interactivo del dashboard).
- `src/audiodesign/dashboard.py`, `html_report.py`, `site.py`: dashboard, informe (por secciones reutilizables) y sitio publicable.
- `src/audiodesign/editor.py`: modo editor local (operaciones validadas sobre el JSON, servidor en 127.0.0.1, deshacer y publicar).
- `src/audiodesign/narration.py` y `tools/tts/`: narracion local (voces de Windows y Kokoro).
- `docs/buenas_practicas.md`: base de conocimiento.
- `ejemplo_salida_concierto/`: ejemplo generado.

## Tests
```bash
pip install pytest
python -m pytest
```
Las pruebas en navegador (`tests/test_dashboard_browser.py`) usan el Chromium de `tools/video` y se omiten si no esta instalado.
