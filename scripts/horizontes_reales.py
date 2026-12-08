"""Genera perfiles MOLA y compara la iluminacion anual con el horizonte geometrico."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mars_site.horizonte import ModeloElevacion, perfil_horizonte  # noqa: E402
from mars_site.resumen import resumen_por_sol  # noqa: E402


RAIZ = Path(__file__).resolve().parents[1]
INICIO = "2028 MAR 12 00:00:00 UTC"
SOLES = 669
SITIOS = (
    ("Jezero", 18.4447, 77.4508, "megt44n000hb.img"),
    ("Gale", -4.5895, 137.4417, "megt44n090hb.img"),
    ("Utopia", 25.102, 109.914, "megt44n090hb.img"),
    ("Phoenix", 68.2188, 234.2508, "megt88n180hb.img"),
)


def main() -> None:
    perfiles = {}
    comparaciones = {}
    for nombre, lat, lon, tesela in SITIOS:
        modelo = ModeloElevacion.desde_mola(RAIZ / "data" / "mola" / tesela)
        perfil = perfil_horizonte(
            modelo, lat, lon, altura_observador_m=2.0, distancia_max_km=200.0
        )
        perfiles[nombre] = {
            "latitud_deg": lat,
            "longitud_este_deg": lon,
            "altura_observador_m": 2.0,
            "distancia_max_km": 200.0,
            "azimutes_deg": list(range(360)),
            "horizonte_deg": perfil.tolist(),
            "tesela_inicial": tesela,
        }
        geometrico = resumen_por_sol(lat, lon, INICIO, 0, SOLES, 144, 3)
        real = resumen_por_sol(lat, lon, INICIO, 0, SOLES, 144, 3, horizonte=perfil)
        comparaciones[nombre] = {"geometrico": geometrico, "real_mola": real}
        g, r = geometrico["resumen"], real["resumen"]
        print(
            f"{nombre}: geom min/max sol={g['horas_sol_min']:.3f}/{g['horas_sol_max']:.3f} h, "
            f"luz media={g['irradiancia_horizontal_media_wm2']:.3f} W/m2; "
            f"MOLA min/max sol={r['horas_sol_min']:.3f}/{r['horas_sol_max']:.3f} h, "
            f"luz media={r['irradiancia_horizontal_media_wm2']:.3f} W/m2"
        )

    (RAIZ / "data" / "horizontes.json").write_text(
        json.dumps(perfiles, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (RAIZ / "data" / "resumenes_mola.json").write_text(
        json.dumps(comparaciones, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
