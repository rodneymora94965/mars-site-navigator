"""Extrae el polvo estacional de la climatología de Montabone para los sitios.

Lee los mapas diarios "dust scenario" (LMD, versión 2.5) que Roney bajó a
data/polvo/ y escribe referencias/polvo_montabone_sitios.csv con la
profundidad óptica visible en cada sol del año marciano.

- Variable: cdodtot (absorción a 9,3 µm, columna total hasta la superficie).
- Visible: cdodtot × 2,6, el factor que recomienda la página de LMD
  (https://www-mars.lmd.jussieu.fr/mars/dust_climatology).
- Celda: la más cercana de la grilla de 3° × 3°.
Necesita scipy (scipy.io.netcdf_file); el resto del proyecto no.

Datos: Montabone et al. (2015, Icarus 251:65-95; 2020, JGR Planets,
doi:10.1029/2019JE006111), licencia CC BY-SA 3.0. El CSV derivado conserva
esa licencia.
"""

import csv
from pathlib import Path

import numpy as np
from scipy.io import netcdf_file

RAIZ = Path(__file__).resolve().parents[1]
SITIOS = {
    "Jezero": (18.4447, 77.4508),
    "Gale": (-4.5895, 137.4417),
    "Utopia": (25.102, 109.914),
    "Phoenix": (68.2188, 234.2508),
    "Opportunity": (-1.9462, 354.4734),
}
FACTOR_VISIBLE = 2.6


def main() -> None:
    filas = []
    for anio in (34, 35):
        ruta = RAIZ / "data" / "polvo" / f"dustscenario_MY{anio}_v2-5.nc"
        archivo = netcdf_file(ruta, "r", mmap=False)
        lat = archivo.variables["latitude"][:].copy()
        lon = archivo.variables["longitude"][:].copy()
        ls = archivo.variables["Ls"][:].copy()
        soy = archivo.variables["SOY"][:].copy()
        total = archivo.variables["cdodtot"][:].copy()
        archivo.close()
        for nombre, (la, lo) in SITIOS.items():
            lo180 = ((lo + 180.0) % 360.0) - 180.0
            i = int(np.argmin(np.abs(lat - la)))
            j = int(np.argmin(np.abs(((lon - lo180 + 180.0) % 360.0) - 180.0)))
            for k in range(len(ls)):
                filas.append({
                    "ano_marciano": anio,
                    "sol_del_ano": int(soy[k]),
                    "ls_grados": round(float(ls[k]), 3),
                    "sitio": nombre,
                    "tau_visible": round(float(total[k, i, j]) * FACTOR_VISIBLE, 4),
                })
    destino = RAIZ / "referencias" / "polvo_montabone_sitios.csv"
    with destino.open("w", newline="", encoding="utf-8") as salida:
        escritor = csv.DictWriter(salida, fieldnames=list(filas[0]))
        escritor.writeheader()
        escritor.writerows(filas)
    print(f"{len(filas)} filas en {destino}")


if __name__ == "__main__":
    main()
