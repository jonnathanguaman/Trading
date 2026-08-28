# Especificación técnica — Sistema V3 de alertas FVG → IFVG para NASDAQ (NQ/MNQ)

## 0. Objetivo del proyecto

Construir un sistema completo de monitoreo, detección, puntuación, backtesting y notificación de setups **FVG → IFVG** para NASDAQ, principalmente sobre futuros **NQ/MNQ**.

El sistema **NO debe ejecutar operaciones automáticamente**. Su función es:

1. consumir datos de mercado en tiempo real;
2. construir velas de varias temporalidades;
3. detectar liquidez, sweeps, desplazamiento, estructura, FVG e IFVG;
4. combinar esas señales en un setup multi-timeframe;
5. calcular un score de calidad;
6. estimar entrada, invalidación/SL, objetivos y R:R;
7. enviar una alerta al usuario;
8. guardar todos los setups y su evolución;
9. permitir backtesting y análisis estadístico;
10. mostrar un dashboard con setups, métricas y gráficos.

El usuario final siempre toma la decisión de entrar o no.

---

# 1. Alcance funcional

## 1.1 Instrumentos iniciales

Soportar inicialmente:

- `NQ` — Nasdaq-100 E-mini Futures
- `MNQ` — Nasdaq-100 Micro E-mini Futures

La arquitectura debe permitir agregar posteriormente:

- ES / MES
- YM / MYM
- RTY / M2K
- CFDs como NAS100 / US100
- BTC, ETH u otros mercados

No acoplar la estrategia a un único símbolo.

---

# 2. Stack recomendado

## Backend / estrategia

- Python 3.12+
- FastAPI
- SQLAlchemy 2.x
- Pydantic 2.x
- Alembic
- PostgreSQL 16+
- Redis opcional para cache/eventos
- pandas
- numpy
- scipy opcional
- httpx
- websockets
- pytest
- pytest-asyncio

## Frontend

- React
- TypeScript
- Vite
- TanStack Query
- Lightweight Charts o biblioteca equivalente
- Tailwind CSS

## Infraestructura

- Docker
- Docker Compose
- Nginx opcional
- `.env`
- logs estructurados JSON
- health checks

## Notificaciones

Implementar una interfaz desacoplada:

```text
Notifier
├── TelegramNotifier
├── DiscordNotifier        # opcional
├── EmailNotifier          # opcional
└── WebPushNotifier        # futuro
```

Telegram será el canal principal inicial.

---

# 3. Principio arquitectónico

Implementar como **modular monolith** inicialmente.

No dividir en microservicios innecesarios.

Estructura conceptual:

```text
Market Data
    ↓
Candle Aggregator
    ↓
Market Context Engine
    ├── Sessions
    ├── Liquidity
    ├── Swings
    ├── Structure
    ├── Displacement
    ├── FVG
    └── IFVG
    ↓
Setup Engine
    ↓
Setup Scorer
    ↓
Risk / Target Engine
    ↓
Alert Engine
    ↓
Telegram + Dashboard
    ↓
Outcome Tracker
    ↓
Statistics / Backtester
```

---

# 4. Estructura de carpetas sugerida

```text
nasdaq-ifvg-alerts/
│
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   │
│   │   ├── api/
│   │   │   ├── routes_health.py
│   │   │   ├── routes_market.py
│   │   │   ├── routes_setups.py
│   │   │   ├── routes_backtests.py
│   │   │   ├── routes_stats.py
│   │   │   └── routes_config.py
│   │   │
│   │   ├── core/
│   │   │   ├── config.py
│   │   │   ├── logging.py
│   │   │   ├── time.py
│   │   │   └── constants.py
│   │   │
│   │   ├── db/
│   │   │   ├── base.py
│   │   │   ├── session.py
│   │   │   ├── models/
│   │   │   └── repositories/
│   │   │
│   │   ├── market_data/
│   │   │   ├── base.py
│   │   │   ├── provider_factory.py
│   │   │   ├── csv_provider.py
│   │   │   ├── replay_provider.py
│   │   │   └── live_provider.py
│   │   │
│   │   ├── candles/
│   │   │   ├── aggregator.py
│   │   │   └── validator.py
│   │   │
│   │   ├── strategy/
│   │   │   ├── swings.py
│   │   │   ├── liquidity.py
│   │   │   ├── sweeps.py
│   │   │   ├── displacement.py
│   │   │   ├── structure.py
│   │   │   ├── fvg.py
│   │   │   ├── ifvg.py
│   │   │   ├── htf_bias.py
│   │   │   ├── sessions.py
│   │   │   ├── setup_engine.py
│   │   │   ├── scorer.py
│   │   │   ├── targets.py
│   │   │   └── state_machine.py
│   │   │
│   │   ├── alerts/
│   │   │   ├── base.py
│   │   │   ├── telegram.py
│   │   │   ├── deduplicator.py
│   │   │   └── templates.py
│   │   │
│   │   ├── backtest/
│   │   │   ├── engine.py
│   │   │   ├── simulator.py
│   │   │   ├── metrics.py
│   │   │   ├── walk_forward.py
│   │   │   └── reports.py
│   │   │
│   │   ├── analytics/
│   │   │   ├── outcome_tracker.py
│   │   │   └── statistics.py
│   │   │
│   │   └── workers/
│   │       ├── live_worker.py
│   │       └── outcome_worker.py
│   │
│   ├── tests/
│   │   ├── unit/
│   │   ├── integration/
│   │   └── fixtures/
│   │
│   ├── alembic/
│   ├── pyproject.toml
│   └── Dockerfile
│
├── frontend/
│   ├── src/
│   │   ├── pages/
│   │   ├── components/
│   │   ├── charts/
│   │   ├── api/
│   │   └── types/
│   ├── package.json
│   └── Dockerfile
│
├── config/
│   ├── strategy.default.yaml
│   └── symbols.yaml
│
├── data/
│   └── .gitkeep
│
├── scripts/
│   ├── import_csv.py
│   ├── seed_demo.py
│   └── run_backtest.py
│
├── docker-compose.yml
├── .env.example
├── README.md
└── Makefile
```

---

# 5. Modelo de datos de mercado

## 5.1 Candle

```python
class Candle:
    symbol: str
    timeframe: str
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float | None
```

La propiedad `timestamp` debe representar el inicio de la vela.

Guardar todo internamente en UTC.

Para sesiones y visualización usar zona:

```text
America/New_York
```

Nunca asumir UTC-5 fijo porque Nueva York usa horario de verano.

---

# 6. Temporalidades

Soportar como mínimo:

- 1m
- 5m
- 15m

Opcional:

- 30m
- 1h

Configuración inicial recomendada:

```yaml
timeframes:
  context: 15m
  setup: 5m
  entry: 1m
```

