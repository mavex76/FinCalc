# FinCalc Trading Engine

Motore di trading sistematico per crypto su **Bybit**, scritto in Python.
Componenti: dati storici, strategie, backtester realistico, risk management,
paper trading sull'ambiente demo di Bybit.

## ⚠️ Aspettative oneste

Nessun software garantisce profitti. Questo motore serve a dare **disciplina,
esecuzione sistematica e limiti di rischio non aggirabili** — non un edge
garantito sul mercato. Il percorso obbligato è:

1. backtest su anni di dati, con costi e slippage;
2. **mesi** di paper trading sul demo Bybit;
3. solo dopo, capitale reale piccolo, leva 1x, limiti severi.

I backtest includono commissioni e slippage e usano esecuzione sulla barra
successiva al segnale (niente lookahead), ma restano simulazioni: i risultati
passati non predicono il futuro.

## Struttura

```
fincalc_engine/
  config.py            # configurazione YAML (vedi config.example.yaml)
  data/                # bybit (produzione), coinmetrics/coingecko (sviluppo)
  strategy/            # sma_cross (trend), rsi_meanrev (mean reversion)
  backtest/            # motore di backtest + metriche
  risk/                # sizing, stop, daily loss limit, kill switch
  live/                # paper trader sul demo Bybit
  cli.py               # interfaccia a riga di comando
```

## Installazione

```bash
cd engine
pip install -r requirements.txt
```

## Uso

```bash
# 1. scarica dati storici (Coin Metrics: BTC daily dal 2010, senza API key)
python -m fincalc_engine fetch --source coinmetrics --out data/btc_daily.csv

# in produzione, dal VPS, usa direttamente Bybit:
python -m fincalc_engine fetch --source bybit --symbol BTCUSDT --interval 240 --out data/btc_4h.csv

# 2. backtest
python -m fincalc_engine backtest --data data/btc_daily.csv \
    --strategy sma_cross --param fast=20 --param slow=100 \
    --since 2018-01-01 --equity 1000

# 3. paper trading sul demo Bybit (gira 24/7 su un VPS)
cp config.example.yaml config.yaml          # poi modifica a piacere
export BYBIT_API_KEY=...                    # chiavi del conto DEMO
export BYBIT_API_SECRET=...
python -m fincalc_engine paper --config config.yaml
```

## Risultati di riferimento (BTC daily, 2018 → 2026, 1.000 € iniziali)

| strategia | rendimento | CAGR | Sharpe | max DD | trade |
|---|---|---|---|---|---|
| sma_cross 20/100 | +123% | 10,0% | 0,77 | −21% | 12 |
| rsi_meanrev 14 | +36% | 3,7% | 0,61 | −6% | 48 |
| buy & hold | +469% | — | — | **−77%** | — |

Lettura corretta: il buy & hold ha reso di più ma con drawdown del 77% —
psicologicamente e finanziariamente insostenibile per la maggior parte delle
persone. Le strategie con risk management rendono meno ma mantengono le
perdite entro limiti definiti a priori. Con `risk_per_trade_pct: 1` il motore
impegna per costruzione solo una frazione del capitale per trade: è la
configurazione prudente corretta per iniziare.

## Sicurezza

- Chiavi API **solo** in variabili d'ambiente, mai nel repository.
- Crea le chiavi Bybit senza permesso di prelievo (solo trade).
- Il paper trader si connette al **demo** (`api-demo.bybit.com`); il trading
  reale è bloccato a meno di consenso esplicito via variabile d'ambiente.
- Kill switch: oltre `max_drawdown_kill_pct` il motore liquida e si ferma.

## Test

```bash
python -m pytest tests/
```
