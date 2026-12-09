"""Luz solar superficial marciana con el modelo de Appelbaum y Flood.

Los escenarios representan valores de tau de fuentes concretas, no una
climatología por estación. La variación del polvo con Ls y con el sitio llega
en una ficha posterior.
"""

import csv
import math
from functools import lru_cache
from pathlib import Path
from typing import Any

import spiceypy

import spiceypy

from mars_site.resumen import SEGUNDOS_POR_SOL
from mars_site.horizonte import factor_vista_cielo, tapado
from mars_site.sol import sol_local


_REFERENCIA = Path(__file__).resolve().parents[2] / "referencias" / "appelbaum_flujo_neto.csv"
_POLVO_SITIOS = Path(__file__).resolve().parents[2] / "referencias" / "polvo_montabone_sitios.csv"
_G0_WM2_A_1_UA = 1361.0
_TAU_MIN = 0.1
_TAU_MAX = 6.0

ESCENARIOS = {
    "normal_opportunity": {
        "tau": 0.5,
        "fuente": "JPL, Six Things About Opportunity's Recovery Efforts (16-ago-2018)",
    },
    "limite_recarga_opportunity": {
        "tau": 2.0,
        "fuente": "JPL, Six Things About Opportunity's Recovery Efforts (16-ago-2018)",
    },
    "tormenta_2007": {
        "tau": 5.5,
        "fuente": "JPL, Opportunity Hunkers Down During Dust Storm (2018)",
    },
}


@lru_cache(maxsize=1)
def _tabla() -> tuple[list[float], list[float], dict[tuple[float, float], float]]:
    with _REFERENCIA.open(newline="", encoding="utf-8") as archivo:
        lector = csv.DictReader(archivo)
        columnas = [float(nombre[1:]) for nombre in lector.fieldnames[1:]]
        valores: dict[tuple[float, float], float] = {}
        taus: list[float] = []
        for fila in lector:
            tau = float(fila["tau"])
            taus.append(tau)
            for angulo in columnas:
                valores[(tau, angulo)] = float(fila[f"z{angulo:g}"])
    return taus, columnas, valores


def _validar_tau(tau: float) -> float:
    try:
        valor = float(tau)
    except (TypeError, ValueError):
        raise ValueError("tau debe estar entre 0,1 y 6") from None
    if not math.isfinite(valor) or not _TAU_MIN <= valor <= _TAU_MAX:
        raise ValueError("tau debe estar entre 0,1 y 6; no se extrapola la tabla")
    return valor


def _interpolar(eje: list[float], valor: float) -> tuple[float, float, float]:
    if valor <= eje[0]:
        return eje[0], eje[0], 0.0
    if valor >= eje[-1]:
        return eje[-1], eje[-1], 0.0
    for inferior, superior in zip(eje, eje[1:]):
        if inferior <= valor <= superior:
            if valor == inferior:
                return inferior, inferior, 0.0
            if valor == superior:
                return superior, superior, 0.0
            return inferior, superior, (valor - inferior) / (superior - inferior)
    raise AssertionError("No se encontró el intervalo de interpolación")


def factor_neto(tau: float, cenital_grados: float) -> float:
    """Interpola el factor f(z,tau); en 85°–90° usa la columna de 85°."""
    tau = _validar_tau(tau)
    try:
        z = float(cenital_grados)
    except (TypeError, ValueError):
        raise ValueError("el ángulo cenital debe estar entre 0 y 90 grados") from None
    if not math.isfinite(z) or not 0.0 <= z <= 90.0:
        raise ValueError("el ángulo cenital debe estar entre 0 y 90 grados")

    taus, cenitales, valores = _tabla()
    z = min(z, cenitales[-1])
    t0, t1, ft = _interpolar(taus, tau)
    z0, z1, fz = _interpolar(cenitales, z)
    f00, f01 = valores[(t0, z0)], valores[(t0, z1)]
    f10, f11 = valores[(t1, z0)], valores[(t1, z1)]
    bajo = f00 + (f01 - f00) * fz
    alto = f10 + (f11 - f10) * fz
    return bajo + (alto - bajo) * ft


def _componentes(
    irradiancia_wm2: float, cenital_grados: float, tau: float, albedo: float = 0.1
) -> dict[str, float]:
    tau = _validar_tau(tau)
    if not 0.0 <= albedo < 1.0:
        raise ValueError("albedo debe estar entre 0 inclusive y 1 exclusive")
    if cenital_grados >= 90.0:
        return {"global_wm2": 0.0, "directa_wm2": 0.0, "difusa_wm2": 0.0}
    coseno = math.cos(math.radians(cenital_grados))
    factor = factor_neto(tau, cenital_grados)
    global_wm2 = irradiancia_wm2 * coseno * factor / (1.0 - albedo)
    directa_wm2 = irradiancia_wm2 * coseno * math.exp(-tau / coseno)
    return {
        "global_wm2": global_wm2,
        "directa_wm2": directa_wm2,
        "difusa_wm2": global_wm2 - directa_wm2,
    }