Responsabilidades:

```text
15m = contexto / bias HTF
5m  = sweep + desplazamiento + FVG/IFVG + MSS
1m  = confirmación refinada de entrada
```

El motor debe permitir cambiar estas temporalidades sin modificar código.

---

# 7. Proveedor de datos

Crear una abstracción:

```python
class MarketDataProvider(Protocol):
    async def stream_trades(...)
    async def stream_bars(...)
    async def get_historical_bars(...)
```

Debe existir al menos:

## 7.1 CSVProvider

Para pruebas y desarrollo.

Formato esperado:

```csv
timestamp,open,high,low,close,volume
2026-08-20T13:30:00Z,....
```

## 7.2 ReplayProvider

Lee datos históricos y los reproduce como si fueran tiempo real.

Debe soportar:

```text
1x
5x
10x
50x
MAX
```

Debe ser determinista.

## 7.3 LiveProvider

Implementar un adaptador real separado.

No incrustar credenciales en código.

Variables:

```env
MARKET_DATA_PROVIDER=
MARKET_DATA_API_KEY=
MARKET_DATA_API_SECRET=
```

El resto de la aplicación no debe saber qué proveedor se usa.

---

# 8. Calidad y validación de datos

Antes de ejecutar estrategia:

- rechazar velas con `high < low`;
- verificar `low <= open <= high`;
- verificar `low <= close <= high`;
- evitar timestamps duplicados;
- detectar huecos temporales;
- registrar retrasos;
- detectar datos fuera de orden;
- normalizar precios al tick size del instrumento.

Configuración del símbolo:

```yaml
symbols:
  NQ:
    tick_size: 0.25
    point_value: 20.0

  MNQ:
    tick_size: 0.25
    point_value: 2.0
```

---

# 9. Definición objetiva de swing highs / lows

Usar pivotes configurables.

## Swing High

Una vela `i` es swing high si:

```text
high[i] > high[i-k ... i-1]
AND
high[i] >= high[i+1 ... i+k]
```

## Swing Low

```text
low[i] < low[i-k ... i-1]
AND
low[i] <= low[i+1 ... i+k]
```

Default:

```yaml
structure:
  pivot_left: 2
  pivot_right: 2
```

Importante:

Un swing no puede confirmarse hasta disponer de las velas futuras necesarias.

En backtesting esto debe respetarse estrictamente para evitar **lookahead bias**.

---

# 10. Detección de liquidez

Crear entidades `LiquidityLevel`.

Tipos mínimos:

```text
PREVIOUS_DAY_HIGH
PREVIOUS_DAY_LOW

PREMARKET_HIGH
PREMARKET_LOW

SESSION_HIGH
SESSION_LOW

SWING_HIGH
SWING_LOW

EQUAL_HIGHS
EQUAL_LOWS
```

Modelo:

```python
class LiquidityLevel:
    id: UUID
    symbol: str
    timeframe: str
    type: str
    price: float
    created_at: datetime
    active: bool
    swept_at: datetime | None
    strength: float
```

---

# 11. Previous Day High / Low

Calcular en horario de Nueva York.

Por cada sesión:

```text
PDH = máximo del día anterior
PDL = mínimo del día anterior
```

Mantenerlos activos hasta que sean barridos o expire la sesión actual.

---

# 12. Premarket High / Low

Configurable.

Default:

```yaml
sessions:
  premarket:
    start: "04:00"
    end: "09:29"
```

Calcular:

```text
PMH = máximo premarket
PML = mínimo premarket
```

---

# 13. Equal Highs / Equal Lows

No exigir igualdad perfecta.

Definir tolerancia por ticks o ATR.

Ejemplo:

```yaml
liquidity:
  equal_level_tolerance_ticks: 4
  equal_level_min_touches: 2
  equal_level_max_age_bars: 100
```

Equal highs:

```python
abs(high_a - high_b) <= tick_size * tolerance_ticks
```

Equal lows equivalente.

Agrupar niveles cercanos en una única zona.

---

# 14. Sweep de liquidez

## 14.1 Bearish sweep

Para barrer liquidez superior:

```text
high > liquidity_price + min_penetration
AND
close < liquidity_price
```

## 14.2 Bullish sweep

```text
low < liquidity_price - min_penetration
AND
close > liquidity_price
```

Default:

```yaml
sweep:
  min_penetration_ticks: 1
  max_rejection_bars: 2
  require_close_back_inside: true
```

Permitir configuración alternativa donde el cierre de rechazo ocurra hasta `N` velas después del exceso.

Guardar:

```python
class LiquiditySweep:
    liquidity_level_id
    direction
    sweep_price
    sweep_time
    rejection_time
    penetration_ticks
```

---

# 15. ATR

Calcular ATR configurable.

Default:

```yaml
atr:
  period: 14
```

El ATR debe ser calculado únicamente con información conocida hasta esa vela.

Se utilizará para:

- displacement;
- tamaño relativo de FVG;
- filtros de volatilidad;
- SL mínimo;
- tolerancia de equal highs/lows opcional.

---

# 16. Detección de displacement

El término "desplazamiento" debe ser objetivo.

Una vela se considera displacement si cumple todas o una combinación configurable de:

```text
body_size >= body_atr_multiplier * ATR
range_size >= range_atr_multiplier * ATR
body_ratio >= min_body_ratio
close_location favorable
```

Definiciones:

```python
body = abs(close - open)
range_ = high - low
body_ratio = body / range_
```

Bullish close location:

```python
(close - low) / range_
```

Bearish:

```python
(high - close) / range_
```

Default:

```yaml
displacement:
  body_atr_multiplier: 0.80
  range_atr_multiplier: 1.10
  min_body_ratio: 0.65
  min_close_location: 0.75
```

Para displacement bullish:

- `close > open`
- cierre en parte alta de la vela.

Para bearish:

- `close < open`
- cierre en parte baja.

Opcionalmente aceptar una secuencia de 2-3 velas cuyo movimiento neto supere cierto ATR.

---

# 17. Detección de FVG

Usar definición estricta de tres velas.

Consideremos velas:

```text
A = i-2
B = i-1
C = i
```

## 17.1 Bullish FVG

Existe si:

```python
C.low > A.high
```

Zona:

```text
low_edge  = A.high
high_edge = C.low
```

## 17.2 Bearish FVG

Existe si:

```python
C.high < A.low
```

Zona:

```text
low_edge  = C.high
high_edge = A.low
```

## 17.3 Filtros

No registrar FVG insignificantes.

```yaml
fvg:
  min_gap_ticks: 4
  min_gap_atr_fraction: 0.05
  max_gap_atr_fraction: 2.0
  require_displacement: true
  max_age_bars: 150
```

`require_displacement=true` significa que B o el impulso A-B-C debe cumplir criterio de displacement.

