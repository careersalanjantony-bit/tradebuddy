# Auto-trader research (app 1.26)

Python scripts that test trading rules and a machine-learning model on **real Upstox prices**, judged only on
months the model never saw, after Upstox's charges. Results and what they mean:
[docs/AUTO_TRADER_RESEARCH.md](../docs/AUTO_TRADER_RESEARCH.md). Nothing here runs in the app or the server.

```bash
pip install numpy lightgbm
DATA=/some/folder        # about 2 GB; never commit it
curl -A "Mozilla/5.0" -o $DATA/ind_nifty500list.csv https://nsearchives.nseindia.com/content/indices/ind_nifty500list.csv
python3 research/download.py $DATA 2024-01-01 2026-12-16 14   # 5-minute + daily candles (public API, no key)
python3 research/panel.py $DATA                                 # one array: days × stocks × 75 bars
python3 research/features.py $DATA                              # decision-time facts + outcomes (no look-ahead)
python3 research/rush.py $DATA                                  # the app 1.25 Opening rush rule
python3 research/model.py $DATA $DATA/preds_y.npz y             # walk-forward model, hold to 15:10
python3 research/backtest.py $DATA $DATA/preds_y.npz
python3 research/model.py $DATA $DATA/preds_l.npz yRl           # with safety net + 2R target: buy
python3 research/model.py $DATA $DATA/preds_s.npz yRs           # … and sell first
python3 research/backtestR.py $DATA $DATA/preds_l.npz $DATA/preds_s.npz
python3 research/holdout.py $DATA $DATA/preds_l.npz $DATA/preds_s.npz   # settings chosen on 2025, judged on 2026
```

Swing (a few days' hold) on every NSE stock: write the Upstox NSE instrument list
(`https://assets.upstox.com/market-quote/instruments/exchange/NSE.json.gz`, `segment` NSE_EQ, `instrument_type`
EQ) into `$ALL/ind_nifty500list.csv` (same columns, ISIN in "ISIN Code"), then
`python3 research/download.py $ALL 2026-12-17 2026-12-16 4` (daily only) and `MINVAL=8 python3 research/swing.py $ALL 20`.
