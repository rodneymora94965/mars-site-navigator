"""Pruebas del modelo de polvo de Appelbaum y Flood."""

import csv
import math
from datetime import date
from pathlib import Path

import spiceypy

from mars_site.kernels import cargar
from mars_site.polvo import (
    _componentes,
    directa_horizontal,
    factor_neto,
    insolacion_diaria,
    luz_superficie,
)
from mars_site.sol import ls, sol_local


REFERENCIAS = Path(__file__).resolve().parents[1] / "referencias"
SEGUNDOS_POR_SOL = 88_775.244
HORAS_TERRESTRES_POR_HORA_MARTE = 24.0 / 24.6597
LAT_VIKING = 22.3
LON_VIKING = 312.05


def test_la_tabla_se_reproduce_en_todos_sus_nodos():
    with (REFERENCIAS / "appelbaum_flujo_neto.csv").open(
        newline="", encoding="utf-8"
    ) as archivo:
        lector = csv.DictReader(archivo)
        columnas = lector.fieldnames[1:]
        for fila in lector:
            tau = float(fila["tau"])
            for columna in columnas:
                z = float(columna[1:])
                assert factor_neto(tau, z) == float(fila[columna])


def test_fisica_basica_y_monotonia_con_tau():
    taus = (0.1, 0.5, 1.0, 2.0, 3.25, 6.0)
    for z in (0.0, 30.0, 60.0, 80.0, 85.0):
        globales = []
        for tau in taus:
            valores = _componentes(1000.0, z, tau)
            assert valores["global_wm2"] >= valores["directa_wm2"] >= 0.0
            assert valores["difusa_wm2"] >= 0.0
            globales.append(valores["global_wm2"])
        assert all(a > b for a, b in zip(globales, globales[1:]))


def _cruce_ls(objetivo: float) -> float:
    cargar()
    inicio = spiceypy.str2et("2026 SEP 30 00:00:00 UTC")
    previo_et = inicio
    previo_delta = (ls(spiceypy.et2utc(previo_et, "ISOC", 3)) - objetivo + 180.0) % 360.0 - 180.0
    for indice in range(1, 669):
        actual_et = inicio + indice * SEGUNDOS_POR_SOL
        delta = (ls(spiceypy.et2utc(actual_et, "ISOC", 3)) - objetivo + 180.0) % 360.0 - 180.0
        if previo_delta <= 0.0 <= delta:
            bajo, alto = previo_et, actual_et
            while alto - bajo > 0.25:
                medio = (bajo + alto) / 2.0
                d = (ls(spiceypy.et2utc(medio, "ISOC", 3)) - objetivo + 180.0) % 360.0 - 180.0
                if d < 0.0:
                    bajo = medio
                else:
                    alto = medio
            return (bajo + alto) / 2.0
        previo_et, previo_delta = actual_et, delta
    raise AssertionError(f"No se encontró el cruce de Ls {objetivo} en el año marciano 39")


def _toa_horizontal_wh(et_inicio: float, muestras: int = 720) -> float:
    intervalo = SEGUNDOS_POR_SOL / muestras
    energia = 0.0
    for indice in range(muestras):
        et = et_inicio + (indice + 0.5) * intervalo
        fecha = spiceypy.et2utc(et, "ISOC", 3)
        geometria = sol_local(LAT_VIKING, LON_VIKING, fecha)
        elevacion = geometria["elevacion_grados"]
        if elevacion > 0.0:
            energia += (
                geometria["irradiancia_wm2"]
                * math.sin(math.radians(elevacion))
                * intervalo
                / 3600.0
            )
    return energia


def test_validacion_viking_lander_1_contra_nasa():
    with (REFERENCIAS / "appelbaum_vl1_diario.csv").open(
        newline="", encoding="utf-8"
    ) as archivo:
        filas = list(csv.DictReader(archivo))

    diferencias = []
    for fila in filas:
        cruce = _cruce_ls(float(fila["ls_grados"]))
        comienzo_sol = cruce - SEGUNDOS_POR_SOL / 2.0
        fecha_inicio = spiceypy.et2utc(comienzo_sol, "ISOC", 3)
        tau = float(fila["tau"])
        integradas = insolacion_diaria(
            LAT_VIKING, LON_VIKING, fecha_inicio, tau, muestras=720
        )
        toa = _toa_horizontal_wh(comienzo_sol)
        factor_horas_marte = HORAS_TERRESTRES_POR_HORA_MARTE
        calculado = {
            "toa": toa * factor_horas_marte,
            "global": integradas["global_wh_m2"] * factor_horas_marte,
            "directa": integradas["directa_wh_m2"] * factor_horas_marte,
        }
        referencia = {
            "toa": float(fila["toa_horizontal_wh_m2"]),
            "global": float(fila["global_wh_m2"]),
            "directa": float(fila["directa_wh_m2"]),
        }
        porcentajes = {
            clave: 100.0 * (calculado[clave] - referencia[clave]) / referencia[clave]
            for clave in calculado
        }
        diferencias.append((fila["ls_grados"], tau, calculado, referencia, porcentajes))

    errores = []
    for ls_grados, tau, calculado, referencia, porcentajes in diferencias:
        if abs(porcentajes["toa"]) >= 2.5:
            errores.append(f"Ls {ls_grados}: TOA {porcentajes['toa']:+.3f}%")
        if abs(porcentajes["global"]) >= 3.0:
            errores.append(f"Ls {ls_grados}: global {porcentajes['global']:+.3f}%")
        if tau <= 0.65 and abs(porcentajes["directa"]) >= 4.0:
            errores.append(f"Ls {ls_grados}: directa {porcentajes['directa']:+.3f}%")
    tabla = ["Ls | tau | TOA calc/ref/dif% | Global calc/ref/dif% | Directa calc/ref/dif%"]
    for ls_grados, tau, calc, ref, pct in diferencias:
        tabla.append(
            f"{ls_grados} | {tau:g} | {calc['toa']:.1f}/{ref['toa']:.1f}/{pct['toa']:+.2f}%"
            f" | {calc['global']:.1f}/{ref['global']:.1f}/{pct['global']:+.2f}%"
            f" | {calc['directa']:.1f}/{ref['directa']:.1f}/{pct['directa']:+.2f}%"
        )
    assert not errores, "\n".join([*errores, *tabla])


def test_tau_fuera_de_tabla_y_directa_sin_limite():
    try:
        luz_superficie(22.3, 312.05, "2020 JUN 15 12:00:00 UTC", 10.8)
    except ValueError:
        pass
    else:
        raise AssertionError("tau 10,8 debe quedar fuera de la tabla")
    assert directa_horizontal(22.3, 312.05, "2020 JUN 15 12:00:00 UTC", 10.8) >= 0.0

