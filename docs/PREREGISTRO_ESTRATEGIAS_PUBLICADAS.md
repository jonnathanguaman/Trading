# Preregistro: estrategias publicadas sobre NQ 2015–2026

Escrito el 8 de diciembre de 2026, **antes de implementar o correr** ninguna de estas estrategias. Las reglas
salen de los papers y réplicas del documento "Estrategias de bots para el Nasdaq: qué se afirma y qué se puede
verificar". No se ajusta ningún parámetro: se corre una vez y se reporta todo lo que salga.

## Datos

- NQ 1m continuo (`NQ.v.0`) ajustado por rolls: `data/NQ_1m_2015-2020_adj.csv` + `data/NQ_1m_2021-2026_adj.csv`,
  del 2015-01-01 al 2026-11-30.
- Sesión regular (RTH): barras de 1m con apertura entre 09:30 y 15:59, hora de Nueva York. El cierre del día es el
  cierre de la última barra RTH. En los días de cierre temprano, esa barra es la última antes del cierre.
- Un contrato por trade; resultado en puntos de NQ (1 punto = USD 20).

## Costos (por trade de ida y vuelta)

- **Base:** 0.75 pts. Son USD 5 de comisión (0.25 pts) más 1 tick de deslizamiento por lado (0.50 pts).
- **Estrés:** 2.0 pts, la fricción usada por Mesfin. Se reporta aparte.

## Las cuatro estrategias (N = 4 variantes en total)

**S1. ORB de 5 minutos** (Zarattini y Aziz).

- Primera vela de 5 min: barras de 09:30 a 09:34, con apertura O, cierre C, máximo H y mínimo L.
- Si C > O, compra; si C < O, venta; si C = O, no hay trade.
- Entrada a la apertura de la barra de 09:35.
- Stop en L para compras y en H para ventas. Si la entrada ya está más allá del stop, no hay trade.
- Objetivo a 10 veces el riesgo.
- Si el precio abre más allá del stop, se sale a la apertura. Si stop y objetivo caen en la misma barra, cuenta
  el stop.
- Si no toca ninguno, sale al cierre del día.

**S2. Momentum de la última media hora** (Gao, Han, Li y Zhou, JFE 2018).

- Señal: cierre de la barra de 09:59 menos el cierre RTH del día anterior.
- Si es positiva, compra a la apertura de la barra de 15:30; si es negativa, venta.
- Sale al cierre de la barra de 15:59. Los días sin barra de 15:30 no operan.

**S3. Momentum "noise area"** (Zarattini, Aziz y Barbon, "Beat the Market").

- Ruido de cada minuto del día: media de los últimos 14 días de |cierre del minuto − apertura del día|, en
  puntos.
  - El paper lo mide en porcentaje. En puntos es equivalente y no se distorsiona con el ajuste aditivo.
- Banda superior = max(apertura, cierre anterior) + ruido; banda inferior = min(apertura, cierre anterior) −
  ruido.
- Se decide en el cierre de las barras de 09:59, 10:29, …, 15:29 (cada 30 min desde las 10:00):
  - **Sin posición:** si el precio está sobre la banda superior, compra; si está bajo la inferior, venta.
  - **Comprado:** si el precio cae bajo la banda inferior, se da vuelta a venta. Si no, cierra cuando el precio
    cae bajo max(banda superior, VWAP del día).
  - **Vendido:** al revés.
- Todo se cierra al cierre del día.
- El paper ajusta el tamaño por volatilidad; aquí se usa 1 contrato fijo.

**S4. RSI(2) de Connors** (diario).

- Cierre diario = cierre RTH.
- Compra al cierre si el cierre > SMA(200) y el RSI(2) de Wilder < 5.
- Vende al cierre del primer día en que el cierre > SMA(5).
- Solo compras, sin stop, una posición a la vez.

## Métricas

- **Por trade:**
  - Cantidad de trades, media neta en puntos ± error estándar, y porcentaje de ganadores.
  - En S1, además, R medio.
- **Por día:** serie de P&L diario en puntos sobre todos los días RTH (cero si no hubo trade).
  - S4 se valúa al cierre de cada día mientras está abierta.
  - Sharpe anualizado = media / desviación × √252.
- **Periodos:**
  - 2015–2019: es la muestra de prueba que sugiere el documento.
  - 2020–2026.
  - Total.
- **Dirección aleatoria:** 1,000 corridas, multiplicando el resultado bruto de cada trade por un signo
  aleatorio y restando costos.
  - p = proporción de corridas con Sharpe ≥ al real.
- **Deflated Sharpe** (Bailey y López de Prado):
  - Usa N = 4.
  - La varianza entre ensayos es la de los Sharpe diarios de las cuatro estrategias.
  - T = días del periodo.
- **Referencia:** comprar y mantener 1 contrato (P&L diario de cierre a cierre RTH).

## Criterio de aprobación (con costos base, fijado ahora)

