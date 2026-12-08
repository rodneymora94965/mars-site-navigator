"""Predicción geométrica de pases de orbitadores sobre sitios marcianos."""

import math
from datetime import date, timedelta
from typing import Any

import spiceypy

from mars_site.kernels import cargar, cargar_naves
from mars_site.sol import sol_local


NAVES = {"MRO": -74, "ODYSSEY": -53, "TGO": -143, "MEX": -41}
_NOMBRES_NAIF = {
    "MRO": "MRO",
    "ODYSSEY": "MARS ODYSSEY",
    "TGO": "TRACE GAS ORBITER",
    "MEX": "MARS EXPRESS",
}
_RADIO_MEDIO_MARS_KM = 3389.5


def _codigo_nave(nave: str | int) -> int:
    if isinstance(nave, int):
        return nave
    try:
        codigo = NAVES[nave.upper()]
        nombre_naif = _NOMBRES_NAIF[nave.upper()]
    except (KeyError, AttributeError):
        raise ValueError(f"nave desconocida: {nave!r}") from None
    codigo_cargado = spiceypy.bodn2c(nombre_naif)
    if codigo_cargado != codigo:
        raise ValueError(
            f"NAIF identificó {nombre_naif} como {codigo_cargado}, se esperaba {codigo}"
        )
    return codigo


def _geometria_pase_et(
    codigo: int, lat: float, lon_este: float, et: float
) -> tuple[float, float]:
    latitud, longitud = math.radians(lat), math.radians(lon_este)
    vertical = (
        math.cos(latitud) * math.cos(longitud),
        math.cos(latitud) * math.sin(longitud),
        math.sin(latitud),
    )
    sitio = tuple(_RADIO_MEDIO_MARS_KM * componente for componente in vertical)
    posicion, _ = spiceypy.spkpos(str(codigo), et, "IAU_MARS", "NONE", "MARS")
    relativo = tuple(float(p) - s for p, s in zip(posicion, sitio))
    distancia = math.sqrt(sum(componente * componente for componente in relativo))
    seno = max(
        -1.0,
        min(1.0, sum(v * r for v, r in zip(vertical, relativo)) / distancia),
    )
    return math.degrees(math.asin(seno)), distancia


def _cruce_mascara(
    codigo: int, lat: float, lon_este: float, bajo: float, alto: float, mascara: float
) -> float:
    altura_baja = _geometria_pase_et(codigo, lat, lon_este, bajo)[0] - mascara
    while alto - bajo > 0.5:
        medio = (bajo + alto) / 2.0
        altura_media = _geometria_pase_et(codigo, lat, lon_este, medio)[0] - mascara
        if (altura_media >= 0.0) == (altura_baja >= 0.0):
            bajo, altura_baja = medio, altura_media
        else:
            alto = medio
    return (bajo + alto) / 2.0


def _maximo_altura(
    codigo: int, lat: float, lon_este: float, inicio: float, fin: float
) -> tuple[float, float]:
    razon = (math.sqrt(5.0) - 1.0) / 2.0
    x1 = fin - razon * (fin - inicio)
    x2 = inicio + razon * (fin - inicio)
    h1 = _geometria_pase_et(codigo, lat, lon_este, x1)[0]
    h2 = _geometria_pase_et(codigo, lat, lon_este, x2)[0]
    while fin - inicio > 0.5:
        if h1 >= h2:
            fin, x2, h2 = x2, x1, h1
            x1 = fin - razon * (fin - inicio)
            h1 = _geometria_pase_et(codigo, lat, lon_este, x1)[0]
        else:
            inicio, x1, h1 = x1, x2, h2
            x2 = inicio + razon * (fin - inicio)
            h2 = _geometria_pase_et(codigo, lat, lon_este, x2)[0]
    et_maximo = (inicio + fin) / 2.0
    return et_maximo, _geometria_pase_et(codigo, lat, lon_este, et_maximo)[0]


def _utc(et: float) -> str:
    return spiceypy.et2utc(et, "ISOC", 3)


