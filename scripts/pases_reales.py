"""Calcula pases reales de MRO y Odyssey en tres sitios marcianos."""

from __future__ import annotations

import json
import math
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import spiceypy

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mars_site.kernels import _DIRECTORIO_KERNELS, cargar, cargar_naves  # noqa: E402
from mars_site.pases import pases  # noqa: E402


VENTANAS = {
    "MRO": ("2026-06-01T00:00:00", "2026-07-01T00:00:00"),
    "ODYSSEY": ("2026-11-01T00:00:00", "2026-12-01T00:00:00"),
}
SPK_POR_NAVE = {
    "MRO": "mro_psp79_ssd_mro95a.bsp",
    "ODYSSEY": "m01_map_rec.bsp",
}
SPK_TGO_PENDIENTE = "em16_tgo_fsp_450_01_20260406_20260919_v01.bsp"
SITIOS = (
    {"sitio": "Jezero", "latitud_deg": 18.4447, "longitud_este_deg": 77.4508},
    {"sitio": "Gale", "latitud_deg": -4.5895, "longitud_este_deg": 137.4417},
    {"sitio": "Utopia", "latitud_deg": 25.102, "longitud_este_deg": 109.914},
)
DESTINO = Path(__file__).resolve().parents[1] / "data" / "pases_2026-08-20_2026-09-19.json"


def _fechas(inicio: str, fin: str) -> list[date]:
    primera = date.fromisoformat(inicio[:10])
    ultima = date.fromisoformat(fin[:10])
    return [primera + timedelta(days=i) for i in range((ultima - primera).days)]


def _diario(eventos: list[dict[str, Any]], inicio: str, fin: str) -> list[dict[str, Any]]:
    fechas = _fechas(inicio, fin)
    diario = {
        dia.isoformat(): {"cantidad_pases": 0, "minutos_contacto": 0.0}
        for dia in fechas
    }
    for evento in eventos:
        et_inicio = spiceypy.str2et(evento["inicio_utc"])
        et_fin = spiceypy.str2et(evento["fin_utc"])
        dia_inicio = datetime.fromisoformat(evento["inicio_utc"]).date().isoformat()
        if dia_inicio in diario:
            diario[dia_inicio]["cantidad_pases"] += 1
        for dia in fechas:
            et_dia = spiceypy.str2et(f"{dia.isoformat()}T00:00:00")
            solapamiento = max(0.0, min(et_fin, et_dia + 86400.0) - max(et_inicio, et_dia))
            diario[dia.isoformat()]["minutos_contacto"] += solapamiento / 60.0
    return [
        {"fecha_utc": dia, **valores}
        for dia, valores in diario.items()
    ]


def _resultado(nave: str, sitio: dict[str, Any], mascara: float) -> dict[str, Any]:
    inicio, fin = VENTANAS[nave]
    eventos = pases(
        nave,
        sitio["latitud_deg"],
        sitio["longitud_este_deg"],
        inicio,
        fin,
        mascara_grados=mascara,
    )
    diario = _diario(eventos, inicio, fin)
    cantidades = [fila["cantidad_pases"] for fila in diario]
    contactos = [fila["minutos_contacto"] for fila in diario]
    duraciones = [fila["duracion_min"] for fila in eventos]
    return {
        "nave": nave,
        "sitio": sitio["sitio"],
        "mascara_deg": mascara,
        "ventana_utc": {"inicio": inicio, "fin_exclusivo": fin, "dias": len(diario)},
        "resumen": {
            "pases_dia_media": math.fsum(cantidades) / len(diario),
            "pases_dia_min": min(cantidades),
            "pases_dia_max": max(cantidades),
            "duracion_media_min": math.fsum(duraciones) / len(duraciones) if duraciones else 0.0,
            "duracion_max_min": max(duraciones, default=0.0),
            "contacto_min_dia_media": math.fsum(contactos) / len(diario),
            "contacto_min_dia_min": min(contactos),
            "contacto_min_dia_max": max(contactos),
        },
        "diario": diario,
        "pases": eventos,
    }


def generar_resultados() -> dict[str, Any]:
    """Calcula pases para las naves con trayectoria marciana disponible."""
    cargar()
    cargar_naves()
    faltantes = [
        nombre
        for nombre in SPK_POR_NAVE.values()
        if not (_DIRECTORIO_KERNELS / "naves" / nombre).is_file()
    ]
    if faltantes:
        raise FileNotFoundError(f"Faltan kernels de MRO/Odyssey: {', '.join(faltantes)}")
    resultados = [
        _resultado(nave, sitio, mascara)
        for nave in SPK_POR_NAVE
        for sitio in SITIOS
        for mascara in (0.0, 10.0)
    ]
    return {
        "ventanas_por_nave_utc": {
            nave: {"inicio": inicio, "fin_exclusivo": fin, "dias": 30}
            for nave, (inicio, fin) in VENTANAS.items()
        },
        "tgo": {
            "estado": "pendiente",
            "kernel_necesario": SPK_TGO_PENDIENTE,
            "motivo": "El SPK COG local solo da -143000 respecto de -143, no la órbita de TGO respecto de Marte.",
        },
        "referencia_nasa": {
            "pagina": "NASA Science, Mars Relay Network (5-jun-2026)",
            "limitacion": "La página indica 2 a 4 pases diarios por orbitador, pero no especifica sitio ni máscara; la comparación usa Jezero y máscara de 10° con intervalo 1,5–4,5.",
        },
        "sitios": list(SITIOS),
        "resultados": resultados,
    }


def guardar_resultados(resultado: dict[str, Any], destino: Path = DESTINO) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(resultado, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    resultado = generar_resultados()
    guardar_resultados(resultado)
    print(f"JSON: {DESTINO}")
    print("Nave | Sitio | Máscara | Pases/día media (mín–máx) | Duración media/máx (min) | Contacto min/día media (mín–máx)")
    for fila in resultado["resultados"]:
        resumen = fila["resumen"]
        print(
            f"{fila['nave']} | {fila['sitio']} | {fila['mascara_deg']:.0f}° | "
            f"{resumen['pases_dia_media']:.2f} ({resumen['pases_dia_min']}–{resumen['pases_dia_max']}) | "
            f"{resumen['duracion_media_min']:.2f}/{resumen['duracion_max_min']:.2f} | "
            f"{resumen['contacto_min_dia_media']:.2f} ({resumen['contacto_min_dia_min']:.2f}–{resumen['contacto_min_dia_max']:.2f})"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