def luz_superficie(
    lat: float,
    lon_este: float,
    fecha_utc: str,
    tau: float,
    albedo: float = 0.1,
    horizonte=None,
) -> dict[str, float]:
    """Calcula luz global, directa y difusa horizontal en W/m².

    Con ``horizonte``, el relieve apaga la directa cuando tapa el Sol y la
    difusa se multiplica por el factor de vista del cielo (cielo isotrópico).
    """
    tau = _validar_tau(tau)
    geometria = sol_local(lat, lon_este, fecha_utc)
    elevacion = geometria["elevacion_grados"]
    cenital = 90.0 - elevacion
    cielo = _componentes(
        geometria["irradiancia_wm2"], cenital, tau, albedo=albedo
    )
    visible = (
        elevacion > 0.0
        if horizonte is None
        else not tapado(horizonte, geometria["azimut_grados"], elevacion)
    )
    if horizonte is not None:
        cielo["difusa_wm2"] *= factor_vista_cielo(horizonte)
    if not visible:
        cielo["directa_wm2"] = 0.0
    cielo["global_wm2"] = cielo["directa_wm2"] + cielo["difusa_wm2"]
    lectura = {**cielo, "cenital_grados": cenital}
    if horizonte is not None:
        lectura["visible"] = visible
        lectura["factor_vista_cielo"] = factor_vista_cielo(horizonte)
    return lectura


def directa_horizontal(
    lat: float, lon_este: float, fecha_utc: str, tau: float, horizonte=None
) -> float:
    """Componente directa horizontal; admite tau superiores al rango tabulado."""
    geometria = sol_local(lat, lon_este, fecha_utc)
    cenital = 90.0 - geometria["elevacion_grados"]
    if cenital >= 90.0 or (
        horizonte is not None
        and tapado(horizonte, geometria["azimut_grados"], geometria["elevacion_grados"])
    ):
        return 0.0
    coseno = math.cos(math.radians(cenital))
    return geometria["irradiancia_wm2"] * coseno * math.exp(-float(tau) / coseno)


def insolacion_diaria(
    lat: float,
    lon_este: float,
    fecha_utc_inicio: str,
    tau: float,
    muestras: int = 720,
    horizonte=None,
) -> dict[str, Any]:
    """Integra energía por sol en Wh/m² y duración de luz solar."""
    tau = _validar_tau(tau)
    if not isinstance(muestras, int) or muestras <= 0:
        raise ValueError("muestras debe ser un entero positivo")
    et_inicio = spiceypy.str2et(fecha_utc_inicio)
    intervalo_horas = SEGUNDOS_POR_SOL / muestras / 3600.0
    energia = {"global": 0.0, "directa": 0.0, "difusa": 0.0}
    muestras_con_sol = 0
    for indice in range(muestras):
        et = et_inicio + (indice + 0.5) * SEGUNDOS_POR_SOL / muestras
        fecha = spiceypy.et2utc(et, "ISOC", 3)
        lectura = luz_superficie(lat, lon_este, fecha, tau, horizonte=horizonte)
        if lectura.get("visible", lectura["cenital_grados"] < 90.0):
            muestras_con_sol += 1
        for componente in energia:
            energia[componente] += lectura[f"{componente}_wm2"] * intervalo_horas

    horas_sol = muestras_con_sol * intervalo_horas
    return {
        "total_wh_m2": energia["global"],
        "global_wh_m2": energia["global"],
        "directa_wh_m2": energia["directa"],
        "difusa_wh_m2": energia["difusa"],
        "horas_sol": horas_sol,
    }



@lru_cache(maxsize=1)
def _polvo_sitios() -> dict[tuple[int, str], tuple[list[float], list[float]]]:
    series: dict[tuple[int, str], list[tuple[float, float]]] = {}
    with _POLVO_SITIOS.open(newline="", encoding="utf-8") as archivo:
        for fila in csv.DictReader(archivo):
            clave = (int(fila["ano_marciano"]), fila["sitio"])
            series.setdefault(clave, []).append(
                (float(fila["ls_grados"]), float(fila["tau_visible"]))
            )
    resultado = {}
    for clave, puntos in series.items():
        puntos.sort()
        resultado[clave] = ([p[0] for p in puntos], [p[1] for p in puntos])
    return resultado


def tau_estacional(sitio: str, ls_grados: float, ano_marciano: int = 35) -> float:
    """Profundidad óptica visible del polvo para un sitio según la estación.

    Sale de la climatología de Montabone et al. (2015, 2020), mapas diarios
    "dust scenario" v2.5 de LMD, celda de 3° más cercana, cdodtot × 2,6
    (referencias/polvo_montabone_sitios.csv, scripts/extraer_polvo.py).
    Interpola linealmente en Ls, de forma circular. El año 35 (2019-2021) no
    tuvo tormenta global y se usa como año típico.
    Limitación medida: en la tormenta de 2018 (año 34) da tau 3,1 en la celda
    de Opportunity el 10-jun-2018, mientras que el robot midió 10,8; la
    climatología subestima los picos de las tormentas fuertes.
    """
    datos = _polvo_sitios()
    clave = (int(ano_marciano), sitio)
    if clave not in datos:
        raise ValueError(f"no hay polvo estacional para {sitio} en el año {ano_marciano}")
    eje, taus = datos[clave]
    ls = float(ls_grados) % 360.0
    eje_ext = [eje[-1] - 360.0, *eje, eje[0] + 360.0]
    taus_ext = [taus[-1], *taus, taus[0]]
    for i in range(len(eje_ext) - 1):
        if eje_ext[i] <= ls <= eje_ext[i + 1]:
            ancho = eje_ext[i + 1] - eje_ext[i]
            f = 0.0 if ancho == 0 else (ls - eje_ext[i]) / ancho
            return taus_ext[i] + (taus_ext[i + 1] - taus_ext[i]) * f
    raise ValueError("Ls fuera de rango")