Una estrategia **ayuda** solo si cumple las tres condiciones:

1. Media neta por trade > 0 en 2015–2019 **y** en 2020–2026.
2. p < 0.05 contra dirección aleatoria en el total.
3. Deflated Sharpe > 0.95 en el total.

Si alguna aprueba, el siguiente paso sería validarla una sola vez con datos de 2010–2014 (compra aparte) y
luego en paper trading. Si ninguna aprueba, se reporta así.

## Aclaración de implementación (antes de ver resultados agregados)

Al revisar trades de días sueltos, se vio que en S3 el ruido quedaba vacío por la tarde durante los 14 días
siguientes a un feriado con cierre temprano (por ejemplo, MLK el 2021-01-18). Por eso se saltaban también las
salidas. El ruido de cada minuto se promedia ahora sobre los días que lo tienen dentro de los últimos 14, con un
mínimo de 10. No se había visto ningún resultado agregado al hacer este cambio.

## Limitaciones conocidas de antemano

- 2015–2019 no es una muestra virgen en sentido estricto. Ya se usó para la estrategia FVG→IFVG, y las réplicas
  publicadas (Marx: ORB con Sharpe −0.33 en 2015–2019) dan una expectativa previa.
- Las reglas son fijas y no se eligieron mirando estos datos, pero el resultado no es completamente ciego.
- Se usan barras de 1 minuto: dentro de la barra de entrada no se conoce el orden de máximos y mínimos. Por eso,
  si stop y objetivo caen en la misma barra, se asume el stop.

## Resultado (corrida única, 8 de diciembre de 2026)

**Ninguna estrategia cumple los tres criterios.** La de ruido (S3) falla solo el Deflated Sharpe, por poco
(0.922 frente a 0.95). Datos: 3,072 días RTH, del 2015-01-02 al 2026-11-30. Salida completa en
`data/results/published/run_output.txt`; trades en `data/results/published/*_trades.csv`.

| Estrategia | Trades | Neto/trade 2015–19 | Neto/trade 2020–26 | Sharpe total | p aleatorio | Deflated Sharpe | Sharpe con 2 pts | Veredicto |
|---|---|---|---|---|---|---|---|---|
| S1 ORB 5 min | 3,040 | +1.15 pts | +2.09 pts | +0.32 | 0.057 | 0.109 | +0.08 | No aprueba |
| S2 última media hora | 2,965 | −0.54 pts | −1.92 pts | −0.50 | 0.793 | 0.000 | −0.96 | No aprueba |
| S3 noise area | 2,688 | +1.89 pts | +8.20 pts | +1.01 | <0.001 | 0.922 | +0.79 | No aprueba (falla solo el criterio 3) |
| S4 RSI(2) | 58 | +17.7 pts | +144.0 pts | +0.49 | 0.002 | 0.270 | +0.48 | No aprueba |
| Comprar y mantener | — | — | — | +0.50 | — | — | — | Referencia |

Costos base salvo en la columna de 2 pts. El ORB queda en +0.058R por trade con costos base y en −0.042R con
2 pts, en línea con la réplica de Krueger.

### Revisión exploratoria de S3 (no cambia el veredicto)

- **Retraso en la ejecución:** sigue igual ejecutando 1 minuto después, a la apertura de la barra siguiente
  (Sharpe 1.01). Con 2 minutos baja a 0.90. No depende de operar justo al cierre observado.
- **Lado:** compras y ventas ganan parecido (+5.8 y +5.3 pts netos por trade). No es exposición alcista
  disfrazada; la correlación diaria con comprar y mantener es −0.09.
- **Por año:** Sharpe positivo en 10 de 12 años (negativo en 2016 y 2019).
- **Riesgo:** caída máxima de 2,034 pts (USD 40,700 por contrato NQ; USD 4,070 por MNQ). Los 20 mejores días
  explican el 70 % de la ganancia total: depende de pocos días de tendencia fuerte.

### Siguiente paso posible

Validar S3 una sola vez, con las reglas tal cual, sobre 2010-06-06 → 2014-12-31: 1,439,604 barras, estimado en
USD 5.26 en Databento. Habría que fijar antes el criterio, por ejemplo Sharpe > 0 y p < 0.05 contra dirección
aleatoria en ese periodo.

## Validación de S3 en 2010–2014 (preregistrada el 10 de diciembre de 2026, antes de descargar los datos)

- **Datos:** `NQ.v.0` 1m de 2010-06-06 a 2015-01-01, comprados aparte y ajustados por rolls sobre la misma base
  que 2015–2026. Se usan todos los días RTH del periodo.
- **Regla:** S3 exactamente como arriba, sin cambiar nada: 14 días de ruido con mínimo 10, decisiones cada
  30 min desde las 10:00, salida por VWAP o banda y cierre al final del día.
