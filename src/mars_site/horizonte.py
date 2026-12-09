"""Horizonte topográfico sobre una grilla equirectangular marciana."""

from dataclasses import dataclass
from pathlib import Path
import re

import numpy as np


RADIO_MARS_M = 3_389_500.0


@dataclass(frozen=True)
class ModeloElevacion:
    """Grilla en metros; las coordenadas son los centros de sus píxeles.

    ``lat_norte`` y ``lon_oeste`` identifican el centro de la celda superior
    izquierda. Las filas crecen hacia el sur y las columnas hacia el oeste.
    """

    alturas_m: np.ndarray
    lat_norte: float
    lon_oeste: float
    grados_por_pixel: float
    _teselas_mola: tuple = ()

    def __post_init__(self):
        alturas = np.asarray(self.alturas_m)
        if alturas.ndim != 2 or not alturas.size:
            raise ValueError("alturas_m debe ser una grilla bidimensional no vacía")
        if not self._teselas_mola and not np.all(np.isfinite(alturas)):
            raise ValueError("alturas_m debe contener alturas finitas")
        if not 0.0 < self.grados_por_pixel < 180.0:
            raise ValueError("grados_por_pixel debe estar entre 0 y 180")
        if not -90.0 <= self.lat_norte <= 90.0:
            raise ValueError("lat_norte debe estar entre -90 y 90 grados")
        object.__setattr__(self, "alturas_m", alturas)

    @classmethod
    def desde_mola(cls, ruta_img: str | Path) -> "ModeloElevacion":
        """Abre una MEGDR MOLA usando su etiqueta PDS3.

        Las etiquetas de estas teselas declaran ``SAMPLE_TYPE = MSB_INTEGER``,
        ``SAMPLE_BITS = 16`` y ``UNIT = METER``: enteros signed big-endian en
        metros, sin factor de escala ni desplazamiento adicional. Declaran
        5 632 líneas por 11 520 muestras, resolución 128 píxeles/grado,
        proyección cilíndrica simple, longitudes positivas al este y offsets
        de línea/muestra específicos por producto. Las cotas geográficas
        ``MINIMUM/MAXIMUM_LATITUDE`` y ``WESTERNMOST/EASTERNMOST_LONGITUDE``
        de cada etiqueta fijan el alcance de cada tesela.
        """
        ruta = Path(ruta_img)
        etiquetas = sorted(ruta.parent.glob("*.lbl"))
        if not etiquetas:
            etiqueta = ruta.with_suffix(".lbl")
            if etiqueta.exists():
                etiquetas = [etiqueta]
        teselas = []
        elegida = None
        for lbl in etiquetas:
            texto = lbl.read_text(encoding="ascii", errors="replace")
            campos = {
                clave.upper(): valor.strip().strip('"')
                for clave, valor in re.findall(
                    r"^\s*([A-Z][A-Z0-9_]*)\s*=\s*([^\r\n]+)", texto, re.M
                )
            }

            def numero(nombre):
                valor = campos[nombre].split()[0]
                return float(valor)

            img = lbl.with_suffix(".img")
            if not img.exists():
                continue
            lines, samples = int(numero("LINES")), int(numero("LINE_SAMPLES"))
            bits = int(numero("SAMPLE_BITS"))
            if campos["SAMPLE_TYPE"].upper() != "MSB_INTEGER" or bits != 16:
                raise ValueError(f"Formato MOLA no soportado en {lbl.name}")
            if campos.get("UNIT", "").upper() != "METER":
                raise ValueError(f"Unidad MOLA no soportada en {lbl.name}")
            expected_bytes = lines * samples * bits // 8
            if img.stat().st_size != expected_bytes:
                raise ValueError(
                    f"{img.name}: {img.stat().st_size} bytes, etiqueta espera {expected_bytes}"
                )
            arr = np.memmap(img, dtype=">i2", mode="r", shape=(lines, samples))
            tile = {
                "ruta": img.resolve(),
                "datos": arr,
                "lineas": lines,
                "muestras": samples,
                "res": numero("MAP_RESOLUTION"),
                "centro_lon": numero("CENTER_LONGITUDE"),
                "line_offset": numero("LINE_PROJECTION_OFFSET"),
                "sample_offset": numero("SAMPLE_PROJECTION_OFFSET"),
                "lat_min": numero("MINIMUM_LATITUDE"),
                "lat_max": numero("MAXIMUM_LATITUDE"),
                "lon_west": numero("WESTERNMOST_LONGITUDE"),
                "lon_east": numero("EASTERNMOST_LONGITUDE"),
                "escala": float(campos.get("SCALING_FACTOR", "1").split()[0]),
                "desplazamiento": float(campos.get("OFFSET", "0").split()[0]),
            }
            teselas.append(tile)
            if img.resolve() == ruta.resolve():
                elegida = tile
        if elegida is None:
            raise FileNotFoundError(f"No se encontró etiqueta compatible para {ruta}")
        return cls(
            elegida["datos"], elegida["lat_max"], elegida["lon_west"],
            1.0 / elegida["res"], tuple(teselas)
        )

    def altura_en(self, latitud: float, lon_este: float) -> float:
        latitud = float(latitud)
        if self._teselas_mola:
            lon_este = float(lon_este) % 360.0
            for tile in self._teselas_mola:
                if not (tile["lat_min"] - 1e-9 <= latitud <= tile["lat_max"] + 1e-9):
                    continue
                if not (tile["lon_west"] - 1e-9 <= lon_este <= tile["lon_east"] + 1e-9):
                    continue
                fila = int(round(tile["line_offset"] - latitud * tile["res"])) - 1
                muestra = int(round(
                    (lon_este - tile["centro_lon"]) * tile["res"]
                    + tile["sample_offset"]
                )) - 1
                if 0 <= fila < tile["lineas"] and 0 <= muestra < tile["muestras"]:
                    raw = float(tile["datos"][fila, muestra])
                    return raw * tile["escala"] + tile["desplazamiento"]
            raise ValueError(
                f"las teselas cargadas no cubren latitud {latitud} y longitud {lon_este}"
            )
        lon_oeste = (-float(lon_este)) % 360.0
        fila = int(round((self.lat_norte - latitud) / self.grados_por_pixel))
        diferencia_lon = (lon_oeste - self.lon_oeste + 180.0) % 360.0 - 180.0
        columna = int(round(diferencia_lon / self.grados_por_pixel))
        if not (0 <= fila < self.alturas_m.shape[0]):
            raise ValueError("el modelo no cubre la latitud solicitada")
        if not (0 <= columna < self.alturas_m.shape[1]):
            raise ValueError("el modelo no cubre la longitud solicitada")
        return float(self.alturas_m[fila, columna])


