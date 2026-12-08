"""Validaciones de la Tierra vista desde Marte."""

import csv
import math
from datetime import date
from pathlib import Path

import spiceypy

from mars_site.kernels import cargar
from mars_site.tierra import conjunciones, enlace, horas_tierra_por_sol, tierra_local


REFERENCIA = Path(__file__).resolve().parents[1] / "referencias" / "horizons_tierra_marte_tdb.csv"
UA_KM = 149_597_870.7


def test_distancia_geometrica_contra_horizons():
    cargar()
    agrupadas: dict[str, dict[str, tuple[float, float, float]]] = {}
    with REFERENCIA.open(newline="", encoding="utf-8") as archivo:
        for fila in csv.DictReader(archivo):
            agrupadas.setdefault(fila["jd_tdb"], {})[fila["cuerpo"]] = tuple(
                float(fila[componente]) for componente in ("x_km", "y_km", "z_km")
            )

    for jd, cuerpos in agrupadas.items():
        tierra, marte = cuerpos["EARTH"], cuerpos["MARS"]
        distancia_horizons = math.sqrt(
            sum((a - b) ** 2 for a, b in zip(tierra, marte))
        )
        distancia_spice = enlace(f"JD {jd} TDB")["distancia_ua"] * UA_KM
        assert abs(distancia_spice - distancia_horizons) < 1.0, jd


def test_conjuncion_de_2023():
    resultado = conjunciones("2023-09-01", "2024-01-31")
    assert len(resultado) == 1
    fecha = date.fromisoformat(resultado[0]["fecha"])
    assert date(2023, 11, 11) <= fecha <= date(2023, 11, 25)
    assert resultado[0]["dias_bajo_3_grados"] > 0.0


def test_regresion_de_distancia_angulo_y_conjunciones_2023_2030():
    cargar()
    inicio = spiceypy.str2et("2023 JAN 01 00:00:00 UTC")
    final = spiceypy.str2et("2030 DEC 31 00:00:00 UTC")
    dias = int((final - inicio) // 86_400.0)
    muestras = []
    for indice in range(dias + 1):
        et = inicio + indice * 86_400.0
        fecha = spiceypy.et2utc(et, "ISOC", 0).split("T", 1)[0]
        valores = enlace(fecha)
        muestras.append((date.fromisoformat(fecha), valores))

    minimos_locales = [
        muestras[indice]
        for indice in range(1, len(muestras) - 1)
        if muestras[indice][1]["distancia_ua"]
        <= muestras[indice - 1][1]["distancia_ua"]
        and muestras[indice][1]["distancia_ua"]
        <= muestras[indice + 1][1]["distancia_ua"]
    ]
    maximo = max(muestras, key=lambda fila: fila[1]["distancia_ua"])
    maximo_angulo = max(
        muestras, key=lambda fila: fila[1]["angulo_sol_tierra_grados"]
    )

    acercamientos_esperados = [
        (date(2025, 1, 13), 0.642),
        (date(2027, 2, 20), 0.678),
        (date(2029, 3, 30), 0.647),
    ]
    assert len(minimos_locales) == len(acercamientos_esperados)
    for (fecha_minimo, valores), (fecha_esperada, distancia_esperada) in zip(
        minimos_locales, acercamientos_esperados
    ):
        assert abs((fecha_minimo - fecha_esperada).days) <= 1
        assert math.isclose(
            valores["distancia_ua"], distancia_esperada, abs_tol=0.01
        )
    assert abs((maximo[0] - date(2023, 10, 18)).days) <= 1
    assert math.isclose(maximo[1]["distancia_ua"], 2.550, abs_tol=0.01)
    assert abs((maximo_angulo[0] - date(2024, 9, 27)).days) <= 1
    assert math.isclose(
        maximo_angulo[1]["angulo_sol_tierra_grados"], 41.5, abs_tol=0.1
    )

    eventos = conjunciones("2023-01-01", "2030-12-31")
    publicadas = [date(2023, 11, 18), date(2026, 1, 9), date(2028, 3, 21), date(2030, 5, 25)]
    assert len(eventos) == len(publicadas)
    for evento, esperada in zip(eventos, publicadas):
        assert abs((date.fromisoformat(evento["fecha"]) - esperada).days) <= 1


def test_geometria_local_y_horas_tierra_por_sol():
    local = tierra_local(18.4447, 77.4508, "2028 MAR 12 00:00:00 UTC")
    assert set(local) == {"elevacion_grados", "azimut_grados"}
    assert -90.0 <= local["elevacion_grados"] <= 90.0
    assert 0.0 <= local["azimut_grados"] < 360.0
    horas = horas_tierra_por_sol(
        18.4447, 77.4508, "2028 MAR 12 00:00:00 UTC", 2
    )
    assert len(horas) == 2
    assert all(0.0 <= valor <= 24.65979 for valor in horas)

