"""Pruebas de humo de la cobertura SPICE del proyecto."""

import math

import spiceypy

from mars_site.kernels import cargar


def test_longitud_subsolar_de_marte():
    cargar()
    et = spiceypy.str2et("2028 MAR 12 12:00:00 UTC")
    longitud = math.degrees(spiceypy.lspcn("MARS", et, "NONE"))
    assert 269.0 <= longitud <= 271.0


def test_alias_del_centro_de_marte():
    cargar()
    et = spiceypy.str2et("2028 MAR 12 12:00:00 UTC")
    estado, _ = spiceypy.spkezr("MARS", et, "J2000", "NONE", "MARS BARYCENTER")
    assert all(componente == 0.0 for componente in estado)

