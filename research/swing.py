"""Swing test on daily candles (2022 onwards): hold a few days, Upstox Delivery charges.

Decision after the close of day d; buy at the open of d+1; sell at the open of d+1+H.
Walk-forward: train on everything before the test quarter (gap = H+5 days), test 2024Q1 onwards.
Caveat: today's Nifty 500 list (stocks that left the index are missing) flatters long holds.
"""
import csv, os, sys
import numpy as np
import lightgbm as lgb

DATA = sys.argv[1]
H = int(sys.argv[2]) if len(sys.argv) > 2 else 5
isins = [r['ISIN Code'].strip() for r in csv.DictReader(open(os.path.join(DATA, 'ind_nifty500list.csv')))]
alld = set(); per = {}
for i, isin in enumerate(isins):
    p = os.path.join(DATA, 'd1', f'{isin}.npy')
    if os.path.exists(p):
        a = np.load(p)
        if len(a):
            d = ((a[:, 0].astype(np.int64) + 19800) // 86400)
            per[i] = (d, a[:, 1:6]); alld.update(d.tolist())
days = np.array(sorted(alld)); pos = {d: k for k, d in enumerate(days)}
D, S = len(days), len(isins)
P = np.full((D, S, 5), np.nan, np.float32)
for i, (d, v) in per.items():
    P[[pos[x] for x in d], i] = v
o, h, l, c, v = (P[..., k] for k in range(5))
import datetime as dt
names = np.array([str(dt.date(1970, 1, 1) + dt.timedelta(days=int(d))) for d in days])

with np.errstate(all='ignore'):
    def lag(a, n):
        out = np.full_like(a, np.nan); out[n:] = a[:-n]; return out
    def rmean(a, n):
        cs = np.nancumsum(np.nan_to_num(a), 0); out = np.full_like(a, np.nan); out[n:] = (cs[n:] - cs[:-n]) / n; return out
    def rmax(a, n):
        out = np.full_like(a, np.nan)
        for d in range(n, D): out[d] = np.nanmax(a[d - n + 1:d + 1], 0)
        return out
    def rmin(a, n):
        out = np.full_like(a, np.nan)
        for d in range(n, D): out[d] = np.nanmin(a[d - n + 1:d + 1], 0)
        return out
    r = c / lag(c, 1) - 1
    tr = np.maximum(h - l, np.maximum(np.abs(h - lag(c, 1)), np.abs(l - lag(c, 1)))) / c
    mkt = np.nanmean(r, 1, keepdims=True)
    feats = {
        'r1': r, 'r5': c / lag(c, 5) - 1, 'r10': c / lag(c, 10) - 1, 'r20': c / lag(c, 20) - 1, 'r60': c / lag(c, 60) - 1,
        'r120': c / lag(c, 120) - 1, 'r250': c / lag(c, 250) - 1,
        'hi250': c / rmax(h, 250) - 1, 'lo250': c / rmin(l, 250) - 1, 'hi20': c / rmax(h, 20) - 1, 'lo20': c / rmin(l, 20) - 1,
        'atr14': rmean(tr, 14), 'vol_ratio': rmean(v, 5) / rmean(v, 50), 'lval': np.log10(rmean(v * c, 20)),
        'ma20': c / rmean(c, 20) - 1, 'ma50': c / rmean(c, 50) - 1, 'ma200': c / rmean(c, 200) - 1,
        'clv': (c - l) / (h - l),
        'mkt1': np.broadcast_to(mkt, (D, S)), 'mkt5': np.broadcast_to(rmean(np.broadcast_to(mkt, (D, S)).copy(), 5), (D, S)),
        'mkt20': np.broadcast_to(np.nanmean(c / lag(c, 20) - 1, 1, keepdims=True), (D, S)),
        'breadth50': np.broadcast_to(np.nanmean(c > rmean(c, 50), 1, keepdims=True), (D, S)),
    }
    entry = np.full_like(c, np.nan); entry[:-1] = o[1:]
    exitp = np.full_like(c, np.nan); exitp[:-(1 + H)] = o[1 + H:]
    y = exitp / entry - 1
    MINVAL = float(os.environ.get('MINVAL', '8'))  # 20-day average traded value, log10 rupees (8 = ₹10 crore a day)
    ok = np.isfinite(y) & np.isfinite(feats['r250']) & np.isfinite(feats['lval']) & (feats['lval'] >= MINVAL)
    dd, ss = np.nonzero(ok)
fn = list(feats)
X = np.column_stack([np.asarray(feats[k], np.float32)[dd, ss] for k in fn])
Y = y[dd, ss]; Yc = np.clip(Y, -0.2, 0.2)
qtr = np.array([f"{n[:4]}Q{(int(n[5:7]) - 1) // 3 + 1}" for n in names])
pred = np.full(len(Y), np.nan)
for q in sorted(set(qtr.tolist())):
    if q < '2024Q1': continue
    qd = np.nonzero(qtr == q)[0]
    tr_ = dd < qd.min() - H - 5; te = (dd >= qd.min()) & (dd <= qd.max())
    if te.sum() == 0: continue
    m = lgb.LGBMRegressor(n_estimators=300, learning_rate=0.03, num_leaves=15, min_child_samples=1000, subsample=0.7,
                          subsample_freq=1, colsample_bytree=0.7, reg_lambda=10, verbose=-1, n_jobs=4)
    m.fit(X[tr_], Yc[tr_]); pred[te] = m.predict(X[te])
okp = np.isfinite(pred)
print(f'H={H} unseen rows {okp.sum()} corr {np.corrcoef(pred[okp], Y[okp])[0, 1]:.4f}')
qs = np.quantile(pred[okp], np.linspace(0, 1, 11))
for i in range(10):
    m = okp & (pred >= qs[i]) & (pred <= qs[i + 1])
    print(f'  decile {i + 1}: predicted {100 * pred[m].mean():6.2f}%  real {100 * Y[m].mean():6.2f}%')


def deliv(buy, sell):
    b = min(20, buy * 0.025) + min(20, sell * 0.025)
    return b + (buy + sell) * 0.001 + (buy + sell) * 0.0000307 + buy * 0.00015 + 18.5 * 1.18 + b * 0.18


# portfolio: every H days, buy the top N predictions with equal money; compare to buying all stocks equally
MONEY = 100_000
for N in (5, 10):
    cash = MONEY; curve = []; rows = []
    test_days = sorted(set(dd[okp].tolist()))
    for k in range(0, len(test_days), H):
        d = test_days[k]
        m = okp & (dd == d)
        if m.sum() < N: continue
        idx = np.nonzero(m)[0]
        top = idx[np.argsort(-pred[idx])[:N]]
        each = cash / N
        res = sum(each * Y[i] - deliv(each, each * (1 + Y[i])) for i in top)
        base = np.nanmean(Y[idx]) * cash
        cash += res; rows.append((names[d], res, base))
    t = np.array([(r_[1], r_[2]) for r_ in rows])
    yrs = {}
    for n_, a_, b_ in rows: yrs.setdefault(n_[:4], [0, 0]); yrs[n_[:4]][0] += a_; yrs[n_[:4]][1] += b_
    print(f'  top {N} every {H} days: ₹1 lakh -> ₹{cash:,.0f}; by year (model vs all stocks, ₹, no charges for "all"):',
          ', '.join(f'{y_}: {a_:,.0f} vs {b_:,.0f}' for y_, (a_, b_) in yrs.items()))
