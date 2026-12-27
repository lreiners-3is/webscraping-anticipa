"""Archivo histórico de boletines públicos de Amazonas (Colombia)."""
import hashlib
import json
import re
import subprocess
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

import requests
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

INDICE = "http://ssamazonas.sytes.net/index.php/page/index/31"
MODULO = "11. Boletines epidemiológicos Amazonas"
DESDE = 2026


def categorias(html):
    pagina = BeautifulSoup(html, "html.parser").select_one(".page_text")
    if not pagina:
        raise ValueError("No se encontró el índice de boletines de Amazonas")
    anio = 0
    carpetas = {}
    for nodo in pagina.descendants:
        if nodo.name is None:
            marca = re.fullmatch(r"A[NÑ]O\s*:?\s*(20\d\d)", nodo.strip(), re.I)
            if marca:
                anio = int(marca[1])
        elif nodo.name == "a" and anio >= DESDE:
            enlace = re.fullmatch(r"https://drive\.google\.com/drive/(?:u/\d+/)?folders/([\w-]+)[/?#]?.*",
                                  nodo.get("href", "").strip())
            if not enlace:
                continue
            texto = unicodedata.normalize("NFKD", nodo.get_text(" ", strip=True))
            texto = texto.encode("ascii", "ignore").decode().lower()
            texto = re.sub(r"^boletin(?:es)?\s+(?:epidemiologicos?\s+)?(?:de\s+)?", "", texto)
            texto = re.sub(r"\b20\d\d\b", "", texto)
            nombre = re.sub("[^a-z0-9]+", "_", texto).strip("_") or enlace[1]
            carpetas[anio, enlace[1]] = nombre
    if not carpetas:
        raise ValueError("Sin carpetas de Drive desde 2026. Revisar estructura del índice")
    return carpetas


def listar(carpeta):
    # Solo lectura. No seguir accesos directos fuera de la carpeta enlazada.
    comando = ["rclone", "lsjson", "drive:", "--drive-root-folder-id", carpeta,
               "--drive-skip-shortcuts", "-R", "--files-only", "--hash", "--hash-type", "MD5",
               "--retries", "2", "--low-level-retries", "4", "--log-level", "ERROR"]
    for intento in range(3):
        try:
            return json.loads(subprocess.check_output(comando, timeout=90))
        except (subprocess.SubprocessError, ValueError) as exc:
            if intento == 2:
                raise
            print(f"[Amazonas] Reintentando listado {carpeta}: {exc}")
            time.sleep(5 * (intento + 1))


def periodo(ruta, seccion):
    # En los acumulados manda la fecha final, incluso si empiezan en diciembre.
    fechas = re.findall(r"(?<!\d)(\d\d)[./-](\d\d)[./-](\d{4}|\d{2})(?!\d)", ruta)
    compacto = re.search(r"(?<!\d)(\d\d)(\d\d)(\d\d)\.pdf$", ruta, re.I)
    if compacto:
        fechas.append(compacto.groups())
    fecha = None
    for d, m, a in fechas:
        try:
            fecha = datetime(int(a) if len(a) == 4 else 2000 + int(a), int(m), int(d)).date()
        except ValueError:
            continue
    anios = re.findall(r"(?<!\d)20\d\d(?!\d)", ruta)
    anio = fecha.year if fecha else int(anios[-1]) if anios else seccion
    sem = re.search(r"(?:\b|_)SE(?:M(?:ANA)?)?[\s._-]*(\d{1,2})(?!\d)|(\d{1,2})\s+Acum", ruta, re.I)
    semana = int(sem[1] or sem[2]) if sem else None
    return anio, semana, fecha.isoformat() if fecha else None


def descargar(sesion, archivo, destino):
    temporal = destino.with_suffix(".pdf.part")
    destino.parent.mkdir(parents=True, exist_ok=True)
    try:
        with sesion.get("https://drive.usercontent.google.com/download",
                        params={"id": archivo["ID"], "export": "download", "confirm": "t"},
                        stream=True, timeout=(15, 90)) as r:
            r.raise_for_status()
            with temporal.open("wb") as f:
                for bloque in r.iter_content(256 * 1024):
                    f.write(bloque)
        with temporal.open("rb") as f:
            if f.read(5) != b"%PDF-" or temporal.stat().st_size != archivo["Size"]:
                raise ValueError("Respuesta incompleta o distinta de un PDF")
            f.seek(0)
            if hashlib.file_digest(f, "md5").hexdigest() != archivo["Hashes"]["md5"]:
                raise ValueError("La descarga no coincide con el archivo de Drive")
        temporal.replace(destino)
    finally:
        temporal.unlink(missing_ok=True)


