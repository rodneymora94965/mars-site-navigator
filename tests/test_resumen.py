"""Criterios de aceptación del resumen de iluminación por sol."""

import math
import time
from datetime import date, datetime, timezone

import spiceypy

from mars_site.kernels import cargar
from mars_site.resumen import SEGUNDOS_POR_SOL, resumen_por_sol
from mars_site.sol import ls


INICIO_ANO = "2028 MAR 12 00:00:00 UTC"
SOLES_ANO = 669
MUESTRA_CADA_TRES = 3
MUESTRAS = 144


def _diferencia_ls(valor: float, objetivo: float) -> float:
    return (valor - objetivo + 180.0) % 360.0 - 180.0


def _sol_del_cruce_ls(et_inicio: float, objetivo: float) -> float:
    anterior_et = et_inicio
    anterior_delta = _diferencia_ls(
        ls(spiceypy.et2utc(anterior_et, "ISOC", 3)), objetivo
    )
    for indice in range(1, SOLES_ANO + 1):
        actual_et = et_inicio + indice * SEGUNDOS_POR_SOL
        delta = _diferencia_ls(ls(spiceypy.et2utc(actual_et, "ISOC", 3)), objetivo)
        if anterior_delta <= 0.0 <= delta:
            bajo, alto = anterior_et, actual_et
            while alto - bajo > 0.25:
                medio = (bajo + alto) / 2.0
                diferencia = _diferencia_ls(
                    ls(spiceypy.et2utc(medio, "ISOC", 3)), objetivo
                )
                if diferencia < 0.0:
                    bajo = medio
                else:
                    alto = medio
            return ((bajo + alto) / 2.0 - et_inicio) / SEGUNDOS_POR_SOL
        anterior_et, anterior_delta = actual_et, delta
    raise AssertionError(f"No se encontró el cruce de Ls {objetivo} en el año.")


def test_noche_polar_phoenix_empieza_y_termina_en_los_l_s_de_referencia():
    cargar()
    latitud = 68.2188
    longitud = 234.2508
    umbral = -math.sin(math.radians(90.0 - latitud)) / math.sin(
        math.radians(25.19)
    )
    angulo = math.degrees(math.asin(-umbral))
    ls_inicio, ls_fin = 180.0 + angulo, 360.0 - angulo

    # La referencia T-11 fecha Ls 0 el 17 de agosto de 2028.
    et_inicio = spiceypy.str2et("2028 AUG 17 00:00:00 UTC")
    sol_inicio_teorico = _sol_del_cruce_ls(et_inicio, ls_inicio)
    sol_fin_teorico = _sol_del_cruce_ls(et_inicio, ls_fin)
    desde = math.floor(sol_inicio_teorico) - 4
    hasta = math.ceil(sol_fin_teorico) + 5
    resultado = resumen_por_sol(
        latitud,
        longitud,
        "2028 AUG 17 00:00:00 UTC",
        desde,
        hasta,
    )
    soles_sin_sol = [fila["sol"] for fila in resultado["soles"] if fila["noche_polar"]]

    assert soles_sin_sol
    assert abs(soles_sin_sol[0] - sol_inicio_teorico) < 2.0
    assert abs((soles_sin_sol[-1] + 1) - sol_fin_teorico) < 2.0


def test_regresion_con_las_clases_6_y_10():
    casos = [
        ("Gale", -4.5895, 137.4417, 178.0, 133.0, 221.0, 12.0, 12.7),
        ("Jezero", 18.4447, 77.4508, 170.0, 147.0, 192.0, 11.0, 13.7),
        ("Utopia", 25.102, 109.914, 164.0, 125.0, 189.0, 10.6, 14.2),
        ("Phoenix", 68.2188, 234.2508, 91.0, 0.0, 196.0, 0.0, 24.7),
    ]

    for sitio, lat, lon, media, minimo, maximo, horas_min, horas_max in casos:
        datos = resumen_por_sol(
            lat,
            lon,
            INICIO_ANO,
            0,
            SOLES_ANO,
            muestras_por_sol=MUESTRAS,
            paso_soles=MUESTRA_CADA_TRES,
        )["resumen"]
        assert math.isclose(
            datos["irradiancia_horizontal_media_wm2"], media, abs_tol=2.0
        ), sitio
        assert math.isclose(
            datos["irradiancia_horizontal_min_wm2"], minimo, abs_tol=2.0
        ), sitio
        assert math.isclose(
            datos["irradiancia_horizontal_max_wm2"], maximo, abs_tol=2.0
        ), sitio
        assert math.isclose(datos["horas_sol_min"], horas_min, abs_tol=0.2), sitio
        assert math.isclose(datos["horas_sol_max"], horas_max, abs_tol=0.2), sitio


def test_un_ano_de_un_sitio_cada_tres_soles_tarda_menos_de_60_segundos():
    inicio = time.perf_counter()
    resumen_por_sol(
        18.4447,
        77.4508,
        INICIO_ANO,
        0,
        SOLES_ANO,
        muestras_por_sol=MUESTRAS,
        paso_soles=MUESTRA_CADA_TRES,
    )
    assert time.perf_counter() - inicio < 60.0

