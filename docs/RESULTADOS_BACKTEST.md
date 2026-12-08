# Resultados del backtest de la estrategia FVG → IFVG en NQ

Fecha: diciembre de 2026. Rama: `backtest-performance-and-data` (PR #1).

## Conclusión

**Ninguna variante probada tiene una ventaja demostrada.** En 12 años de datos ajustados por rolls, la
configuración actual (confirmación en 1m, entrada límite en el punto medio del IFVG, stop `last_swings`,
salida en TP1) da **+0.006R ± 0.030 por trade** neto de costos (897 trades), que es cero. Sin la
confirmación en 1m la estrategia pierde de forma consistente: −0.089R ± 0.016, negativa en los 12 años.

Todas las variantes que parecían positivas en los datos de diseño fallaron en su prueba fuera de muestra
preregistrada. No se recomienda operar en real con estas alertas.

## Datos

| Archivo | Contenido | Costo Databento |
|---|---|---|
| `data/NQ_1m_2021-2026.csv` (+ `.dbn.zst`) | `NQ.v.0`, `GLBX.MDP3`, `ohlcv-1m`, 2021-01-01 → 2026-12-01 | $7.64 |
| `data/NQ_1m_2015-2020.csv` (+ `.dbn.zst`) | Igual, 2015-01-01 → 2021-01-01, 2,056,379 barras | $7.51 |
| `data/NQ_roll_gaps.csv` | Salto medido en cada uno de los 47 rolls | $0.0101 |
| `data/*_adj.csv` | Series ajustadas hacia atrás (aditivo) por los rolls | — |

- `NQ.v.0` es el contrato de mayor volumen. Cambia de contrato cada trimestre a las 00:00 UTC.
- Sin ajustar, cada roll crea un salto: entre −17 y +29 pts en 2015–2020, y de hasta 318 pts en 2021–2026.
- `adjust-rolls` mide cada salto con el contrato nuevo durante la hora previa al roll; los 47 se midieron
  con 23 a 60 minutos superpuestos. Tras el ajuste, el salto en la barra del roll queda en una mediana de
  0.75 pts (máximo 3.25), y las dos series se unen sin corte.
- Ninguno de los archivos tiene duplicados, velas OHLC inválidas ni precios fuera del tick de 0.25.

## Cómo se mide

- **R realizado por trade simulado, neto de costos:**
  - La entrada límite solo se llena si el precio la toca. Si no la toca en `entry_expiry_bars` (60), el
    setup queda `NO_TRIGGER`.
  - En la vela del fill solo cuenta el stop.
  - Las velas que tocan stop y target a la vez se resuelven según `ambiguous_bar_policy`.
  - Costos: comisión de $5 por contrato y 1 tick de deslizamiento.
  - Tiempo máximo en el trade: 390 barras.
  - Las métricas se calculan solo sobre trades con fill. Se reporta la media ± error estándar.
- **TP1, TP2 y TP3** son tres salidas alternativas para el mismo setup: se cierra toda la posición en el
  target 1, 2 o 3.
- **Separación de datos:**
  - Diseño: 2021–2024.
  - Validación única: 2025–2026.
  - Segunda validación: 2015–2020, comprada después.
  - Cada prueba fuera de muestra se preregistró antes de correrla: regla, salida y criterio de éxito.
- Cada año se corre como un backtest independiente que arranca en frío. Así los años se procesan en
  paralelo.

## Historia de los resultados

### 1. Métricas infladas (motor anterior, 2021–2026)

El reporte original daba **+0.68R por trade**. Contaba cada ganador como 2R y daba por llenada toda
entrada. Medido con trades simulados, el mismo motor daba −0.051R (TP1), −0.029R (TP2) y −0.016R (TP3)
en unos 5,760 trades, con unos 4.5 setups por día y un riesgo medio de ~84 pts.

### 2. Análisis por dimensión

El score no discriminaba: el sweep, el MSS y el IFVG fresco estaban presentes en casi el 100 % de los
setups, porque el código aceptaba cualquier sweep o MSS pasado. Se implementó la **secuencia ordenada
en el tiempo** (sweep → desplazamiento → MSS → IFVG → retest, con ventanas de barras). Bajó a ~2.1
setups por día, con −0.02R a −0.07R por trade.

Un aparente edge en sweeps del premarket era un artefacto: usaba el máximo y mínimo del premarket
mientras la ventana seguía abierta, y desapareció con los niveles finales de la spec.

### 3. Selección de liquidez, confirmación en 1m y stops (datos sin ajustar, diseño 2021–2024)

Todas usan la secuencia y los niveles de la spec: PMH/PML finales, día Globex desde las 18:00, sesiones
Asia y Londres.

| Variante | Qué cambia | Setups | Trades | TP1 | TP2 | TP3 |
|---|---|---|---|---|---|---|
| V0_all | Todos los niveles, sin confirmación | 1,630 | 1,323 | −0.071 ± 0.025 | −0.060 ± 0.033 | −0.049 ± 0.037 |
| V1_key | Solo niveles clave (PDH/PDL, PM, sesiones) | 836 | 703 | −0.067 ± 0.033 | −0.088 ± 0.042 | −0.076 ± 0.047 |
| V2_key_s15 | Clave + swings de 15m | 1,620 | 1,357 | −0.065 ± 0.025 | −0.053 ± 0.032 | −0.042 ± 0.036 |
| V3_key_s5_15 | Clave + swings de 5m y 15m | 2,042 | 1,679 | −0.046 ± 0.022 | −0.033 ± 0.029 | −0.030 ± 0.033 |
| V4_key_equal | Clave + máximos y mínimos iguales | 1,743 | 1,412 | −0.066 ± 0.025 | −0.050 ± 0.032 | −0.036 ± 0.036 |
| C1_confirm_close | Confirmación 1m, entrada a mercado | 585 | 585 | −0.041 ± 0.036 | −0.052 ± 0.045 | −0.064 ± 0.048 |
| **C2_confirm_mid** | Confirmación 1m, límite en el punto medio | 585 | 313 | **+0.049 ± 0.050** | +0.007 ± 0.065 | −0.018 ± 0.071 |
| S1_swing | C2 con stop `swing` | 544 | 105 | +0.041 ± 0.096 | +0.061 ± 0.134 | +0.156 ± 0.164 |
| S2_retest | C2 con stop `retest` | 483 | 22 | +0.057 ± 0.221 | +0.053 ± 0.318 | +0.233 ± 0.410 |
| S3_zone | C2 con stop `zone` | 420 | 3 | — | — | — |
| S4_atr | C2 con stop 1.5 × ATR | 575 | 176 | −0.068 ± 0.076 | −0.052 ± 0.103 | +0.021 ± 0.127 |
| S5_retest_min15 | C2 con stop `retest`, mínimo 15 pts | 545 | 93 | −0.165 ± 0.104 | −0.141 ± 0.143 | −0.067 ± 0.178 |
| M1_swing | Entrada a mercado, stop `swing` | 544 | 544 | −0.069 ± 0.042 | −0.042 ± 0.057 | −0.039 ± 0.066 |
| M2_retest | Entrada a mercado, stop `retest` | 483 | 483 | −0.079 ± 0.046 | −0.060 ± 0.063 | −0.095 ± 0.073 |
| M4_atr | Entrada a mercado, stop 1.5 × ATR | 575 | 575 | −0.090 ± 0.040 | −0.063 ± 0.054 | −0.068 ± 0.061 |
| M5_retest_min15 | Entrada a mercado, `retest` mínimo 15 pts | 545 | 545 | −0.091 ± 0.043 | −0.071 ± 0.059 | −0.067 ± 0.069 |

- Con entrada límite en el punto medio, los stops ajustados casi nunca se llenan (S2: 22 trades; S3: 3).
  Sus medias no son interpretables.
- Con entrada a mercado, todos los stops pierden.
- De unas 50 configuraciones de diseño, la mejor fue **C2 + TP1**: +0.049R ± 0.050, lejos de ser
  significativa (t ≈ 1).

### 4. Validación única 2025–2026 (preregistrada: C2, TP1) — FALLÓ

| Variante | Periodo | Setups | Trades | TP1 | TP2 | TP3 |
|---|---|---|---|---|---|---|
| C2_confirm_mid | 2025–2026 | 342 | 180 | **−0.081 ± 0.068** | +0.027 ± 0.089 | +0.120 ± 0.108 |

Por año en TP1: 2025 −0.20, 2026 +0.03. TP3 salió positivo, pero no era la regla preregistrada y no
es significativo (t ≈ 1.1). Elegirlo ahora sería ajustar a los datos de validación.

### 5. Filtro de tendencia en temporalidad mayor — descartado en diseño

Hipótesis: operar solo a favor de la tendencia, definida como el último cierre completo frente a su
EMA(N). Se probó con N ∈ {20, 50, 200}, en 15m, 1h y diario (día de 18:00 NY), y con TP1–TP3, sobre
2021–2026 para V0 y C2.

- Los setups a favor de la tendencia no fueron mejores que los setups en contra.
- V0 a favor: entre −0.099R y +0.003R según la combinación.
- C2 a favor: entre −0.050R y +0.047R. Algunas combinaciones salieron positivas en ambas mitades (1h
  EMA200 TP1: +0.015R ± 0.057; diario EMA50 TP3: +0.047R ± 0.088), pero ninguna se acerca a ser
  significativa, y en la mayoría de las combinaciones C2 rindió más en contra de la tendencia que a favor.

Al no tener apoyo en los datos de diseño, no se gastó la validación en ella.

### 6. Filtro horario, validación única 2015–2020 — FALLÓ

Preregistro (escrito antes de correr la estrategia sobre 2015–2020):

> Filtro F: descartar setups creados entre 08:00 y 09:30 NY (alrededor de las noticias de las 08:30).
> En 2021–2026 esa franja fue negativa en ambas mitades para V0 (−0.30R ± 0.07) y C2 (−0.22R ± 0.13).
> H1 (el filtro es real): en 2015–2020, V0 TP1, la franja rinde menos que el resto, con una diferencia
> mayor a 2 errores estándar. H2 (edge operable): C2 TP1 con el filtro, 6 años juntos, media > 0 y
> media > 2 errores estándar. Solo si H2 pasa se justificaría el paper trading.

| Hipótesis | Resultado 2015–2020 | ¿Pasa? |
|---|---|---|
| H1 | Franja −0.062R (114 trades) frente al resto −0.111R: diferencia −0.05R, t = −0.5, signo contrario | No |
| H2 | C2 TP1 filtrado: −0.008R ± 0.045 (388 trades), t = −0.2 | No |

En C2 la franja 08:00–09:30 fue la mejor de 2015–2020 (+0.59R, 26 trades), lo contrario que en
2021–2026: el patrón horario era ruido.

### 7. Doce años con datos ajustados por rolls

| Variante | Periodo | Setups | Trades | TP1 | TP2 | TP3 |
|---|---|---|---|---|---|---|
| C2_confirm_mid | 2015–2020 | 750 | 407 | +0.017 ± 0.044 | +0.019 ± 0.056 | −0.011 ± 0.062 |
| C2_confirm_mid | 2021–2026 | 930 | 490 | −0.003 ± 0.041 | +0.018 ± 0.053 | +0.040 ± 0.061 |
| **C2_confirm_mid** | **2015–2026** | 1,680 | 897 | **+0.006 ± 0.030** | +0.018 ± 0.038 | +0.017 ± 0.043 |
| V0_all | 2015–2020 | 1,905 | 1,506 | −0.110 ± 0.024 | −0.104 ± 0.030 | −0.105 ± 0.033 |
| V0_all | 2021–2026 | 2,446 | 1,968 | −0.073 ± 0.021 | −0.050 ± 0.027 | −0.025 ± 0.031 |
| **V0_all** | **2015–2026** | 4,351 | 3,474 | **−0.089 ± 0.016** | −0.074 ± 0.020 | −0.060 ± 0.023 |

- C2, TP1 por año: 2015 +0.08, 2016 −0.06, 2017 +0.05, 2018 −0.07, 2019 +0.14, 2020 +0.01, 2021 +0.12,
  2022 +0.06, 2023 −0.12, 2024 +0.12, 2025 −0.19, 2026 +0.02.
- V0, TP1: negativo los 12 años.
- El ajuste por rolls cambió los resultados en menos de 0.01R: los rolls afectan muy pocos días.

## Qué queda y qué no se debe hacer

- **No quedan datos fuera de muestra sin usar** en 2015–2026. Una idea nueva necesita otra fuente de
  validación: datos de 2010–2014 (~$6, Databento tiene `GLBX.MDP3` desde 2010) o paper trading. Con unos
  75 trades por año, el paper trading tardaría años en distinguir un edge de +0.1R.
- Seguir ajustando filtros sobre estos mismos setups multiplica las comparaciones; alguno saldrá
  positivo por azar.
- Partes de la spec sin implementar: `fvg.max_age_bars` no se usa y los niveles de liquidez nunca
  caducan. Es poco probable que cambien un resultado que está en cero.

## Reproducir

Desde `backend/`. Los resultados por trade de este documento están en `data/results/`, excluido de git.

```bash
# Datos ajustados (reutiliza data/NQ_roll_gaps.csv sin volver a pagar)
python -m app.cli adjust-rolls --dbn ../data/NQ_1m_2015-2020.dbn.zst ../data/NQ_1m_2021-2026.dbn.zst

# Un archivo por año
python scripts/research/split_years.py ../data/NQ_1m_2021-2026_adj.csv ../data/results/years a

# Una variante y un año (un proceso por año y variante; corren en paralelo)
python scripts/research/export_variants.py ../data/results/years/a2021.csv C2_confirm_mid ../data/results/adjusted_2015-2026/C2_confirm_mid_2021.csv

# Tablas
python scripts/research/summarize.py ../data/results/adjusted_2015-2026 "" C2_confirm_mid,V0_all 2015-2020 2021-2026 2015-2026
python scripts/research/time_filter.py ../data/results/raw_2015-2020 "" 2015,2016,2017,2018,2019,2020
python scripts/research/trend_filter.py ../data/NQ_1m_2021-2026.csv 1 ../data/results/raw_2021-2026/C2_confirm_mid_202*.csv
```

| Carpeta en `data/results/` | Contenido |
|---|---|
| `raw_2021-2026/` | Las 16 variantes de la sección 3, por año, con datos sin ajustar |
| `raw_2015-2020/` | V0 y C2 de la validación de la sección 6 |
| `adjusted_2015-2026/` | V0 y C2 de la sección 7 |
| `trend_filter/` | Setups de 2021–2026 con las columnas de tendencia de la sección 5 |
| `PREREG_2015_2020.txt` | Preregistro original de la sección 6 |
