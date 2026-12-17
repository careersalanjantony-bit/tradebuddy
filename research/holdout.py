"""Honest check of the sell-first model: choose the settings on 2025 only, then judge them on 2026.

Settings tried on 2025: expected-R bar, the stocks' liquidity floor, trades a day, money at risk.
The 2026 result of the setting chosen on 2025 is the number that counts (it was never looked at).
"""
import itertools, os, sys
import numpy as np

DATA = sys.argv[1]
pl = np.load(sys.argv[2])['pred']; ps = np.load(sys.argv[3])['pred']
z = np.load(os.path.join(DATA, 'features.npz'))
days = z['days']
ok = np.isfinite(ps)
F = {k: z[k][ok] for k in ('yRs', 'yRl', 'stp', 'lval20', 'day', 'slot', 'stock', 'mkt_open', 'mkt_gap')}
ps = ps[ok]; pl = pl[ok]
year = np.array([days[d][:4] for d in F['day']])


def charges(buy, sell):
    b = min(20, buy * 0.001) + min(20, sell * 0.001)
    txn = (buy + sell) * 0.0000297; sebi = (buy + sell) * 0.000001
    return b + sell * 0.00025 + txn + sebi + buy * 0.00003 + (b + txn + sebi) * 0.18


def slip(lv):
    return 0.0002 if lv >= 9 else (0.0004 if lv >= 8 else 0.0008)


def run(mask, thr, minlv, maxpos, risk, money=100_000, lev=2.0, side=-1):
    p = ps if side < 0 else pl
    y = F['yRs'] if side < 0 else F['yRl']
    m = mask & (p > thr) & (F['lval20'] >= minlv)
    idx = np.nonzero(m)[0]
    idx = idx[np.lexsort((-p[idx], F['slot'][idx], F['day'][idx]))]
    taken = {}; nets = []; days_ = {}
    for i in idx:
        d = F['day'][i]; n = taken.setdefault(d, set())
        if len(n) >= maxpos or F['stock'][i] in n: continue
        stp = F['stp'][i]; posv = min(money * risk / stp, money * lev / maxpos)
        r = y[i]; gross = r * stp * posv
        net = gross - charges(posv, posv * (1 + r * stp)) - 2 * slip(F['lval20'][i]) * posv
        n.add(F['stock'][i]); nets.append(net); days_[d] = days_.get(d, 0) + net
    if len(nets) < 30: return None
    a = np.array(nets); eq = np.cumsum([days_[d] for d in sorted(days_)])
    dd = (np.maximum.accumulate(np.concatenate([[0], eq])) - np.concatenate([[0], eq])).max()
    t = a.mean() / (a.std() / np.sqrt(len(a)))
    return dict(n=len(a), net=a.sum(), won=(a > 0).mean(), dd=dd, t=t)


for side, name in ((-1, 'sell first'), (1, 'buy')):
    grid = list(itertools.product((0.0, 0.1, 0.2, 0.3, 0.4), (7.5, 8.0, 8.5, 9.0), (1, 2, 3), (0.005, 0.01)))
    res = []
    for thr, lv, mp, rk in grid:
        r25 = run(year == '2025', thr, lv, mp, rk, side=side)
        if r25: res.append(((thr, lv, mp, rk), r25))
    res.sort(key=lambda x: -x[1]['t'])
    print(f'\n{name}: best 5 settings on 2025 (chosen by steadiness), and the same settings on 2026 (never looked at):')
    for (thr, lv, mp, rk), r25 in res[:5]:
        r26 = run(year == '2026', thr, lv, mp, rk, side=side)
        f = lambda r: f"trades {r['n']:>4} net ₹{r['net']:>8,.0f} won {100 * r['won']:.0f}% worst fall ₹{r['dd']:>7,.0f} t={r['t']:+.1f}" if r else 'too few trades'
        print(f'  E[R]>{thr} liquid>=₹{10 ** lv / 1e7:,.0f} cr/day {mp}/day risk {100 * rk:.1f}%:\n     2025: {f(r25)}\n     2026: {f(r26)}')
