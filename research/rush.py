"""The app 1.25 Opening rush rule on real 5-minute prices (Nifty 500, Jan 2024 – Dec 2026).

Candidate at the close of bars 0..3 (09:20–09:35): opened >= 1 % above yesterday's close, price above the
open and the day's average price (VWAP), volume so far >= 1.5x its usual (same time, last 10 days),
within 0.15 % of the day's high, not more than 2.5 % above the open. First signal per stock per day.
Entry: next bar's open. Safety net: under max(VWAP, low) − 5 paise, kept 0.3–1.2 % below the entry.
Exit "half and half": half at 1R (rest's net moves to the entry), the rest at 2R, else at 15:10.
Size: 0.25 % of ₹1 lakh at risk, at most ₹35,000 a trade; Upstox intraday charges + slippage 0.04 %/side.
"""
import os, sys
import numpy as np

DATA = sys.argv[1]
z = np.load(os.path.join(DATA, 'panel.npz'))
bars = z['bars']; days = z['days']
D, S = bars.shape[:2]
o, h, l, c, v = (bars[..., i] for i in range(5))
MONEY, RISK, CAP, SLIP = 100_000, 0.0025, 35_000, 0.0004


def charges(buy, sell):
    b = min(20, buy * 0.001) + min(20, sell * 0.001)
    txn = (buy + sell) * 0.0000297; sebi = (buy + sell) * 0.000001
    return b + sell * 0.00025 + txn + sebi + buy * 0.00003 + (b + txn + sebi) * 0.18


with np.errstate(all='ignore'):
    last = np.full((D, S), np.nan, np.float32)
    for k in range(75):
        last = np.where(np.isfinite(c[:, :, k]), c[:, :, k], last)
    pc = np.full_like(last, np.nan); pc[1:] = last[:-1]
    cumv = np.nancumsum(np.nan_to_num(v), axis=2)
    cumpv = np.nancumsum(np.nan_to_num((h + l + c) / 3 * v), axis=2)
    trades = []
    used = np.zeros((D, S), bool)
    for k in range(4):
        cv = cumv[:, :, k]
        base = np.full_like(cv, np.nan)
        for d in range(10, D):
            base[d] = np.nanmean(cv[d - 10:d], axis=0)
        vw = cumpv[:, :, k] / cv
        hi = np.nanmax(h[:, :, :k + 1], axis=2); lo = np.nanmin(l[:, :, :k + 1], axis=2)
        price = c[:, :, k]; op = o[:, :, 0]
        sig = (~used & (op / pc - 1 >= 0.01) & (price > op) & (price > vw) & (cv / base >= 1.5)
               & (price >= hi * (1 - 0.0015)) & (price / op - 1 < 0.025) & np.isfinite(o[:, :, k + 1]))
        used |= sig
        for d, s in zip(*np.nonzero(sig)):
            e = o[d, s, k + 1]
            stop = max(vw[d, s], lo[d, s]) - 0.05
            stop = min(max(stop, e * (1 - 0.012)), e * (1 - 0.003))
            R = e - stop
            qty = int(min(MONEY * RISK / R, CAP / e))
            if qty < 1:
                continue
            half = qty // 2; rest = qty - half
            pnl = 0.0; sold_half = False; cur_stop = stop; done = False
            for b in range(k + 1, 71):
                lo_, hi_, op_ = l[d, s, b], h[d, s, b], o[d, s, b]
                if not np.isfinite(lo_):
                    continue
                if lo_ <= cur_stop:  # the net first (cautious)
                    px = min(op_, cur_stop)
                    pnl += (px - e) * (rest if sold_half else qty); done = True; break
                if not sold_half and hi_ >= e + R:
                    pnl += R * half; sold_half = True; cur_stop = e
                if sold_half and hi_ >= e + 2 * R:
                    pnl += 2 * R * rest; done = True; break
            if not done:
                px = o[d, s, 71] if np.isfinite(o[d, s, 71]) else last[d, s]
                pnl += (px - e) * (rest if sold_half else qty)
            pos = qty * e
            cost = charges(pos, pos + pnl) + 2 * SLIP * pos + (20 * 1.18 if sold_half else 0)
            trades.append((d, pnl, pnl - cost, pnl / (R * qty)))
t = np.array(trades)
print(f'Opening rush (app 1.25 rule) on {days[0]}..{days[-1]}: {len(t)} trades on {len(set(t[:, 0].astype(int)))} days')
print(f'  won {100 * (t[:, 2] > 0).mean():.0f}%, average {t[:, 3].mean():+.2f} R before costs, net ₹{t[:, 2].sum():,.0f} (before costs ₹{t[:, 1].sum():,.0f})')
for y in ('2024', '2025', '2026'):
    m = np.array([days[int(d)].startswith(y) for d in t[:, 0]])
    print(f'  {y}: trades {m.sum():>4}, net ₹{t[m, 2].sum():>8,.0f}, avg {t[m, 3].mean():+.2f} R before costs')
