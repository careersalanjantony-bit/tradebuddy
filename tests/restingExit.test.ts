import { describe, expect, it } from 'vitest';
import { newWallet, openShort, placeOrder, processWallet, restingExitPrice, type MarketCtx, type WalletQuote } from '../src/wallet/wallet';

/**
 * App v1.26 — automatic stop-losses and targets fill like orders WAITING at the exchange, not at the
 * next price the app happens to see (NPST, 9 Dec 2026: stop ₹1,866, sold at ₹1,861 → −1.5 R, not −1 R).
 */

const T0 = Date.parse('2026-12-09T04:00:00Z'); // 09:30 IST
const ctx = (over: Partial<MarketCtx> = {}): MarketCtx => ({ now: T0, today: '2026-12-09', t: 570, open: true, ...over });
const q = (ltp: number, open: number | null = null, at = T0): WalletQuote => ({ ltp, prevClose: null, fetchedAt: at, open });
const K = 'NSE_EQ|INE001';

describe('restingExitPrice', () => {
  it('a waiting stop-loss sells at the stop, however far the price fell before the app looked', () => {
    expect(restingExitPrice(1, 1866, 1861, 1880, false, 'stop')).toBe(1866);
    expect(restingExitPrice(-1, 1010, 1016, 1000, false, 'stop')).toBe(1010);
  });
  it('shares kept overnight that open beyond the stop sell at the opening price (a gap)', () => {
    expect(restingExitPrice(1, 100, 95, 96, true, 'stop')).toBe(96);
    expect(restingExitPrice(1, 100, 99, 101, true, 'stop')).toBe(100);
    // bought today: the price passed the stop during the session
    expect(restingExitPrice(1, 100, 95, 96, false, 'stop')).toBe(100);
  });
  it('a waiting target sells at the target (or at a higher opening price after a gap)', () => {
    expect(restingExitPrice(1, 110, 112, 100, false, 'target')).toBe(110);
    expect(restingExitPrice(1, 110, 112, 113, true, 'target')).toBe(113);
    expect(restingExitPrice(-1, 90, 88, 100, false, 'target')).toBe(90);
  });
  it('no level: the live price', () => {
    expect(restingExitPrice(1, 0, 99, null, false, 'stop')).toBe(99);
  });
});

describe('the practice wallet uses it', () => {
  it('a buy: the stop sells at the stop (− slippage), not at the lower price seen later', () => {
    const b = placeOrder(newWallet(T0), { key: K, symbol: 'NPST', side: 'buy', qty: 8, type: 'market', stop: 1866, target: 1900, sellByClose: true }, q(1878), ctx());
    expect(b.ok).toBe(true);
    if (!b.ok) return;
    const r = processWallet(b.wallet, { [K]: q(1861, 1880, T0 + 60_000) }, ctx({ now: T0 + 60_000, t: 571 }));
    expect(r.events[0]!.fill).toMatchObject({ reason: 'stop', side: 'sell' });
    expect(r.events[0]!.fill.price).toBeCloseTo(1865.6, 1); // 1866 × (1 − 0.02 %), to 5 paise
  });
  it('a buy: the target sells at the target, not at a higher price seen later', () => {
    const b = placeOrder(newWallet(T0), { key: K, symbol: 'ABC', side: 'buy', qty: 10, type: 'market', stop: 990, target: 1030, sellByClose: true }, q(1000), ctx());
    if (!b.ok) throw new Error('not placed');
    const r = processWallet(b.wallet, { [K]: q(1036, 1000, T0 + 60_000) }, ctx({ now: T0 + 60_000, t: 571 }));
    expect(r.events[0]!.fill).toMatchObject({ reason: 'target' });
    expect(r.events[0]!.fill.price).toBeLessThanOrEqual(1030);
    expect(r.events[0]!.fill.price).toBeGreaterThan(1029.7);
  });
  it('shares kept overnight that open below the stop sell near the opening price', () => {
    const b = placeOrder(newWallet(T0), { key: K, symbol: 'ABC', side: 'buy', qty: 10, type: 'market', stop: 990, target: 1100, sellByClose: false }, q(1000), ctx());
    if (!b.ok) throw new Error('not placed');
    const next = T0 + 86_400_000;
    const r = processWallet(b.wallet, { [K]: q(975, 980, next) }, ctx({ now: next, today: '2026-12-10' }));
    expect(r.events[0]!.fill).toMatchObject({ reason: 'stop' });
    expect(r.events[0]!.fill.price).toBeGreaterThan(979.5);
    expect(r.events[0]!.fill.price).toBeLessThanOrEqual(980);
  });
  it('sell first: the stop buys back at the stop (+ slippage)', () => {
    const s = openShort(newWallet(T0), { key: K, symbol: 'ABC', qty: 10, stop: 1010, t1: 990, t2: 980 }, q(1000), ctx());
    if (!s.ok) throw new Error('not opened');
    const r = processWallet(s.wallet, { [K]: q(1016, 1000, T0 + 60_000) }, ctx({ now: T0 + 60_000, t: 571 }));
    expect(r.events[0]!.fill).toMatchObject({ reason: 'stop' });
    expect(r.events[0]!.fill.price).toBeCloseTo(1010.25, 1);
  });
});
