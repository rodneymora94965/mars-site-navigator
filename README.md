# Mars Site Navigator

Herramienta educativa de Solaris Core que calcula, para un sitio de Marte, la luz del Sol (con relieve y polvo), cuándo se ve la Tierra, cuánto tarda la señal y cuándo pasan los orbitadores de relevo. Sitios incluidos: Gale, Jezero, Utopia y Phoenix.

**Estado: en desarrollo. Validación pendiente (mayo de 2027).** Cada módulo tiene pruebas contra fuentes independientes (ver la tabla); el modelo tiene límites que se describen abajo.

Página web: `web/index.html` (estática; los datos están precalculados en `web/datos/`). Comprobación de la página contra Python: `web/prueba.html`.

| Qué se calcula | Se compara contra |
|---|---|
| Estaciones (Ls) | The Planetary Society, calendario marciano (17 de 17 fechas en el mismo día) |
| Horas de Sol | Fórmula independiente de la duración del día (dentro de 0,15 h) |
| Luz en el suelo con polvo | Appelbaum y Flood, NASA TM-102299, insolación del Viking Lander 1 (dentro de 3 %) |
| Polvo según la estación | Montabone et al. 2015 y 2020 (LMD); tau habitual de Opportunity según JPL |
| Distancia y conjunciones | JPL Horizons (menos de 1 km); pausa de comandos de la NASA de nov-2023 |
| Pases de orbitadores | Órbitas reales de MRO, Odyssey y TGO (NAIF); NASA, 2 a 4 pases por día |
| Relieve | MOLA (PDS); piso de Jezero contra ESA y DLR |

Proyecto independiente. No está afiliado a la NASA ni respaldado por ella. Licencia MIT para el código; `referencias/polvo_montabone_sitios.csv` es un derivado de datos CC BY-SA 3.0 y conserva esa licencia.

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

Los escenarios Opportunity y tormenta de 2007 son valores fijos de referencia. El polvo según la estación está en la sección "Polvo según la estación".

## Aproximaciones

`de440s.bsp` incluye el baricentro de Marte (NAIF 4), no el centro del planeta (NAIF 499). El archivo `marte_centro_alias.bsp` representa 499 respecto de 4 con posición y velocidad cero entre 2019-01-01 y 2046-01-01, en J2000. Es una aproximación: el centro real se estima a unos 20 cm del baricentro por la influencia de Fobos y Deimos. No se encontró `gm_de440.tpc` en los archivos disponibles para confirmar esa estimación.


## Pases de orbitadores

`mars_site.pases.pases` calcula pases completos sobre una ubicación con los SPK disponibles en `data/kernels/naves/`. Omite eventos que cruzan los bordes del intervalo. `scripts/pases_reales.py` genera `data/pases_2026-08-20_2026-09-19.json` y resume pases con máscaras de 0° y 10° para Jezero, Gale y Utopia. MRO se calcula del 1-jun al 1-jul de 2026 y Odyssey del 1-nov al 1-dic de 2026, usando para cada nave su ventana de cobertura de 30 días.

La comparación con NASA Science, “Mars Relay Network” (5-jun-2026), usa Jezero y máscara de 10°; la página indica entre 2 y 4 pases diarios por orbitador, pero no especifica sitio ni máscara. La prueba usa el intervalo amplio de 1,5 a 4,5 pases/día por esa limitación.

