# Mars Site Navigator

Base del Mars Site Navigator de Solaris Core. Este repositorio prepara los kernels SPICE y el paquete Python; todavía no implementa los cálculos de luz solar, visibilidad de la Tierra, polvo ni pases de orbitadores.

## Preparación

Con Python 3.11 o más nuevo y `numpy`, `spiceypy` y `pytest` disponibles:

```powershell
python scripts/copiar_kernels.py
python scripts/crear_alias_marte.py
python -m pytest -q
```

Los kernels se guardan en `data/kernels/` y no se incluyen en Git. El alias de Marte se genera localmente a partir del baricentro incluido en `de440s.bsp`.

## Polvo

`mars_site.polvo` calcula la luz directa, difusa y global en superficie con la tabla de Appelbaum y Flood para `0,1 ≤ tau ≤ 6`. `directa_horizontal` permite calcular la componente directa fuera de ese rango sin extrapolar la tabla.

Los escenarios Opportunity y tormenta de 2007 son valores de referencia, no una climatología por estación. La variación del polvo con Ls y con el sitio llega en una ficha posterior.

## Aproximaciones

`de440s.bsp` incluye el baricentro de Marte (NAIF 4), no el centro del planeta (NAIF 499). El archivo `marte_centro_alias.bsp` representa 499 respecto de 4 con posición y velocidad cero entre 2019-01-01 y 2046-01-01, en J2000. Es una aproximación: el centro real se estima a unos 20 cm del baricentro por la influencia de Fobos y Deimos. No se encontró `gm_de440.tpc` en los archivos disponibles para confirmar esa estimación.


## Pases de orbitadores

`mars_site.pases.pases` calcula pases completos sobre una ubicación del sitio con el SPK de la nave cargado en SPICE. Omite los pases que ya estaban en curso al inicio del intervalo o siguen en curso al final. `resumen_pases` agrupa el resultado por fecha UTC y suma la duración diaria.

Con los kernels locales del proyecto cargados, `spiceypy.bodn2c` confirma los códigos NAIF usados por el módulo: `MRO` = −74, `MARS ODYSSEY` = −53, `TRACE GAS ORBITER` = −143 y `MARS EXPRESS` = −41. No se descargaron ni cargaron SPK de naves para esta confirmación; la validación de cobertura y pases reales queda pendiente de contar con esos kernels.

## Horizonte topográfico

`mars_site.horizonte.ModeloElevacion` recibe una grilla equirectangular de alturas en metros sobre una esfera de radio 3 389 500 m. `lat_norte` y `lon_oeste` señalan el centro del píxel superior izquierdo; filas avanzan al sur y columnas al oeste. El perfil calcula la elevación exacta en el plano radial por gran círculos muestreados a la resolución angular de la grilla. Este radio medio es una aproximación y podrá cambiar al incorporar el modelo real de MOLA.

El relieve puede ocultar el Sol o la Tierra en los cálculos de sitio y de luz. La luz difusa conserva el supuesto de T-14: no se aplica un factor de vista del cielo, por lo que el sombreado del horizonte afecta la componente directa, no reduce la difusa.