- **Costos:** base, 0.75 pts por trade de ida y vuelta.
- **Criterio de aprobación** (las dos condiciones a la vez, en el periodo completo):
  1. Sharpe anualizado > 0.
  2. p < 0.05 contra 1,000 corridas de dirección aleatoria.
- **Solo informativo** (no decide): costos de estrés de 2 pts, resultado por año, y S1, S2 y S4 en el mismo
  periodo.
- **Si aprueba:** el siguiente paso sería paper trading con MNQ antes de arriesgar dinero.
- **Si falla:** se descarta S3 y se reporta así.

### Resultado de la validación (corrida única, 10 de diciembre de 2026)

**S3 aprueba el criterio tal como estaba escrito, pero por muy poco y solo con costos base.** Datos: 1,164 días
RTH, del 2010-06-07 al 2014-12-30. Faltan el 2014-12-31 y la última hora del 2014-12-30, que no vinieron en la
descarga, y Databento marca 8 días de 2014 como degradados. Salida completa en
`data/results/published_2010-2014/run_output.txt`.

| Estrategia | Trades | Neto/trade (costos base) | Sharpe | p aleatorio | Sharpe con 2 pts |
|---|---|---|---|---|---|
| **S3 noise area** | 1,009 | +0.11 ± 0.37 pts | **+0.14** | **0.007** | −1.39 |
| S1 ORB 5 min | 1,141 | +0.03 ± 0.38 pts | +0.04 | 0.018 | −1.50 |
| S2 última media hora | 1,126 | −0.49 ± 0.20 pts | −1.11 | 0.098 | −3.96 |
| S4 RSI(2) | 16 | +20.5 ± 17.1 pts | +0.46 | 0.128 | +0.44 |
| Comprar y mantener | — | — | +1.26 | — | — |

- S3 por año: 2010 (junio–diciembre) −3.29, 2011 +0.32, 2012 +0.80, 2013 −0.08, 2014 +0.89.
- Neto por trade de +0.11 pts: unos USD 2 por trade en NQ, económicamente cero. Con 2 pts de costo pierde.
- Contra dirección aleatoria sí gana (p = 0.007): la dirección elegida tiene información, pero el costo se come
  casi toda la ventaja en este periodo.

### Lectura exploratoria (después de ver la validación; no es una prueba)

La ventaja bruta de S3, medida como fracción del rango diario, es parecida en los tres periodos. Lo que cambia
es el peso del costo fijo, porque el rango diario de NQ en puntos se multiplicó por 8.

| Periodo | Rango diario medio | Bruto por trade | Bruto / rango | Costo 0.75 pts / rango |
|---|---|---|---|---|
| 2010–2014 | 33.5 pts | +0.86 pts | 2.6 % | 2.2 % |
| 2015–2019 | 69.1 pts | +2.58 pts | 3.7 % | 1.1 % |
| 2020–2026 | 266.5 pts | +8.95 pts | 3.4 % | 0.3 % |

Si esto se mantiene, la rentabilidad neta depende de que la volatilidad en puntos siga alta frente al costo.
Con el NQ actual (rango ~270 pts), incluso 2 pts de costo son menos del 1 % del rango.

## Forward test de S3, etapa 1 (preregistrado el 10 de diciembre de 2026, antes de descargar sesiones nuevas)

- **Qué se prueba:** S3 sin ningún cambio, con el código de `backend/app/strategy/noise_area.py`. Es el mismo
  código de la prueba 2015–2026 y de la validación 2010–2014; las dos corridas se reprodujeron idénticas tras
  moverlo.
- **Periodo:** todas las sesiones RTH completas desde el 2026-12-01, que es el primer día posterior a los datos
  usados.
- **Datos:** `NQ.v.0` 1m de Databento histórico, bajado después de cada sesión con
  `python -m app.cli forward-test` y ajustado por rolls con el mismo método.
  - Una sesión cuenta solo cuando hay datos hasta su cierre de las 16:00 NY.
  - Resultados en `data/forward/` (`trades.csv`, `daily.csv`) y gasto en `data/forward/spend.csv`.
- **Costos:** base 0.75 pts y estrés 2.0 pts por trade de ida y vuelta, como antes.
- **Revisión a los 60 trades** (unos 3 meses):
  - Se pasa a la etapa 2 (paper trading en un bróker con ejecución real, por ejemplo IBKR) solo si el resultado
    neto acumulado con costos base es > 0.
  - Con 60 trades el error estándar de la media es de unos 14 pts, frente a los +8.2 pts esperados. La revisión
    no puede confirmar la ventaja: solo detecta un fallo grave o un problema de implementación.
- **Regla de corte:** si la caída desde el máximo del acumulado (costos base) supera 2,034 pts, que es la peor
  caída del backtest 2015–2026, se detiene el test.
- **Sin cambios durante el test:** cualquier cambio de reglas, parámetros o costos reinicia el conteo desde
  cero, con un preregistro nuevo.
