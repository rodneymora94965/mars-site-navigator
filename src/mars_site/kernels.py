"""Carga idempotente de los kernels SPICE locales del proyecto."""

from pathlib import Path

import spiceypy


_DIRECTORIO_KERNELS = Path(__file__).resolve().parents[2] / "data" / "kernels"
_ARCHIVOS = ("naif0012.tls", "pck00011.tpc", "de440s.bsp", "marte_centro_alias.bsp")
_cargados = False


def cargar() -> None:
    """Carga una sola vez los kernels requeridos por el navegador."""
    global _cargados
    if _cargados:
        return

    faltantes = [nombre for nombre in _ARCHIVOS if not (_DIRECTORIO_KERNELS / nombre).is_file()]
    if "marte_centro_alias.bsp" in faltantes:
        raise FileNotFoundError(
            "Falta data/kernels/marte_centro_alias.bsp; corré scripts/crear_alias_marte.py."
        )
    if faltantes:
        raise FileNotFoundError(
            f"Faltan kernels en {_DIRECTORIO_KERNELS}: {', '.join(faltantes)}; "
            "corré scripts/copiar_kernels.py."
        )

    for nombre in _ARCHIVOS:
        spiceypy.furnsh(str(_DIRECTORIO_KERNELS / nombre))
    _cargados = True

