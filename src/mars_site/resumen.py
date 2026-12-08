"""Resúmenes JSON de iluminación local por sol marciano."""

import json
import math
from pathlib import Path
from typing import Any

import spiceypy

from mars_site.kernels import cargar
from mars_site.horizonte import tapado
from mars_site.sol import ls, sol_local


SEGUNDOS_POR_SOL = 88_775.244
MUESTRAS_POR_DEFECTO = 144
SUPUESTOS = "sin atmósfera, sin relieve, horizonte geométrico"


def resumen_por_sol(
    latitud_deg: float,
    longitud_este_deg: float,
    fecha_inicio_utc: str,
    sol_desde: int,
    sol_hasta: int,
    muestras_por_sol: int = MUESTRAS_POR_DEFECTO,
    paso_soles: int = 1,
    horizonte=None,
) -> dict[str, Any]:
    """Calcula estadísticas solares para el rango semiabierto de soles indicado.

    ``fecha_inicio_utc`` fija el comienzo del sol 0 y ``sol_hasta`` no se incluye.
    La luz horizontal se promedia sobre el sol completo, también durante la noche.
    """
    if not isinstance(sol_desde, int) or not isinstance(sol_hasta, int):
        raise TypeError("sol_desde y sol_hasta deben ser enteros")
    if sol_desde < 0 or sol_hasta <= sol_desde:
        raise ValueError("el rango de soles debe ser creciente y comenzar en cero o más")
    if not isinstance(muestras_por_sol, int) or muestras_por_sol <= 0:
        raise ValueError("muestras_por_sol debe ser un entero positivo")
    if not isinstance(paso_soles, int) or paso_soles <= 0:
        raise ValueError("paso_soles debe ser un entero positivo")

    cargar()
    et_inicio = spiceypy.str2et(fecha_inicio_utc)
    paso_segundos = SEGUNDOS_POR_SOL / muestras_por_sol
    duracion_muestra_horas = paso_segundos / 3600.0
    datos: list[dict[str, Any]] = []

    for indice_sol in range(sol_desde, sol_hasta, paso_soles):
        et_sol = et_inicio + indice_sol * SEGUNDOS_POR_SOL
        luces_horizontales: list[float] = []
        muestras_con_sol = 0
        for muestra in range(muestras_por_sol):
            et = et_sol + muestra * paso_segundos
            fecha = spiceypy.et2utc(et, "ISOC", 3)
            geometria = sol_local(latitud_deg, longitud_este_deg, fecha)
            visible = (
                geometria["elevacion_grados"] > 0.0
                if horizonte is None
                else not tapado(
                    horizonte,
                    geometria["azimut_grados"],
                    geometria["elevacion_grados"],
                )
            )
            if visible:
                muestras_con_sol += 1
            luces_horizontales.append(
                geometria["irradiancia_horizontal_wm2"] if visible else 0.0
            )

        horas_sol = muestras_con_sol * duracion_muestra_horas
        datos.append(
            {
                "sol": indice_sol,
                "inicio_utc": spiceypy.et2utc(et_sol, "ISOC", 3),
                "ls_grados": ls(spiceypy.et2utc(et_sol, "ISOC", 3)),
                "horas_sol": horas_sol,
                "irradiancia_horizontal_media_wm2": math.fsum(luces_horizontales)
                / muestras_por_sol,
                "noche_polar": muestras_con_sol == 0,
                "dia_polar": muestras_con_sol == muestras_por_sol,
            }
        )

    irradiancias = [fila["irradiancia_horizontal_media_wm2"] for fila in datos]
    horas = [fila["horas_sol"] for fila in datos]
    resultado = {
        "sitio": {
            "latitud_deg": latitud_deg,
            "longitud_este_deg": longitud_este_deg,
        },
        "periodo": {
            "inicio_utc": fecha_inicio_utc,
            "sol_desde": sol_desde,
            "sol_hasta_exclusivo": sol_hasta,
            "paso_soles": paso_soles,
            "duracion_sol_s": SEGUNDOS_POR_SOL,
        },
        "muestras_por_sol": muestras_por_sol,
        "supuestos": SUPUESTOS if horizonte is None else (
            "sin atmósfera, con relieve y horizonte topográfico"
        ),
        "soles": datos,
        "resumen": {
            "cantidad_soles": len(datos),
            "irradiancia_horizontal_media_wm2": math.fsum(irradiancias) / len(irradiancias),
            "irradiancia_horizontal_min_wm2": min(irradiancias),
            "irradiancia_horizontal_max_wm2": max(irradiancias),
            "horas_sol_min": min(horas),
            "horas_sol_max": max(horas),
            "soles_sin_sol": sum(fila["noche_polar"] for fila in datos),
            "soles_dia_polar": sum(fila["dia_polar"] for fila in datos),
        },
    }
    return resultado


def guardar_json(resumen: dict[str, Any], destino: str | Path) -> None:
    """Escribe el resumen en UTF-8, con formato JSON legible."""
    ruta = Path(destino)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(
        json.dumps(resumen, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

