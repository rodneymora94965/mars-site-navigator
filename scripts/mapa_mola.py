"""Genera web/datos/mapa_mola.png: relieve sombreado de Marte con MOLA.

Lee data/mola/megt90n000cb.img (MEGDR de MOLA a 4 píxeles por grado,
1440 × 720, enteros de 16 bits MSB, metros respecto del areoide; formato
tomado de megt90n000cb.lbl). Centra el mapa en 0° (de -180° a 180° este)
para que coincida con la cuadrícula de la página. El sombreado es solo
visual (luz desde el noroeste); los colores son la altura.
Fuente: Smith et al., MGS MOLA MEGDR, PDS Geosciences Node.
"""

from pathlib import Path

import numpy as np
from PIL import Image

RAIZ = Path(__file__).resolve().parents[1]


def main() -> None:
    datos = np.fromfile(RAIZ / "data" / "mola" / "megt90n000cb.img", dtype=">i2")
    altura = datos.reshape(720, 1440).astype(float)
    altura = np.roll(altura, 720, axis=1)  # 0..360 este -> -180..180 este
    dy, dx = np.gradient(altura, 14800.0)  # unos 14,8 km por píxel en el ecuador
    pendiente = np.arctan(np.hypot(dx, dy) * 12.0)
    aspecto = np.arctan2(-dx, dy)
    sol_az, sol_alt = np.radians(315.0), np.radians(40.0)
    sombra = (np.sin(sol_alt) * np.cos(pendiente)
              + np.cos(sol_alt) * np.sin(pendiente) * np.cos(sol_az - aspecto))
    sombra = np.clip(sombra, 0, 1)
    norm = np.clip((altura + 8000.0) / 18000.0, 0, 1)
    bajo = np.array([40, 55, 70.0]); alto = np.array([200, 120, 75.0])
    color = bajo[None, None, :] * (1 - norm[..., None]) + alto[None, None, :] * norm[..., None]
    color = color * (0.35 + 1.1 * sombra[..., None])
    imagen = Image.fromarray(np.clip(color, 0, 255).astype(np.uint8)).resize((720, 360), Image.LANCZOS)
    destino = RAIZ / "web" / "datos" / "mapa_mola.png"
    imagen.save(destino, optimize=True)
    print(destino, destino.stat().st_size, "bytes; altura", altura.min(), altura.max())


if __name__ == "__main__":
    main()
