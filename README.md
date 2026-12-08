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

`mars_site.pases.pases` calcula pases completos sobre una ubicación con los SPK disponibles en `data/kernels/naves/`. Omite eventos que cruzan los bordes del intervalo. `scripts/pases_reales.py` genera `data/pases_2026-08-20_2026-09-19.json` y resume pases con máscaras de 0° y 10° para Jezero, Gale y Utopia. MRO se calcula del 1-jun al 1-jul de 2026 y Odyssey del 1-nov al 1-dic de 2026, usando para cada nave su ventana de cobertura de 30 días.

La comparación con NASA Science, “Mars Relay Network” (5-jun-2026), usa Jezero y máscara de 10°; la página indica entre 2 y 4 pases diarios por orbitador, pero no especifica sitio ni máscara. La prueba usa el intervalo amplio de 1,5 a 4,5 pases/día por esa limitación.

TGO queda pendiente. El SPK local `em16_tgo_cog_454_01_20220101_20260919_v01.bsp` solo contiene el centro de gravedad `-143000` relativo a TGO `-143`, por lo que no permite obtener su posición respecto de Marte por sí solo. El `aareadme.txt` de NAIF identifica como trayectoria operacional mars-céntrica de TGO el archivo [`em16_tgo_fsp_450_01_20260406_20260919_v01.bsp`](https://naif.jpl.nasa.gov/pub/naif/EXOMARS2016/kernels/spk/em16_tgo_fsp_450_01_20260406_20260919_v01.bsp) (67 MB), con cuerpo `-143` y centro Marte (`499`; `4` es el baricentro). Contiene datos reconstruidos y predichos. No se descargó. La prueba TGO se salta con un mensaje que identifica este kernel pendiente.

## Horizonte topográfico

`mars_site.horizonte.ModeloElevacion` recibe una grilla equirectangular de alturas en metros sobre una esfera de radio 3 389 500 m. `lat_norte` y `lon_oeste` señalan el centro del píxel superior izquierdo; filas avanzan al sur y columnas al oeste. El perfil calcula la elevación exacta en el plano radial por gran círculos muestreados a la resolución angular de la grilla. Este radio medio es una aproximación y podrá cambiar al incorporar el modelo real de MOLA.

El relieve puede ocultar el Sol o la Tierra en los cálculos de sitio y de luz. La luz difusa conserva el supuesto de T-14: no se aplica un factor de vista del cielo, por lo que el sombreado del horizonte afecta la componente directa, no reduce la difusa.
