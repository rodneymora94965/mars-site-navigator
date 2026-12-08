"""Carga idempotente de los kernels SPICE locales del proyecto."""

from pathlib import Path
import warnings

import spiceypy


_DIRECTORIO_KERNELS = Path(__file__).resolve().parents[2] / "data" / "kernels"
_ARCHIVOS = ("naif0012.tls", "pck00011.tpc", "de440s.bsp", "marte_centro_alias.bsp")
_cargados = False
_naves_cargadas: set[Path] = set()
_SPK_NAVES_ESPERADOS = (
    "mro_psp79_ssd_mro95a.bsp",
    "m01_map_rec.bsp",
    "em16_tgo_fsp_450_01_20260406_20260919_v01.bsp",
)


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


def cargar_naves() -> list[Path]:
    """Carga los SPK disponibles y avisa con claridad cuáles faltan."""
    directorio = _DIRECTORIO_KERNELS / "naves"
    archivos = sorted(directorio.glob("*.bsp")) if directorio.is_dir() else []
    faltantes = [nombre for nombre in _SPK_NAVES_ESPERADOS if not (directorio / nombre).is_file()]
    if faltantes:
        warnings.warn(
            f"Faltan SPK de naves en {directorio}: {', '.join(faltantes)}",
            RuntimeWarning,
            stacklevel=2,
        )
    if not archivos:
        warnings.warn(
            f"No hay archivos SPK de naves para cargar en {directorio}",
            RuntimeWarning,
            stacklevel=2,
        )
        return []

    for archivo in archivos:
        ruta = archivo.resolve()
        if ruta not in _naves_cargadas:
            spiceypy.furnsh(str(ruta))
            _naves_cargadas.add(ruta)
    return archivos

