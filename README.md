# NASDAQ IFVG Alerts V3

Sistema modular de monitoreo, replay, backtesting, scoring y alertas para setups FVG -> IFVG en NQ/MNQ. No ejecuta operaciones ni incluye servicios de broker: solo analiza, alerta, registra journal y calcula estadisticas.

## Arquitectura

El backend es un monolito modular FastAPI/Python:

- `market_data`: CSV, replay determinista y adaptador live desacoplado.
- `candles`: validacion, normalizacion a tick y agregacion 1m -> 5m/15m.
- `strategy`: ATR, displacement, swings, liquidez, sweeps, MSS, FVG, IFVG, retest, score y riesgo.
- `backtest`: runner historico compartiendo el mismo motor que live/replay.
- `analytics`: outcome, MFE/MAE y estadisticas.
- `alerts`: interfaz `Notifier`, Telegram y deduplicacion.
- `api`: health, market state, setups, stats, backtests, config y WebSocket.

El frontend es React + TypeScript + Vite con TanStack Query y Lightweight Charts.

## Instalacion Local

```bash
cd backend
python -m pip install -e ".[test]"
python -m pytest
uvicorn app.main:app --reload
```

En otra terminal:

```bash
cd frontend
npm install
npm run dev
```

Backend: `http://localhost:8000`. Dashboard: `http://localhost:5173`.

## Docker

```bash
copy .env.example .env
docker compose up -d --build
```

Servicios minimos: Postgres, backend y frontend.

## Configuracion

La estrategia se configura en `config/strategy.default.yaml`. Los parametros importantes son configurables: temporalidades, pivotes, tolerancias de liquidez, displacement ATR/body, FVG/IFVG, MSS, scoring, sesiones NY y riesgo.

Cada backtest/setup guarda `strategy_version` y `config_hash` para reproducibilidad.

## Datos

Formato CSV esperado:

```csv
timestamp,open,high,low,close,volume
2026-08-20T13:30:00Z,21800,21820,21790,21810,1000
```

Comandos:

```bash
cd backend
python -m app.cli validate-data --path ../data/nq.csv --symbol NQ
python -m app.cli backtest --path ../data/nq.csv --symbol NQ
python -m app.cli replay --path ../data/nq.csv --symbol NQ
```

## Datos Recomendados Para Backtesting

Para backtesting serio de NQ/MNQ, usa Databento con CME Globex `GLBX.MDP3` y schema `ohlcv-1m`.

1. Crea una cuenta en Databento.
2. Copia tu API key.
3. Agregala a `.env` o a tu entorno:

```env
DATABENTO_API_KEY=tu_api_key
```

4. Descarga contrato continuo front month de NQ:

```bash
cd backend
python -m app.cli download-databento \
  --databento-symbol NQ.v.0 \
  --start 2026-01-01 \
  --end 2026-06-30 \
  --output ../data/NQ_databento_1m_2026H1.csv
```

Para MNQ:

```bash
python -m app.cli download-databento \
  --databento-symbol MNQ.v.0 \
  --start 2026-01-01 \
  --end 2026-06-30 \
  --output ../data/MNQ_databento_1m_2026H1.csv
```

Luego valida y prueba:

```bash
python -m app.cli validate-data --path ../data/NQ_databento_1m_2026H1.csv --symbol NQ
python -m app.cli backtest --path ../data/NQ_databento_1m_2026H1.csv --symbol NQ
```

El archivo generado queda listo para subirlo desde el dashboard.

Los resultados de la investigación (12 años de NQ, variantes probadas y validaciones fuera de muestra) están en [docs/RESULTADOS_BACKTEST.md](docs/RESULTADOS_BACKTEST.md), y las estrategias publicadas (ORB, momentum, noise area, RSI(2)) con su preregistro y validación 2010–2014 en [docs/PREREGISTRO_ESTRATEGIAS_PUBLICADAS.md](docs/PREREGISTRO_ESTRATEGIAS_PUBLICADAS.md); los scripts para reproducirlos, en `backend/scripts/research/`.

### Ajuste de cambios de contrato (rolls)

