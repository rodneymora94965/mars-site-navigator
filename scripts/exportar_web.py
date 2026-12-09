"""Exporta datos estaticos precalculados para la interfaz del sitio."""

from __future__ import annotations

import json
import math
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

import spiceypy

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mars_site.horizonte import factor_vista_cielo, tapado  # noqa: E402
from mars_site.kernels import cargar  # noqa: E402
from mars_site.polvo import ESCENARIOS as _ESCENARIOS_FIJOS, _componentes, tau_estacional  # noqa: E402

ESCENARIOS = {
    **_ESCENARIOS_FIJOS,
    "estacional_tipico": {
        "tau": None,
        "fuente": "Montabone et al. (2015, 2020), climatología de polvo LMD v2.5, año marciano 35 (2019-2021, sin tormenta global), cdodtot × 2,6",
    },
}
from mars_site.resumen import SEGUNDOS_POR_SOL, resumen_por_sol  # noqa: E402
from mars_site.tierra import _sitio, conjunciones, enlace, horas_tierra_por_sol  # noqa: E402


RAIZ = Path(__file__).resolve().parents[1]
DESTINO = RAIZ / "web" / "datos"
SITIOS = (
    ("Gale", -4.5895, 137.4417),
    ("Jezero", 18.4447, 77.4508),
    ("Utopia", 25.102, 109.914),
    ("Phoenix", 68.2188, 234.2508),
)
INICIO_ANO = "2028 MAR 12 00:00:00 UTC"
SOLES_ANO = 669
PASO_SOLES = 3
MUESTRAS_POR_SOL = 144
RADIO_SOLAR_KM_UA = 149_597_870.7
FLUJO_1_UA = 1361.0

FUENTES = [
    {"nombre": "The Planetary Society · Mars Calendar", "url": "https://www.planetary.org/articles/mars-calendar"},
    {"nombre": "Appelbaum y Flood · NASA TM-102299", "url": "https://ntrs.nasa.gov/citations/19890018252"},
    {"nombre": "JPL Horizons", "url": "https://ssd.jpl.nasa.gov/horizons/app.html"},
    {"nombre": "NASA · Mars Relay Network", "url": "https://science.nasa.gov/mars/"},
    {"nombre": "ESA · Perseverance en Jezero", "url": "https://www.esa.int/Science_Exploration/Space_Science/Mars_Express/"},
    {"nombre": "NASA PIA26476", "url": "https://photojournal.jpl.nasa.gov/catalog/PIA26476"},
    {"nombre": "DLR · Jezero crater", "url": "https://www.dlr.de/en/latest/news/2020/03/20200929_perseverance-landing-site-jezero-crater"},
    {"nombre": "NASA · November 2023 solar conjunction", "url": "https://science.nasa.gov/solar-system/skywatching/"},
]
SUPUESTOS = [
    "Año marciano iniciado el 2028-03-12; se muestrea un sol de cada tres con 144 muestras por sol.",
    "Geometría sin atmósfera; la radiación usa los tres escenarios fijos de polvo Appelbaum y Flood.",
    "Horizonte real MOLA desde 2 m de altura y radio esférico medio de Marte; no se aplica factor de vista del cielo a la luz difusa.",
    "Las horas de Tierra visible se muestrean cada 600 s dentro de cada sol mostrado.",
    "El enlace Tierra-Marte usa muestras mensuales entre 2026 y 2030; las ventanas de pases son propias de cada nave.",
]


def _base(tipo: str, generado: str) -> dict[str, Any]:
    return {"tipo": tipo, "supuestos": SUPUESTOS, "fuentes": FUENTES, "generado_utc": generado}


def _vector_norma(vector) -> float:
    return math.sqrt(sum(float(x) * float(x) for x in vector))


def _base_sol(lat: float, lon: float):
    punto, vertical, este, norte = _sitio(lat, lon)
    return punto, tuple(vertical), tuple(este), tuple(norte)


