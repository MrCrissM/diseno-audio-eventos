# Prueba de extremo a extremo del dashboard

Ejecuta el JavaScript real de `dashboard.html` sobre un DOM simulado (jsdom): navegacion, filtros, orden, zoom, ficha de cajas y modo oscuro.

```bash
python -m audiodesign dashboard proyectos/amplificacion_rukakura/amplificacion_rukakura.json -o salida
npm install jsdom          # en cualquier carpeta; no es dependencia del proyecto
node tests/js/dashboard_e2e.js salida/dashboard.html
```

Los textos esperados (26 canales, 10 cajas, EON510) corresponden a `proyectos/amplificacion_rukakura/amplificacion_rukakura.json`.

## Humo sobre cualquier proyecto

`dashboard_smoke.js` abre uno o varios dashboards, recorre todas las vistas y falla si hay errores de JavaScript. Sirve para proyectos sin geometria del local (sin planta), como las plantillas:

```bash
python -m audiodesign dashboard templates/conferencia.json -o salida_conf
node tests/js/dashboard_smoke.js salida/dashboard.html salida_conf/dashboard.html
```
