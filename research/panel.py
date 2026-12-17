"""Builds a dense panel from the downloaded 5-minute candles.

panel.npz: days (YYYY-MM-DD strings), isins, bars float32[D, S, 75, 5] (o, h, l, c, v), NaN where missing.
Bars are the 75 regular-session 5-minute bars starting 09:15 ... 15:25 IST.
"""
import csv, glob, os, sys, datetime as dt
import numpy as np

DATA = sys.argv[1]
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))

isins, symbols, industry = [], [], []
with open(os.path.join(DATA, 'ind_nifty500list.csv')) as f:
    for row in csv.DictReader(f):
        isins.append(row['ISIN Code'].strip()); symbols.append(row['Symbol'].strip()); industry.append(row['Industry'].strip())

per = {}
alldays = set()
for i, isin in enumerate(isins):
    p = os.path.join(DATA, 'm5', f'{isin}.npy')
    if not os.path.exists(p):
        continue
    a = np.load(p)
    if not len(a):
        continue
    t = a[:, 0].astype(np.int64)
    local = t + 19800  # IST seconds
    day = local // 86400
    mins = (local % 86400) // 60
    slot = (mins - (9 * 60 + 15)) // 5
    ok = (slot >= 0) & (slot < 75) & ((mins - (9 * 60 + 15)) % 5 == 0)
    per[i] = (day[ok], slot[ok], a[ok, 1:6])
    alldays.update(np.unique(day[ok]).tolist())

days = np.array(sorted(alldays))
# keep only days on which most stocks traded (drops odd special sessions)
D, S = len(days), len(isins)
pos = {d: k for k, d in enumerate(days)}
bars = np.full((D, S, 75, 5), np.nan, dtype=np.float32)
for i, (day, slot, v) in per.items():
    di = np.array([pos[d] for d in day])
    bars[di, i, slot] = v
count = np.isfinite(bars[:, :, 0, 3]).sum(1)
keep = count >= 0.5 * np.median(count)
days, bars = days[keep], bars[keep]
names = np.array([dt.date(1970, 1, 1) + dt.timedelta(days=int(d)) for d in days]).astype(str)
print('days', len(names), names[0], names[-1], 'stocks with data', len(per), 'dropped days', int((~keep).sum()))
np.savez(os.path.join(DATA, 'panel.npz'), days=names, isins=np.array(isins), symbols=np.array(symbols), industry=np.array(industry), bars=bars)
