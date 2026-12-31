# fx & ir-derivatives-pricer

An interactive, single-file web app that prices FX Forwards, FX Swaps, Interest Rate Swaps (IRS), Cross Currency Swaps (CCS) and European FX Options, for USD/VND and the G10 currencies against USD.

> **For learning purposes only.** Not for trading, valuation or investment decisions. Market data comes from public sources on different dates, and some of it is illustrative.

**Live demo:** https://dukemint.github.io/fx-and-ir-derivatives-pricer/

## Features

- **Market data** by risk factor: spot, zero curves, swap points, cross-currency basis and volatility surface (tenors from O/N)
- **Manual input:** edit any value or paste `key,value` lines. Overrides are saved in your browser
- **Pricing:** NPV, fair/par rates, cashflows, sensitivities, spot or rate scenarios and charts
- Daily data refresh with GitHub Actions; no server

## Methodology

Notation: `V` valuation date, `ts` spot date, `S` spot (quote per base), `N` base notional, `K` contract rate, `DFb` / `DFq` discount factors of the base / quote currency.

### Discount curves

Curve time is ACT/365. Missing tenors are linearly interpolated, with flat extrapolation.

```
t <= 1Y :  DF(t) = 1 / (1 + r(t) * t)
t >  1Y :  DF(n) = (1 - c(n) * sum[DF(1..n-1)]) / (1 + c(n))     annual bootstrap
zero(t)  = -ln(DF(t)) / t                                         continuous
```

Between annual nodes, discount factors are log-linearly interpolated.

**FX discounting** for a non-USD currency applies the basis `b` to its rate curve:

```
DF_fx(t) = DF(t) * exp(-b(t) * t)
```

**USD/VND (default):** the VND curve is implied from market swap points `p`, and the basis input is not used. A switch allows the VND rate curve instead.

```
DF_vnd(t) = DF_vnd(ts) * [DF_usd(t) / DF_usd(ts)] * S / (S + p(t - ts))
```

Beyond the last swap point tenor, the curve continues with the forward rates of the VND rate curve.

### FX Forward

```
F(T)  = S * [DFb(T) / DFb(ts)] / [DFq(T) / DFq(ts)]
NPV   = ± N * (F(T) - K) * DFq(T)                 (quote currency)
```

### FX Swap

```
NPV = ± N * [(Fn - Kn) * DFq(Tn) - (Ff - Kf) * DFq(Tf)]       + for Buy/Sell
Implied quote rate = [Ff/Fn * (1 + rb * τ_base) - 1] / τ_quote
```

### Interest Rate Swap

Single curve: the same curve projects and discounts.

```
Forward rate  f_i = (DF(start_i) / DF(end_i) - 1) / τ_i
PV_fixed = N * R * sum[τ_i * DF(end_i)]
PV_float = N * sum[f_i * τ_i * DF(end_i)]
Par rate = PV_float / (N * sum[τ_i * DF(end_i)])
```

### Cross Currency Swap

Float coupons are projected on each currency's rate curve. All flows are discounted on the FX curve. Principal exchange is optional.

```
S0  = S * DFq(ts) / DFb(ts)
NPV = ± (PV_base * S0 - PV_quote)                 + receive base, pay quote
```

The par rate or spread is solved on the quote leg so that `NPV = 0`.

### FX Option (Garman–Kohlhagen, forward form)

`φ = +1` for a call on the base currency, `-1` for a put. `T` is time to expiry (ACT/365), `Td` the delivery date.

```
d1 = [ln(F/K) + σ²T/2] / (σ√T),   d2 = d1 - σ√T
Premium = N * DFq(Td) * φ * [F * N(φ d1) - K * N(φ d2)]
```

**Smile:** quadratic in forward call delta `x = N(d1)`, limited to [0.05, 0.95] and solved iteratively.

```
σ(x) = ATM - 2 * RR25 * (x - 0.5) + 16 * BF25 * (x - 0.5)²
```

ATM, RR and BF are linearly interpolated in time.

### Sensitivities

Calculated by bump-and-reprice.

| Measure | Bump |
|---|---|
| Delta, Gamma | spot ±0.1% (gamma is reported per 1% spot move) |
| Vega | +1 volatility point |
| Theta | valuation date +1 day |
| DV01 / Rho | +1bp parallel shift, one currency at a time |

## Conventions and assumptions

- **Spot date:** T+2 business days (USD/CAD: T+1)
- **Business days:** weekends, 1 January and 25 December only. No full Vietnam, US or other holiday calendars
- **Date roll:** Modified Following
- **Coupon day count:** ACT/360 for USD, EUR, JPY, CHF, SEK, NOK; ACT/365 for VND, GBP, AUD, NZD, CAD
- **Curves:** government par yields and money market rates are used as a proxy. These are not OIS curves
- **IRS:** fixed and float legs share one payment frequency. Trades that started before the valuation date are not supported (no historical fixings)
- **Options:** European exercise only
- **Not modelled:** bid/ask, credit, funding and other valuation adjustments, collateral terms

## Market data

A GitHub Actions workflow runs `scripts/update_data.py` every day at about 07:30 Vietnam time, writes `data.json`, and deploys the site. The page shows the source and date of each value. If a source fails, its previous value is kept; before the first successful fetch, the snapshot built into `index.html` is used.

| Data | Source | Update |
|---|---|---|
| G10 spot | ECB euro reference rates, crossed to USD | Automatic |
| USD/VND spot | [Rates By Exchange Rate API](https://www.exchangerate-api.com), indicative | Automatic |
| USD | US Treasury par yields, New York Fed (SOFR) | Automatic |
| EUR | ECB Data Portal (€STR, AAA euro area par yields) | Automatic |
| CAD, JPY, GBP | Bank of Canada, Japan Ministry of Finance, Bank of England | Automatic |
| AUD, SEK, NOK | Reserve Bank of Australia, Sveriges Riksbank, Norges Bank | Automatic |
| VND curve, USD/VND swap points, basis, volatility | `manual.json` | By hand |
| CHF, NZD, and tenors a source does not publish | Built-in snapshot (mainly Investing.com, 26 Oct 2026) | Static |

**Volatility is illustrative and basis is set to 0. Neither is market data.**

**Reload latest data** re-reads the deployed files, then requests fresh values from the browser:

| Refreshed on click | Daily only (the source blocks browser requests, or is not wired up) |
|---|---|
| G10 spot ([Frankfurter](https://frankfurter.dev), ECB rates), USD/VND spot, SOFR, EUR, CAD and NOK rates | US Treasury curve, JPY, GBP, AUD, SEK |

Most of these sources publish once per business day, so a click often returns the same values. Values fetched on click are not saved; reloading the page returns to the daily data.

To update a manual value, edit `v` and `asof` in `manual.json` on GitHub and commit. The site is redeployed automatically.

Third-party data remains subject to each provider's terms of use.

## Testing

Internal consistency checks only:

- NPV is approximately zero at the fair or par rate (apart from rounding)
- The 3M USD/VND forward reproduces the input swap points
- Option put–call parity holds
- A EUR/USD Float/Float CCS with zero basis has a zero par spread

The results have **not** been validated against an independent pricing system.

## Run locally

```
python3 scripts/update_data.py
python3 -m http.server
```

Then open http://localhost:8000.
