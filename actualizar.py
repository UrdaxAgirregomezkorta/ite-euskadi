"""Descarga el registro público de ITE (Euskoregite, Open Data Euskadi) y genera los datos de la web.

Uso: python actualizar.py
- Solo procesa una provincia si su archivo ha cambiado.
- Si un archivo llega roto o incompleto, conserva los datos anteriores de esa provincia.
- Guarda en web/d/novedades.json los edificios cuya situación ha cambiado.
"""
import datetime as dt, json, os, re, sys, tempfile, time, unicodedata, urllib.error, urllib.request
from pathlib import Path
import pandas as pd

BASE = os.environ.get("ITE_BASE", "https://opendata.euskadi.eus/contenidos/ds_registros/inspeccion_tecnica_edificios/opendata")
PROVINCIAS = {"araba": "Araba", "bizkaia": "Bizkaia", "gipuzkoa": "Gipuzkoa"}
SALIDA = Path(os.environ.get("ITE_SALIDA", Path(__file__).parent / "web" / "d"))
VERSION = 1            # súbelo si cambias el formato de salida: obliga a reprocesar todo
DIAS_NOVEDADES = 120
HOY = dt.date.today()
PARTES = ["cubierta", "cerramientos", "estructura", "suministro agua", "evacuación agua", "cimentación"]
ACCESO = ["Accesible vía pública", "Accesible entrada", "Accesible cada plta."]
TIPOS = ["Pol. Indus.", "Diseminado", "Calle", "Barrio", "Avenida", "Plaza", "Bajada", "Paseo", "Camino", "Grupo", "Polígono"]
COLUMNAS = ["Municipio", "Calle", "Portal", "Edificio ID", "Latitud", "Longitud", "Año construcción", "Exento", "Fecha próxima ITE",
            "ITE publicada", "ITE fecha recepción", "SUB publicada", "SUB fecha firma", "SUB Fecha publicación", "Estado",
            "Eficiencia valor global ITE", *ACCESO, *[f"{t} valor {p}" for t in ("ITE", "SUB") for p in PARTES]]


def leer(ruta, defecto):
    try:
        return json.loads(ruta.read_text("utf-8"))
    except FileNotFoundError:
        return defecto


def escribir(ruta, texto):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_suffix(".tmp")
    tmp.write_text(texto, "utf-8")
    tmp.replace(ruta)


def descargar(prov, modificado):
    """Devuelve (ruta, Last-Modified), o (None, None) si no ha cambiado."""
    cab = {"User-Agent": "ite-euskadi (reutilizacion de datos abiertos)"}
    if modificado:
        cab["If-Modified-Since"] = modificado
    for intento in range(4):
        fd, tmp = tempfile.mkstemp(suffix=".xlsx")
        try:
            with os.fdopen(fd, "wb") as f, urllib.request.urlopen(urllib.request.Request(f"{BASE}/edificios-{prov}.xlsx", headers=cab), timeout=180) as r:
                n = 0
                while b := r.read(1 << 20):
                    f.write(b)
                    n += len(b)
                esperado = r.headers.get("Content-Length")
                if esperado and int(esperado) != n:
                    raise OSError(f"descarga incompleta: {n} de {esperado} bytes")
                return Path(tmp), r.headers.get("Last-Modified")
        except (OSError, urllib.error.HTTPError) as e:
            Path(tmp).unlink(missing_ok=True)
            cod = getattr(e, "code", None)
            if cod == 304:
                return None, None
            if intento == 3 or (cod and 400 <= cod < 500 and cod != 429):
                raise
            time.sleep(float(os.environ.get("ITE_ESPERA", 15)) * 2 ** intento)


def slug(s):
    s = unicodedata.normalize("NFD", s.split(" / ")[0]).encode("ascii", "ignore").decode().lower()
    return re.sub("[^a-z0-9]+", "-", s).strip("-")


def registro(r):
    txt = lambda c: "" if pd.isna(r[c]) else str(r[c]).strip()
    def num(c, f=float):
        try:
            return f(float(txt(c)))
        except (ValueError, OverflowError):
            return 0
    calle = txt("Calle")
    eu, _, es = calle.partition("/")
    if not es:
        eu, es = "", calle
    tipo = next((t for t in TIPOS if es.startswith(t + " ")), "")
    ite, sub = txt("ITE publicada") == "Si", txt("ITE publicada") == "Si" and txt("SUB publicada") == "Si"
    anio = num("Año construcción", int)
    return [num("Edificio ID", int), tipo, eu if tipo else "", es[len(tipo):].strip(), txt("Portal"),
            anio if 1500 <= anio <= HOY.year else 0, txt("Fecha próxima ITE")[:10], txt("Estado"), int(txt("Exento") == "Si"),
            [num(f"ITE valor {p}", int) for p in PARTES] if ite else 0, [num(f"SUB valor {p}", int) for p in PARTES] if sub else 0,
            txt("ITE fecha recepción")[:10] if ite else "", txt("SUB fecha firma")[:10] if sub else "",
            txt("Eficiencia valor global ITE") if ite else "", "".join("1" if txt(c) == "Si" else "0" for c in ACCESO) if ite else "",
            round(num("Longitud")), round(num("Latitud"))]


