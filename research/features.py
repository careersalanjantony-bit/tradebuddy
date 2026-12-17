"""Decision-time features and outcomes from the panel (no look-ahead).

A decision is made at the CLOSE of bar k (time 09:20 + 5k); the trade enters at the OPEN of bar k+1 and
the plain outcome is the move to the open of bar 71 (15:10, the app's "sell everything by 3:10").
Every feature uses only bars 0..k of today and earlier days.
"""
import os, sys
import numpy as np

DATA = sys.argv[1]
SLOTS = [int(x) for x in (sys.argv[2] if len(sys.argv) > 2 else '0,2,5,8,14,20,32,44,56').split(',')]
EXIT_BAR = 71

z = np.load(os.path.join(DATA, 'panel.npz'))
bars = z['bars']  # D, S, 75, 5
days, industry = z['days'], z['industry']
D, S = bars.shape[:2]
o, h, l, c, v = (bars[..., i] for i in range(5))
with np.errstate(all='ignore'):
    # ---- daily series
    dclose = c[:, :, 74]
    dclose = np.where(np.isfinite(dclose), dclose, np.nanmax(np.where(np.isfinite(c), c, np.nan), axis=2))
    # last valid close of the day
    lastc = np.full((D, S), np.nan, np.float32)
    for k in range(75):
        lastc = np.where(np.isfinite(c[:, :, k]), c[:, :, k], lastc)
    dclose = lastc
    dopen = o[:, :, 0]
    dhigh = np.nanmax(h, axis=2); dlow = np.nanmin(l, axis=2)
    dvol = np.nansum(v, axis=2)
    dval = dvol * dclose

    def shift(a, n=1):
        out = np.full_like(a, np.nan)
        out[n:] = a[:-n]
        return out

    pc = shift(dclose)
    def ret_n(n):
        return pc / shift(dclose, n + 1) - 1  # return over the n days before today (known at the open)
    r1, r5, r20, r60 = (pc / shift(dclose, 2) - 1), ret_n(5), ret_n(20), ret_n(60)
    tr = np.maximum(dhigh - dlow, np.maximum(np.abs(dhigh - shift(dclose)), np.abs(dlow - shift(dclose)))) / dclose
    def rolling_mean_prev(a, n):
        cs = np.nancumsum(np.nan_to_num(a), axis=0)
        cnt = np.cumsum(np.isfinite(a), axis=0)
        s = np.full_like(a, np.nan); k = np.full_like(a, np.nan)
        s[n:] = cs[n - 1:-1] - np.vstack([np.zeros((1, a.shape[1])), cs[:-n - 1]])
        k[n:] = cnt[n - 1:-1] - np.vstack([np.zeros((1, a.shape[1])), cnt[:-n - 1]])
        return s / np.maximum(k, 1)
    atr14 = rolling_mean_prev(tr, 14)
    val20 = rolling_mean_prev(dval, 20)
    hi20 = np.full_like(dclose, np.nan); lo20 = np.full_like(dclose, np.nan)
    for d in range(21, D):
        hi20[d] = np.nanmax(dhigh[d - 20:d], axis=0); lo20[d] = np.nanmin(dlow[d - 20:d], axis=0)
    prev_rng = shift((dclose - dlow) / (dhigh - dlow))
    gap = dopen / pc - 1

    # cumulative volume per slot, and its 10-day average at the same slot
    cumv = np.nancumsum(np.nan_to_num(v), axis=2)
    tp = (h + l + c) / 3
    cumpv = np.nancumsum(np.nan_to_num(tp * v), axis=2)

    ind_codes = {s: i for i, s in enumerate(sorted(set(industry.tolist())))}
    ind = np.array([ind_codes[s] for s in industry])

    rows = []
    for k in SLOTS:
        ck = c[:, :, k]
        entry = o[:, :, k + 1]
        exitp = o[:, :, EXIT_BAR]
        y = exitp / entry - 1
        y30 = o[:, :, min(k + 7, EXIT_BAR)] / entry - 1
        y60 = o[:, :, min(k + 13, EXIT_BAR)] / entry - 1
        # risk-managed outcome in R: safety net at max(0.4 %, 0.25 x daily ATR), capped 1.5 %; target 2R; else 15:10.
        # If the net and the target are both inside one 5-minute bar, the net counts (the cautious choice).
        stp = np.clip(0.25 * atr14, 0.004, 0.015)
        def path(side):
            res = np.full((D, S), np.nan, np.float32); done = np.zeros((D, S), bool)
            for b in range(k + 1, EXIT_BAR):
                lo_, hi_ = l[:, :, b], h[:, :, b]
                if side > 0:
                    hit_s = ~done & (lo_ <= entry * (1 - stp)); hit_t = ~done & ~hit_s & (hi_ >= entry * (1 + 2 * stp))
                    # a gap through the net fills at the bar's open
                    fill_s = np.minimum(o[:, :, b], entry * (1 - stp)) / entry - 1
                else:
                    hit_s = ~done & (hi_ >= entry * (1 + stp)); hit_t = ~done & ~hit_s & (lo_ <= entry * (1 - 2 * stp))
                    fill_s = -(np.maximum(o[:, :, b], entry * (1 + stp)) / entry - 1)
                res = np.where(hit_s, fill_s / stp, res); res = np.where(hit_t, 2.0, res)
                done |= hit_s | hit_t
            res = np.where(done, res, side * (exitp / entry - 1) / stp)
            return res
        yRl, yRs = path(1), path(-1)
        mkt_y = np.nanmean(np.where(np.isfinite(y), y, np.nan), axis=1, keepdims=True)
        hk = np.nanmax(h[:, :, :k + 1], axis=2); lk = np.nanmin(l[:, :, :k + 1], axis=2)
        vw = cumpv[:, :, k] / cumv[:, :, k]
        cv = cumv[:, :, k]
        cv10 = rolling_mean_prev(cv, 10)
        def back(n):
            j = max(0, k - n)
            base = c[:, :, j] if k - n >= 0 else o[:, :, 0]
            return ck / base - 1
        r_open = ck / dopen - 1
        rets = c[:, :, 1:k + 1] / c[:, :, :k] - 1 if k >= 2 else np.zeros((D, S, 1), np.float32)
        ivol = np.nanstd(rets, axis=2) if k >= 2 else np.full((D, S), np.nan, np.float32)
        mkt_open = np.nanmean(r_open, axis=1, keepdims=True)
        mkt_b6 = np.nanmean(back(6), axis=1, keepdims=True)
        breadth = np.nanmean(r_open > 0, axis=1, keepdims=True)
        mkt_gap = np.nanmean(gap, axis=1, keepdims=True)
        mkt_r1 = np.nanmean(r1, axis=1, keepdims=True)
        # industry average of r_open (minus market)
        ind_open = np.full((D, S), np.nan, np.float32)
        for g in range(len(ind_codes)):
            m = ind == g
            ind_open[:, m] = np.nanmean(r_open[:, m], axis=1, keepdims=True)
        rank_open = (np.argsort(np.argsort(np.nan_to_num(r_open, nan=-9), axis=1), axis=1) / S).astype(np.float32)
        last_bar = c[:, :, k] / o[:, :, k] - 1
        f = {
            'slot': np.full((D, S), k, np.float32),
            'r_open': r_open, 'r_prev': ck / pc - 1, 'gap': gap,
            'r_b1': back(1), 'r_b3': back(3), 'r_b6': back(6), 'r_b12': back(12),
            'vwap_d': ck / vw - 1, 'hi_d': ck / hk - 1, 'lo_d': ck / lk - 1,
            'rng_pos': (ck - lk) / (hk - lk), 'rvol': cv / cv10, 'ivol': ivol, 'last_bar': last_bar,
            'atr14': atr14, 'r1': r1, 'r5': r5, 'r20': r20, 'r60': r60,
            'hi20_d': pc / hi20 - 1, 'lo20_d': pc / lo20 - 1, 'prev_rng': prev_rng,
            'lval20': np.log10(val20), 'lprice': np.log10(ck),
            'mkt_open': np.broadcast_to(mkt_open, (D, S)), 'mkt_b6': np.broadcast_to(mkt_b6, (D, S)),
            'breadth': np.broadcast_to(breadth, (D, S)), 'mkt_gap': np.broadcast_to(mkt_gap, (D, S)),
            'mkt_r1': np.broadcast_to(mkt_r1, (D, S)),
            'rel_open': r_open - mkt_open, 'ind_rel': ind_open - mkt_open, 'rank_open': rank_open,
            'ind': np.broadcast_to(ind[None, :].astype(np.float32), (D, S)),
        }
        ok = np.isfinite(entry) & np.isfinite(exitp) & np.isfinite(y30) & np.isfinite(y60) & np.isfinite(ck) & np.isfinite(atr14) & np.isfinite(val20)
        dd, ss = np.nonzero(ok)
        blk = {name: np.asarray(a, np.float32)[dd, ss] for name, a in f.items()}
        blk['y'] = y[dd, ss].astype(np.float32)
        blk['yRl'] = yRl[dd, ss].astype(np.float32); blk['yRs'] = yRs[dd, ss].astype(np.float32)
        blk['stp'] = stp[dd, ss].astype(np.float32)
        blk['y30'] = y30[dd, ss].astype(np.float32)
        blk['y60'] = y60[dd, ss].astype(np.float32)
        blk['ymkt'] = np.broadcast_to(mkt_y, (D, S))[dd, ss].astype(np.float32)
        blk['day'] = dd.astype(np.int32); blk['stock'] = ss.astype(np.int32)
        blk['entry'] = entry[dd, ss].astype(np.float32)
        rows.append(blk)
        print('slot', k, len(dd), flush=True)

out = {name: np.concatenate([b[name] for b in rows]) for name in rows[0]}
np.savez(os.path.join(DATA, 'features.npz'), days=days, **out)
print('rows', len(out['y']))
