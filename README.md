# TradeBuddy 1.26.0 (2026-12-17)

This branch only holds the newest TradeBuddy app file, for updates from inside the app.

## What's new

- Auto-trader: kinds of trade that have not proven themselves no longer use money - they are followed as shadow trades until they show a profit after charges.
- Why: their small "learning" trades lost money (36% won), and a test on 3 years of real prices found none of them wins after Upstox charges.
- Safety nets and targets now sell like a real stop-loss order waiting at the exchange - at the stop price, not at a later, worse price.
- The auto-trader may trade less or not at all until a kind proves itself. Staying out is better than losing.
- Not a guarantee - you place every order yourself.

## How to update

- **In TradeBuddy:** tap **Update now** on Home (or Me → App updates → Check now). Your practice money, settings and login stay.
- **Without the app:** open [TradeBuddy-1.26.0.apk](TradeBuddy-1.26.0.apk) on the phone → **View raw** to download → open the file → Install.

SHA-256 of the app file: `659c673d917db9eb5be5680681e2cdaf0d2ac11360ba5609063555468c10d371` · built from commit `de0137a` (tag `v1.26.0`) by the release pipeline.
