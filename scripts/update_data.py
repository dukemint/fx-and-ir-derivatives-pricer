#!/usr/bin/env python3
"""Fetch market data from public sources into data.json (standard library only).

Each source is independent. If one fails, its previous values are kept.
"""
import csv, io, json, sys, time, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "data.json"
NOW = datetime.now(timezone.utc)
UA = "fx-derivatives-pricer (learning project; github.com/dukemint/fx-derivatives-pricer)"


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8-sig", errors="replace")


def rate(ccy, tenor, value, asof):
    v = float(value)
    if not -3 < v < 40:
        raise ValueError(f"implausible rate {v} for {ccy} {tenor}")
    return f"curve|{ccy}|{tenor}", round(v, 4), str(asof)


def ecb_fx():
    root = ET.fromstring(get("https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml"))
    day = next(e.get("time") for e in root.iter() if e.get("time"))
    eur = {e.get("currency"): float(e.get("rate")) for e in root.iter() if e.get("currency")}
    usd = eur["USD"]
    pairs = {"EUR/USD": usd, "GBP/USD": usd / eur["GBP"], "AUD/USD": usd / eur["AUD"],
             "NZD/USD": usd / eur["NZD"], "USD/JPY": eur["JPY"] / usd, "USD/CHF": eur["CHF"] / usd,
             "USD/CAD": eur["CAD"] / usd, "USD/SEK": eur["SEK"] / usd, "USD/NOK": eur["NOK"] / usd}
    return [(f"spot|{p}", round(v, 4), day) for p, v in pairs.items()]


def er_api_vnd():
    d = json.loads(get("https://open.er-api.com/v6/latest/USD"))
    v = float(d["rates"]["VND"])
    if not 15000 < v < 50000:
        raise ValueError(f"implausible USD/VND {v}")
    day = datetime.fromtimestamp(d["time_last_update_unix"], timezone.utc).date()
    return [("spot|USD/VND", round(v, 1), str(day))]


def us_treasury():
    cols = {"1 Mo": "1M", "3 Mo": "3M", "6 Mo": "6M", "1 Yr": "1Y", "2 Yr": "2Y",
            "3 Yr": "3Y", "5 Yr": "5Y", "7 Yr": "7Y", "10 Yr": "10Y"}
    for year in (NOW.year, NOW.year - 1):   # the new year's file is empty in early January
        url = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
               f"daily-treasury-rates.csv/{year}/all?type=daily_treasury_yield_curve"
               f"&field_tdr_date_value={year}&page&_format=csv")
        rows = list(csv.DictReader(io.StringIO(get(url))))
        if rows:
            last = max(rows, key=lambda r: datetime.strptime(r["Date"], "%m/%d/%Y"))
            day = datetime.strptime(last["Date"], "%m/%d/%Y").date()
            return [rate("USD", t, last[c], day) for c, t in cols.items() if last.get(c)]
    raise ValueError("no Treasury rows")


def ny_fed_sofr():
    d = json.loads(get("https://markets.newyorkfed.org/api/rates/secured/sofr/last/1.json"))["refRates"][0]
    return [rate("USD", "ON", d["percentRate"], d["effectiveDate"])]


def ecb_series(path):
    url = f"https://data-api.ecb.europa.eu/service/data/{path}?lastNObservations=1&format=csvdata"
    row = list(csv.DictReader(io.StringIO(get(url))))[-1]
    return row["OBS_VALUE"], row["TIME_PERIOD"]


def ecb_eur():
    out = [rate("EUR", "ON", *ecb_series("EST/B.EU000A2X2A25.WT"))]
    for t in ["3M", "6M", "1Y", "2Y", "3Y", "5Y", "7Y", "10Y"]:   # AAA euro area par yields
        out.append(rate("EUR", t, *ecb_series(f"YC/B.U2.EUR.4F.G_N_A.SV_C_YM.PY_{t}")))
    return out


def bank_of_canada():
    ids = {"AVG.INTWO": "ON", "V80691342": "1M", "V80691344": "3M", "V80691345": "6M",
           "V80691346": "1Y", "BD.CDN.2YR.DQ.YLD": "2Y", "BD.CDN.3YR.DQ.YLD": "3Y",
           "BD.CDN.5YR.DQ.YLD": "5Y", "BD.CDN.7YR.DQ.YLD": "7Y", "BD.CDN.10YR.DQ.YLD": "10Y"}
    url = f"https://www.bankofcanada.ca/valet/observations/{','.join(ids)}/json?recent=15"
    obs = sorted(json.loads(get(url))["observations"], key=lambda o: o["d"])
    latest = {}
    for o in obs:
        for sid, tenor in ids.items():
            if o.get(sid, {}).get("v") not in (None, ""):
                latest[tenor] = (o[sid]["v"], o["d"])
    if not latest:
        raise ValueError("no observations")
    return [rate("CAD", t, *v) for t, v in latest.items()]


def mof_japan():
    text = get("https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/jgbcme.csv")
    rows = [r for r in csv.reader(io.StringIO(text)) if r]
    head = next(r for r in rows if r[0] == "Date")
    last = [r for r in rows if r[0][:4].isdigit()][-1]
    day = datetime.strptime(last[0], "%Y/%m/%d").date()
    return [rate("JPY", t, last[head.index(t)], day) for t in ["1Y", "2Y", "3Y", "5Y", "7Y", "10Y"]]


