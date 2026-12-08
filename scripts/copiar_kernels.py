"""Copia kernels SPICE disponibles en la carpeta local del proyecto NASA."""

from pathlib import Path
import shutil
import sys


ARCHIVOS = ("de440s.bsp", "naif0012.tls", "pck00011.tpc")
ORIGEN = (
    Path(__file__).resolve().parents[2]
    / "proyecto Nasa 2026"
    / "luna_polo_sur"
    / "kernels"
)
DESTINO = Path(__file__).resolve().parents[1] / "data" / "kernels"


def main() -> int:
    faltantes = [nombre for nombre in ARCHIVOS if not (ORIGEN / nombre).is_file()]
    if faltantes:
        print(f"No se encontraron en {ORIGEN}: {', '.join(faltantes)}.", file=sys.stderr)
        print(
            "Descarga los kernels faltantes desde "
            "https://naif.jpl.nasa.gov/pub/naif/generic_kernels/ "
            "y colócalos en esa carpeta.",
            file=sys.stderr,
        )
        return 1

    DESTINO.mkdir(parents=True, exist_ok=True)
    for nombre in ARCHIVOS:
        shutil.copy2(ORIGEN / nombre, DESTINO / nombre)
        print(f"Copiado: {nombre}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