Modelo:

```python
class FVG:
    id
    symbol
    timeframe
    direction       # BULLISH / BEARISH
    lower_price
    upper_price
    midpoint
    created_at
    origin_bar_index
    size_ticks
    size_atr
    status
```

Estados:

```text
OPEN
PARTIALLY_MITIGATED
MITIGATED
INVALIDATED
EXPIRED
```

---

# 18. Mitigación de FVG

Un FVG se considera tocado si la vela posterior solapa la zona.

Calcular porcentaje de mitigación:

```python
mitigation_pct = penetrated_distance / zone_size
```

Guardar:

```text
0%
25%
50%
75%
100%
```

No destruir la entidad al tocarla.

El historial es importante para backtesting.

---

# 19. Invalidación de FVG

Este punto es fundamental para producir un IFVG.

## Bullish FVG invalidado

Si una vela posterior:

```text
close < lower_price
```

## Bearish FVG invalidado

```text
close > upper_price
```

Default:

```yaml
ifvg:
  invalidation_mode: "close"
  required_closes: 1
```

Opciones:

```text
wick
close
two_closes
```

Default debe ser `close`.

Evitar invalidar simplemente por una mecha.

---

# 20. Conversión FVG → IFVG

Cuando un FVG es invalidado:

```text
Bullish FVG invalidado hacia abajo
→ Bearish IFVG

Bearish FVG invalidado hacia arriba
→ Bullish IFVG
```

El IFVG conserva exactamente los límites del FVG original.

Modelo:

```python
class IFVG:
    id
    source_fvg_id
    symbol
    timeframe
    direction
    lower_price
    upper_price
    midpoint
    created_at
    invalidated_at
    first_retest_at
    retest_count
    status
```

Estados:

```text
ACTIVE
RETESTED
CONFIRMED
FAILED
EXPIRED
```

---

# 21. Retest del IFVG

Un retest ocurre solo DESPUÉS de la invalidación.

## Bearish IFVG

Precio estaba debajo de la zona y vuelve hacia arriba.

Condición básica:

```text
high >= lower_price
```

## Bullish IFVG

Precio estaba encima y regresa hacia abajo:

```text
low <= upper_price
```

No contar como retest la misma vela que provoca la invalidación.

Config:

```yaml
ifvg:
  min_bars_before_retest: 1
  max_bars_to_retest: 50
  max_retests: 2
```

Priorizar primer retest.

---

# 22. Consequential Encroachment / 50 %

Calcular:

```python
midpoint = (lower_price + upper_price) / 2
```

El sistema debe permitir tres modelos:

```yaml
entry:
  mode: confirmation
```

Opciones:

```text
touch
midpoint
confirmation
```

### touch

Entrada estimada en primer contacto con IFVG.

### midpoint

Entrada estimada en 50 %.

### confirmation

Requiere confirmación 1m.

Default:

```text
confirmation
```

---

# 23. Market Structure Shift (MSS)

Implementar MSS basado en swing confirmado.

## Bearish MSS

Después de un sweep superior:

1. identificar último swing low válido;
2. esperar cierre debajo de ese swing;
3. exigir displacement o impulso suficiente.

```text
close < swing_low
```

## Bullish MSS

```text
close > swing_high
```

Config:

```yaml
mss:
  require_close: true
  require_displacement: true
  max_bars_after_sweep: 20
```

Guardar el nivel estructural roto y la vela de ruptura.

---

# 24. BOS y CHOCH

Implementar internamente conceptos genéricos:

```text
BOS
CHOCH
MSS
```

Pero para el setup FVG-IFVG utilizar principalmente MSS.

No depender de etiquetas visuales ambiguas.

La lógica debe basarse en swings y cierres.

---

# 25. HTF Bias — 15 minutos

El contexto 15m no debe ser una "opinión".

Crear estados:

```text
BULLISH
BEARISH
NEUTRAL
```

Calcular score HTF usando:

1. último MSS/BOS;
2. secuencia de swing highs/lows;
3. ubicación respecto al rango reciente;
4. displacement reciente;
5. opcionalmente PDH/PDL.

Ejemplo de algoritmo inicial:

```text
+2 último MSS bullish
-2 último MSS bearish

+1 HH + HL predominantes
-1 LH + LL predominantes

+1 displacement bullish reciente
-1 displacement bearish reciente
```

Interpretación:

```text
score >= +2 → BULLISH
score <= -2 → BEARISH
else         → NEUTRAL
```

No usar medias móviles como requisito principal.

Guardar el score bruto para poder analizarlo.

---

# 26. Premium / Discount opcional

Crear rango de negociación usando swing high y swing low HTF.

```python
equilibrium = (range_high + range_low) / 2
```

Para SHORT:

- preferir IFVG en premium.

Para LONG:

- preferir IFVG en discount.

No debe ser condición obligatoria inicialmente.

Usar como componente del score.

---

# 27. Sesiones

Todo en `America/New_York`.

Config inicial:

```yaml
sessions:
  timezone: America/New_York

  premarket:
    start: "04:00"
    end: "09:29"

  rth:
    start: "09:30"
    end: "16:00"

  primary_alert_window:
    start: "09:30"
    end: "11:30"

  secondary_alert_window:
    start: "13:30"
    end: "15:30"
```

Permitir activar/desactivar ventanas.

No hardcodear horarios.

---

# 28. Máquina de estados del setup

Esto es muy importante.

No usar un bloque gigante de `if`.

Definir:

```text
WAITING_FOR_LIQUIDITY
    ↓
LIQUIDITY_SWEPT
    ↓
DISPLACEMENT_CONFIRMED
    ↓
MSS_CONFIRMED
    ↓
FVG_INVALIDATED
    ↓
IFVG_ACTIVE
    ↓
WAITING_RETEST
    ↓
RETESTED
    ↓
ENTRY_CONFIRMED
    ↓
ALERTED
    ↓
TRACKING
    ↓
WON / LOST / EXPIRED
```

No todos los caminos tienen que ser obligatorios si la configuración permite flexibilidad.

Guardar cada transición.

---

# 29. Setup SHORT

Secuencia ideal:

```text
1. Existe buy-side liquidity
2. Precio la barre
3. Aparece rejection
4. Se produce displacement bearish
5. Se confirma MSS bearish
6. Un bullish FVG previo es invalidado
7. Ese FVG se convierte en bearish IFVG
8. Precio retestea IFVG
9. HTF no contradice fuertemente
10. RR disponible >= mínimo
11. Score >= threshold
12. Enviar alerta SHORT
```

---

# 30. Setup LONG