def _luz_y_tierra(et: float, frame, perfil, fvc: float = 1.0, tau_sol: float | None = None):
    punto, vertical, este, norte = frame
    sol, _ = spiceypy.spkpos("SUN", et, "IAU_MARS", "LT+S", "MARS")
    hacia_sol = tuple(float(s) - float(p) for s, p in zip(sol, punto))
    distancia_sol = _vector_norma(hacia_sol)
    direccion_sol = tuple(v / distancia_sol for v in hacia_sol)
    seno = max(-1.0, min(1.0, sum(a * b for a, b in zip(vertical, direccion_sol))))
    elevacion = math.degrees(math.asin(seno))
    az_este = sum(a * b for a, b in zip(este, direccion_sol))
    az_norte = sum(a * b for a, b in zip(norte, direccion_sol))
    azimut = math.degrees(math.atan2(az_este, az_norte)) % 360.0
    irradiancia = FLUJO_1_UA / ((distancia_sol / RADIO_SOLAR_KM_UA) ** 2)
    visible_sol = elevacion > 0.0 and not tapado(perfil, azimut, elevacion)
    cenital = 90.0 - elevacion
    luces_geo = {}
    luces_mola = {}
    for nombre, escenario in ESCENARIOS.items():
        tau = escenario["tau"] if escenario["tau"] is not None else tau_sol
        componentes = _componentes(irradiancia, cenital, tau)
        luces_geo[nombre] = componentes["global_wm2"]
        difusa = componentes["difusa_wm2"] * fvc
        luces_mola[nombre] = (
            componentes["directa_wm2"] + difusa if visible_sol else difusa
        )

    tierra, _ = spiceypy.spkpos("EARTH", et, "IAU_MARS", "LT+S", "MARS")
    hacia_tierra = tuple(float(t) - float(p) for t, p in zip(tierra, punto))
    distancia_tierra = _vector_norma(hacia_tierra)
    direccion_tierra = tuple(v / distancia_tierra for v in hacia_tierra)
    seno_tierra = max(-1.0, min(1.0, sum(a * b for a, b in zip(vertical, direccion_tierra))))
    elevacion_tierra = math.degrees(math.asin(seno_tierra))
    az_este_tierra = sum(a * b for a, b in zip(este, direccion_tierra))
    az_norte_tierra = sum(a * b for a, b in zip(norte, direccion_tierra))
    azimut_tierra = math.degrees(math.atan2(az_este_tierra, az_norte_tierra)) % 360.0
    visible_tierra_geo = elevacion_tierra > 0.0
    visible_tierra_mola = not tapado(perfil, azimut_tierra, elevacion_tierra)
    return elevacion_tierra, visible_tierra_geo, visible_tierra_mola, luces_geo, luces_mola


def exportar_sitios(generado: str) -> dict[str, Any]:
    resumenes = json.loads((RAIZ / "data" / "resumenes_mola.json").read_text(encoding="utf-8"))
    perfiles = json.loads((RAIZ / "data" / "horizontes.json").read_text(encoding="utf-8"))
    salida = _base("series_anuales_por_sitio", generado)
    salida["periodo"] = {
        "inicio_utc": "2028-03-12",
        "soles_hasta_exclusivo": SOLES_ANO,
        "paso_soles": PASO_SOLES,
        "muestras_por_sol": MUESTRAS_POR_SOL,
    }
    salida["escenarios_polvo"] = {
        nombre: {"tau": datos["tau"], "fuente": datos["fuente"]}
        for nombre, datos in ESCENARIOS.items()
    }
    salida["sitios"] = {}
    et_inicio = spiceypy.str2et(INICIO_ANO)
    segundos_muestra = SEGUNDOS_POR_SOL / MUESTRAS_POR_SOL
    for nombre, lat, lon in SITIOS:
        print(f"Exportando {nombre}…", flush=True)
        perfil = perfiles[nombre]["horizonte_deg"]
        fvc = factor_vista_cielo(perfil)
        frame = _base_sol(lat, lon)
        geometrico = resumenes[nombre]["geometrico"]["soles"]
        real = resumenes[nombre]["real_mola"]["soles"]
        dias = []
        for indice, (geo, mola) in enumerate(zip(geometrico, real)):
            sol = geo["sol"]
            luces_geo = {clave: 0.0 for clave in ESCENARIOS}
            luces_mola = {clave: 0.0 for clave in ESCENARIOS}
            visibles_tierra_geo = visibles_tierra_mola = 0
            et_sol = et_inicio + sol * SEGUNDOS_POR_SOL
            tau_medido = tau_estacional(nombre, geo["ls_grados"])
            # La tabla de Appelbaum empieza en tau 0,1: valores menores (39 soles de
            # Phoenix) se suben a 0,1; da un poco menos de luz, del orden de 1 %.
            tau_sol = max(tau_medido, 0.1)
            for muestra in range(MUESTRAS_POR_SOL):
                et = et_sol + muestra * segundos_muestra
                _, tierra_geo, tierra_mola, muestra_geo, muestra_mola = _luz_y_tierra(et, frame, perfil, fvc, tau_sol)
                visibles_tierra_geo += int(tierra_geo)
                visibles_tierra_mola += int(tierra_mola)
                for clave in ESCENARIOS:
                    luces_geo[clave] += muestra_geo[clave]
                    luces_mola[clave] += muestra_mola[clave]
            for coleccion in (luces_geo, luces_mola):
                for clave in coleccion:
                    coleccion[clave] /= MUESTRAS_POR_SOL
            dias.append({
                "sol": sol,
                "fecha_utc": geo["inicio_utc"],
                "ls_deg": geo["ls_grados"],
                "tau_estacional": tau_medido,
                "tau_estacional_usado": tau_sol,
                "horas_sol_geometrico": geo["horas_sol"],
                "horas_sol_mola": mola["horas_sol"],
                "irradiancia_horizontal_geometrica_wm2": geo["irradiancia_horizontal_media_wm2"],
                "irradiancia_horizontal_mola_wm2": mola["irradiancia_horizontal_media_wm2"],
                "luz_global_geometrico_wm2": luces_geo,
                "luz_global_mola_wm2": luces_mola,
                "horas_tierra_geometrico": visibles_tierra_geo * segundos_muestra / 3600.0,
                "horas_tierra_mola": visibles_tierra_mola * segundos_muestra / 3600.0,
            })
            if (indice + 1) % 25 == 0:
                print(f"  {nombre}: {indice + 1}/{len(geometrico)} soles", flush=True)
        resumen_por_escenario = {}
        for escenario in ESCENARIOS:
            valores = [dia["luz_global_mola_wm2"][escenario] for dia in dias]
            peor = min(dias, key=lambda dia: dia["luz_global_mola_wm2"][escenario])
            resumen_por_escenario[escenario] = {
                "luz_media_wm2": math.fsum(valores) / len(valores),
                "luz_minima_wm2": min(valores),
                "sol_peor": peor["sol"],
                "fecha_peor_utc": peor["fecha_utc"],
                "soles_sin_sol": resumenes[nombre]["real_mola"]["resumen"]["soles_sin_sol"],
            }
        referencia_geo = resumen_por_sol(lat, lon, INICIO_ANO, 0, 1, MUESTRAS_POR_SOL)
        referencia_mola = resumen_por_sol(
            lat, lon, INICIO_ANO, 0, 1, MUESTRAS_POR_SOL, horizonte=perfil
        )
        tierra_geo = horas_tierra_por_sol(lat, lon, INICIO_ANO, 1, MUESTRAS_POR_SOL)[0]
        tierra_mola = horas_tierra_por_sol(
            lat, lon, INICIO_ANO, 1, MUESTRAS_POR_SOL, horizonte=perfil
        )[0]
        salida["sitios"][nombre] = {
            "latitud_deg": lat,
            "longitud_este_deg": lon,
            "factor_vista_cielo": fvc,
            "resumen_geometrico": resumenes[nombre]["geometrico"]["resumen"],
            "resumen_mola": resumenes[nombre]["real_mola"]["resumen"],
            "resumen_por_escenario": resumen_por_escenario,
            "validacion_python": {
                "horas_sol_geometrico": referencia_geo["soles"][0]["horas_sol"],
                "irradiancia_geometrica_wm2": referencia_geo["soles"][0]["irradiancia_horizontal_media_wm2"],
                "horas_sol_mola": referencia_mola["soles"][0]["horas_sol"],
                "irradiancia_mola_wm2": referencia_mola["soles"][0]["irradiancia_horizontal_media_wm2"],
                "horas_tierra_geometrico": tierra_geo,
                "horas_tierra_mola": tierra_mola,
            },
            "soles": dias,
        }
    return salida


