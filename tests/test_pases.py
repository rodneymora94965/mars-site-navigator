"""Pases sintéticos: comparación analítica y cobertura temporal."""

import math
from contextlib import contextmanager

import numpy as np
import pytest
import spiceypy

from mars_site.kernels import cargar
from mars_site.pases import pases


RADIO_MARS_KM = 3389.5
GM_MARS_KM3_S2 = 42828.37


@contextmanager
def _orbita_sintetica(tmp_path, altura_km, plano="meridiano"):
    cargar()
    radio_orbita = RADIO_MARS_KM + altura_km
    velocidad_angular = math.sqrt(GM_MARS_KM3_S2 / radio_orbita**3)
    periodo = 2.0 * math.pi / velocidad_angular
    centro = spiceypy.str2et("2028 JAN 01 00:00:00 UTC")
    epochs = np.arange(centro - periodo, centro + 2.0 * periodo + 0.1, 10.0)
    tiempos = epochs - centro
    coseno = np.cos(velocidad_angular * tiempos)
    seno = np.sin(velocidad_angular * tiempos)
    if plano == "ecuatorial":
        estados = np.column_stack(
            (
                radio_orbita * coseno,
                radio_orbita * seno,
                np.zeros_like(tiempos),
                -radio_orbita * velocidad_angular * seno,
                radio_orbita * velocidad_angular * coseno,
                np.zeros_like(tiempos),
            )
        )
    else:
        estados = np.column_stack(
            (
                radio_orbita * coseno,
                np.zeros_like(tiempos),
                radio_orbita * seno,
                -radio_orbita * velocidad_angular * seno,
                np.zeros_like(tiempos),
                radio_orbita * velocidad_angular * coseno,
            )
        )
    archivo = tmp_path / f"orbita_{altura_km}.bsp"
    handle = spiceypy.spkopn(str(archivo), "SYNTHETIC MARS ORBIT", 0)
    try:
        spiceypy.spkw09(
            handle,
            -999,
            499,
            "IAU_MARS",
            float(epochs[0]),
            float(epochs[-1]),
            f"CIRCULAR ORBIT {altura_km} KM",
            3,
            len(epochs),
            estados,
            epochs,
        )
    finally:
        spiceypy.spkcls(handle)
    spiceypy.furnsh(str(archivo))
    try:
        # Reserva margen de interpolación SPK y de conversión UTC↔TDB.
        yield periodo, float(epochs[0] + 120.0), float(epochs[-1] - 120.0)
    finally:
        spiceypy.unload(str(archivo))


def _analitico(altura_km, mascara_grados):
    radio_orbita = RADIO_MARS_KM + altura_km
    periodo_min = (
        2.0 * math.pi * math.sqrt(radio_orbita**3 / GM_MARS_KM3_S2) / 60.0
    )
    elevacion = math.radians(mascara_grados)
    semiangulo = math.acos(RADIO_MARS_KM * math.cos(elevacion) / radio_orbita) - elevacion
    return 2.0 * semiangulo / (2.0 * math.pi) * periodo_min


@pytest.mark.parametrize(
    "altura, esperado_horizonte, esperado_10",
    [(300.0, 14.65, 9.58), (400.0, 17.4, 12.0)],
)
def test_duracion_y_altura_maxima_contra_geometria_analitica(
    tmp_path, altura, esperado_horizonte, esperado_10
):
    with _orbita_sintetica(tmp_path, altura) as (_, primero, ultimo):
        desde = spiceypy.et2utc(primero, "ISOC", 3)
        hasta = spiceypy.et2utc(ultimo, "ISOC", 3)
        for mascara, esperado in ((0.0, esperado_horizonte), (10.0, esperado_10)):
            eventos = pases(-999, 0.0, 0.0, desde, hasta, mascara, paso_s=20.0)
            assert eventos
            duracion_analitica = _analitico(altura, mascara)
            assert math.isclose(
                eventos[0]["duracion_min"], duracion_analitica, abs_tol=0.05
            )
            assert math.isclose(
                eventos[0]["duracion_min"], esperado, abs_tol=0.05
            )
            assert abs(eventos[0]["altura_max_grados"] - 90.0) <= 0.1


def test_un_pase_por_vuelta_con_bordes_recortados(tmp_path):
    with _orbita_sintetica(tmp_path, 300.0) as (periodo, primero, ultimo):
        eventos = pases(
            -999,
            0.0,
            0.0,
            spiceypy.et2utc(primero, "ISOC", 3),
            spiceypy.et2utc(ultimo, "ISOC", 3),
            paso_s=20.0,
        )
        # Los pases centrados en los extremos del intervalo quedan recortados y se omiten.
        assert 2 <= len(eventos) <= 3
        assert all(evento["duracion_min"] > 0.0 for evento in eventos)


def test_sitio_fuera_de_la_huella_orbital_no_tiene_pases(tmp_path):
    with _orbita_sintetica(tmp_path, 300.0, plano="ecuatorial") as (_, primero, ultimo):
        eventos = pases(
            -999,
            30.0,
            0.0,
            spiceypy.et2utc(primero, "ISOC", 3),
            spiceypy.et2utc(ultimo, "ISOC", 3),
            paso_s=20.0,
        )
        assert eventos == []