```text
1. Existe sell-side liquidity
2. Precio la barre
3. Aparece rejection
4. Se produce displacement bullish
5. Se confirma MSS bullish
6. Un bearish FVG previo es invalidado
7. Ese FVG se convierte en bullish IFVG
8. Precio retestea IFVG
9. HTF no contradice fuertemente
10. RR disponible >= mínimo
11. Score >= threshold
12. Enviar alerta LONG
```

---

# 31. Confirmación de entrada en 1m

Default:

```yaml
entry:
  require_ltf_confirmation: true
  ltf: 1m
```

Para SHORT:

Dentro o inmediatamente después del retest del bearish IFVG:

- micro swing low;
- cierre debajo del micro swing low;
- preferentemente displacement bearish.

Para LONG, inverso.

Timeout:

```yaml
entry:
  confirmation_timeout_bars: 10
```

Si no aparece confirmación, marcar:

```text
RETEST_WITHOUT_CONFIRMATION
```

No alertar como setup principal.

Opcionalmente enviar alerta secundaria.

---

# 32. Scoring del setup

Total máximo: `100`.

Default:

```yaml
scoring:
  liquidity_sweep: 20
  displacement: 15
  mss: 15
  ifvg_quality: 15
  htf_alignment: 15
  session_quality: 10
  risk_reward: 10

  alert_threshold: 75
  high_priority_threshold: 85
```

---

# 33. Cálculo de score

## 33.1 Liquidity sweep — 20

```text
PDH / PDL                           20
PMH / PML                           18
Equal highs / lows                  16
Major swing                         14
Minor swing                         10
No sweep                             0
```

---

## 33.2 Displacement — 15

Escalar según fuerza relativa:

```python
strength = body / ATR
```

Ejemplo:

```text
< 0.8 ATR          0
0.8–1.0            8
1.0–1.3           12
>= 1.3            15
```

Agregar condición de body ratio.

---

# 34. MSS — 15

```text
sin MSS                            0
MSS sin displacement              8
MSS + displacement               15
```

---

# 35. Calidad IFVG — 15

Considerar:

- tamaño del gap;
- edad;
- primer retest;
- zona no excesivamente mitigada;
- creación asociada a displacement.

Ejemplo:

```text
primer retest                      +5
FVG originado con displacement     +4
gap 0.10–0.50 ATR                  +3
edad <= 20 barras                  +3
```

Máximo 15.

---

# 36. HTF alignment — 15

Para SHORT:

```text
15m bearish        15
15m neutral         8
15m bullish         0
```

Para LONG inverso.

Opcional:

si HTF es claramente contrario, usar veto.

```yaml
htf:
  hard_veto_on_opposite_bias: false
```

---

# 37. Session quality — 10

Ejemplo:

```text
09:30–10:30 ET     10
10:30–11:30 ET      8
13:30–15:30 ET      6
resto RTH            3
fuera de ventanas    0
```

Todos los valores deben ser configurables.

---

# 38. Risk / Reward — 10

```text
RR < 1.5             0
1.5–1.99             3
2.0–2.49             6
2.5–2.99             8
>= 3.0              10
```

Config:

```yaml
risk:
  minimum_rr: 2.0
```

---

# 39. Hard filters

Aunque el score sea alto, NO alertar si:

```text
- datos stale
- spread/data quality anormal
- zona IFVG expirada
- retest número > permitido
- RR < mínimo
- setup fuera del horario permitido, si strict_session=true
- faltan velas suficientes
- SL calculado <= entrada para long
- SL calculado >= entrada para short
- target está del lado incorrecto
- instrumento no configurado
```

---

# 40. Entrada estimada

No asumir que el usuario ejecutó la operación.

Guardar:

```text
entry_reference
```

Para modo `confirmation`:

SHORT:

```text
entry = close de vela que confirma MSS 1m
```

o configurable:

```text
entry = midpoint del IFVG
```

Guardar ambos:

```text
zone_entry_reference
confirmation_entry_reference
```

---

# 41. Stop Loss / invalidación

Tres modos:

```text
ZONE
SWING
ATR
```

Default:

```yaml
risk:
  stop_mode: swing
  stop_buffer_ticks: 4
```

SHORT:

```text
SL = max(rejection_swing_high, IFVG.upper_price)
     + buffer
```

LONG:

```text
SL = min(rejection_swing_low, IFVG.lower_price)
     - buffer
```

Validar distancia mínima.

---

# 42. Objetivos

Prioridad:

```text
1. liquidez opuesta externa
2. PDL/PDH
3. PML/PMH
4. swing importante
5. RR fijo fallback
```

Para SHORT:

buscar sell-side liquidity debajo de entry.

Para LONG:

buy-side liquidity encima.

Guardar varios:

```text
TP1
TP2
TP3
```

Ejemplo:

```text
TP1 = 2R
TP2 = liquidez opuesta principal
TP3 = liquidez externa HTF
```

---

# 43. Cálculo de R

```python
risk_points = abs(entry - stop)
reward_points = abs(target - entry)
rr = reward_points / risk_points
```

Dinero:

```python
risk_usd = risk_points * point_value * contracts
```

No sugerir tamaño de posición de forma automática salvo que el usuario configure un riesgo máximo.

El sistema puede mostrar cálculo informativo.

---

# 44. Alertas Telegram

Formato mínimo:

```text
🚨 NQ — BEARISH IFVG

Score: 88/100
TF setup: 5m
Confirmación: 1m
Hora NY: 10:07

IFVG:
21840.25 – 21847.50

Retest:
21845.75

Entrada ref:
21842.50

Invalidación:
21852.25

TP1:
21823.00

TP2:
21810.50

RR TP1:
1:2.1

RR TP2:
1:3.4

Confluencias:
✓ Sweep PMH
✓ Displacement bearish
✓ MSS bearish
✓ Bullish FVG invalidado
✓ Primer retest
✓ HTF bearish

Estado:
ESPERANDO DECISIÓN MANUAL
```

---

# 45. Alertas en etapas

Opcionalmente soportar:

```text
WATCH
READY
TRIGGERED
INVALIDATED
```

### WATCH

IFVG activo y precio acercándose.

### READY

Precio toca zona.

### TRIGGERED

Confirmación 1m.

### INVALIDATED

Setup falló antes de entrada.

Default para evitar ruido:

```yaml
alerts:
  send_watch: false
  send_ready: false
  send_triggered: true
  send_invalidated: false
```

---

# 46. Deduplicación

No enviar la misma alerta varias veces.

Clave sugerida:

```text
symbol
direction
ifvg_id
setup_timeframe
entry_confirmation_time
```

Crear `alert_fingerprint`.

Mantener persistencia en DB.

---

# 47. Cooldown

Config:

```yaml
alerts:
  symbol_cooldown_minutes: 5
```

No debe bloquear un setup realmente distinto.

---

# 48. Telegram Bot

Variables:

