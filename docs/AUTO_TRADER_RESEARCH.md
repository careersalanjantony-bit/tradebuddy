# Auto-trader research: can a prediction model make money after charges? (Dec 2026, app 1.26)

**Short answer: not reliably, not with the data the app has.** On real prices it never saw, after Upstox's
charges, no rule or model below makes money well enough to trust with money. App 1.26 therefore stops
spending money on unproven ideas and fixes how stop-losses fill. The one small lead (sell first on
very busy stocks, one trade a day) is a lead to watch with no money, not a proven edge.

Pretend money only. Nothing here is financial advice and nothing here can promise a profit.

---

## 1. Why this was done

On 17 Dec 2026 the owner's auto-trader (₹1 lakh pretend money, running since 25 Nov) stood at
**₹94,034: −₹5,988, 43 of 118 trades won (36 %)**. Its own learning card:

| Kind | Won | Result |
| --- | --- | --- |
| Rising today | 17 / 42 | −₹3,416 |
| Top picks | 0 / 1 | −₹6,221 |
| Sell first | 18 / 37 | −₹4,702 |
| Breakout | 8 / 38 | −₹5,455 |

(Rows overlap: a trade can belong to more than one kind.) The 9–10 Dec trades were mostly Intraday scanner
buys that hit the safety net and lost 1.2–1.9 R after charges, not the planned 1 R.

The owner asked for "the most advanced prediction models" so that it makes money. Before writing a new
strategy into the app, it had to be tested on real prices, honestly.

## 2. What was wrong in the live record