TGO se calcula del 20-ago al 19-sep de 2026 (fin exclusivo, 30 días). El archivo local [`em16_tgo_fsp_450_01_20260406_20260919_v01.bsp`](https://naif.jpl.nasa.gov/pub/naif/EXOMARS2016/kernels/spk/em16_tgo_fsp_450_01_20260406_20260919_v01.bsp) (67 MB) contiene la trayectoria mars-céntrica de TGO: cuerpo `-143`, centro Marte (`499`; `4` es el baricentro). Según el `aareadme.txt` de NAIF, este FSP mezcla datos reconstruidos y predichos. Su cobertura, medida con `spkcov`, cubre la ventana usada. El archivo COG `em16_tgo_cog_454_01_20220101_20260919_v01.bsp` describe `-143000` relativo a `-143`; no sustituye la trayectoria mars-céntrica.

## Horizonte topográfico

`mars_site.horizonte.ModeloElevacion` recibe una grilla equirectangular de alturas en metros sobre una esfera de radio 3 389 500 m. `lat_norte` y `lon_oeste` señalan el centro del píxel superior izquierdo; filas avanzan al sur y columnas al oeste. El perfil calcula la elevación exacta en el plano radial por gran círculos muestreados a la resolución angular de la grilla. Con MOLA, las alturas del areoide se ponen sobre esa esfera; a 200 km de alcance el error es despreciable.

El relieve puede ocultar el Sol o la Tierra en los cálculos de sitio y de luz. El relieve apaga la luz directa cuando tapa el Sol y reduce la difusa con el factor de vista del cielo (ver abajo).

**Actualización (mejora 18):** la luz difusa ahora se multiplica por el factor de vista del cielo de un suelo horizontal con cielo isotrópico: el promedio en azimut de cos²(h), con h la altura del horizonte (Dozier y Frew, 1990, IEEE TGRS 28(5):963-969, caso de pendiente cero). Con MOLA da 0,99825 en Jezero, 0,99173 en Gale, 0,99998 en Utopia y 0,9999 en Phoenix: el relieve de estos sitios tapa menos del 1 % del cielo. El cielo real de Marte no es isotrópico (el polvo brilla más cerca del Sol), así que esto es una aproximación.
`ModeloElevacion.desde_mola` lee las etiquetas PDS3 junto a las teselas MEGDR. Estas declaran enteros MSB signed de 16 bits en metros, 5 632 × 11 520 muestras a 128 px/grado, proyección cilíndrica simple, longitudes este positivas y offsets y límites propios de cada tesela; no declaran factor de escala ni desplazamiento, así que se usan directamente los metros almacenados. Las alturas MOLA son topografía respecto del areoide y se aplican sobre la esfera de radio 3 389 500 m. Esta aproximación esférica introduce un error despreciable en el alcance local de 200 km.

`python scripts/horizontes_reales.py` escribe los perfiles de 0° a 359° en `data/horizontes.json` y los resúmenes anuales T-12 geométricos y con MOLA para Jezero, Gale, Utopia y Phoenix en `data/resumenes_mola.json`.


## Polvo según la estación (mejora 18)

`polvo.tau_estacional(sitio, ls)` da la profundidad óptica visible del polvo para Gale, Jezero, Utopia, Phoenix y Opportunity a partir de la climatología de Montabone et al. (Icarus 251:65-95, 2015; JGR Planets, doi:10.1029/2019JE006111, 2020), mapas diarios "dust scenario" v2.5 de LMD (https://www-mars.lmd.jussieu.fr/mars/dust_climatology), licencia CC BY-SA 3.0.

- `scripts/extraer_polvo.py` (necesita scipy) lee `data/polvo/dustscenario_MY34_v2-5.nc` y `MY35`, que no van en git, y escribe `referencias/polvo_montabone_sitios.csv`. Ese CSV derivado conserva la licencia CC BY-SA 3.0.
- Visible = `cdodtot` (absorción a 9,3 µm, columna total) × 2,6, el factor que indica LMD. Se usa la celda de 3° más cercana.
- La web usa el año 35 (2019-2021, sin tormenta global) como "año típico". En la web, los valores menores que 0,1 (39 soles en Phoenix) se suben a 0,1 porque ahí empieza la tabla de Appelbaum.
- Validación: la mediana en la zona de Opportunity es 0,44; JPL dice que el tau habitual ahí es 0,5.
- **Limitación medida:** el 10-jun-2018 Opportunity midió tau 10,8, y la climatología del año 34 da 3,1 en su celda. Subestima los picos de las tormentas fuertes. Por eso la tormenta se sigue mostrando como escenario fijo (tormenta de 2007, tau 5,5) y no con el año 34.

## Mapa de relieve (mejora 18)

`scripts/mapa_mola.py` genera `web/datos/mapa_mola.png` con el MEGDR de MOLA a 4 píxeles por grado (`data/mola/megt90n000cb.img`, PDS Geosciences Node). Alturas de −8068 m (Hellas) a 21 134 m (Olympus Mons). El sombreado es solo visual.
