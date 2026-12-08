"""Aceptacion del lector y del relieve MOLA real."""

import math
import re
from pathlib import Path

import numpy as np
import pytest

from mars_site.horizonte import ModeloElevacion, RADIO_MARS_M, _destino


RAIZ = Path(__file__).resolve().parents[1]
MOLA = RAIZ / "data" / "mola"
SITIOS = (
    ("Jezero", 18.4447, 77.4508, "megt44n000hb.img"),
    ("Gale", -4.5895, 137.4417, "megt44n090hb.img"),
    ("Utopia", 25.102, 109.914, "megt44n090hb.img"),
    ("Phoenix", 68.2188, 234.2508, "megt88n180hb.img"),
)
FALTAN = [nombre for _, _, _, nombre in SITIOS if not (MOLA / nombre).is_file()]
pytestmark = pytest.mark.skipif(FALTAN, reason=f"Faltan teselas MOLA: {FALTAN}")


def _campo(etiqueta: Path, nombre: str):
    texto = etiqueta.read_text(encoding="ascii", errors="replace")
    coincidencia = re.search(rf"^\s*{nombre}\s*=\s*([^\r\n]+)", texto, re.M)
    return None if coincidencia is None else coincidencia.group(1).strip().strip('"')


def test_minimo_y_maximo_de_cada_tesela_si_la_etiqueta_los_declara():
    for etiqueta in MOLA.glob("*.lbl"):
        img = etiqueta.with_suffix(".img")
        if not img.exists():
            continue
        modelo = ModeloElevacion.desde_mola(img)
        tile = next(t for t in modelo._teselas_mola if t["ruta"] == img.resolve())
        minimo = _campo(etiqueta, "MINIMUM")
        maximo = _campo(etiqueta, "MAXIMUM")
        if minimo is not None:
            assert float(np.min(tile["datos"])) == pytest.approx(float(minimo.split()[0]))
        if maximo is not None:
            assert float(np.max(tile["datos"])) == pytest.approx(float(maximo.split()[0]))


def test_sitio_perseverance_y_borde_del_crater_jezero(capsys):
    modelo = ModeloElevacion.desde_mola(MOLA / "megt44n000hb.img")
    lat, lon = 18.4447, 77.4508
    piso = modelo.altura_en(lat, lon)
    assert -2800.0 <= piso <= -2500.0, f"piso MOLA de Jezero: {piso:.1f} m"
    azimutes = range(0, 360, 45)
    resultados = []
    paso_m = RADIO_MARS_M * math.radians(modelo.grados_por_pixel)
    distancias = np.arange(paso_m, 30_000.0 + paso_m * 0.25, paso_m)
    dentro = []
    for az in azimutes:
        valores = []
        for distancia in distancias:
            lat2, lon2 = _destino(lat, lon, math.radians(az), float(distancia))
            h = modelo.altura_en(lat2, lon2)
            gamma = distancia / RADIO_MARS_M
            elev = math.degrees(math.atan2(
                (RADIO_MARS_M + h) * math.cos(gamma) - (RADIO_MARS_M + piso + 2.0),
                (RADIO_MARS_M + h) * math.sin(gamma),
            ))
            valores.append(elev)
        inicio = int(np.searchsorted(distancias, 5_000.0))
        fin = int(np.searchsorted(distancias, 30_000.0, side="right"))
        local = np.asarray(valores[inicio:fin])
        i = inicio + int(np.argmax(local))
        distancia_km = float(distancias[i] / 1000.0)
        resultados.append((az, distancia_km, valores[i]))
        dentro.append(5.0 <= distancia_km <= 30.0)
    print("azimut_deg | distancia_km | altura_horizonte_deg")
    for az, distancia, altura in resultados:
        print(f"{az:>10} | {distancia:>12.3f} | {altura:>20.5f}")
    assert sum(dentro) >= 5, f"picos 5–30 km en {sum(dentro)}/8 direcciones: {resultados}"


def test_horizonte_real_coherente_con_descenso_geometrico():
    from mars_site.horizonte import perfil_horizonte

    incidencias = []
    geometrico = -math.degrees(math.acos(RADIO_MARS_M / (RADIO_MARS_M + 2.0)))
    for _, lat, lon, img in SITIOS:
        modelo = ModeloElevacion.desde_mola(MOLA / img)
        suelo = modelo.altura_en(lat, lon)
        perfil = perfil_horizonte(modelo, lat, lon, 2.0, 200.0)
        for az, elev in enumerate(perfil):
            if elev < geometrico - 0.01:
                terrenos = []
                for distancia in np.arange(500.0, 200_001.0, 1000.0):
                    lat2, lon2 = _destino(lat, lon, math.radians(az), float(distancia))
                    terrenos.append(modelo.altura_en(lat2, lon2))
                if min(terrenos) >= suelo:
                    incidencias.append((lat, lon, az, float(elev), suelo))
    assert not incidencias, f"horizonte debajo de esfera sin terreno inferior: {incidencias[:10]}"
