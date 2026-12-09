"""Pruebas del horizonte topográfico y su integración con las efemérides."""

import math
from datetime import date, timedelta

import numpy as np
import spiceypy

from mars_site.horizonte import (
    ModeloElevacion,
    RADIO_MARS_M,
    perfil_horizonte,
    tapado,
)
from mars_site.kernels import cargar
from mars_site.polvo import luz_superficie
from mars_site.resumen import SEGUNDOS_POR_SOL, resumen_por_sol
from mars_site.sol import sol_local
from mars_site.tierra import horas_tierra_por_sol, tierra_local


def _modelo_local(lat, lon_este, resolucion, extension):
    mitad = math.ceil(extension / resolucion)
    oeste_sitio = (-lon_este) % 360.0
    return ModeloElevacion(
        np.zeros((2 * mitad + 1, 2 * mitad + 1), dtype=float),
        lat + mitad * resolucion,
        (oeste_sitio - mitad * resolucion) % 360.0,
        resolucion,
    )


def _modelo_con_anillo(lat, lon_este, resolucion, extension, ancho_m):
    modelo = _modelo_local(lat, lon_este, resolucion, extension)
    alturas = np.zeros_like(modelo.alturas_m)
    filas, columnas = np.ogrid[: alturas.shape[0], : alturas.shape[1]]
    latitudes = np.radians(modelo.lat_norte - filas * resolucion)
    longitudes_oeste = (modelo.lon_oeste + columnas * resolucion) % 360.0
    lon_sitio_oeste = (-lon_este) % 360.0
    delta_lon = np.radians((longitudes_oeste - lon_sitio_oeste + 180.0) % 360.0 - 180.0)
    phi0 = math.radians(lat)
    cos_gamma = (
        np.sin(latitudes) * math.sin(phi0)
        + np.cos(latitudes) * math.cos(phi0) * np.cos(delta_lon)
    )
    distancias = RADIO_MARS_M * np.arccos(np.clip(cos_gamma, -1.0, 1.0))
    alturas[np.abs(distancias - 20_000.0) <= ancho_m / 2.0] = 1000.0
    return ModeloElevacion(
        alturas,
        modelo.lat_norte,
        modelo.lon_oeste,
        resolucion,
    )


def _horas_formula(latitud, ls_grados, mascara_grados):
    declinacion = math.asin(
        math.sin(math.radians(25.19)) * math.sin(math.radians(ls_grados))
    )
    alpha = math.radians(mascara_grados)
    cos_h0 = (math.sin(alpha) - math.sin(math.radians(latitud)) * math.sin(declinacion)) / (
        math.cos(math.radians(latitud)) * math.cos(declinacion)
    )
    if cos_h0 <= -1.0:
        return 24.6597
    if cos_h0 >= 1.0:
        return 0.0
    return 2.0 * math.degrees(math.acos(cos_h0)) / 360.0 * 24.6597


def _horas_muestreadas(latitud, lon_este, inicio_et, horizonte):
    muestras = math.ceil(SEGUNDOS_POR_SOL / 600.0)
    visibles = 0
    for indice in range(muestras):
        fecha = spiceypy.et2utc(inicio_et + indice * 600.0, "ISOC", 3)
        lectura = sol_local(latitud, lon_este, fecha)
        visibles += (
            lectura["elevacion_grados"] > 0.0
            and not tapado(
                horizonte, lectura["azimut_grados"], lectura["elevacion_grados"]
            )
        )
    return visibles * 600.0 / 3600.0


