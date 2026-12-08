"""Crea el alias SPK de centro de Marte respecto de su baricentro."""

from pathlib import Path

import numpy as np
import spiceypy


RAIZ = Path(__file__).resolve().parents[1]
KERNELS = RAIZ / "data" / "kernels"
SALIDA = KERNELS / "marte_centro_alias.bsp"


def main() -> None:
    KERNELS.mkdir(parents=True, exist_ok=True)
    lsk = KERNELS / "naif0012.tls"
    if not lsk.is_file():
        raise FileNotFoundError(
            f"Falta {lsk}; primero corré scripts/copiar_kernels.py."
        )

    spiceypy.furnsh(str(lsk))
    inicio = spiceypy.str2et("2019 JAN 1 00:00:00 UTC")
    fin = spiceypy.str2et("2046 JAN 1 00:00:00 UTC")
    if SALIDA.exists():
        SALIDA.unlink()

    handle = spiceypy.spkopn(str(SALIDA), "MARS CENTER APPROXIMATION", 0)
    try:
        spiceypy.spkw08(
            handle,
            499,
            4,
            "J2000",
            inicio,
            fin,
            "MARS CENTER = MARS BARYCENTER",
            1,
            2,
            np.zeros((2, 6)),
            inicio,
            fin - inicio,
        )
    finally:
        spiceypy.spkcls(handle)
        spiceypy.kclear()

    print(f"Creado: {SALIDA}")


if __name__ == "__main__":
    main()

