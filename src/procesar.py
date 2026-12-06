"""Procesamiento batch de turnos ficticios del Grupo 2 (UTN FRLP)."""

from pathlib import Path
import sys

import pandas as pd


# Funciona desde el host y desde Docker (/app/src/procesar.py).
RAIZ = Path(__file__).resolve().parent.parent
ARCHIVO_ENTRADA = RAIZ / "datos" / "turnos.csv"
DIRECTORIO_SALIDA = RAIZ / "resultados"
COLUMNAS_ESPERADAS = {
    "fecha", "especialidad", "turno_id",
    "hora_programada", "minutos_espera", "estado",
}


def limpiar_turnos(df):
    """Aplica las mismas reglas de limpieza del notebook de la Unidad 2."""
    datos = df.copy()

    for columna in ("especialidad", "estado"):
        datos[columna] = datos[columna].astype("string").str.strip().str.lower()
        datos[columna] = datos[columna].replace("", pd.NA)

    datos["hora_programada"] = datos["hora_programada"].astype("string").str.strip()
    datos["hora_programada"] = datos["hora_programada"].replace("", pd.NA)

    minutos_originales = pd.to_numeric(datos["minutos_espera"], errors="coerce")
    auditoria = {
        "especialidad faltante": int(datos["especialidad"].isna().sum()),
        "hora programada faltante": int(datos["hora_programada"].isna().sum()),
        "espera faltante original": int(minutos_originales.isna().sum()),
        "espera negativa": int(minutos_originales.lt(0).sum()),
        "estado faltante": int(datos["estado"].isna().sum()),
    }

    datos["especialidad"] = datos["especialidad"].fillna("sin_especificar")
    datos["hora_programada"] = datos["hora_programada"].fillna("no_informada")
    datos["minutos_espera"] = minutos_originales
    datos.loc[datos["minutos_espera"] < 0, "minutos_espera"] = float("nan")

    no_atendidos = datos["estado"].isin(["ausente", "cancelado"])
    datos.loc[no_atendidos, "minutos_espera"] = (
        datos.loc[no_atendidos, "minutos_espera"].fillna(0)
    )
    datos["fecha"] = pd.to_datetime(datos["fecha"], errors="coerce")
    return datos, auditoria


def generar_resumen(datos):
    """Genera el resumen por especialidad con la misma lógica del notebook."""
    conteos = datos.groupby(["especialidad", "estado"]).size().unstack(fill_value=0)
    for estado in ("atendido", "ausente", "cancelado"):
        if estado not in conteos.columns:
            conteos[estado] = 0

    conteos = conteos.rename(columns={
        "atendido": "turnos_atendidos",
        "ausente": "turnos_ausentes",
        "cancelado": "turnos_cancelados",
    })
    conteos["total_turnos"] = conteos[
        ["turnos_atendidos", "turnos_ausentes", "turnos_cancelados"]
    ].sum(axis=1)

    promedios = (
        datos.loc[datos["estado"] == "atendido"]
        .groupby("especialidad")["minutos_espera"]
        .mean()
        .rename("espera_promedio_min")
    )
    resumen = conteos.join(promedios, how="left").reset_index()
    resumen["supera_20_min"] = resumen["espera_promedio_min"] > 20
    columnas = [
        "especialidad", "total_turnos", "turnos_atendidos",
        "turnos_ausentes", "turnos_cancelados",
        "espera_promedio_min", "supera_20_min",
    ]
    resumen = resumen[columnas].sort_values(
        "espera_promedio_min", ascending=False, na_position="last"
    )
    resumen["espera_promedio_min"] = resumen["espera_promedio_min"].round(2)
    return resumen.reset_index(drop=True)


def main():
    print(f"Leyendo CSV desde: {ARCHIVO_ENTRADA}", flush=True)
    if not ARCHIVO_ENTRADA.is_file():
        raise FileNotFoundError(f"No se encontró el CSV de entrada: {ARCHIVO_ENTRADA}")

    originales = pd.read_csv(ARCHIVO_ENTRADA)
    faltantes = COLUMNAS_ESPERADAS - set(originales.columns)
    if faltantes:
        raise ValueError(f"Faltan columnas obligatorias: {sorted(faltantes)}")
    print(f"Registros leídos: {len(originales)}", flush=True)

    procesados, auditoria = limpiar_turnos(originales)
    print(f"Auditoría de inconsistencias: {auditoria}", flush=True)
    resumen = generar_resumen(procesados)

    DIRECTORIO_SALIDA.mkdir(parents=True, exist_ok=True)
    ruta_resumen = DIRECTORIO_SALIDA / "resumen_especialidades.csv"
    ruta_csv = DIRECTORIO_SALIDA / "datos_procesados.csv"
    ruta_parquet = DIRECTORIO_SALIDA / "datos_procesados.parquet"

    resumen.to_csv(ruta_resumen, index=False, encoding="utf-8-sig")
    procesados.to_csv(ruta_csv, index=False, encoding="utf-8-sig")
    procesados.to_parquet(ruta_parquet, index=False, compression="snappy")

    print("Resumen generado:\n" + resumen.to_string(index=False), flush=True)
    print(f"CSV procesado: {ruta_csv} ({ruta_csv.stat().st_size} bytes)", flush=True)
    print(f"Parquet: {ruta_parquet} ({ruta_parquet.stat().st_size} bytes)", flush=True)
    print(f"Resumen: {ruta_resumen}", flush=True)
    print("Procesamiento finalizado correctamente.", flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR de procesamiento: {exc}", file=sys.stderr, flush=True)
        sys.exit(1)
