# Pruebas del dashboard en un navegador real

`dashboard_e2e.mjs` abre `dashboard.html` en Chromium (Playwright, el de `tools/video`) con WebGL y comprueba: navegacion por todas las vistas, filtros y busqueda, pestanas de tablas y descarga CSV, planta y ficha de las cajas, el visor 3D (dibujo, vistas, clic sobre un equipo, recorrido guiado, barra de tiempo, capas), el informe completo y su indice, la busqueda global, el modo oscuro, la impresion y la version movil (menu desplegable y sin desplazamiento horizontal).

```bash
cd tools/video && npm install          # una sola vez: playwright-core, three y esbuild
cd ../..
python -m audiodesign dashboard proyectos/amplificacion_rukakura/amplificacion_rukakura.json -o salida
node tests/js/dashboard_e2e.mjs salida/dashboard.html
```

`editor_e2e.mjs` hace lo mismo con el **modo editor** (`python -m audiodesign editar copia.json --no-abrir`, copiando antes el proyecto: la prueba lo modifica): edita celdas, formularios, fichas, canales, pendientes y cables, comprueba que todo se actualiza y que deshacer y el modo solo lectura funcionan.

```bash
node tests/js/editor_e2e.mjs "http://127.0.0.1:8765/?k=CLAVE" [carpeta-de-capturas]
```

`github_e2e.mjs` prueba la **web publicada** (boton Editar con GitHub simulado): rechaza a otra cuenta y a un token sin permiso de escritura, deja entrar al propietario, y comprueba que **Guardar** envia el lote de cambios a `.ediciones/`.

```bash
node tests/js/github_e2e.mjs docs_site/index.html
```

`pytest` lo ejecuta solo (`tests/test_dashboard_browser.py`) cuando `tools/video/node_modules` existe; si no, esas pruebas se omiten.

Los textos esperados (26 canales, 10 cajas, EON510) corresponden a `proyectos/amplificacion_rukakura/amplificacion_rukakura.json`. Para otro proyecto, `tests/test_dashboard_browser.py::test_templates_without_room_geometry_load_without_errors` comprueba que una plantilla sin medidas del local (sin planta ni recorrido 3D) abre sin errores de JavaScript.