def transformar(ruta):
    """{municipio: [registros]}, con una fila por edificio: la de su inspección más reciente."""
    d = pd.read_excel(ruta, dtype=str)
    if faltan := [c for c in COLUMNAS if c not in d.columns]:
        raise ValueError(f"el archivo ha cambiado de formato; faltan columnas: {faltan}")
    d = d.dropna(subset=["Municipio", "Calle", "Edificio ID"])
    d["_i"], d["_s"] = d["ITE publicada"].eq("Si"), d["SUB publicada"].eq("Si")
    d = d.sort_values(["_i", "ITE fecha recepción", "_s", "SUB Fecha publicación"], na_position="first", kind="stable")
    d = d.drop_duplicates("Edificio ID", keep="last").sort_values(["Municipio", "Calle", "Portal", "Edificio ID"])
    out = {}
    for r in d[COLUMNAS].to_dict("records"):
        out.setdefault(r["Municipio"].strip(), []).append(registro(r))
    return out


def suelto(r):
    """Cubierta o fachada con un defecto de grado 1 a 3 sin reparar: lo que conviene mirar cuando hay viento."""
    return bool(r[9]) and any(0 < ((r[10] and r[10][i]) or r[9][i]) < 4 for i in (0, 1))


def generar_mapa(indice, paso=500):
    """Agrupa los edificios en celdas de 500 m para el mapa de la portada y cuenta los que conviene revisar con viento."""
    celdas, tot, por_mun, viento = {}, [0, 0, 0], [], dict.fromkeys(PROVINCIAS.values(), 0)
    for k, i in enumerate(indice):
        por_mun.append([0, 0])
        for r in leer(SALIDA / f"{i[0]}.json", []):
            mal = r[7] in ("S1", "S2", "S3")
            tot[0] += 1
            tot[1] += mal
            por_mun[k][0] += 1
            por_mun[k][1] += mal
            tot[2] += r[7] in ("PE", "PC") and not r[8]
            viento[i[3]] += suelto(r)
            if 460000 < r[15] < 606000 and 4695000 < r[16] < 4815000:
                c = celdas.setdefault((r[15] // paso, r[16] // paso), [0, 0, {}])
                c[0] += 1
                c[1] += mal
                c[2][k] = c[2].get(k, 0) + 1
    lista = [[x, y, c[0], c[1], max(c[2], key=c[2].get)] for (x, y), c in sorted(celdas.items())]
    escribir(SALIDA / "mapa.json", json.dumps({"paso": paso, "total": tot, "viento": viento, "mun": por_mun, "celdas": lista}, separators=(",", ":")))


def main():
    est = leer(SALIDA / "estado.json", {"version": VERSION, "provincias": {}})
    indice = leer(SALIDA / "indice.json", [])            # [slug, municipio, nº edificios, provincia]
    novedades = leer(SALIDA / "novedades.json", [])      # [fecha, slug, id, estado antes, estado ahora, próxima antes, próxima ahora]
    misma, fallos, tocado = est.get("version") == VERSION, [], False
    for prov, nombre in PROVINCIAS.items():
        ant, ruta = est["provincias"].get(prov, {}), None
        try:
            ruta, mod = descargar(prov, ant.get("modificado") if misma else None)
            if ruta is None:
                print(f"{nombre}: sin cambios")
                continue
            datos = transformar(ruta)
            total = sum(map(len, datos.values()))
            if total < max(1000, .9 * ant.get("edificios", 0)):
                raise ValueError(f"solo llegan {total} edificios; antes había {ant.get('edificios', 0)}")
            usados = {i[0] for i in indice if i[3] != nombre}
            viejo = {r[0]: r for i in indice if i[3] == nombre for r in leer(SALIDA / f"{i[0]}.json", [])}
            nuevo_ind, n_nov = [], 0
            for mun, regs in datos.items():
                s = slug(mun)
                s = s if s not in usados else f"{s}-{prov}"
                usados.add(s)
                for r in regs:
                    v = viejo.get(r[0])
                    if v and (v[7], v[6]) != (r[7], r[6]):
                        novedades.append([HOY.isoformat(), s, r[0], v[7], r[7], v[6], r[6]])
                        n_nov += 1
                escribir(SALIDA / f"{s}.json", "[\n" + ",\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in regs) + "\n]\n")
                nuevo_ind.append([s, mun, len(regs), nombre])
            for i in indice:
                if i[3] == nombre and i[0] not in {x[0] for x in nuevo_ind}:
                    (SALIDA / f"{i[0]}.json").unlink(missing_ok=True)
            indice = [i for i in indice if i[3] != nombre] + nuevo_ind
            est["provincias"][prov] = {"edificios": total, "modificado": mod, "actualizado": HOY.isoformat()}
            tocado = True
            print(f"{nombre}: {total} edificios, {len(datos)} municipios, {n_nov} cambios")
        except Exception as e:
            fallos.append(f"{nombre}: {e}")
            print(f"ERROR {nombre}: {e}. Se conservan los datos anteriores.", file=sys.stderr)
        finally:
            if ruta:
                ruta.unlink(missing_ok=True)
    if tocado:
        lim = (HOY - dt.timedelta(days=DIAS_NOVEDADES)).isoformat()
        # si una provincia falló durante un cambio de versión, la próxima vez se vuelve a procesar todo
        est["version"] = VERSION if misma or not fallos else est.get("version")
        escribir(SALIDA / "indice.json", json.dumps(sorted(indice, key=lambda i: slug(i[1])), ensure_ascii=False, separators=(",", ":")))
        escribir(SALIDA / "novedades.json", json.dumps([n for n in novedades if n[0] >= lim], separators=(",", ":")))
        escribir(SALIDA / "estado.json", json.dumps(est, ensure_ascii=False, indent=1))
    if tocado or not (SALIDA / "mapa.json").exists():
        generar_mapa(leer(SALIDA / "indice.json", []))
    if fallos:
        Path("fallos.txt").write_text("\n".join(fallos), "utf-8")


if __name__ == "__main__":
    main()