def exportar_enlace(generado: str) -> dict[str, Any]:
    cargar()
    muestras = []
    for year in range(2026, 2031):
        for month in range(1, 13):
            fecha = date(year, month, 1).isoformat()
            dato = enlace(fecha)
            muestras.append({"fecha_utc": fecha, **dato})
    eventos = conjunciones("2026-01-01", "2031-01-01")
    salida = _base("enlace_tierra_marte", generado)
    salida["periodo"] = {"desde": "2026-01-01", "hasta_exclusivo": "2031-01-01", "paso": "mensual"}
    salida["muestras"] = muestras
    salida["validacion_python"] = {
        fecha: enlace(fecha)
        for fecha in ("2026-01-01", "2028-03-01", "2030-12-01")
    }
    salida["conjunciones"] = eventos
    return salida


def exportar_pases(generado: str) -> dict[str, Any]:
    fuente = json.loads((RAIZ / "data" / "pases_2026-08-20_2026-09-19.json").read_text(encoding="utf-8"))
    salida = _base("pases_reales_por_nave", generado)
    salida["referencia_nasa"] = fuente["referencia_nasa"]
    salida["sitios"] = fuente["sitios"]
    salida["pases_por_nave"] = {}
    for fila in fuente["resultados"]:
        salida["pases_por_nave"].setdefault(fila["nave"], {"ventana_utc": fila["ventana_utc"], "resultados": []})
        salida["pases_por_nave"][fila["nave"]]["resultados"].append(fila)
    return salida


def main() -> None:
    cargar()
    DESTINO.mkdir(parents=True, exist_ok=True)
    generado = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    salidas = {
        "sitios.json": exportar_sitios(generado),
        "enlace.json": exportar_enlace(generado),
        "pases.json": exportar_pases(generado),
    }
    for nombre, datos in salidas.items():
        (DESTINO / nombre).write_text(json.dumps(datos, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        print(f"{nombre}: {len(datos)} elementos principales")


if __name__ == "__main__":
    main()