def pases(
    nave: str | int,
    lat: float,
    lon_este: float,
    desde_utc: str,
    hasta_utc: str,
    mascara_grados: float = 0.0,
    paso_s: float = 20.0,
) -> list[dict[str, Any]]:
    """Encuentra pases completos cuyo máximo rebasa la máscara indicada.

    Los eventos que ya estaban sobre la máscara al inicio, o siguen sobre ella
    al final del intervalo, se consideran recortados y se omiten.
    """
    if not -90.0 < mascara_grados < 90.0:
        raise ValueError("mascara_grados debe estar entre -90 y 90 grados")
    if paso_s <= 0.0:
        raise ValueError("paso_s debe ser positivo")
    cargar()
    cargar_naves()
    codigo = _codigo_nave(nave)
    et_inicio, et_fin = spiceypy.str2et(desde_utc), spiceypy.str2et(hasta_utc)
    if et_fin <= et_inicio:
        raise ValueError("hasta_utc debe ser posterior a desde_utc")

    muestras: list[tuple[float, float]] = []
    et = et_inicio
    while et < et_fin:
        muestras.append((et, _geometria_pase_et(codigo, lat, lon_este, et)[0]))
        et += paso_s
    muestras.append((et_fin, _geometria_pase_et(codigo, lat, lon_este, et_fin)[0]))

    resultados: list[dict[str, Any]] = []
    dentro = muestras[0][1] >= mascara_grados
    inicio_evento: float | None = None
    for (et0, h0), (et1, h1) in zip(muestras, muestras[1:]):
        siguiente_dentro = h1 >= mascara_grados
        if not dentro and siguiente_dentro:
            inicio_evento = _cruce_mascara(
                codigo, lat, lon_este, et0, et1, mascara_grados
            )
        elif dentro and not siguiente_dentro and inicio_evento is not None:
            fin_evento = _cruce_mascara(
                codigo, lat, lon_este, et0, et1, mascara_grados
            )
            et_maximo, altura_maxima = _maximo_altura(
                codigo, lat, lon_este, inicio_evento, fin_evento
            )
            fecha_maximo = _utc(et_maximo)
            sol_visible = (
                sol_local(lat, lon_este, fecha_maximo)["elevacion_grados"] > 0.0
            )
            resultados.append(
                {
                    "inicio_utc": _utc(inicio_evento),
                    "fin_utc": _utc(fin_evento),
                    "duracion_min": (fin_evento - inicio_evento) / 60.0,
                    "altura_max_grados": altura_maxima,
                    "hora_altura_max_utc": fecha_maximo,
                    "sol_en_sitio": sol_visible,
                }
            )
            inicio_evento = None
        dentro = siguiente_dentro
    return resultados


def resumen_pases(
    nave: str | int,
    lat: float,
    lon_este: float,
    desde_utc: str,
    hasta_utc: str,
    mascara_grados: float = 0.0,
    paso_s: float = 20.0,
) -> list[dict[str, Any]]:
    """Agrupa los pases por fecha UTC y suma sus minutos diarios."""
    lista = pases(
        nave, lat, lon_este, desde_utc, hasta_utc, mascara_grados, paso_s
    )
    inicio = date.fromisoformat(_utc(spiceypy.str2et(desde_utc)).split("T", 1)[0])
    fin = date.fromisoformat(_utc(spiceypy.str2et(hasta_utc)).split("T", 1)[0])
    por_fecha: dict[str, list[float]] = {}
    for pase in lista:
        fecha = pase["inicio_utc"].split("T", 1)[0]
        por_fecha.setdefault(fecha, []).append(pase["duracion_min"])
    salida = []
    fecha = inicio
    while fecha <= fin:
        clave = fecha.isoformat()
        duraciones = por_fecha.get(clave, [])
        salida.append(
            {
                "fecha": clave,
                "cantidad_pases": len(duraciones),
                "minutos_totales": sum(duraciones),
            }
        )
        fecha += timedelta(days=1)
    return salida