def ejecutar(raiz, registrar):
    raiz.mkdir(parents=True, exist_ok=True)
    indice = raiz / "inventario_boletines.json"
    inventario = json.loads(indice.read_text(encoding="utf8")) if indice.exists() else {}
    conteo = dict(nuevos=0, actualizados=0, sin_cambios=0, anteriores=0, errores=0)
    vistos = set()
    with requests.Session() as sesion:
        reintentos = Retry(total=3, backoff_factor=2, status_forcelist=[429, 500, 502, 503, 504])
        for prefijo in ("http://", "https://"):
            sesion.mount(prefijo, HTTPAdapter(max_retries=reintentos))
        respuesta = sesion.get(INDICE, timeout=(15, 60))
        respuesta.raise_for_status()
        fuentes = categorias(respuesta.content)
        for (seccion, carpeta), categoria in sorted(fuentes.items()):
            try:
                archivos = listar(carpeta)
            except (subprocess.SubprocessError, ValueError, OSError) as exc:
                print(f"[Amazonas] Error al listar {categoria}: {exc}")
                conteo["errores"] += 1
                continue
            print(f"[Amazonas] {seccion}/{categoria}: {len(archivos)} archivos")
            for item in archivos:
                if item["MimeType"] != "application/pdf" and not item["Name"].lower().endswith(".pdf"):
                    continue
                anio, semana, fecha = periodo(item["Path"], seccion)
                if anio < DESDE:
                    conteo["anteriores"] += 1
                    continue
                clave = item["ID"]
                if clave in vistos:
                    continue
                vistos.add(clave)
                previo = inventario.get(clave)
                nombre = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", item["Name"]).strip(". ")
                if not nombre.lower().endswith(".pdf"):
                    nombre += ".pdf"
                ruta = Path(str(anio), categoria, nombre)
                if previo:
                    ruta = Path(previo["archivo"])
                elif (raiz / ruta).exists():
                    ruta = ruta.with_name(f"{ruta.stem}_{clave}.pdf")
                destino = raiz / ruta
                try:
                    if not destino.resolve().is_relative_to(raiz.resolve()):
                        raise ValueError("Ruta fuera del archivo de Amazonas")
                    md5 = item["Hashes"]["md5"]
                    if previo and previo["md5"] == md5 and destino.exists() and destino.stat().st_size == item["Size"]:
                        estado = "sin_cambios"
                    else:
                        descargar(sesion, item, destino)
                        estado = "actualizados" if previo else "nuevos"
                    conteo[estado] += 1
                    inventario[clave] = dict(archivo=ruta.as_posix(), categoria=categoria, anio=anio,
                        semana=semana, fecha=fecha, ruta_origen=item["Path"], md5=md5,
                        url=f"https://drive.google.com/file/d/{clave}/view", modificado=item["ModTime"],
                        descargado=previo["descargado"] if estado == "sin_cambios" else datetime.now(timezone.utc).isoformat())
                    registrar(MODULO, categoria, ruta.as_posix(), fecha=fecha or "",
                              periodo=f"{anio} SE {semana}" if semana else str(anio), huella=md5)
                except (requests.RequestException, ValueError, KeyError, OSError) as exc:
                    print(f"[Amazonas] Error en {ruta}: {exc}")
                    conteo["errores"] += 1
            tmp = indice.with_suffix(".json.part")
            tmp.write_text(json.dumps(inventario, ensure_ascii=False, sort_keys=True, indent=2), encoding="utf8")
            tmp.replace(indice)
    resultado = dict(carpetas=len(fuentes), pdf_identificados=len(vistos), **conteo)
    print("[Amazonas]", resultado)
    if conteo["errores"] or not vistos:
        raise RuntimeError(f"Extracción de Amazonas incompleta: {resultado}")
    return resultado