1. **Money on kinds with no edge.** App 1.24 (the owner's choice, "loose the rules") let kinds not proven
   yet trade at a learning size (0.2 % at risk). Nearly all the trades above were such learning trades. A
   kind with no edge loses its charges on every trade, so learning with money is a slow, steady loss.
2. **Charges are large next to small trades.** With ₹1 lakh and 0.2 % at risk (₹200), a same-day round
   trip costs ₹40–80 in Upstox charges: **0.2–0.4 R** before the trade has started.
3. **Stop-losses filled late.** The pretend wallet sold a stopped trade at the next price the app saw (the
   server looks every 30 s), not at the stop price. Example: NPST, 9 Dec, 8 shares, bought ₹1,878.30,
   safety net ₹1,866, sold at ₹1,861.00 = −1.5 R before charges. A real stop-loss order waiting at the
   exchange would have sold near ₹1,866 (−1 R).
4. **Buying late.** Ideas like "rising today" and "breakout" are found after a stock has already moved.
   The test below confirms that buying after the move has no edge.

## 3. Data (all real, nothing made up)

* **Upstox historical candles (v3)**, the public endpoint (no key, no account):
  * 5-minute candles for the **Nifty 500** (today's list, from NSE): 2 Jan 2024 – 16 Dec 2026, 732 trading
    days, about 1.2 GB. Requests of at most 28 days (longer ranges are refused), within Upstox's rate limits.
  * Daily candles for **all 2,814 NSE equity (EQ) stocks** in the Upstox instrument list, from 2022.
* No order-book, news, results-day or corporate-action data: none is available historically to the app.
* **Survivorship bias:** today's Nifty 500 misses stocks that fell out of the index. This flatters holding
  for days, so the swing test was repeated on all 2,814 NSE stocks with a liquidity filter that uses only
  past data (20-day average traded value ≥ ₹10 crore a day).

## 4. Method

* **Decisions only from what was known then.** Decisions at 9:20, 9:30, 9:45, 10:00, 10:30, 11:00, 12:00,
  13:00 and 14:00 use only earlier 5-minute bars and earlier days. The trade enters at the **next bar's open**,
  never at the bar the decision saw. 3,027,036 decision rows.
* **Facts the model sees (34):** move since the open, the gap, moves over the last 5–60 minutes, distance
  to the day's average price (VWAP), high and low, position in the day's range, volume against the usual
  volume at that time of day, intraday volatility, ATR, 1/5/20/60-day moves, distance to the 20-day high and
  low, liquidity, price, the whole market's move, gap and breadth, the stock's move against the market and
  against its industry, its rank among all stocks.
* **Model:** gradient-boosted trees (LightGBM, the standard strong model for this kind of table data), 150
  trees. **Walk-forward:** to predict a quarter it trains only on days before it (5-day gap), then moves on.
  Every result below is on **unseen quarters: Jan 2025 – Dec 2026** for same-day trades, Jan 2024 – Dec 2026
  for the daily (swing) test.
* **Costs:** Upstox intraday charges (brokerage ₹20 or 0.1 % per order, STT 0.025 % on the sell, exchange,
  SEBI, stamp, 18 % GST) plus **slippage** 0.02 / 0.04 / 0.08 % per side by liquidity. Swing uses Upstox
  delivery charges (STT 0.1 % both sides, stamp 0.015 %, DP ₹18.50 + GST, brokerage ₹20 or 2.5 %).
* **Results in R** (1 R = the money at risk on the trade) and in ₹ on ₹1 lakh.
* **Holdout:** for the best-looking idea, settings were chosen on 2025 only and then judged once on 2026.

Scripts: [`research/`](../research/) (see its README to rerun everything; the data is not committed).

## 5. Results

### 5.1 The 1.25 Opening rush rule (buy at the open)

2,145 trades over 2024–2026: 36 % won, **−0.01 R a trade before charges**. With charges, ₹1 lakh at 0.25 %
risk: **−₹2,08,556** (2024 −₹84.8k, 2025 −₹55.3k, 2026 −₹68.4k). It loses every year.

### 5.2 Model: hold until 15:10 (no safety net)

* The prediction sorts the day's moves only a little (correlation 0.023).
* Top tenth +0.17 %, bottom tenth +0.13 %: hardly any difference.
* Before charges the best picks gain about 0.2–0.25 % a trade; charges and slippage take most of it.
* Neighbouring settings give wildly different results (−₹26k to +₹1.2 lakh; "0.6 % risk, 1 a day"
  +₹1,19,870 but "0.4 %" +₹14k with an ₹80k fall on the way). That is noise, not an edge.

### 5.3 Model: the app's way (safety net + 2 R target, sold by 15:10)

Safety net = 0.25 × ATR, between 0.4 % and 1.5 %.

| Side | Sorting (correlation) | After charges, all settings tried |
| --- | --- | --- |
| **Buy** | 0.019 | **every setting loses**: −₹6.7k to −₹1.31 lakh |
| **Sell first** | 0.013 | −₹55k to +₹22.6k; before charges +₹82k to +₹1.61 lakh (about +0.26 R a trade) |

Buying is clearly a loser after charges. Sell-first has a real gross edge that charges mostly eat.

### 5.4 Holdout: settings chosen on 2025, judged on 2026

| | 2025 (chosen here) | 2026 (never looked at) |
| --- | --- | --- |
| **Sell first**, best setting: expected R > 0.1, stocks trading ≥ ₹100 crore a day, 1 trade a day, 1 % risk | +₹38,781 (229 trades) | **+₹25,187** (211 trades, 44 % won, worst fall ₹10,733) |
| Sell first, the next four settings | +₹38k to +₹48k each | +₹2,709, +₹7,658, +₹1,216, +₹19,411 |
| **Buy**, best setting (1 a day, stocks ≥ ₹10 crore a day) | +₹15,168 (234 trades) | **−₹8,598** (233 trades); all five best 2025 buy settings lost in 2026 |

The sell-first 2026 result is positive in all five settings, which is encouraging, but its statistical
strength is weak (t = +1.3; luck alone gives this about 1 time in 10), and 2026 is well below 2025 for every
setting. It is **a lead, not a proof**.

### 5.5 Swing (hold 5, 10 or 20 days), all busy NSE stocks

| Hold | Sorting | Top tenth vs bottom tenth (before charges) | ₹1 lakh, model's top picks, after charges |
| --- | --- | --- | --- |
| 20 days | 0.004 | flat | top 5: ₹1.98 lakh (2024 +₹58k, 2025 −₹8.9k, 2026 +₹48.7k) |
| 10 days | 0.035 | +1.24 % vs 0.00 % | top 5: ₹2.00 lakh (2026 −₹2.0k); top 10: ₹1.79 lakh |
| 5 days | 0.056 | +1.21 % vs −0.27 % | top 5: ₹1.98 lakh (2025 −₹10.7k); **top 10: ₹63,040** |

Buying every busy stock equally (no charges) made +₹25–27k in 2024 and about ±₹5k in 2025 and 2026.

The top tenth does a little better than the rest, but the money results jump around: the same 5-day model
turns ₹1 lakh into ₹1.98 lakh with 5 stocks and into **₹63k** with 10, and the 20-day model's "good" result
comes from a model whose sorting is almost zero (0.004). That is the signature of luck in a few big
winners, not of a dependable edge. Delivery charges (about 0.9 % per round trip on a ₹10k position) also
punish frequent swing trades.

## 6. Conclusions

1. **No strategy here is a reliable money-maker after charges.** Calling any of them "accurate" would be
   untrue. A more advanced model does not create an edge that is not in the data; it mostly finds noise
   faster.
2. **Buying same-day (rising stocks, breakouts, the opening rush) loses after charges** — on 3 years of
   data, in every setting tried. This matches the live record.
3. **Selling first on very busy stocks, at most one trade a day**, is the only idea that stayed positive on
   unseen 2026 data. It is small and not proven.
4. **Staying out is a valid result.** Not trading loses nothing; trading without an edge loses the charges.

## 7. What app 1.26 changes

* **No money for kinds not proven yet** (`LEARNING_WITH_MONEY = false` in `src/bot/policy.ts`). They are
  followed as shadow trades (no money) and earn trial size only when their own record, or their past test,
  shows an edge after charges. `BotState.learnWithMoney` turns the 1.24 learning size back on.
* **Stop-losses and targets fill at their price** (`restingExitPrice` in `src/wallet/wallet.ts`), like an
  order waiting at the exchange; after an overnight gap past the level, at the opening price.

## 8. Possible next steps (the owner decides)

* Add the sell-first model as a **shadow kind** (no money) to see whether its edge holds on live prices.
  It would need the model to run on the server (a Python or ONNX model, or a port of the trees to
  TypeScript), and at least 30–50 live shadow trades before any money.
* Better data could change the picture (order book, news, results days), but it costs money and is not
  part of the app today.
