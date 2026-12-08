# Referencias para las pruebas de aceptación (no editar)

Estos archivos los prepara Claude. Codex los usa en las pruebas, pero no los cambia.

## horizons_tierra_marte_tdb.csv (para T-02)
- Fuente: JPL Horizons API, consultada el 8-dic-2026.
- Posición y velocidad heliocéntricas de la Tierra (399) y Marte (499), centro 500@10 (Sol), plano eclíptica J2000 (ICRF), km y km/s, tiempo TDB.
- 20 fechas entre 2026 y 2041 por cuerpo.
- Comprobación hecha por Claude: SPICE DE440s (ECLIPJ2000, sin corrección de luz, 'EARTH' y 'MARS BARYCENTER') coincide con Horizons a 0,0002 km como máximo.

## burke2010_minimos_c3.csv (para T-03)
- Fuente: Burke, Falck y McGuire 2010, "Interplanetary Mission Design Handbook: Earth-to-Mars Mission Opportunities 2026 to 2045", NASA/TM-2010-216764. https://ntrs.nasa.gov/citations/20100037210
- C3 mínimo de 2026, 2028, 2031 y 2033, con su tipo (I o II) y sus fechas de salida y llegada (tablas 1 a 5). En 2026 y 2028 también RLA, DLA y velocidad de llegada.
- Comprobación hecha por Claude con un Lambert propio sobre DE440s, en esas mismas fechas: C3 de 9,184 / 8,999 / 8,170 / 7,709 contra 9,144 / 8,928 / 8,237 / 7,781 publicados (diferencias de 0,4 a 0,9 %).
- 2035, 2037 y 2039 quedan FUERA por ahora: las fechas leídas del texto del PDF dan C3 de 35, 63 y 51 contra 10,19, 14,84 y 12,17 publicados. Puede ser un error de lectura o una errata del informe. Claude lo revisa en las páginas impresas 41, 48 y 55 antes de agregarlos.

## propulsion_isp.csv (para T-04)
- Impulso especifico por tecnologia, con la pagina de donde sale cada numero (abiertas el 8-dic-2026).
- Quimica: RL10 de L3Harris (465,5 s el RL10B-2). La pagina no dice si es en vacio; para motores de etapa superior lo es en la practica.
- Nuclear termica: "above 900 s" (NASA, Houts et al.). Aerospace America (1-feb-2023) advierte no exagerar: unas 2 veces la quimica, no 4 o 5. DRACO apuntaba a 900 s.
- Electrica solar: NEXT-C, 4220 s maximo, empuje de 25 a 235 mN. Con ese empuje el viaje NO es impulsivo: Lambert + ecuacion del cohete no lo representa. Queda fuera de T-04 hasta que Roney decida como tratarla.

## misiones_reales.csv (para T-07)
- Perseverance (Cabo Canaveral) y ExoMars 2016 (Baikonur) con fechas de fuente oficial.
- Tianwen-1: llegada 10-feb-2021 (encendido ~11:52 GMT), Spaceflight Now citando a CNSA.
- Latitudes de sitios con fuente: ver datos/sitios_fuentes.csv (Kourou 5,05; Cabo Canaveral SLC-41 28,583; Baikonur 45,6).

- estaciones_marte.csv: fechas UTC de Ls 0, 90, 180 y 270, años marcianos 36 a 40. Fuente: The Planetary Society, "Mars' Calendar" (tabla de Cantor, James y Calvin 2010), https://www.planetary.org/articles/mars-calendar. Comprobado por Claude con SPICE el 8-dic-2026: 17 de 17 en el mismo día UTC (Ls 90 de 2021 cae a las 23:50 del día anterior).

- appelbaum_flujo_neto.csv: función de flujo neto normalizada f(z, tau) en la superficie de Marte, albedo 0,1 (datos de Pollack). Fuente: Appelbaum y Landis, "Feasibility of Solar Power for Mars", NASA, NTRS 19910009888, tabla III (https://ntrs.nasa.gov/api/citations/19910009888/downloads/19910009888.pdf); es la tabla III de Appelbaum y Flood, NASA TM-102299 (1989). Transcrita de la capa de texto del PDF; dígitos dudosos en tau 0,3/20° (0,841) y tau 1,6/20° (0,618). Comprobado por Claude: monótona en z y tau; global ≥ directa en todos los puntos.
- appelbaum_vl1_diario.csv: insolación diaria horizontal en el Viking Lander 1 (22,3° N), tablas II, IV, V y VI de Appelbaum y Flood, NASA TM-102299 (1989), https://ntrs.nasa.gov/citations/19890018252. Unidades del informe: Wh/m² por sol en horas de Marte (1/24 de sol); multiplicar por 24,65/24 para horas terrestres. Prototipo de Claude con SPICE (8-dic-2026): TOA −1,4 a −0,3 %, global −1,7 a +1,1 %.
