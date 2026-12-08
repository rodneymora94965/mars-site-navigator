"""Geometría de la Tierra y del enlace Tierra-Marte desde Marte."""

import math
from datetime import date
from typing import Any

import spiceypy

from mars_site.kernels import cargar
from mars_site.horizonte import tapado
from mars_site.resumen import SEGUNDOS_POR_SOL


_UA_KM = 149_597_870.7
_VELOCIDAD_LUZ_KMS = 299_792.458
_RADIO_TIERRA_MARTE_UA_CONJUNCION = 1.5


def _vector_cuerpo_et(cuerpo: str, et: float, marco: str, correccion: str):
    vector, _ = spiceypy.spkpos(cuerpo, et, marco, correccion, "MARS")
    return tuple(float(componente) for componente in vector)


def _norma(vector) -> float:
    return math.sqrt(sum(componente * componente for componente in vector))


def _angulo_sol_tierra_et(et: float) -> tuple[float, float]:
    tierra = _vector_cuerpo_et("EARTH", et, "J2000", "NONE")
    sol = _vector_cuerpo_et("SUN", et, "J2000", "NONE")
    distancia = _norma(tierra)
    norma_sol = _norma(sol)
    coseno = sum(e * s for e, s in zip(tierra, sol)) / (distancia * norma_sol)
    angulo = math.degrees(math.acos(max(-1.0, min(1.0, coseno))))
    return distancia, angulo


def _sitio(lat: float, lon_este: float):
    _, radios = spiceypy.bodvrd("MARS", "RADII", 3)
    radio_ecuatorial, _, radio_polar = (float(valor) for valor in radios)
    achatamiento = (radio_ecuatorial - radio_polar) / radio_ecuatorial
    latitud, longitud = math.radians(lat), math.radians(lon_este)
    punto = spiceypy.georec(longitud, latitud, 0.0, radio_ecuatorial, achatamiento)
    vertical = spiceypy.surfnm(radio_ecuatorial, radio_ecuatorial, radio_polar, punto)
    este = (-math.sin(longitud), math.cos(longitud), 0.0)
    norte = (
        vertical[1] * este[2] - vertical[2] * este[1],
        vertical[2] * este[0] - vertical[0] * este[2],
        vertical[0] * este[1] - vertical[1] * este[0],
    )
    return punto, vertical, este, norte


def _geometria_local_et(lat: float, lon_este: float, et: float) -> dict[str, float]:
    punto, vertical, este, norte = _sitio(lat, lon_este)
    tierra_marte = _vector_cuerpo_et("EARTH", et, "IAU_MARS", "LT+S")
    hacia_tierra = tuple(t - p for t, p in zip(tierra_marte, punto))
    distancia = _norma(hacia_tierra)
    direccion = tuple(componente / distancia for componente in hacia_tierra)
    seno_elevacion = max(
        -1.0, min(1.0, sum(v * d for v, d in zip(vertical, direccion)))
    )
    azimut_este = sum(e * d for e, d in zip(este, direccion))
    azimut_norte = sum(n * d for n, d in zip(norte, direccion))
    return {
        "elevacion_grados": math.degrees(math.asin(seno_elevacion)),
        "azimut_grados": math.degrees(math.atan2(azimut_este, azimut_norte)) % 360.0,
    }


def tierra_local(
    lat: float, lon_este: float, fecha_utc: str, horizonte=None
) -> dict[str, float]:
    """Elevación y azimut geocéntricos de la Tierra desde un sitio marciano."""
    cargar()
    et = spiceypy.str2et(fecha_utc)
    geometria = _geometria_local_et(lat, lon_este, et)
    if horizonte is not None:
        geometria["visible"] = not tapado(
            horizonte, geometria["azimut_grados"], geometria["elevacion_grados"]
        )
    return geometria


def enlace(fecha_utc: str) -> dict[str, float]:
    """Distancia, demora de luz y separación angular Tierra-Sol vista desde Marte."""
    cargar()
    et = spiceypy.str2et(fecha_utc)
    distancia_km, angulo = _angulo_sol_tierra_et(et)
    distancia_ua = distancia_km / _UA_KM
    return {
        "distancia_ua": distancia_ua,
        "minutos_luz": distancia_km / _VELOCIDAD_LUZ_KMS / 60.0,
        "angulo_sol_tierra_grados": angulo,
    }


