"""Walk-forward gradient-boosted model on decision-time features, judged only on months it never saw.

Train on every day before the test quarter (with a 5-day gap), predict the quarter, move on.
Then: (1) how well the prediction sorts tomorrow's moves (deciles), (2) a money test with Upstox
intraday charges and slippage on ₹1 lakh, a few positions a day, sold by 15:10.
"""
import os, sys, json
import numpy as np
import lightgbm as lgb

DATA = sys.argv[1]
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(DATA, 'preds.npz')
z = np.load(os.path.join(DATA, 'features.npz'))
days = z['days']
NON = {'y', 'y30', 'y60', 'ymkt', 'yRl', 'yRs', 'stp', 'day', 'stock', 'entry', 'days'}
TARGET = sys.argv[3] if len(sys.argv) > 3 else 'y'
feat = [k for k in z.files if k not in NON]
X = np.column_stack([z[k] for k in feat]).astype(np.float32)
y = z[TARGET] - (z['ymkt'] if TARGET == 'y' and os.environ.get('REL') else 0); dayi = z['day']; stock = z['stock']
month = np.array([d[:7] for d in days])
qtr = np.array([f"{d[:4]}Q{(int(d[5:7]) - 1) // 3 + 1}" for d in days])
yc = np.clip(y, -0.05, 0.05) if not TARGET.startswith('yR') else np.clip(y, -3, 3)

first_test = '2025Q1'
quarters = sorted(set(qtr.tolist()))
pred = np.full(len(y), np.nan, np.float32)
imp = np.zeros(len(feat))
for q in quarters:
    if q < first_test:
        continue
    qdays = np.nonzero(qtr == q)[0]
    start = qdays.min()
    tr = dayi < start - 5
    te = (dayi >= start) & (dayi <= qdays.max())
    m = lgb.LGBMRegressor(n_estimators=150, learning_rate=0.06, num_leaves=31, min_child_samples=2000, max_bin=63,
                          subsample=0.5, subsample_freq=1, colsample_bytree=0.7, reg_lambda=10, verbose=-1, n_jobs=4)
    rng = np.random.default_rng(1)
    tri = np.nonzero(tr)[0]
    if len(tri) > 800_000:
        tri = np.sort(rng.choice(tri, 800_000, replace=False))
    m.fit(X[tri], yc[tri])
    pred[te] = m.predict(X[te])
    imp += m.booster_.feature_importance('gain')
    print(q, 'train', int(tr.sum()), 'test', int(te.sum()), flush=True)

np.savez(OUT, pred=pred)
order = np.argsort(-imp)
print('top features:', ', '.join(f'{feat[i]}' for i in order[:15]))