def _buscar_cruce_ls(fecha, objetivo):
    comienzo = spiceypy.str2et((fecha - timedelta(days=6)).isoformat())
    paso = 600.0

    def delta(et):
        ls = math.degrees(spiceypy.lspcn("MARS", et, "NONE"))
        return (ls - objetivo + 180.0) % 360.0 - 180.0

    et0, d0 = comienzo, delta(comienzo)
    for indice in range(1, 12 * 24 * 3600 // int(paso) + 1):
        et1 = comienzo + indice * paso
        d1 = delta(et1)
        if d0 <= 0.0 <= d1:
            bajo, alto = et0, et1
            while alto - bajo > 0.25:
                medio = (bajo + alto) / 2.0
                if delta(medio) < 0.0:
                    bajo = medio
                else:
                    alto = medio
            return (bajo + alto) / 2.0
        et0, d0 = et1, d1
    raise AssertionError(f"No se encontró el cruce de Ls {objetivo}")


def test_marte_liso_descenso_del_horizonte():
    resolucion = 0.005
    modelo = _modelo_local(0.0, 0.0, resolucion, 0.19)
    perfil = perfil_horizonte(
        modelo, 0.0, 0.0, altura_observador_m=2.0, distancia_max_km=10.0
    )
    esperado = -math.degrees(math.acos(RADIO_MARS_M / (RADIO_MARS_M + 2.0)))
    assert len(perfil) == 360
    assert np.allclose(perfil, -0.0622, atol=0.005)
    assert np.allclose(perfil, esperado, atol=0.005)


def test_cresta_en_un_azimut_usa_geometria_exacta():
    resolucion = 0.001
    modelo = _modelo_local(0.0, 0.0, resolucion, 0.38)
    filas, columnas = np.ogrid[: modelo.alturas_m.shape[0], : modelo.alturas_m.shape[1]]
    latitudes = modelo.lat_norte - filas * resolucion
    longitudes_oeste = (modelo.lon_oeste + columnas * resolucion) % 360.0
    dx = np.radians((0.0 - longitudes_oeste + 180.0) % 360.0 - 180.0) * RADIO_MARS_M
    dy = np.radians(latitudes) * RADIO_MARS_M
    distancias = np.hypot(dx, dy)
    azimutes = np.degrees(np.arctan2(dx, dy)) % 360.0
    diferencia_azimut = (azimutes - 90.0 + 180.0) % 360.0 - 180.0
    paso_m = RADIO_MARS_M * math.radians(resolucion)
    muro = (np.abs(distancias - 20_000.0) <= paso_m) & (
        np.abs(diferencia_azimut) <= math.degrees(1.5 * paso_m / 20_000.0)
    )
    alturas = modelo.alturas_m.copy()
    alturas[muro] = 1000.0
    modelo = ModeloElevacion(alturas, modelo.lat_norte, modelo.lon_oeste, resolucion)
    perfil = perfil_horizonte(modelo, 0.0, 0.0, distancia_max_km=21.0)
    assert np.count_nonzero(muro) >= 3
    assert math.isclose(perfil[90], 2.6872, abs_tol=0.02)


def test_borde_de_crater_horas_de_sol_contra_formula_independiente():
    cargar()
    latitud, longitud = 18.4447, 77.45
    resolucion = 0.0003
    modelo = _modelo_con_anillo(latitud, longitud, resolucion, 0.4, 60.0)
    perfil = perfil_horizonte(
        modelo, latitud, longitud, distancia_max_km=20.5
    )
    assert np.allclose(perfil, 2.6872, atol=0.02)

    casos = [
        (90.0, date(2029, 3, 3), 13.57, 13.13),
        (270.0, date(2028, 3, 12), 11.09, 10.66),
    ]
    for ls_grados, fecha, horas_sin, horas_con in casos:
        et = _buscar_cruce_ls(fecha, ls_grados)
        esperado_sin = _horas_formula(latitud, ls_grados, 0.0)
        esperado_con = _horas_formula(latitud, ls_grados, 2.6872)
        assert math.isclose(esperado_sin, horas_sin, abs_tol=0.01)
        assert math.isclose(esperado_con, horas_con, abs_tol=0.01)
        assert math.isclose(
            _horas_muestreadas(latitud, longitud, et, perfil),
            esperado_con,
            abs_tol=0.15,
        )


def test_sol_bajo_el_perfil_no_aporta_luz_directa():
    perfil = np.full(360, 90.0)
    valores = luz_superficie(
        18.4447,
        77.45,
        "2029 MAR 03 12:00:00 UTC",
        0.5,
        horizonte=perfil,
    )
    assert valores["visible"] is False
    assert valores["directa_wm2"] == 0.0
    assert valores["global_wm2"] == valores["difusa_wm2"]


def test_horizonte_opcional_se_aplica_a_sol_resumen_y_tierra():
    perfil = np.full(360, 90.0)
    local = sol_local(18.4447, 77.45, "2029 MAR 03 12:00:00 UTC", horizonte=perfil)
    assert local["irradiancia_horizontal_wm2"] == 0.0
    resumen = resumen_por_sol(
        18.4447,
        77.45,
        "2029 MAR 03 00:00:00 UTC",
        0,
        1,
        muestras_por_sol=4,
        horizonte=perfil,
    )
    assert resumen["soles"][0]["horas_sol"] == 0.0
    assert "relieve" in resumen["supuestos"]
    tierra = tierra_local(18.4447, 77.45, "2028 MAR 12 00:00:00 UTC", horizonte=perfil)
    assert tierra["visible"] is False
    assert horas_tierra_por_sol(
        18.4447, 77.45, "2028 MAR 12 00:00:00 UTC", 1, 4, horizonte=perfil
    ) == [0.0]


def test_factor_vista_cielo_contra_geometria():
    """Referencias analíticas (Claude): liso = 1; horizonte parejo α = cos²α."""
    from mars_site.horizonte import factor_vista_cielo
    assert factor_vista_cielo(np.full(360, -0.0622)) == 1.0
    assert math.isclose(factor_vista_cielo(np.full(360, 2.6872)), 0.997801, abs_tol=1e-6)
    assert math.isclose(factor_vista_cielo(np.full(360, 30.0)), 0.75, abs_tol=1e-12)
    medio = np.where(np.arange(360) < 180, 30.0, 0.0)
    assert math.isclose(factor_vista_cielo(medio), 0.875, abs_tol=1e-12)


def test_factor_vista_cielo_reduce_solo_la_difusa():
    perfil = np.full(360, 30.0)
    sin = luz_superficie(18.4447, 77.45, "2029 MAR 03 06:00:00 UTC", 0.5)
    con = luz_superficie(18.4447, 77.45, "2029 MAR 03 06:00:00 UTC", 0.5, horizonte=perfil)
    assert con["visible"] is True
    assert math.isclose(con["directa_wm2"], sin["directa_wm2"], rel_tol=1e-12)
    assert math.isclose(con["difusa_wm2"], 0.75 * sin["difusa_wm2"], rel_tol=1e-12)
    assert math.isclose(con["global_wm2"], con["directa_wm2"] + con["difusa_wm2"], rel_tol=1e-12)
