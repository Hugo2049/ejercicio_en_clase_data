"""
Descarga los .zip de importacion de vehiculos del Portal SAT (2025 completo
y lo transcurrido de 2026), los descomprime en la carpeta 'Datos' y unifica
todos los archivos de texto en un solo dataset guardado como .csv.
"""
import io
import time
import warnings
import zipfile
from pathlib import Path

import pandas as pd
import requests

BASE_DIR = Path(__file__).resolve().parent
DATOS_DIR = BASE_DIR / "Datos"
OUTPUT_CSV = BASE_DIR / "importacion_vehiculos_2025_2026.csv"

BASE_URL = "https://portal.sat.gob.gt/portal/descarga/5030/importacion-de-vehiculos/{id}/{slug}.zip"
HEADERS = {"User-Agent": "Mozilla/5.0"}
INTENTOS = 3

# (anio, mes, nombre del mes, id del archivo, slug) tomados del listado del Portal SAT
ARCHIVOS = [
    (2025, 1, "enero", 84293, "importacion_de_vehiculos_2025_enero"),
    (2025, 2, "febrero", 85486, "importacion_de_vehiculos_2025_febrero"),
    (2025, 3, "marzo", 85782, "importacion_de_vehiculos_2025_marzo"),
    (2025, 4, "abril", 86197, "importacion_de_vehiculos_2025_abril"),
    (2025, 5, "mayo", 87242, "importacion_de_vehiculos_2025_mayo"),
    (2025, 6, "junio", 88664, "importacion_de_vehiculos_2025_junio"),
    (2025, 7, "julio", 89721, "importacion_de_vehiculos_2025_julio"),
    (2025, 8, "agosto", 90410, "importacion_de_vehiculos_2025_agosto"),
    (2025, 9, "septiembre", 90819, "importacion_de_vehiculos_2025_septiembre"),
    (2025, 10, "octubre", 91306, "importacion_de_vehiculos_2025_octubre"),
    (2025, 11, "noviembre", 91804, "importacion_de_vehiculos_2025_noviembre"),
    (2025, 12, "diciembre", 92286, "importacion_de_vehiculos_2025_diciembre"),
    (2026, 1, "enero", 92970, "importacion_de_vehiculos_2026_enero"),
    (2026, 2, "febrero", 93616, "importacion_de_vehiculos_2026_febrero"),
    (2026, 3, "marzo", 94099, "importacion_de_vehiculos_2026_marzo"),
    (2026, 4, "abril", 94735, "importacion_de_vehiculos_2026_abril"),
    (2026, 5, "mayo", 95111, "importacion_de_vehiculos_2026_mayo"),
    (2026, 6, "junio", 95529, "importacion_de_vehiculos_2026_junio"),
]


def descargar_y_descomprimir(anio, mes, mes_nombre, file_id, slug):
    carpeta_mes = DATOS_DIR / str(anio) / f"{mes:02d}_{mes_nombre}"

    if any(carpeta_mes.glob("*.txt")):
        print(f"  {anio}-{mes:02d} ({mes_nombre}): ya estaba descargado, se omite.")
        return carpeta_mes

    url = BASE_URL.format(id=file_id, slug=slug)
    ultimo_error = None
    for intento in range(1, INTENTOS + 1):
        try:
            resp = requests.get(url, headers=HEADERS, timeout=60)
            resp.raise_for_status()
            break
        except requests.RequestException as err:
            ultimo_error = err
            print(f"    intento {intento}/{INTENTOS} fallo ({err}), reintentando...")
            time.sleep(2)
    else:
        raise RuntimeError(f"No se pudo descargar {url}") from ultimo_error

    carpeta_mes.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
        zf.extractall(carpeta_mes)

    print(f"  {anio}-{mes:02d} ({mes_nombre}): descargado y descomprimido ({len(resp.content) / 1024:.0f} KB).")
    return carpeta_mes


def leer_mes(carpeta_mes, anio, mes):
    partes = []
    for txt in sorted(carpeta_mes.glob("*.txt")):
        # Algunos archivos del SAT traen filas mal formadas (un pipe "|" de mas
        # dentro de un campo de texto libre); se omiten y se reportan.
        with warnings.catch_warnings(record=True) as capturadas:
            warnings.simplefilter("always")
            df = pd.read_csv(
                txt, sep="|", encoding="ISO-8859-1", index_col=False, on_bad_lines="warn"
            )
        omitidas = sum(1 for w in capturadas if "Skipping line" in str(w.message))
        if omitidas:
            print(f"    aviso: se omitieron {omitidas} filas mal formadas en {txt.name}")
        df.columns = df.columns.str.strip()
        partes.append(df)

    df_mes = pd.concat(partes, ignore_index=True)
    df_mes.insert(0, "anio_reporte", anio)
    df_mes.insert(1, "mes_reporte", mes)
    return df_mes


def main():
    DATOS_DIR.mkdir(exist_ok=True)
    print(f"Descargando {len(ARCHIVOS)} archivos del Portal SAT...")

    dataframes = []
    for anio, mes, mes_nombre, file_id, slug in ARCHIVOS:
        carpeta_mes = descargar_y_descomprimir(anio, mes, mes_nombre, file_id, slug)
        dataframes.append(leer_mes(carpeta_mes, anio, mes))
        time.sleep(0.5)

    df_final = pd.concat(dataframes, ignore_index=True)
    df_final["Fecha de la Poliza"] = pd.to_datetime(
        df_final["Fecha de la Poliza"], format="%d/%m/%Y", errors="coerce"
    )

    df_final.to_csv(OUTPUT_CSV, index=False, encoding="utf-8-sig")

    print(f"\nDataset unificado: {df_final.shape[0]:,} filas x {df_final.shape[1]} columnas")
    print(f"Guardado en: {OUTPUT_CSV}")


if __name__ == "__main__":
    main()
