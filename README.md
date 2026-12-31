[README.md](https://github.com/user-attachments/files/37037148/README.md)
# fx-derivatives-pricer# FX Derivatives Pricer

An interactive, single-file web app that prices FX Forwards, FX Swaps, Interest Rate Swaps (IRS), Cross Currency Swaps (CCS) and European FX Options, for USD/VND and the G10 currencies against USD.

> **For learning purposes only.** Not for trading, valuation or investment decisions. Market data is a static snapshot, and some of it is illustrative.

**Live demo:** `https://<username>.github.io/<repository>/`

## Features

- **Market data** by risk factor: spot, zero curves, swap points, cross-currency basis and volatility surface (tenors from O/N)
- **Manual input:** edit any value or paste `key,value` lines. Overrides are saved in your browser
- **Pricing:** NPV, fair/par rates, cashflows, sensitivities, spot or rate scenarios and charts
- No server or build step. Open `index.html` in a browser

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

## Market data sources

Snapshot collected on 31 December 2026. Dates differ between sources.

| Data | Source | As of |
|---|---|---|
| Spot USD/VND | Trading Economics | 30 Dec 2026 |
| Spot EUR/USD, USD/JPY, GBP/USD | Babypips market recap | 30 Dec 2026 |
| Other G10 spot | Derived from ECB reference rates (via iban.com) and EUR/USD | 30 Dec 2026 |
| USD O/N (SOFR) | New York Fed, via FRED | 28 Dec 2026 |
| USD 1M–10Y | US Treasury par yields, via rateworkbench.com | 18 Dec 2026 |
| VND O/N–6M | Interbank rates, nmquan.vn | 29 Dec 2026 |
| VND 1Y–10Y | Government yields, Investing.com | 26 Oct 2026 |
| Other government yields | Investing.com (EUR uses Germany) | 26 Oct 2026 |
| EUR O/N (€STR), CHF O/N (SARON) | bluegamma.io | 2 Dec 2026 |
| GBP O/N (SONIA) | cf.com | 22 Dec 2026 |
| USD/VND swap points | Investing.com (mid) | 23 Oct 2026 |
| Cross-currency basis | No source. Set to 0 | n/a |
| Volatility surface | **Illustrative, not market data** | n/a |

O/N rates for JPY, AUD, NZD, CAD, SEK and NOK are blank and extrapolated from the first available tenor.

Third-party data remains subject to each provider's terms of use. Check them before redistributing.

## Testing

Internal consistency checks only:

- NPV is approximately zero at the fair or par rate (apart from rounding)
- The 3M USD/VND forward reproduces the input swap points
- Option put–call parity holds
- A EUR/USD Float/Float CCS with zero basis has a zero par spread

The results have **not** been validated against an independent pricing system.

## Run locally

Download `index.html` and open it in a browser.
