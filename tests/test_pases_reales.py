"""Aceptación de pases reales para MRO y Odyssey; TGO queda pendiente."""

import math

import pytest
import spiceypy

from mars_site.kernels import _DIRECTORIO_KERNELS, cargar, cargar_naves
from mars_site.pases import NAVES
from scripts.pases_reales import SPK_POR_NAVE, SPK_TGO_PENDIENTE, VENTANAS, generar_resultados


def _exigir_mro_odyssey():
    faltantes = [
        nombre
        for nombre in SPK_POR_NAVE.values()
        if not (_DIRECTORIO_KERNELS / "naves" / nombre).is_file()
    ]
    if faltantes:
        pytest.skip(f"faltan kernels de MRO/Odyssey: {', '.join(faltantes)}")
    cargar()
    cargar_naves()


@pytest.fixture(scope="session")
def resultados_reales():
    _exigir_mro_odyssey()
    return generar_resultados()


def test_cobertura_mro_y_odyssey_en_sus_ventanas():
    _exigir_mro_odyssey()
    for nave, archivo in SPK_POR_NAVE.items():
        inicio, fin = (spiceypy.str2et(x) for x in VENTANAS[nave])
        cobertura = spiceypy.spkcov(str(_DIRECTORIO_KERNELS / "naves" / archivo), NAVES[nave])
        assert any(
            spiceypy.wnfetd(cobertura, i)[0] <= inicio
            and spiceypy.wnfetd(cobertura, i)[1] >= fin
            for i in range(spiceypy.wncard(cobertura))
        ), f"{nave} no cubre su ventana de 30 días"


def test_tgo_pendiente_por_kernel_de_trayectoria_marscentrica():
    if not (_DIRECTORIO_KERNELS / "naves" / SPK_TGO_PENDIENTE).is_file():
        pytest.skip(
            f"TGO pendiente: falta {SPK_TGO_PENDIENTE}; el SPK COG local solo da -143000 relativo a -143."
        )
    pytest.skip("TGO: integrar la trayectoria mars-céntrica una vez disponible el SPK y validar su centro.")


def test_pases_diarios_compatibles_con_referencia_nasa(resultados_reales):
    filas = [
        fila
        for fila in resultados_reales["resultados"]
        if fila["sitio"] == "Jezero" and fila["mascara_deg"] == 10.0
    ]
    assert {fila["nave"] for fila in filas} == set(SPK_POR_NAVE)
    for fila in filas:
        media = fila["resumen"]["pases_dia_media"]
        assert 1.5 <= media <= 4.5, f"{fila['nave']}: {media:.3f} pases/día"


def test_duracion_de_pase_no_supera_limite_cenital(resultados_reales):
    radio_maximo_km = {nave: 0.0 for nave in SPK_POR_NAVE}
    for nave, archivo in SPK_POR_NAVE.items():
        inicio, fin = (spiceypy.str2et(x) for x in VENTANAS[nave])
        et = inicio
        while et <= fin:
            posicion, _ = spiceypy.spkpos(str(NAVES[nave]), et, "J2000", "NONE", "MARS")
            radio = math.sqrt(sum(float(componente) ** 2 for componente in posicion))
            radio_maximo_km[nave] = max(radio_maximo_km[nave], radio)
            et += 60.0

    for nave, radio_orbita in radio_maximo_km.items():
        semiarco = math.acos(3389.5 / radio_orbita)
        periodo_s = 2.0 * math.pi * math.sqrt(radio_orbita**3 / 42828.37)
        limite_min = (semiarco / math.pi) * (periodo_s / 60.0) * 1.10
        for fila in resultados_reales["resultados"]:
            if fila["nave"] == nave:
                assert fila["resumen"]["duracion_max_min"] <= limite_min, (
                    f"{nave}/{fila['sitio']}/{fila['mascara_deg']}°: "
                    f"{fila['resumen']['duracion_max_min']:.3f} > {limite_min:.3f} min"
                )
