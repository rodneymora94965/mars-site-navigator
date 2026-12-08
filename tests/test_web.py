"""Integridad y valores de referencia de los datos publicados para la web."""

import json
import math
from datetime import datetime, timezone
from pathlib import Path

from mars_site.resumen import resumen_por_sol
from mars_site.tierra import horas_tierra_por_sol, enlace


RAIZ = Path(__file__).resolve().parents[1]
WEB_DATOS = RAIZ / "web" / "datos"
INICIO_ANO = "2028 MAR 12 00:00:00 UTC"


def _json(nombre):
    return json.loads((WEB_DATOS / nombre).read_text(encoding="utf-8"))


def _sin_no_finitos(valor, ruta="$"):
    if isinstance(valor, dict):
        for clave, contenido in valor.items():
            _sin_no_finitos(contenido, f"{ruta}.{clave}")
    elif isinstance(valor, list):
        for indice, contenido in enumerate(valor):
            _sin_no_finitos(contenido, f"{ruta}[{indice}]")
    elif isinstance(valor, float):
        assert math.isfinite(valor), f"valor no finito en {ruta}: {valor}"


def test_cada_json_tiene_metadatos_y_valores_finitos():
    for nombre in ("sitios.json", "enlace.json", "pases.json"):
        datos = _json(nombre)
        assert datos["supuestos"]
        assert datos["fuentes"]
        assert datos["generado_utc"].endswith("Z")
        datetime.fromisoformat(datos["generado_utc"].replace("Z", "+00:00")).astimezone(timezone.utc)
        _sin_no_finitos(datos)


def test_series_por_sitio_coinciden_con_modulos_python():
    datos = _json("sitios.json")
    perfiles = json.loads((RAIZ / "data" / "horizontes.json").read_text(encoding="utf-8"))
    coordenadas = {
        "Gale": (-4.5895, 137.4417),
        "Jezero": (18.4447, 77.4508),
        "Utopia": (25.102, 109.914),
        "Phoenix": (68.2188, 234.2508),
    }
    comprobaciones = 0
    for nombre, (lat, lon) in coordenadas.items():
        sitio = datos["sitios"][nombre]
        dia = sitio["soles"][0]
        referencia = sitio["validacion_python"]
        perfil = perfiles[nombre]["horizonte_deg"]
        geometrico = resumen_por_sol(lat, lon, INICIO_ANO, 0, 1, 144)
        real = resumen_por_sol(lat, lon, INICIO_ANO, 0, 1, 144, horizonte=perfil)
        tierra_geo = horas_tierra_por_sol(lat, lon, INICIO_ANO, 1, 144)[0]
        tierra_real = horas_tierra_por_sol(lat, lon, INICIO_ANO, 1, 144, horizonte=perfil)[0]
        pares = (
            (dia["horas_sol_geometrico"], geometrico["soles"][0]["horas_sol"]),
            (dia["irradiancia_horizontal_geometrica_wm2"], geometrico["soles"][0]["irradiancia_horizontal_media_wm2"]),
            (dia["horas_sol_mola"], real["soles"][0]["horas_sol"]),
            (dia["irradiancia_horizontal_mola_wm2"], real["soles"][0]["irradiancia_horizontal_media_wm2"]),
            (dia["horas_tierra_geometrico"], tierra_geo),
            (dia["horas_tierra_mola"], tierra_real),
            (referencia["horas_sol_geometrico"], geometrico["soles"][0]["horas_sol"]),
            (referencia["irradiancia_geometrica_wm2"], geometrico["soles"][0]["irradiancia_horizontal_media_wm2"]),
            (referencia["horas_sol_mola"], real["soles"][0]["horas_sol"]),
            (referencia["irradiancia_mola_wm2"], real["soles"][0]["irradiancia_horizontal_media_wm2"]),
            (referencia["horas_tierra_geometrico"], tierra_geo),
            (referencia["horas_tierra_mola"], tierra_real),
        )
        for actual, esperado in pares:
            assert math.isclose(actual, esperado, rel_tol=0.0, abs_tol=1e-9), nombre
            comprobaciones += 1
    assert comprobaciones >= 15


def test_enlace_mensual_coincide_con_efemerides_python():
    datos = _json("enlace.json")
    comprobaciones = 0
    for fecha, referencia in datos["validacion_python"].items():
        fila = next(m for m in datos["muestras"] if m["fecha_utc"] == fecha)
        calculado = enlace(fecha)
        for campo in ("distancia_ua", "minutos_luz", "angulo_sol_tierra_grados"):
            assert math.isclose(fila[campo], calculado[campo], rel_tol=0.0, abs_tol=1e-10)
            assert math.isclose(referencia[campo], calculado[campo], rel_tol=0.0, abs_tol=1e-10)
            comprobaciones += 2
    assert comprobaciones == 18


def test_pases_conservan_la_ventana_real_de_cada_nave():
    datos = _json("pases.json")["pases_por_nave"]
    esperadas = {
        "MRO": ("2026-06-01T00:00:00", "2026-07-01T00:00:00"),
        "ODYSSEY": ("2026-11-01T00:00:00", "2026-12-01T00:00:00"),
        "TGO": ("2026-08-20T00:00:00", "2026-09-19T00:00:00"),
    }
    assert set(datos) == set(esperadas)
    for nave, (inicio, fin) in esperadas.items():
        assert datos[nave]["ventana_utc"]["inicio"] == inicio
        assert datos[nave]["ventana_utc"]["fin_exclusivo"] == fin
        assert datos[nave]["ventana_utc"]["dias"] == 30
        assert all(fila["ventana_utc"] == datos[nave]["ventana_utc"] for fila in datos[nave]["resultados"])
