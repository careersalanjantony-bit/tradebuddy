"""Money test of the risk-managed trades (safety net + 2R target, sold by 15:10) on unseen months.

Two walk-forward predictions: expected R of buying (yRl) and of selling first (yRs). Each day, in time
order, it takes the strongest expected R above THR, at most MAXPOS trades a day, one per stock.
Size: RISK of the money at risk per trade (position = risk / safety-net distance), at most LEV x money.
Costs: Upstox intraday charges + slippage by liquidity (0.02 % / 0.04 % / 0.08 % per side).
"""
import os, sys
import numpy as np

DATA = sys.argv[1]
pl = np.load(sys.argv[2])['pred']; ps = np.load(sys.argv[3])['pred']
z = np.load(os.path.join(DATA, 'features.npz'))
days = z['days']
ok = np.isfinite(pl) & np.isfinite(ps)
F = {k: z[k][ok] for k in ('yRl', 'yRs', 'stp', 'lval20', 'day', 'slot', 'stock')}
pl, ps = pl[ok], ps[ok]
month = np.array([days[d][:7] for d in F['day']])
months = sorted(set(month.tolist()))


def charges(buy, sell):
    b = min(20, buy * 0.001) + min(20, sell * 0.001)
    txn = (buy + sell) * 0.0000297; sebi = (buy + sell) * 0.000001
    return b + sell * 0.00025 + txn + sebi + buy * 0.00003 + (b + txn + sebi) * 0.18


def slip(lv):
    return 0.0002 if lv >= 9 else (0.0004 if lv >= 8 else 0.0008)


print('unseen', len(pl), days[F['day'].min()], '→', days[F['day'].max()])
for name, p, yy in (('buy', pl, F['yRl']), ('sell first', ps, F['yRs'])):
    q = np.quantile(p, np.linspace(0, 1, 11))
    print(f'{name}: decile of expected R → real R (before costs):',
          ' '.join(f'{yy[(p >= q[i]) & (p <= q[i + 1])].mean():+.2f}' for i in range(10)), f' corr {np.corrcoef(p, yy)[0, 1]:.3f}')


def run(thr, maxpos, risk, lev=2.0, money=100_000, sides='both', label=''):
    best = np.where(pl >= ps, pl, ps); side = np.where(pl >= ps, 1, -1)
    if sides == 'long': best, side = pl, np.ones_like(pl, dtype=int)
    if sides == 'short': best, side = ps, -np.ones_like(ps, dtype=int)
    order = np.lexsort((-best, F['slot'], F['day']))
    taken = {}; tr = []; by_m = {m: 0.0 for m in months}
    for i in order:
        if best[i] <= thr: continue
        d = F['day'][i]; n = taken.setdefault(d, set())
        if len(n) >= maxpos or F['stock'][i] in n: continue
        stp = F['stp'][i]; posv = min(money * risk / stp, money * lev / maxpos)
        r = F['yRl'][i] if side[i] > 0 else F['yRs'][i]
        gross = r * stp * posv
        net = gross - charges(posv, posv * (1 + r * stp)) - 2 * slip(F['lval20'][i]) * posv
        n.add(F['stock'][i]); tr.append((d, net, gross)); by_m[days[d][:7]] += net
    if not tr:
        print(f'{label:<38} no trades'); return None
    t = np.array(tr)
    daily = {}
    for d, net, _ in tr: daily[d] = daily.get(d, 0) + net
    eq = np.cumsum([daily[d] for d in sorted(daily)])
    dd = (np.maximum.accumulate(np.concatenate([[0], eq])) - np.concatenate([[0], eq])).max()
    yrs = {}
    for m, v in by_m.items(): yrs[m[:4]] = yrs.get(m[:4], 0) + v
    print(f'{label:<38} trades {len(t):>5} won {100 * (t[:, 1] > 0).mean():3.0f}% net ₹{t[:, 1].sum():>9,.0f} '
          f'(before costs ₹{t[:, 2].sum():>9,.0f}) worst fall ₹{dd:>7,.0f} months up {sum(v > 0 for v in by_m.values())}/{len(months)} '
          + ' '.join(f'{y}:{v:,.0f}' for y, v in yrs.items()))
    return by_m


for sides in ('both', 'long', 'short'):
    for thr in (0.0, 0.1, 0.2, 0.3):
        for maxpos in (2, 5):
            run(thr, maxpos, 0.005, sides=sides, label=f'{sides} E[R]>{thr} max {maxpos}/day')
