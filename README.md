# ITE Euskadi (nombre provisional)

Consulta de la inspección técnica de edificios (ITE) de Euskadi, con informe para la junta de propietarios.

- `actualizar.py` descarga el registro de Open Data Euskadi, lo valida y genera `web/d/`.
- `.github/workflows/actualizar.yml` lo ejecuta cada día y publica `web/` en GitHub Pages.
- `web/index.html` es la página. No necesita compilación.

## Puesta en marcha
1. Settings → Pages → Source: **GitHub Actions**.
2. Actions → «Actualizar datos y web» → **Run workflow**.

## En local
    pip install -r requirements.txt
    python actualizar.py
    python -m http.server -d web

Si una descarga falla o llega incompleta, se conservan los datos anteriores y la ejecución termina en rojo, para que GitHub avise.

Datos: Euskoregite, Open Data Euskadi, licencia CC BY 4.0. Datos transformados. Proyecto independiente, no oficial.
