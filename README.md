# Inspección técnica de edificios en Euskadi

Consulta de la inspección técnica (ITE) de cada edificio de Euskadi, con informe para la junta de propietarios y revisión de cubiertas y fachadas en días de viento. En castellano y euskera.

Web: https://urdaxagirregomezkorta.github.io/ite-euskadi/

- `actualizar.py` descarga el registro de Open Data Euskadi, lo valida y genera `web/d/`.
- `.github/workflows/actualizar.yml` lo ejecuta cada día y publica `web/` en GitHub Pages.
- `web/index.html` es la página. No necesita compilación.

## Datos

- [Inspección técnica de edificios de Euskadi (Euskoregite)](https://opendata.euskadi.eus/catalogo/-/inspeccion-tecnica-de-edificios-de-euskadi-euskoregite/), de Open Data Euskadi, licencia CC BY 4.0. Datos transformados.
- [Predicción meteorológica actual, por comarcas (Euskalmet)](https://opendata.euskadi.eus/catalogo/-/prediccion-meteorologica-actual/), de Open Data Euskadi, licencia CC BY. La página la lee en el momento de la consulta y no necesita clave. Si no responde, todo lo demás funciona igual.

Dos avisos sobre el registro:

- Cuando un edificio no tiene ninguna inspección, su «próxima ITE» es el año de construcción más 51. Un edificio de 1600 figura con fecha de 1651. La web no muestra las fechas anteriores a 2013 y explica la situación con palabras.
- El registro no distingue las casas unifamiliares sin fachada a la vía pública, que solo presentan la ITE si el ayuntamiento la pide (Decreto 117/2018, artículo 11).

## Puesta en marcha
1. Settings → Pages → Source: **GitHub Actions**.
2. Actions → «Actualizar datos y web» → **Run workflow**.

## En local
    pip install -r requirements.txt
    python actualizar.py
    python -m http.server -d web

Si una descarga falla o llega incompleta, se conservan los datos anteriores y la ejecución termina en rojo, para que GitHub avise.

Tipografías Source Sans 3 y Source Serif 4, con licencia SIL OFL, y mapas con Leaflet y OpenStreetMap. Proyecto independiente, no oficial.