`NQ.v.0` cambia de contrato cada trimestre y el precio salta por el spread entre contratos (hasta ~300 pts),
lo que crea barridos y FVG falsos. `adjust-rolls` mide cada salto con el contrato nuevo durante la hora previa
al roll (cuesta centavos; pide confirmación) y escribe `<archivo>_adj.csv` con ajuste aditivo hacia atrás.
Los saltos medidos se guardan en `../data/NQ_roll_gaps.csv` y se reutilizan sin volver a pagar
(`--refresh` los mide de nuevo, por ejemplo tras descargar más datos).

```bash
python -m app.cli adjust-rolls --dbn ../data/NQ_1m_2015-2020.dbn.zst ../data/NQ_1m_2021-2026.dbn.zst --estimate-only
python -m app.cli adjust-rolls --dbn ../data/NQ_1m_2015-2020.dbn.zst ../data/NQ_1m_2021-2026.dbn.zst
```

`backtest`, `replay` y `validate-data` usan por defecto `../data/NQ_1m_2021-2026_adj.csv` si no se pasa `--path`.

### Forward test de la estrategia noise area

`forward-test` baja las sesiones nuevas de NQ (centavos por día, con tope `--max-cost`), mide los rolls
nuevos y corre la estrategia noise area congelada sobre cada sesión completa desde el 2026-12-01.
Resultados en `data/forward/`; reglas, revisión y corte en
[docs/PREREGISTRO_ESTRATEGIAS_PUBLICADAS.md](docs/PREREGISTRO_ESTRATEGIAS_PUBLICADAS.md).

```bash
python -m app.cli forward-test --estimate-only   # cuánto cuesta la próxima descarga
python -m app.cli forward-test                   # descarga (pide confirmación) y evalúa
```

`backend/scripts/forward_test_daily.cmd` lo corre sin preguntar para el Programador de tareas de Windows.

## API

- `GET /api/v1/health`
- `GET /api/v1/market/{symbol}/state`
- `GET /api/v1/market/{symbol}/zones`
- `GET /api/v1/setups`
- `GET /api/v1/setups/{id}`
- `GET /api/v1/statistics/summary`
- `GET /api/v1/statistics/by-hour`
- `GET /api/v1/statistics/by-score`
- `GET /api/v1/statistics/by-liquidity`
- `POST /api/v1/backtests`
- `GET /api/v1/backtests/{id}`
- `GET /api/v1/backtests/{id}/trades`
- `GET /api/v1/config`
- `PUT /api/v1/config`
- `WS /ws/market/{symbol}`

## Telegram

Configura `.env`:

```env
TELEGRAM_ENABLED=true
TELEGRAM_BOT_TOKEN=...
TELEGRAM_CHAT_ID=...
```

Las alertas incluyen side, score, entrada, SL, targets, RR, HTF bias y razones explicables del score.

## Tests

```bash
cd backend
python -m pytest
```

La suite cubre FVG bullish/bearish, falsos positivos, gap minimo, mitigacion, invalidacion, IFVG, retest, expiracion, swings sin lookahead, equal highs/lows, sweeps, displacement, MSS, HTF/session DST, RR, replay determinista y backtest reproducible.

Fixtures obligatorios:

- `backend/tests/fixtures/bearish_ifvg_a_plus.json`
- `backend/tests/fixtures/bullish_ifvg_a_plus.json`
- `backend/tests/fixtures/fake_ifvg_no_displacement.json`
- `backend/tests/fixtures/lookahead_swing.json`

## Live Provider

`LiveProvider` es un adaptador separado y falla explicitamente hasta configurar un proveedor real. Las credenciales se leen por entorno:

```env
MARKET_DATA_PROVIDER=live
MARKET_DATA_API_KEY=
MARKET_DATA_API_SECRET=
```

El resto del sistema consume la interfaz `MarketDataProvider` sin conocer el proveedor.

## Seguridad y Operacion

- Secrets solo en `.env`.
- CORS configurable.
- No se loggean tokens.
- Postgres no se expone publicamente en `docker-compose.yml`.
- Health checks incluidos.
- El sistema guarda UTC y convierte a America/New_York para sesiones/UI.

## Disclaimer

Este software es un sistema de analisis, alertas, journal y backtesting. No es asesoramiento financiero y no ejecuta ordenes. Antes de usarlo para decisiones reales, valida con historicos de calidad, out-of-sample, replay y paper trading.