```env
TELEGRAM_BOT_TOKEN=
TELEGRAM_CHAT_ID=
```

Implementar inicialmente envío.

Opcionalmente botones:

```text
[ Tomé entrada ]
[ Ignorar ]
[ Ver setup ]
```

Si se implementan botones mediante long polling, guardar:

```text
user_decision = TAKEN / IGNORED
```

No ejecutar trades.

---

# 49. Dashboard

Páginas mínimas:

```text
/                  Overview
/live              Live market
/setups            Setup history
/setups/:id        Setup detail
/backtests         Backtest runner
/statistics        Statistics
/settings          Strategy config
/logs              System health/logs
```

---

# 50. Live market page

Mostrar:

- gráfico candlestick;
- PDH/PDL;
- PMH/PML;
- swing liquidity;
- FVG;
- IFVG;
- sweeps;
- MSS;
- entry reference;
- stop;
- targets.

Permitir activar/desactivar overlays.

---

# 51. Setup detail

Mostrar:

```text
timestamp
symbol
direction
score
state
HTF bias
sweep source
displacement metrics
MSS
source FVG
IFVG zone
retest
entry
SL
TP
RR
outcome
MFE
MAE
screenshot/chart
```

Además:

```text
score breakdown
```

---

# 52. Base de datos

Tablas mínimas:

```text
candles
swings
liquidity_levels
liquidity_sweeps
fvgs
ifvgs
structure_events
displacements
setups
setup_events
alerts
trade_outcomes
backtest_runs
backtest_trades
strategy_configs
system_events
```

---

# 53. Tabla candles

Índice único:

```text
(symbol, timeframe, timestamp)
```

Índices:

```text
(symbol, timeframe, timestamp DESC)
```

Si hay muchos datos, particionar por mes.

---

# 54. Tabla setups

Campos sugeridos:

```text
id UUID
symbol
direction
setup_timeframe
entry_timeframe

created_at
triggered_at
expired_at

state
score

htf_bias
htf_score

liquidity_type
liquidity_price
sweep_time

fvg_id
ifvg_id

entry_price
stop_price
tp1_price
tp2_price
tp3_price

rr_tp1
rr_tp2
rr_tp3

user_decision
outcome
```

---

# 55. Outcome tracking

Después de una alerta, seguir el precio aunque el usuario no haya tomado la operación.

Resultados:

```text
WIN_TP1
WIN_TP2
LOSS
BREAKEVEN
NO_TRIGGER
EXPIRED
AMBIGUOUS
```

Guardar:

```text
MFE = maximum favorable excursion
MAE = maximum adverse excursion
time_to_tp
time_to_sl
```

---

# 56. Regla para velas que tocan TP y SL

En backtesting de OHLC existe ambigüedad si una vela toca ambos.

No inventar el orden.

Opciones:

```yaml
backtest:
  ambiguous_bar_policy: conservative
```

`conservative`:

```text
contar como SL
```

Opciones futuras:

```text
optimistic
skip
lower_timeframe_resolution
```

Preferir datos 1m para resolver trades 5m.

---

# 57. Backtesting

El mismo motor de estrategia debe utilizarse en:

```text
LIVE
REPLAY
BACKTEST
```

No crear una lógica distinta para backtesting.

Principio:

```text
same strategy code, different data source
```

---

# 58. Evitar lookahead bias

Reglas estrictas:

- no usar swing hasta que esté confirmado;
- no usar cierre de vela antes de terminar;
- no usar PDH antes del día siguiente;
- no usar PMH definitivo antes del final del premarket, salvo "current PMH";
- ATR solo usa datos previos;
- no conocer resultado futuro de IFVG;
- no reordenar eventos.

Agregar tests específicos.

---

# 59. Motor de replay

Debe avanzar vela por vela:

```python
for candle in candles:
    engine.on_candle(candle)
```

Nunca pasar un DataFrame completo a una función que accidentalmente pueda acceder a futuro para producir señales.

---

# 60. Métricas de backtest

Calcular:

```text
total_setups
triggered_setups

wins
losses
expired

win_rate

avg_rr
median_rr

expectancy_r

profit_factor_r

avg_mfe
avg_mae

max_consecutive_losses
max_consecutive_wins

max_drawdown_r

average_hold_time

setup_frequency_per_day
```

---

# 61. Estadísticas por dimensión

Separar por:

```text
symbol
LONG / SHORT
hora
día de semana
sesión
liquidity type
HTF bias
score bucket
IFVG size
retest number
RR bucket
volatility bucket
setup timeframe
```

Ejemplos:

```text
Score 75–79
Score 80–84
Score 85–89
Score 90+
```

---

# 62. Walk-forward testing

Implementar:

```text
train period
validation period
test period
```

Aunque no se use Machine Learning.

Objetivo:

evitar ajustar parámetros mirando todo el histórico.

Ejemplo:

```text
3 meses desarrollo
1 mes validación
1 mes test
```

Después mover ventana.

Guardar resultados de cada periodo.

---

# 63. Optimización de parámetros

No hacer optimización automática agresiva al principio.

Soportar grid search opcional sobre:

```text
min_gap_ticks
ATR displacement
pivot size
alert threshold
minimum RR
retest max age
session windows
```

Cada run debe guardar:

```text
config hash
period
result
```

Advertir sobre overfitting en README.

---

# 64. Configuración central

Archivo:

```text
config/strategy.default.yaml
```

Ejemplo:

```yaml
strategy:
  enabled: true

symbols:
  - NQ
  - MNQ

timeframes:
  context: 15m
  setup: 5m
  entry: 1m

atr:
  period: 14

structure:
  pivot_left: 2
  pivot_right: 2

liquidity:
  equal_level_tolerance_ticks: 4
  equal_level_min_touches: 2
  equal_level_max_age_bars: 100

sweep:
  min_penetration_ticks: 1
  max_rejection_bars: 2
  require_close_back_inside: true

displacement:
  body_atr_multiplier: 0.80
  range_atr_multiplier: 1.10
  min_body_ratio: 0.65
  min_close_location: 0.75

fvg:
  min_gap_ticks: 4
  min_gap_atr_fraction: 0.05
  max_gap_atr_fraction: 2.0
  require_displacement: true
  max_age_bars: 150

ifvg:
  invalidation_mode: close
  required_closes: 1
  min_bars_before_retest: 1
  max_bars_to_retest: 50
  max_retests: 2

mss:
  require_close: true
  require_displacement: true
  max_bars_after_sweep: 20

entry:
  mode: confirmation
  require_ltf_confirmation: true
  ltf: 1m
  confirmation_timeout_bars: 10

risk:
  stop_mode: swing
  stop_buffer_ticks: 4
  minimum_rr: 2.0

htf:
  hard_veto_on_opposite_bias: false

scoring:
  liquidity_sweep: 20
  displacement: 15
  mss: 15
  ifvg_quality: 15
  htf_alignment: 15
  session_quality: 10
  risk_reward: 10
  alert_threshold: 75
  high_priority_threshold: 85

sessions:
  timezone: America/New_York

  premarket:
    start: "04:00"
    end: "09:29"

  rth:
    start: "09:30"
    end: "16:00"

  primary_alert_window:
    start: "09:30"
    end: "11:30"

  secondary_alert_window:
    start: "13:30"
    end: "15:30"

alerts:
  telegram_enabled: true
  send_watch: false
  send_ready: false
  send_triggered: true
  send_invalidated: false
  symbol_cooldown_minutes: 5

backtest:
  ambiguous_bar_policy: conservative
```

