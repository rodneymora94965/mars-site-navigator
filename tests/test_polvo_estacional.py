"""Polvo estacional de la climatología de Montabone (LMD v2.5)."""

import csv
import math
import statistics
from pathlib import Path

from mars_site.polvo import tau_estacional

CSV = Path(__file__).resolve().parents[1] / "referencias" / "polvo_montabone_sitios.csv"


def _serie(ano, sitio):
    with CSV.open(newline="", encoding="utf-8") as archivo:
        return [(float(f["ls_grados"]), float(f["tau_visible"]))
                for f in csv.DictReader(archivo)
                if int(f["ano_marciano"]) == ano and f["sitio"] == sitio]


def test_interpolacion_devuelve_los_nodos():
    for ls, tau in _serie(35, "Jezero")[::50]:
        assert math.isclose(tau_estacional("Jezero", ls), tau, abs_tol=1e-9)


def test_opportunity_tipico_contra_jpl():
    """JPL (16-ago-2018): el tau habitual en la zona de Opportunity es 0,5."""
    taus = [t for _, t in _serie(35, "Opportunity")]
    assert 0.35 <= statistics.median(taus) <= 0.65


def test_limitacion_documentada_tormenta_2018():
    """Opportunity midió tau 10,8 el 10-jun-2018 (Ls 190,8, año 34).

    La climatología da unos 3,1 en su celda: subestima el pico. Esta prueba
    fija esa limitación para que no se olvide ni cambie sin aviso.
    """
    valor = tau_estacional("Opportunity", 190.8, ano_marciano=34)
    assert 2.8 <= valor <= 3.4
    assert valor < 10.8 / 3


def test_sitios_dentro_de_la_tabla_en_el_ano_tipico():
    for sitio in ("Jezero", "Gale", "Utopia", "Phoenix"):
        assert max(t for _, t in _serie(35, sitio)) <= 6.0