def _minimo_dorado(inicio: float, fin: float) -> tuple[float, float]:
    razon = (math.sqrt(5.0) - 1.0) / 2.0
    x1 = fin - razon * (fin - inicio)
    x2 = inicio + razon * (fin - inicio)
    f1 = _angulo_sol_tierra_et(x1)[1]
    f2 = _angulo_sol_tierra_et(x2)[1]
    while fin - inicio > 0.5:
        if f1 <= f2:
            fin, x2, f2 = x2, x1, f1
            x1 = fin - razon * (fin - inicio)
            f1 = _angulo_sol_tierra_et(x1)[1]
        else:
            inicio, x1, f1 = x1, x2, f2
            x2 = inicio + razon * (fin - inicio)
            f2 = _angulo_sol_tierra_et(x2)[1]
    et_minimo = (inicio + fin) / 2.0
    return et_minimo, _angulo_sol_tierra_et(et_minimo)[1]


def _cruce_umbral(et_minimo: float, direccion: int, umbral: float) -> float:
    dentro = et_minimo
    fuera = dentro + direccion * 86_400.0
    while _angulo_sol_tierra_et(fuera)[1] < umbral:
        dentro, fuera = fuera, fuera + direccion * 86_400.0
    bajo, alto = (fuera, dentro) if direccion < 0 else (dentro, fuera)
    while alto - bajo > 0.5:
        medio = (bajo + alto) / 2.0
        if _angulo_sol_tierra_et(medio)[1] < umbral:
            if direccion < 0:
                alto = medio
            else:
                bajo = medio
        else:
            if direccion < 0:
                bajo = medio
            else:
                alto = medio
    return (bajo + alto) / 2.0


def _fecha_utc(et: float) -> str:
    return spiceypy.et2utc(et, "ISOC", 3).split("T", 1)[0]


def conjunciones(desde: str, hasta: str) -> list[dict[str, Any]]:
    """Encuentra mínimos angulares con la Tierra detrás del Sol y su duración."""
    cargar()
    et_desde, et_hasta = spiceypy.str2et(desde), spiceypy.str2et(hasta)
    if et_hasta <= et_desde:
        raise ValueError("hasta debe ser posterior a desde")
    paso = 86_400.0
    muestras = [
        (et_desde + i * paso, *_angulo_sol_tierra_et(et_desde + i * paso))
        for i in range(math.floor((et_hasta - et_desde) / paso) + 1)
    ]
    halladas: list[dict[str, Any]] = []
    for indice in range(1, len(muestras) - 1):
        _, _, previo = muestras[indice - 1]
        et, distancia, angulo = muestras[indice]
        _, _, siguiente = muestras[indice + 1]
        if not (angulo <= previo and angulo <= siguiente):
            continue
        et_minimo, angulo_minimo = _minimo_dorado(
            muestras[indice - 1][0], muestras[indice + 1][0]
        )
        distancia_minima, _ = _angulo_sol_tierra_et(et_minimo)
        if distancia_minima <= _RADIO_TIERRA_MARTE_UA_CONJUNCION * _UA_KM:
            continue
        if angulo_minimo >= 3.0:
            continue
        inicio_3 = _cruce_umbral(et_minimo, -1, 3.0)
        fin_3 = _cruce_umbral(et_minimo, 1, 3.0)
        halladas.append(
            {
                "fecha": _fecha_utc(et_minimo),
                "angulo_minimo_grados": angulo_minimo,
                "dias_bajo_3_grados": (fin_3 - inicio_3) / paso,
            }
        )
    return halladas


def horas_tierra_por_sol(
    lat: float,
    lon_este: float,
    desde: str,
    soles: int,
    muestras_por_sol: int = 144,
    horizonte=None,
) -> list[float]:
    """Horas por sol marciano durante las que la Tierra supera el horizonte."""
    if not isinstance(soles, int) or soles <= 0:
        raise ValueError("soles debe ser un entero positivo")
    if not isinstance(muestras_por_sol, int) or muestras_por_sol <= 0:
        raise ValueError("muestras_por_sol debe ser un entero positivo")
    cargar()
    et_inicio = spiceypy.str2et(desde)
    intervalo = SEGUNDOS_POR_SOL / muestras_por_sol

    def visible_et(et: float) -> bool:
        geometria = _geometria_local_et(lat, lon_este, et)
        if horizonte is None:
            return geometria["elevacion_grados"] > 0.0
        return not tapado(
            horizonte, geometria["azimut_grados"], geometria["elevacion_grados"]
        )

    return [
        sum(
            visible_et(et_inicio + sol * SEGUNDOS_POR_SOL + i * intervalo)
            for i in range(muestras_por_sol)
        )
        * intervalo
        / 3600.0
        for sol in range(soles)
    ]