---

# 65. API REST

## Health

```http
GET /api/v1/health
```

## Market state

```http
GET /api/v1/market/{symbol}/state
```

## Active zones

```http
GET /api/v1/market/{symbol}/zones
```

## Setups

```http
GET /api/v1/setups
GET /api/v1/setups/{id}
```

Filtros:

```text
symbol
direction
min_score
state
from
to
liquidity_type
```

## Stats

```http
GET /api/v1/statistics/summary
GET /api/v1/statistics/by-hour
GET /api/v1/statistics/by-score
GET /api/v1/statistics/by-liquidity
```

## Backtest

```http
POST /api/v1/backtests
GET  /api/v1/backtests/{id}
GET  /api/v1/backtests/{id}/trades
```

## Config

```http
GET /api/v1/config
PUT /api/v1/config
```

Validar configuración con Pydantic.

---

# 66. WebSocket del dashboard

Endpoint:

```text
/ws/market/{symbol}
```

Eventos:

```text
candle
liquidity_created
liquidity_swept
fvg_created
fvg_invalidated
ifvg_created
ifvg_retested
mss
setup_watch
setup_triggered
setup_invalidated
```

---

# 67. Event model

Crear eventos internos tipados.

Ejemplo:

```python
@dataclass
class FVGInvalidatedEvent:
    fvg_id: UUID
    timestamp: datetime
    price: float
```

Esto facilita:

- logging;
- testing;
- replay;
- dashboard;
- alertas.

---

# 68. Idempotencia

Procesar dos veces la misma vela no debe crear:

- 2 FVG idénticos;
- 2 sweeps idénticos;
- 2 IFVG;
- 2 alertas.

Crear claves únicas por evento.

---

# 69. Logging

Formato JSON:

```json
{
  "timestamp": "...",
  "level": "INFO",
  "component": "ifvg_detector",
  "symbol": "NQ",
  "event": "IFVG_CREATED",
  "fvg_id": "...",
  "lower": 21840.25,
  "upper": 21847.50
}
```

Niveles:

```text
DEBUG
INFO
WARNING
ERROR
```

---

# 70. Monitoring

Endpoint:

```text
/health
```

Debe verificar:

- DB;
- provider;
- última vela recibida;
- Telegram;
- worker activo.

Mostrar:

```text
last_market_data_at
market_data_lag_seconds
last_strategy_event_at
alerts_sent_today
```

---

# 71. Manejo de reconexiones

Si WebSocket del proveedor cae:

1. loggear;
2. reconectar con exponential backoff;
3. pedir histórico faltante;
4. rellenar gap;
5. continuar;
6. evitar duplicados.

No ejecutar señales sobre datos incompletos.

---

# 72. Inicio del sistema

Al iniciar:

1. cargar configuración;
2. conectar DB;
3. cargar últimos estados;
4. solicitar suficiente histórico para:
   - ATR;
   - swings;
   - PDH/PDL;
   - FVG activos;
5. reconstruir estado;
6. abrir stream;
7. comenzar alertas.

No empezar "en frío" con solo una vela.

---

# 73. Restart safety

Un reinicio no debe perder:

- FVG activos;
- IFVG;
- setups esperando retest;
- alertas enviadas;
- outcome tracking.

Persistir estado crítico.

---

# 74. Screenshots de setups

Opcional V3.

Generar imagen del gráfico alrededor del setup:

```text
- 50 velas antes
- 20 después o hasta alerta
- IFVG sombreado
- liquidez
- sweep
- MSS
- entry
- SL
- TP
```

Adjuntar a Telegram.

No es requisito para el primer commit, pero sí para la V3 final.

---

# 75. News filter opcional

Diseñar interfaz:

```python
class EconomicCalendarProvider:
    async def get_events(...)
```

Tipos:

```text
HIGH
MEDIUM
LOW
```

Config:

```yaml
news_filter:
  enabled: false
  block_minutes_before: 5
  block_minutes_after: 10
  importance: HIGH
```

No acoplar a un proveedor específico.

Si está desactivado, el sistema funciona normalmente.

---

# 76. Modo paper/journal

No ejecutar órdenes.

Permitir que usuario marque:

```text
TAKEN
IGNORED
MISSED
```

Si marca `TAKEN`, guardar:

```text
manual_entry_price
manual_stop
manual_target
notes
```

Esto permite comparar:

```text
estrategia teórica
vs
decisiones reales del usuario
```

---

# 77. Métricas de usuario

Separar:

```text
system_outcome
user_trade_outcome
```

Ejemplo:

```text
setup válido ganó
usuario no entró
```

o:

```text
setup perdió
usuario lo ignoró
```

No mezclar ambas estadísticas.

---

# 78. Backtest report

Generar reporte con:

```text
period
config
symbols

total setups
win rate
expectancy
profit factor
max drawdown

performance by hour
performance by score
performance by liquidity
performance long vs short
performance by weekday

top 10 setups
worst 10 setups
```

Exportar:

```text
JSON
CSV
```

PDF opcional.

---

# 79. Tests unitarios obligatorios

Crear tests para:

```text
bullish FVG
bearish FVG
no false FVG
min gap
FVG mitigation
FVG invalidation
bullish IFVG
bearish IFVG
first retest
expired IFVG
swing high
swing low
equal highs
equal lows
bullish sweep
bearish sweep
displacement
bullish MSS
bearish MSS
HTF bias
score
RR
target selection
deduplication
session timezone
DST
```

---

# 80. Tests de escenarios

Crear fixtures sintéticos.

Ejemplo SHORT:

```text
1. build equal highs
2. sweep highs
3. bearish displacement
4. break swing low
5. invalidate bullish FVG
6. retest bearish IFVG
7. 1m confirmation
8. setup score >= 75
9. exactly one alert
```

Validar estado final.

---

# 81. Test de no-lookahead

Crear test donde:

- swing parece existir;
- todavía no han ocurrido velas `pivot_right`;
- el sistema NO puede usarlo.

Otro:

