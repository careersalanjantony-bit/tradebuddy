"""Money test of walk-forward predictions on unseen months.

Each trading day, in time order, it takes the strongest predictions beyond a threshold (buy if the model
expects a rise, sell first if it expects a fall), at most MAXPOS trades a day, each with MONEY/MAXPOS,
entered at the next bar's open, closed at 15:10. Costs: Upstox intraday charges + SLIP per side.
"""
import os, sys
import numpy as np

DATA = sys.argv[1]
PREDS = sys.argv[2] if len(sys.argv) > 2 else os.path.join(DATA, 'preds.npz')
MONEY = 100_000
SLIP = 0.0005

z = np.load(os.path.join(DATA, 'features.npz'))
p = np.load(PREDS)['pred']
days = z['days']; y = z[sys.argv[3] if len(sys.argv) > 3 else 'y']; dayi = z['day']; slot = z['slot']; stock = z['stock']
ok = np.isfinite(p)
y, dayi, slot, stock, p = y[ok], dayi[ok], slot[ok], stock[ok], p[ok]
month = np.array([days[d][:7] for d in dayi])


def charges(buy, sell):
    b = min(20, buy * 0.001) + min(20, sell * 0.001)
    txn = (buy + sell) * 0.0000297; sebi = (buy + sell) * 0.000001
    return b + sell * 0.00025 + txn + sebi + buy * 0.00003 + (b + txn + sebi) * 0.18


print('Unseen rows', len(y), 'from', days[dayi.min()], 'to', days[dayi.max()])
# 1) does the prediction sort the moves? deciles of the prediction vs the real move to 15:10
q = np.quantile(p, np.linspace(0, 1, 11))
print('decile  predicted  real-move  (per cent, to 15:10)')
for i in range(10):
    m = (p >= q[i]) & (p <= q[i + 1])
    print(f'{i + 1:>6} {100 * p[m].mean():>10.3f} {100 * y[m].mean():>10.3f}')
print('correlation', np.corrcoef(p, y)[0, 1].round(4))


def run(thr, maxpos, side_mode='both', slots=None, label=''):
    order = np.lexsort((-np.abs(p), slot, dayi))
    pnl_by_day = {}
    trades = []
    taken = {}
    for i in order:
        d = dayi[i]
        if slots is not None and slot[i] not in slots:
            continue
        n = taken.get(d, set())
        if len(n) >= maxpos or stock[i] in n:
            continue
        s = 1 if p[i] > thr else (-1 if p[i] < -thr else 0)
        if s == 0 or (side_mode == 'long' and s < 0) or (side_mode == 'short' and s > 0):
            continue
        pos = MONEY / maxpos
        gross = s * y[i] * pos
        buy = pos if s > 0 else pos * (1 + y[i])
        sell = pos * (1 + y[i]) if s > 0 else pos
        net = gross - charges(buy, sell) - 2 * SLIP * pos
        n.add(stock[i]); taken[d] = n
        trades.append((d, net, gross, s))
        pnl_by_day[d] = pnl_by_day.get(d, 0) + net
    t = np.array(trades)
    if not len(t):
        print(label, 'no trades'); return
    months = sorted(set(month.tolist()))
    by_m = {m_: 0.0 for m_ in months}
    for d, net, _, _ in trades:
        by_m[days[int(d)][:7]] += net
    tot = t[:, 1].sum(); eq = np.cumsum([pnl_by_day[d] for d in sorted(pnl_by_day)])
    dd = (np.maximum.accumulate(np.concatenate([[0], eq])) - np.concatenate([[0], eq])).max()
    pos_m = sum(1 for v in by_m.values() if v > 0)
    print(f'{label:<34} trades {len(t):>5}  won {100 * (t[:, 1] > 0).mean():4.0f}%  net ₹{tot:>9,.0f}  gross ₹{t[:, 2].sum():>9,.0f}  '
          f'worst fall ₹{dd:>7,.0f}  months up {pos_m}/{len(months)}')
    return by_m


for side in ('both', 'long', 'short'):
    for thr in (0.002, 0.004, 0.006, 0.01):
        for maxpos in (1, 3):
            run(thr, maxpos, side, label=f'{side} thr {100 * thr:.1f}% max {maxpos}/day')
bm = run(0.004, 3, 'both', label='detail: both 0.4% 3/day')
if bm:
    print(' '.join(f'{k}:{v:,.0f}' for k, v in bm.items()))