def bank_of_england():
    ids = {"IUDSOIA": "ON", "IUDSNPY": "5Y", "IUDMNPY": "10Y"}
    start = (NOW - timedelta(days=30)).strftime("%d/%b/%Y")
    url = ("https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?csv.x=yes"
           f"&Datefrom={start}&Dateto=now&SeriesCodes={','.join(ids)}&CSVF=TN&UsingCodes=Y&VPD=Y&VFD=N")
    latest = {}
    for row in csv.DictReader(io.StringIO(get(url))):
        day = datetime.strptime(row["DATE"], "%d %b %Y").date()
        for sid, tenor in ids.items():
            if (row.get(sid) or "").strip():
                latest[tenor] = (row[sid], day)
    if not latest:
        raise ValueError("no observations")
    return [rate("GBP", t, *v) for t, v in latest.items()]


def rba_table(name, ids, days_first=True):
    rows = list(csv.reader(io.StringIO(get(f"https://www.rba.gov.au/statistics/tables/csv/{name}-data.csv"))))
    head = next(r for r in rows if r and r[0] == "Series ID")
    out = []
    for sid, tenor in ids.items():
        col = head.index(sid)
        for r in reversed(rows):
            if len(r) > col and r[col].strip() and r[0][:2].isdigit():
                fmt = "%d-%b-%Y" if "-" in r[0] else "%d/%m/%Y"
                out.append(rate("AUD", tenor, r[col], datetime.strptime(r[0], fmt).date()))
                break
    return out


def rba():
    return (rba_table("f1", {"FIRMMCRID": "ON"}) +
            rba_table("f2", {"FCMYGBAG2D": "2Y", "FCMYGBAG3D": "3Y",
                             "FCMYGBAG5D": "5Y", "FCMYGBAG10D": "10Y"}))


def riksbank():
    out = []
    d = json.loads(get("https://api.riksbank.se/swestr/v1/latest/SWESTR"))
    out.append(rate("SEK", "ON", d["rate"], d["date"]))
    ids = {"SETB1MBENCHC": "1M", "SETB3MBENCH": "3M", "SETB6MBENCH": "6M", "SEGVB2YC": "2Y",
           "SEGVB5YC": "5Y", "SEGVB7YC": "7Y", "SEGVB10YC": "10Y"}
    for sid, tenor in ids.items():
        time.sleep(13)   # anonymous access is limited to about 5 calls a minute
        d = json.loads(get(f"https://api.riksbank.se/swea/v1/Observations/Latest/{sid}"))
        out.append(rate("SEK", tenor, d["value"], d["date"]))
    return out


def norges_bank():
    def rows(path):
        text = get(f"https://data.norges-bank.no/api/data/{path}?format=csv&lastNObservations=1")
        return list(csv.DictReader(io.StringIO(text), delimiter=";" if ";" in text.split("\n")[0] else ","))
    out = [rate("NOK", "ON", r["OBS_VALUE"], r["TIME_PERIOD"]) for r in rows("SHORT_RATES/B.NOWA.ON.R")]
    for r in rows("GOVT_GENERIC_RATES/B.."):
        tenor = {"3M": "3M", "6M": "6M", "12M": "1Y", "3Y": "3Y", "5Y": "5Y", "10Y": "10Y"}.get(r["TENOR"])
        fresh = r["TIME_PERIOD"] >= (NOW - timedelta(days=30)).strftime("%Y-%m-%d")
        if tenor and fresh:
            out.append(rate("NOK", tenor, r["OBS_VALUE"], r["TIME_PERIOD"]))
    return out


SOURCES = [
    ("ECB reference rates", ecb_fx), ("ExchangeRate-API", er_api_vnd),
    ("US Treasury par yields", us_treasury), ("New York Fed SOFR", ny_fed_sofr),
    ("ECB Data Portal", ecb_eur), ("Bank of Canada", bank_of_canada),
    ("Japan Ministry of Finance", mof_japan), ("Bank of England", bank_of_england),
    ("Reserve Bank of Australia", rba), ("Sveriges Riksbank", riksbank),
    ("Norges Bank", norges_bank),
]


def main():
    old = json.loads(OUT.read_text()) if OUT.exists() else {}
    values, status, ok = old.get("values", {}), {}, 0
    for name, fn in SOURCES:
        try:
            rows = fn()
            if not rows:
                raise ValueError("no data returned")
            for key, v, asof in rows:
                values[key] = {"v": v, "asof": asof, "src": name}
            status[name] = f"ok ({len(rows)} values)"
            ok += 1
        except Exception as e:
            status[name] = f"failed: {type(e).__name__}: {e}"[:200]
        print(f"{name}: {status[name]}", flush=True)
    if not ok:
        sys.exit("All sources failed; data.json left unchanged.")
    OUT.write_text(json.dumps({"updated": NOW.strftime("%Y-%m-%d %H:%M UTC"), "status": status,
                               "values": dict(sorted(values.items()))}, indent=1) + "\n")


if __name__ == "__main__":
    main()