- IFVG se retestea en vela futura;
- señal no debe aparecer antes.

---

# 82. Test de replay vs live

Con el mismo dataset:

```text
ReplayProvider
vs
sequential live feed
```

Deben producir exactamente los mismos eventos.

---

# 83. Backtest acceptance

Para una configuración fija y dataset fijo:

```text
same input
→ same setups
→ same scores
→ same outcomes
```

100 % determinista.

---

# 84. Rendimiento

Objetivo inicial:

- procesar 1m, 5m y 15m de varios símbolos sin retraso;
- latencia estrategia después del cierre de vela < 1 segundo en hardware normal;
- API responsive;
- no recalcular todo el histórico en cada vela.

Trabajar incrementalmente.

---

# 85. Seguridad

- secrets solo por `.env`;
- nunca loggear tokens;
- CORS configurable;
- dashboard con auth opcional si se expone a Internet;
- PostgreSQL no debe exponerse públicamente;
- validar todos los inputs;
- rate limit en endpoints sensibles;
- backups.

---

# 86. Docker Compose

Servicios mínimos:

```text
postgres
backend
frontend
```

Opcional:

```text
redis
nginx
```

El proyecto debe arrancar con:

```bash
docker compose up -d
```

---

# 87. Variables `.env.example`

```env
APP_ENV=development
APP_HOST=0.0.0.0
APP_PORT=8000

DATABASE_URL=postgresql+asyncpg://user:password@postgres:5432/ifvg

MARKET_DATA_PROVIDER=replay
MARKET_DATA_API_KEY=
MARKET_DATA_API_SECRET=

TELEGRAM_ENABLED=false
TELEGRAM_BOT_TOKEN=
TELEGRAM_CHAT_ID=

DEFAULT_SYMBOL=NQ
LOG_LEVEL=INFO
```

---

# 88. CLI

Agregar comandos:

```bash
python -m app.cli import-data ...
python -m app.cli replay ...
python -m app.cli backtest ...
python -m app.cli validate-data ...
```

Ejemplo:

```bash
python -m app.cli backtest \
  --symbol NQ \
  --from 2026-01-01 \
  --to 2026-06-30
```

---

# 89. README

Debe incluir:

1. propósito;
2. arquitectura;
3. instalación;
4. `.env`;
5. provider de datos;
6. importar datos;
7. ejecutar replay;
8. ejecutar live;
9. ejecutar backtest;
10. Telegram;
11. dashboard;
12. configuración;
13. tests;
14. troubleshooting;
15. disclaimer de que es sistema de análisis/alertas y no ejecución automática.

---

# 90. Plan de implementación para Codex

Implementar por fases.

## Fase 1 — Foundation

- estructura;
- config;
- DB;
- modelos;
- candles;
- CSV;
- replay;
- tests base.

Entrega:

```text
datos históricos reproducibles
```

---

## Fase 2 — FVG / IFVG

- ATR;
- displacement;
- FVG;
- mitigation;
- invalidation;
- IFVG;
- retest;
- tests.

Entrega:

```text
detector FVG → IFVG determinista
```

---

## Fase 3 — Liquidity / Structure

- swings;
- PDH/PDL;
- PMH/PML;
- equal highs/lows;
- sweeps;
- MSS;
- tests.

Entrega:

```text
contexto estructural objetivo
```

---

## Fase 4 — Multi-timeframe

- 15m bias;
- 5m setup;
- 1m confirmation;
- event coordination;
- setup state machine.

Entrega:

```text
setup completo
```

---

## Fase 5 — Scoring / Risk

- score;
- hard filters;
- entry;
- stop;
- targets;
- RR;
- tests.

Entrega:

```text
setup puntuado
```

---

## Fase 6 — Telegram

- notifier interface;
- Telegram;
- templates;
- dedupe;
- cooldown.

Entrega:

```text
alertas reales
```

---

## Fase 7 — Backtesting

- historical runner;
- simulator;
- outcomes;
- MFE/MAE;
- metrics;
- exports;
- no-lookahead tests.

Entrega:

```text
estadísticas reproducibles
```

---

## Fase 8 — Dashboard

- API;
- WebSocket;
- React;
- live chart;
- setups;
- stats;
- settings.

Entrega:

```text
UI completa
```

---

## Fase 9 — Production hardening

- reconnect;
- persistence;
- monitoring;
- health;
- Docker;
- backups;
- security;
- logs.

Entrega:

```text
sistema listo para ejecución continua
```

---

# 91. Reglas de codificación para Codex

Codex debe seguir:

```text
1. No hardcodear estrategia.
2. Todo parámetro importante debe estar en configuración.
3. Funciones pequeñas y testeables.
4. Tipado estricto.
5. Evitar estado global.
6. Separar provider de estrategia.
7. Live y backtest deben compartir el mismo motor.
8. No usar datos futuros.
9. Toda señal debe poder explicar por qué apareció.
10. Cada setup debe incluir score breakdown.
11. Cada evento debe tener timestamp.
12. Idempotencia obligatoria.
13. Los cálculos de precio deben respetar tick size.
14. Usar Decimal donde sea conveniente para precios/ticks.
15. Guardar UTC; convertir a NY solo en capa de sesión/UI.
```

---

# 92. Explainability

Cada alerta debe tener un objeto:

```json
{
  "reasons": [
    {
      "type": "LIQUIDITY_SWEEP",
      "score": 20,
      "detail": "Premarket High swept"
    },
    {
      "type": "DISPLACEMENT",
      "score": 15,
      "detail": "Body = 1.34 ATR"
    },
    {
      "type": "MSS",
      "score": 15,
      "detail": "5m swing low broken on close"
    }
  ]
}
```

Nunca producir un score sin poder explicar sus componentes.

---

# 93. Strategy versioning

Cada setup debe guardar:

```text
strategy_version
config_hash
```

Ejemplo:

```text
strategy_version = "3.0.0"
```

Si cambian parámetros, los resultados históricos deben seguir siendo atribuibles a la configuración original.

---

# 94. Config hash

Serializar configuración ordenadamente y calcular SHA-256.

Guardar en:

```text
setups
backtest_runs
alerts
```

---

# 95. Reproducibilidad

Un backtest debe guardar:

```text
dataset id/hash
strategy version
config hash
start
end
symbol
timeframes
```

---

# 96. Calidad del setup: ejemplos

## Setup A+

```text
PDH sweep
+
bearish displacement 1.4 ATR
+
MSS bearish
+
fresh bullish FVG invalidado
+
first bearish IFVG retest
+
15m bearish
+
09:30–10:30 ET
+
RR 3.2
=
score >= 90
```

## Setup mediocre

```text
minor swing sweep
+
weak displacement
+
MSS
+
second IFVG retest
+
15m neutral
+
outside primary session
+
RR 1.8
=
score aproximado 60–70
```

