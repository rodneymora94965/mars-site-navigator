"""Pruebas de referencia de geometría e irradiancia solar marciana."""

import csv
import math
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import spiceypy

from mars_site.kernels import cargar
from mars_site.sol import ls, sol_local


REFERENCIAS = Path(__file__).resolve().parents[1] / "referencias"
SEGUNDOS_SOL = 24.6597 * 3600.0


def _diferencia_circular(grados: float, objetivo: float) -> float:
    return (grados - objetivo + 180.0) % 360.0 - 180.0


def _fecha_spice(fecha: datetime) -> str:
    return fecha.strftime("%Y-%m-%dT%H:%M:%S")


def _buscar_cruce(fecha: date, objetivo: float) -> datetime:
    cargar()
    comienzo = datetime.combine(fecha, datetime.min.time(), timezone.utc) - timedelta(days=6)
    paso = 600.0
    t0 = comienzo
    et0 = spiceypy.str2et(_fecha_spice(t0))
    d0 = _diferencia_circular(ls(_fecha_spice(t0)), objetivo)
    cantidad = int(12 * 24 * 3600 / paso)

    for indice in range(1, cantidad + 1):
        t1 = comienzo + timedelta(seconds=indice * paso)
        et1 = spiceypy.str2et(_fecha_spice(t1))
        d1 = _diferencia_circular(ls(_fecha_spice(t1)), objetivo)
        if d0 <= 0.0 <= d1:
            bajo, alto = et0, et1
            while alto - bajo > 0.25:
                medio = (bajo + alto) / 2.0
                delta = _diferencia_circular(
                    math.degrees(spiceypy.lspcn("MARS", medio, "NONE")), objetivo
                )
                if delta < 0.0:
                    bajo = medio
                else:
                    alto = medio
            instante = spiceypy.et2utc((bajo + alto) / 2.0, "ISOC", 3)
            return datetime.fromisoformat(instante).replace(tzinfo=timezone.utc)
        t0, et0, d0 = t1, et1, d1

    raise AssertionError(f"No se encontró el cruce de Ls {objetivo} cerca de {fecha}.")


def test_cruces_de_estaciones_en_fecha_publicada():
    with (REFERENCIAS / "estaciones_marte.csv").open(
        newline="", encoding="utf-8"
    ) as archivo:
        filas = list(csv.DictReader(archivo))

    for fila in filas:
        fecha = date.fromisoformat(fila["fecha_utc"])
        cruce = _buscar_cruce(fecha, float(fila["ls_grados"]))
        publicada = datetime.combine(fecha, datetime.min.time(), timezone.utc)
        assert abs((cruce - publicada).total_seconds()) < 24 * 3600


def _horas_formula(latitud: float, ls_grados: float) -> float:
    declinacion = math.asin(
        math.sin(math.radians(25.19)) * math.sin(math.radians(ls_grados))
    )
    coseno_h0 = -math.tan(math.radians(latitud)) * math.tan(declinacion)
    if coseno_h0 <= -1.0:
        return 24.6597
    if coseno_h0 >= 1.0:
        return 0.0
    h0 = math.degrees(math.acos(coseno_h0))
    return 2.0 * h0 / 360.0 * 24.6597


def _horas_contadas(latitud: float, lon_este: float, inicio: datetime) -> float:
    et_inicio = spiceypy.str2et(_fecha_spice(inicio))
    conteo = 0
    paso = 600.0
    muestras = math.ceil(SEGUNDOS_SOL / paso)
    for indice in range(muestras):
        instante = spiceypy.et2utc(et_inicio + indice * paso, "ISOC", 3)
        if sol_local(latitud, lon_este, instante)["elevacion_grados"] > 0.0:
            conteo += 1
    return conteo * paso / 3600.0


def test_duracion_del_dia_contra_formula_independiente():
    cargar()
    casos = [
        ("Jezero", 18.4447, 77.45, 90.0, date(2029, 3, 3), 13.57),
        ("Jezero", 18.4447, 77.45, 270.0, date(2028, 3, 12), 11.09),
        ("Gale", -4.5895, 137.4, 90.0, date(2029, 3, 3), 12.03),
        ("Gale", -4.5895, 137.4, 270.0, date(2028, 3, 12), 12.63),
        ("Utopia", 25.102, 110.0, 90.0, date(2029, 3, 3), 14.07),
        ("Utopia", 25.102, 110.0, 270.0, date(2028, 3, 12), 10.59),
        ("Phoenix", 68.2188, 234.25, 90.0, date(2029, 3, 3), 24.66),
        ("Phoenix", 68.2188, 234.25, 270.0, date(2028, 3, 12), 0.0),
    ]

    for sitio, latitud, longitud, ls_grados, fecha, esperado_tabla in casos:
        inicio = _buscar_cruce(fecha, ls_grados)
        calculado = _horas_contadas(latitud, longitud, inicio)
        esperado = _horas_formula(latitud, ls_grados)
        assert math.isclose(esperado, esperado_tabla, abs_tol=0.01), sitio
        assert math.isclose(calculado, esperado, abs_tol=0.15), (
            sitio,
            ls_grados,
            calculado,
            esperado,
        )


def test_irradiancia_media_en_marte():
    inicio = datetime(2028, 3, 12, tzinfo=timezone.utc)
    valores = [
        sol_local(0.0, 0.0, _fecha_spice(inicio + timedelta(days=d)))[
            "irradiancia_wm2"
        ]
        for d in range(687)
    ]
    media = sum(valores) / len(valores)
    assert 580.0 <= media <= 593.0

