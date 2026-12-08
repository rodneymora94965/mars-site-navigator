"""Posición del Sol y luz incidente en un sitio de Marte.

El modelo no incluye atmósfera, refracción ni relieve.
"""

import math

import spiceypy

from mars_site.kernels import cargar
from mars_site.horizonte import tapado


_UA_KM = 149_597_870.7
_FLUJO_1_UA_WM2 = 1361.0


def ls(fecha_utc: str) -> float:
    """Devuelve la longitud solar marciana Ls en grados, entre 0 y 360."""
    cargar()
    et = spiceypy.str2et(fecha_utc)
    return math.degrees(spiceypy.lspcn("MARS", et, "NONE")) % 360.0


def sol_local(
    lat: float, lon_este: float, fecha_utc: str, horizonte=None
) -> dict[str, float]:
    """Calcula geometría solar e irradiancia en un sitio planetográfico.

    No modela atmósfera, refracción ni relieve.
    """
    cargar()
    et = spiceypy.str2et(fecha_utc)
    _, radios = spiceypy.bodvrd("MARS", "RADII", 3)
    radio_ecuatorial, _, radio_polar = (float(valor) for valor in radios)
    achatamiento = (radio_ecuatorial - radio_polar) / radio_ecuatorial
    latitud = math.radians(lat)
    longitud = math.radians(lon_este)

    sitio = spiceypy.georec(
        longitud, latitud, 0.0, radio_ecuatorial, achatamiento
    )
    vertical = spiceypy.surfnm(radio_ecuatorial, radio_ecuatorial, radio_polar, sitio)
    sol_marte, _ = spiceypy.spkpos("SUN", et, "IAU_MARS", "LT+S", "MARS")
    hacia_sol = [float(s) - float(p) for s, p in zip(sol_marte, sitio)]
    distancia_km = math.sqrt(sum(componente * componente for componente in hacia_sol))
    direccion = [componente / distancia_km for componente in hacia_sol]

    seno_elevacion = max(-1.0, min(1.0, sum(u * s for u, s in zip(vertical, direccion))))
    elevacion = math.asin(seno_elevacion)
    este = (-math.sin(longitud), math.cos(longitud), 0.0)
    norte = (
        vertical[1] * este[2] - vertical[2] * este[1],
        vertical[2] * este[0] - vertical[0] * este[2],
        vertical[0] * este[1] - vertical[1] * este[0],
    )
    componente_este = sum(e * s for e, s in zip(este, direccion))
    componente_norte = sum(n * s for n, s in zip(norte, direccion))

    distancia_ua = distancia_km / _UA_KM
    irradiancia = _FLUJO_1_UA_WM2 / (distancia_ua**2)
    azimut = math.degrees(math.atan2(componente_este, componente_norte)) % 360.0
    visible = (
        elevacion > 0.0
        if horizonte is None
        else not tapado(horizonte, azimut, math.degrees(elevacion))
    )
    return {
        "elevacion_grados": math.degrees(elevacion),
        "azimut_grados": azimut,
        "distancia_ua": distancia_ua,
        "irradiancia_wm2": irradiancia,
        "irradiancia_horizontal_wm2": (
            irradiancia * max(0.0, seno_elevacion) if visible else 0.0
        ),
    }