No alertar si threshold = 75.

---

# 97. Expiración

Liquidity:

- configurable por sesión/barras.

FVG:

```yaml
fvg:
  max_age_bars: 150
```

IFVG:

```yaml
ifvg:
  max_bars_to_retest: 50
```

Setup:

```yaml
setup:
  max_lifetime_minutes: 120
```

No reutilizar zonas eternamente.

---

# 98. Prioridad entre múltiples IFVG

Si existen varios:

ranking sugerido:

```text
1. primer retest
2. asociado al displacement más fuerte
3. más cercano a sweep
4. alineado HTF
5. mejor RR
6. más reciente
```

No enviar 5 alertas simultáneas sobre zonas prácticamente iguales.

Agregar merge de zonas si solapan > configurable.

---

# 99. Overlapping zones

Config:

```yaml
zones:
  merge_overlap_threshold: 0.70
```

Si dos IFVG de misma dirección solapan > 70 %:

- mantener ambos internamente;
- seleccionar uno como `primary`;
- no duplicar alerta.

---

# 100. Entrada manual y resultado

Dashboard debe permitir:

```text
Taken
Ignored
Missed
```

Si Taken:

```text
actual_entry
actual_stop
actual_target
contracts optional
notes
```

Mostrar después:

```text
system RR
actual RR
system outcome
actual outcome
```

---

# 101. Sin ejecución automática

Está prohibido en esta versión:

- enviar órdenes;
- modificar órdenes;
- cerrar posiciones;
- operar mediante API del broker.

No implementar ninguna clase `BrokerExecutionService`.

Solo:

```text
analysis
alerts
journal
backtest
```

---

# 102. Criterios de aceptación V3

La V3 se considera completa cuando:

```text
[ ] Consume NQ/MNQ
[ ] Soporta replay
[ ] Construye 1m/5m/15m
[ ] Detecta swings
[ ] Detecta PDH/PDL
[ ] Detecta PMH/PML
[ ] Detecta equal highs/lows
[ ] Detecta sweeps
[ ] Detecta displacement
[ ] Detecta MSS
[ ] Detecta FVG
[ ] Gestiona mitigación
[ ] Detecta invalidación
[ ] Convierte a IFVG
[ ] Detecta primer retest
[ ] Calcula HTF bias
[ ] Confirma entrada 1m
[ ] Calcula score
[ ] Calcula SL/targets/RR
[ ] Envía Telegram
[ ] No duplica alertas
[ ] Guarda setup completo
[ ] Sigue outcome
[ ] Calcula MFE/MAE
[ ] Ejecuta backtests
[ ] Evita lookahead
[ ] Produce estadísticas
[ ] Dashboard live
[ ] Dashboard histórico
[ ] Docker Compose
[ ] Tests automatizados
[ ] README completo
```

---

# 103. Primer escenario end-to-end obligatorio

Crear un fixture sintético llamado:

```text
bearish_ifvg_a_plus.json
```

Debe contener una secuencia donde:

```text
1. NQ forma PMH.
2. Precio barre PMH.
3. Cierra nuevamente debajo.
4. Aparece displacement bearish.
5. Se rompe swing low 5m.
6. Existe bullish FVG.
7. El cierre rompe debajo del bullish FVG.
8. Se crea bearish IFVG.
9. Precio retestea IFVG.
10. En 1m aparece bearish MSS.
11. HTF 15m = bearish.
12. RR >= 3.
13. Score >= 85.
14. Se genera exactamente una alerta.
15. El precio llega posteriormente a TP2.
16. Outcome = WIN_TP2.
```

Este fixture debe pasar como test automatizado.

---

# 104. Segundo escenario obligatorio

```text
bullish_ifvg_a_plus.json
```

Proceso inverso:

```text
PDL/PML sweep
→ bullish displacement
→ bullish MSS
→ bearish FVG invalidado
→ bullish IFVG
→ retest
→ 1m confirmation
→ alert
→ target
```

---

# 105. Escenario negativo obligatorio

Fixture:

```text
fake_ifvg_no_displacement.json
```

Debe tener:

- FVG invalidado;
- retest;
- pero sin displacement ni sweep válido.

Resultado esperado:

```text
score < threshold
NO ALERT
```

---

# 106. Escenario de lookahead obligatorio

Fixture donde visualmente hay swing high, pero aún no está confirmado.

Resultado:

```text
NO SWEEP EVENT
hasta que pivot_right haya concluido.
```

---

# 107. Objetivo de producto final

El flujo final para el usuario debe ser:

```text
NASDAQ se mueve
        ↓
sistema detecta contexto
        ↓
identifica sweep
        ↓
displacement + MSS
        ↓
FVG invalidado
        ↓
IFVG
        ↓
retest
        ↓
confirmación 1m
        ↓
score >= 75
        ↓
calcula entrada/SL/TP/RR
        ↓
Telegram
        ↓
USUARIO REVISA
        ↓
TOMA O IGNORA EL TRADE
        ↓
sistema registra resultado
        ↓
estadísticas mejoran evaluación futura
```

---

# 108. Instrucción final para Codex

Implementa el proyecto progresivamente y mantén siempre el repositorio ejecutable.

Para cada fase:

1. escribe código;
2. agrega migraciones necesarias;
3. agrega tests;
4. ejecuta tests;
5. corrige errores;
6. documenta;
7. realiza un commit lógico;
8. continúa a la siguiente fase.

No saltes directamente al dashboard.

Primero debe quedar perfectamente validado:

```text
Market data
→ Liquidity
→ Sweep
→ Displacement
→ MSS
→ FVG
→ IFVG
→ Retest
→ Setup
→ Score
→ Alert
```

El objetivo principal no es que el sistema encuentre muchos setups.

El objetivo es que cada setup sea:

```text
OBJETIVO
EXPLICABLE
REPRODUCIBLE
BACKTESTEABLE
CONFIGURABLE
SIN LOOKAHEAD
SIN DUPLICADOS
```

Cuando exista ambigüedad conceptual, elegir una regla cuantificable y configurable en lugar de una interpretación visual subjetiva.

---

# 109. Nota sobre validación de estrategia

Los parámetros incluidos en este documento son valores iniciales para construir y probar el sistema, no parámetros que deban asumirse como óptimos.

Antes de usar las alertas para tomar decisiones reales:

- ejecutar backtests con datos históricos de calidad;
- separar periodos de desarrollo y validación;
- revisar resultados out-of-sample;
- probar en replay;
- utilizar paper trading;
- comparar resultados por sesión, score y tipo de liquidez;
- evitar modificar parámetros después de cada pérdida individual.

El software debe facilitar esta validación estadística y no asumir que una configuración es rentable por defecto.