def _destino(latitud: float, lon_este: float, azimut: float, distancia_m: float):
    phi1 = np.radians(latitud)
    lam1 = np.radians(lon_este)
    delta = distancia_m / RADIO_MARS_M
    seno_phi2 = np.sin(phi1) * np.cos(delta) + np.cos(phi1) * np.sin(delta) * np.cos(azimut)
    phi2 = np.arcsin(np.clip(seno_phi2, -1.0, 1.0))
    lam2 = lam1 + np.arctan2(
        np.sin(azimut) * np.sin(delta) * np.cos(phi1),
        np.cos(delta) - np.sin(phi1) * np.sin(phi2),
    )
    return float(np.degrees(phi2)), float(np.degrees(lam2) % 360.0)


def perfil_horizonte(
    modelo: ModeloElevacion,
    lat: float,
    lon_este: float,
    altura_observador_m: float = 2.0,
    distancia_max_km: float = 200.0,
    paso_azimut_grados: float = 1.0,
) -> np.ndarray:
    """Calcula el horizonte por azimut, desde el norte y en sentido horario."""
    if altura_observador_m < 0.0:
        raise ValueError("altura_observador_m no puede ser negativa")
    if distancia_max_km <= 0.0:
        raise ValueError("distancia_max_km debe ser positiva")
    if not 0.0 < paso_azimut_grados <= 360.0:
        raise ValueError("paso_azimut_grados debe estar entre 0 y 360")

    paso_m = RADIO_MARS_M * np.radians(modelo.grados_por_pixel)
    distancias = np.arange(paso_m, distancia_max_km * 1000.0 + paso_m * 0.25, paso_m)
    if not len(distancias):
        raise ValueError("distancia_max_km debe cubrir al menos un píxel")
    azimutes = np.arange(0.0, 360.0, paso_azimut_grados)
    resultado = np.empty(len(azimutes), dtype=float)

    altura_suelo = modelo.altura_en(lat, lon_este)
    radio_observador = RADIO_MARS_M + altura_suelo + altura_observador_m
    for indice, azimut_grados in enumerate(azimutes):
        azimut = np.radians(azimut_grados)
        maximo = -90.0
        for distancia in distancias:
            lat2, lon2 = _destino(lat, lon_este, azimut, float(distancia))
            altura_terreno = modelo.altura_en(lat2, lon2)
            gamma = distancia / RADIO_MARS_M
            radio_terreno = RADIO_MARS_M + altura_terreno
            vertical = radio_terreno * np.cos(gamma) - radio_observador
            horizontal = radio_terreno * np.sin(gamma)
            elevacion = float(np.degrees(np.arctan2(vertical, horizontal)))
            maximo = max(maximo, elevacion)
        resultado[indice] = maximo
    return resultado


def tapado(perfil: np.ndarray, azimut_grados: float, elevacion_grados: float) -> bool:
    """Indica si un cuerpo queda por debajo del perfil circular de horizonte."""
    valores = np.asarray(perfil, dtype=float)
    if valores.ndim != 1 or not valores.size:
        raise ValueError("perfil debe ser un arreglo unidimensional no vacío")
    posicion = (float(azimut_grados) % 360.0) * len(valores) / 360.0
    posicion_entera = np.floor(posicion)
    inferior = int(posicion_entera) % len(valores)
    superior = (inferior + 1) % len(valores)
    fraccion = posicion - posicion_entera
    horizonte = valores[inferior] + (valores[superior] - valores[inferior]) * fraccion
    return float(elevacion_grados) < horizonte


def factor_vista_cielo(perfil) -> float:
    """Fracción del cielo visible para una superficie horizontal, entre 0 y 1.

    Supone cielo difuso isotrópico. Para un suelo horizontal, el factor es el
    promedio en azimut de cos²(h), con h la altura del horizonte en ese azimut
    (Dozier y Frew, 1990, IEEE TGRS 28(5):963-969, ec. para pendiente cero).
    Las alturas negativas se toman como 0: una superficie horizontal no ve
    cielo por debajo de su propio plano. Marte liso da 1; un horizonte parejo
    de altura α da cos²α.
    """
    valores = np.asarray(perfil, dtype=float)
    if valores.ndim != 1 or not valores.size:
        raise ValueError("perfil debe ser un arreglo unidimensional no vacío")
    alturas = np.radians(np.clip(valores, 0.0, 90.0))
    return float(np.mean(np.cos(alturas) ** 2))
