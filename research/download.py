"""Download real Upstox candles (public historical API, no key) for the Nifty 500 list.

5-minute candles from START to END in 28-day chunks, and daily candles since 2022.
Saved per stock as numpy arrays: data/m5/<ISIN>.npy (t_epoch_s, o, h, l, c, v) and data/d1/<ISIN>.npy.
"""
import csv, json, os, sys, time, datetime as dt, urllib.request, urllib.error, concurrent.futures as cf
import numpy as np

BASE = 'https://api.upstox.com/v3/historical-candle/'
DATA = sys.argv[1]
START = dt.date.fromisoformat(sys.argv[2])
END = dt.date.fromisoformat(sys.argv[3])
WORKERS = int(sys.argv[4]) if len(sys.argv) > 4 else 6


def get(url):
    for attempt in range(8):
        try:
            req = urllib.request.Request(url, headers={'Accept': 'application/json', 'User-Agent': 'research-script'})
            with urllib.request.urlopen(req, timeout=60) as r:
                d = json.load(r)
            if d.get('status') == 'success':
                return d['data']['candles']
            return None
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504):
                time.sleep(2 ** attempt)
                continue
            if e.code == 400:
                return None
            raise
        except Exception:
            time.sleep(2 ** attempt)
    return None


def parse(candles):
    out = []
    for c in candles or []:
        t = dt.datetime.fromisoformat(c[0]).timestamp()
        out.append((t, c[1], c[2], c[3], c[4], c[5]))
    a = np.array(sorted(out), dtype=np.float64) if out else np.zeros((0, 6))
    if len(a):
        _, idx = np.unique(a[:, 0], return_index=True)
        a = a[idx]
    return a


def one(isin):
    key = urllib.parse.quote(f'NSE_EQ|{isin}', safe='')
    p5 = os.path.join(DATA, 'm5', f'{isin}.npy')
    pd1 = os.path.join(DATA, 'd1', f'{isin}.npy')
    if not os.path.exists(pd1):
        np.save(pd1, parse(get(f'{BASE}{key}/days/1/{END}/2022-01-01')))
    if os.path.exists(p5):
        return isin, 'cached'
    parts = []
    a = START
    while a <= END:
        b = min(END, a + dt.timedelta(days=27))
        c = get(f'{BASE}{key}/minutes/5/{b}/{a}')
        if c:
            parts.extend(c)
        a = b + dt.timedelta(days=1)
    np.save(p5, parse(parts))
    return isin, len(parts)


if __name__ == '__main__':
    import urllib.parse
    os.makedirs(os.path.join(DATA, 'm5'), exist_ok=True)
    os.makedirs(os.path.join(DATA, 'd1'), exist_ok=True)
    isins = []
    with open(os.path.join(DATA, 'ind_nifty500list.csv')) as f:
        for row in csv.DictReader(f):
            isins.append(row['ISIN Code'].strip())
    t0 = time.time()
    done = 0
    with cf.ThreadPoolExecutor(WORKERS) as ex:
        for isin, n in ex.map(one, isins):
            done += 1
            if done % 25 == 0:
                print(f'{done}/{len(isins)} {time.time() - t0:.0f}s', flush=True)
    print('done', time.time() - t0)
