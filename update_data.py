import calendar
import json
import math
import time
import warnings
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import yfinance as yf

warnings.filterwarnings("ignore")

# ============================================================================
# 1. 352 KURUMSAL VARLIK HAVUZU (110 US · 37 ETF · 100 BIST · 55 EU · 50 ASIA)
# ============================================================================
US_LIST = [
    ("AAPL", "Apple", "NASDAQ"), ("MSFT", "Microsoft", "NASDAQ"), ("NVDA", "NVIDIA", "NASDAQ"),
    ("AMZN", "Amazon", "NASDAQ"), ("GOOGL", "Alphabet", "NASDAQ"), ("META", "Meta", "NASDAQ"),
    ("TSLA", "Tesla", "NASDAQ"), ("BRK-B", "Berkshire B", "NYSE"), ("AVGO", "Broadcom", "NASDAQ"),
    ("JPM", "JPMorgan", "NYSE"), ("LLY", "Eli Lilly", "NYSE"), ("V", "Visa", "NYSE"),
    ("UNH", "UnitedHealth", "NYSE"), ("XOM", "ExxonMobil", "NYSE"), ("MA", "Mastercard", "NYSE"),
    ("COST", "Costco", "NASDAQ"), ("HD", "Home Depot", "NYSE"), ("PG", "Procter & Gamble", "NYSE"),
    ("JNJ", "Johnson & Johnson", "NYSE"), ("WMT", "Walmart", "NYSE"), ("NFLX", "Netflix", "NASDAQ"),
    ("ABBV", "AbbVie", "NYSE"), ("BAC", "Bank of America", "NYSE"), ("ORCL", "Oracle", "NYSE"),
    ("CRM", "Salesforce", "NYSE"), ("CVX", "Chevron", "NYSE"), ("KO", "Coca-Cola", "NYSE"),
    ("MRK", "Merck", "NYSE"), ("AMD", "AMD", "NASDAQ"), ("PEP", "PepsiCo", "NASDAQ"),
    ("TMO", "Thermo Fisher", "NYSE"), ("ACN", "Accenture", "NYSE"), ("LIN", "Linde", "NASDAQ"),
    ("CSCO", "Cisco", "NASDAQ"), ("MCD", "McDonald's", "NYSE"), ("ADBE", "Adobe", "NASDAQ"),
    ("WFC", "Wells Fargo", "NYSE"), ("ABT", "Abbott", "NYSE"), ("PM", "Philip Morris", "NYSE"),
    ("GE", "GE Aerospace", "NYSE"), ("QCOM", "Qualcomm", "NASDAQ"), ("INTU", "Intuit", "NASDAQ"),
    ("IBM", "IBM", "NYSE"), ("TXN", "Texas Inst.", "NASDAQ"), ("ISRG", "Intuitive Surg.", "NASDAQ"),
    ("DIS", "Disney", "NYSE"), ("NOW", "ServiceNow", "NYSE"), ("CAT", "Caterpillar", "NYSE"),
    ("GS", "Goldman Sachs", "NYSE"), ("AMAT", "Applied Mat.", "NASDAQ"), ("UBER", "Uber", "NYSE"),
    ("RTX", "RTX Corp", "NYSE"), ("SPGI", "S&P Global", "NYSE"), ("T", "AT&T", "NYSE"),
    ("VZ", "Verizon", "NYSE"), ("BLK", "BlackRock", "NYSE"), ("LOW", "Lowe's", "NYSE"),
    ("MS", "Morgan Stanley", "NYSE"), ("AXP", "American Exp.", "NYSE"), ("PFE", "Pfizer", "NYSE"),
    ("NEE", "NextEra Energy", "NYSE"), ("HON", "Honeywell", "NASDAQ"), ("UNP", "Union Pacific", "NYSE"),
    ("SYK", "Stryker", "NYSE"), ("PLTR", "Palantir", "NASDAQ"), ("PANW", "Palo Alto", "NASDAQ"),
    ("LRCX", "Lam Research", "NASDAQ"), ("KLAC", "KLA Corp", "NASDAQ"), ("MU", "Micron", "NASDAQ"),
    ("CRWD", "CrowdStrike", "NASDAQ"), ("SCHW", "Charles Schwab", "NYSE"), ("C", "Citigroup", "NYSE"),
    ("BA", "Boeing", "NYSE"), ("DE", "Deere & Co", "NYSE"), ("LMT", "Lockheed Martin", "NYSE"),
    ("COP", "ConocoPhillips", "NYSE"), ("SLB", "SLB", "NYSE"), ("MDT", "Medtronic", "NYSE"),
    ("BMY", "Bristol Myers", "NYSE"), ("GILD", "Gilead", "NASDAQ"), ("VRTX", "Vertex", "NASDAQ"),
    ("REGN", "Regeneron", "NASDAQ"), ("AMGN", "Amgen", "NASDAQ"), ("NKE", "Nike", "NYSE"),
    ("SBUX", "Starbucks", "NASDAQ"), ("TJX", "TJX Cos", "NYSE"), ("BKNG", "Booking", "NASDAQ"),
    ("ABNB", "Airbnb", "NASDAQ"), ("INTC", "Intel", "NASDAQ"), ("PYPL", "PayPal", "NASDAQ"),
    ("COIN", "Coinbase", "NASDAQ"), ("MSTR", "Strategy", "NASDAQ"), ("HOOD", "Robinhood", "NASDAQ"),
    ("SOFI", "SoFi Tech", "NASDAQ"), ("SNOW", "Snowflake", "NYSE"), ("DDOG", "Datadog", "NASDAQ"),
    ("NET", "Cloudflare", "NYSE"), ("SHOP", "Shopify", "NASDAQ"), ("FTNT", "Fortinet", "NASDAQ"),
    ("SNPS", "Synopsys", "NASDAQ"), ("ANET", "Arista Net.", "NYSE"), ("APP", "AppLovin", "NASDAQ"),
    ("ETN", "Eaton Corp", "NYSE"), ("GEV", "GE Vernova", "NYSE"), ("CEG", "Constellation En.", "NASDAQ"),
    ("VST", "Vistra Corp", "NYSE"), ("MRVL", "Marvell Tech", "NASDAQ"), ("SPOT", "Spotify", "NYSE"),
    ("MELI", "MercadoLibre", "NASDAQ"), ("KKR", "KKR & Co", "NYSE"),
]

ETF_LIST = [
    ("SPY", "S&P 500 ETF", "AMEX"), ("QQQ", "Nasdaq 100 ETF", "NASDAQ"), ("DIA", "Dow Jones ETF", "AMEX"),
    ("IWM", "Russell 2000", "AMEX"), ("VTI", "Total US Market", "AMEX"), ("VOO", "Vanguard S&P", "AMEX"),
    ("SMH", "Semiconductor", "NASDAQ"), ("SOXX", "iShares Semi", "NASDAQ"), ("ARKK", "ARK Innovation", "AMEX"),
    ("TQQQ", "3x Nasdaq 100", "NASDAQ"), ("XLK", "Teknoloji SPDR", "AMEX"), ("XLF", "Finans SPDR", "AMEX"),
    ("XLV", "Sağlık SPDR", "AMEX"), ("XLE", "Enerji SPDR", "AMEX"), ("XLI", "Sanayi SPDR", "AMEX"),
    ("XLY", "Tüketim SPDR", "AMEX"), ("XLP", "Temel Tük. SPDR", "AMEX"), ("XLU", "Altyapı SPDR", "AMEX"),
    ("XLC", "İletişim SPDR", "AMEX"), ("XLB", "Materyal SPDR", "AMEX"), ("XLRE", "GYO SPDR", "AMEX"),
    ("GLD", "Altın ETF", "AMEX"), ("SLV", "Gümüş ETF", "AMEX"), ("IAU", "iShares Altın", "AMEX"),
    ("USO", "Ham Petrol ETF", "AMEX"), ("UNG", "Doğalgaz ETF", "AMEX"), ("CPER", "Bakır ETF", "AMEX"),
    ("DBC", "Emtia Sepeti", "AMEX"), ("PPLT", "Platin ETF", "AMEX"), ("TLT", "ABD 20Y Tahvil", "NASDAQ"),
    ("HYG", "Yüksek Getiri", "AMEX"), ("LQD", "Şirket Tahvili", "AMEX"), ("EEM", "Gelişen Ülkeler", "AMEX"),
    ("FXI", "Çin Large-Cap", "AMEX"), ("URA", "Uranyum ETF", "AMEX"), ("VGK", "Avrupa ETF", "AMEX"),
    ("EWJ", "Japonya ETF", "AMEX"),
]

BIST_SYMS = [
    "THYAO", "ASELS", "KCHOL", "AKBNK", "GARAN", "ISCTR", "YKBNK", "TUPRS", "BIMAS", "SAHOL",
    "EREGL", "SISE", "FROTO", "TOASO", "TCELL", "TTKOM", "SASA", "HEKTS", "ENKAI", "PGSUS",
    "PETKM", "KOZAL", "KOZAA", "KRDMD", "MGROS", "SOKM", "ULKER", "AEFES", "CCOLA", "ARCLK",
    "VESTL", "HALKB", "VAKBN", "TSKB", "EKGYO", "ISGYO", "ENJSA", "ASTOR", "KONTR", "SMRTG",
    "GESAN", "EUPWR", "ALFAS", "CWENE", "MIATK", "OYAKC", "CIMSA", "AKCNS", "NUHCM", "BTCIM",
    "DOAS", "OTKAR", "TTRAK", "TAVHL", "CLEBI", "AGHOL", "DOHOL", "ALARK", "TKFEN", "ZOREN",
    "ODAS", "AKSEN", "AKSA", "GUBRF", "BRSAN", "MAVI", "MPARK", "ECILC", "DEVA", "SELEC",
    "ISDMR", "IPEKE", "BERA", "CANTE", "YEOTK", "SDTTR", "REEDR", "TABGD", "KAYSE", "BFREN",
    "EGEEN", "KONYA", "GOLTS", "ANSGR", "TURSG", "ISMEN", "SKBNK", "ALBRK", "ENERY", "KCAER",
    "AKFYE", "BIOEN", "GWIND", "PAPIL", "ARDYZ", "AYGAZ", "VESBE", "TRGYO", "LOGO", "KORDS",
]

EU_LIST = [
    ("ASML.AS", "ASML", "EUR", "EURONEXT:ASML"), ("MC.PA", "LVMH", "EUR", "EURONEXT:MC"),
    ("SAP.DE", "SAP", "EUR", "XETR:SAP"), ("NOVO-B.CO", "Novo Nordisk", "DKK", "OMXCOP:NOVO_B"),
    ("OR.PA", "L'Oréal", "EUR", "EURONEXT:OR"), ("RMS.PA", "Hermès", "EUR", "EURONEXT:RMS"),
    ("SIE.DE", "Siemens", "EUR", "XETR:SIE"), ("AZN.L", "AstraZeneca", "GBX", "LSE:AZN"),
    ("SHEL.L", "Shell", "GBX", "LSE:SHEL"), ("NESN.SW", "Nestlé", "CHF", "SIX:NESN"),
    ("ROG.SW", "Roche", "CHF", "SIX:ROG"), ("NOVN.SW", "Novartis", "CHF", "SIX:NOVN"),
    ("HSBA.L", "HSBC", "GBX", "LSE:HSBA"), ("TTE.PA", "TotalEnergies", "EUR", "EURONEXT:TTE"),
    ("AIR.PA", "Airbus", "EUR", "EURONEXT:AIR"), ("SU.PA", "Schneider El.", "EUR", "EURONEXT:SU"),
    ("ALV.DE", "Allianz", "EUR", "XETR:ALV"), ("DTE.DE", "Deutsche Tel.", "EUR", "XETR:DTE"),
    ("ULVR.L", "Unilever", "GBX", "LSE:ULVR"), ("SAN.PA", "Sanofi", "EUR", "EURONEXT:SAN"),
    ("AI.PA", "Air Liquide", "EUR", "EURONEXT:AI"), ("SAF.PA", "Safran", "EUR", "EURONEXT:SAF"),
    ("EL.PA", "EssilorLux.", "EUR", "EURONEXT:EL"), ("ITX.MC", "Inditex", "EUR", "BME:ITX"),
    ("IBE.MC", "Iberdrola", "EUR", "BME:IBE"), ("SAN.MC", "Santander", "EUR", "BME:SAN"),
    ("BBVA.MC", "BBVA", "EUR", "BME:BBVA"), ("ENEL.MI", "Enel", "EUR", "MIL:ENEL"),
    ("ISP.MI", "Intesa Sanp.", "EUR", "MIL:ISP"), ("UCG.MI", "UniCredit", "EUR", "MIL:UCG"),
    ("RACE.MI", "Ferrari", "EUR", "MIL:RACE"), ("UBSG.SW", "UBS Group", "CHF", "SIX:UBSG"),
    ("ABBN.SW", "ABB Ltd", "CHF", "SIX:ABBN"), ("CFR.SW", "Richemont", "CHF", "SIX:CFR"),
    ("ZURN.SW", "Zurich Ins.", "CHF", "SIX:ZURN"), ("RHM.DE", "Rheinmetall", "EUR", "XETR:RHM"),
    ("MBG.DE", "Mercedes-Benz", "EUR", "XETR:MBG"), ("BMW.DE", "BMW", "EUR", "XETR:BMW"),
    ("VOW3.DE", "Volkswagen", "EUR", "XETR:VOW3"), ("MUV2.DE", "Munich Re", "EUR", "XETR:MUV2"),
    ("IFX.DE", "Infineon", "EUR", "XETR:IFX"), ("ADS.DE", "Adidas", "EUR", "XETR:ADS"),
    ("DB1.DE", "Deutsche Börse", "EUR", "XETR:DB1"), ("BAS.DE", "BASF", "EUR", "XETR:BAS"),
    ("ADYEN.AS", "Adyen", "EUR", "EURONEXT:ADYEN"), ("INGA.AS", "ING Group", "EUR", "EURONEXT:INGA"),
    ("PRX.AS", "Prosus", "EUR", "EURONEXT:PRX"), ("RR.L", "Rolls-Royce", "GBX", "LSE:RR."),
    ("RIO.L", "Rio Tinto", "GBX", "LSE:RIO"), ("GSK.L", "GSK", "GBX", "LSE:GSK"),
    ("ENR.DE", "Siemens Energy", "EUR", "XETR:ENR"), ("BA.L", "BAE Systems", "GBX", "LSE:BA."),
    ("BP.L", "BP", "GBX", "LSE:BP."), ("DSY.PA", "Dassault Sys.", "EUR", "EURONEXT:DSY"),
    ("VOLV-B.ST", "Volvo B", "SEK", "OMXSTO:VOLV_B"),
]

ASIA_LIST = [
    ("7203.T", "Toyota", "JPY", "TSE:7203"), ("6758.T", "Sony", "JPY", "TSE:6758"),
    ("8306.T", "MUFG", "JPY", "TSE:8306"), ("9984.T", "SoftBank", "JPY", "TSE:9984"),
    ("8035.T", "Tokyo Electron", "JPY", "TSE:8035"), ("6861.T", "Keyence", "JPY", "TSE:6861"),
    ("6501.T", "Hitachi", "JPY", "TSE:6501"), ("9983.T", "Fast Retailing", "JPY", "TSE:9983"),
    ("8058.T", "Mitsubishi Corp", "JPY", "TSE:8058"), ("7974.T", "Nintendo", "JPY", "TSE:7974"),
    ("6098.T", "Recruit", "JPY", "TSE:6098"), ("4063.T", "Shin-Etsu", "JPY", "TSE:4063"),
    ("8316.T", "SMFG", "JPY", "TSE:8316"), ("7011.T", "Mitsubishi Hvy", "JPY", "TSE:7011"),
    ("6857.T", "Advantest", "JPY", "TSE:6857"), ("8001.T", "ITOCHU", "JPY", "TSE:8001"),
    ("9432.T", "NTT", "JPY", "TSE:9432"), ("0700.HK", "Tencent", "HKD", "HKEX:700"),
    ("9988.HK", "Alibaba HK", "HKD", "HKEX:9988"), ("3690.HK", "Meituan", "HKD", "HKEX:3690"),
    ("1810.HK", "Xiaomi", "HKD", "HKEX:1810"), ("1211.HK", "BYD", "HKD", "HKEX:1211"),
    ("0941.HK", "China Mobile", "HKD", "HKEX:941"), ("1299.HK", "AIA Group", "HKD", "HKEX:1299"),
    ("0388.HK", "HKEX", "HKD", "HKEX:388"), ("9618.HK", "JD.com HK", "HKD", "HKEX:9618"),
    ("9888.HK", "Baidu HK", "HKD", "HKEX:9888"), ("9999.HK", "NetEase HK", "HKD", "HKEX:9999"),
    ("0981.HK", "SMIC", "HKD", "HKEX:981"), ("2318.HK", "Ping An", "HKD", "HKEX:2318"),
    ("005930.KS", "Samsung El.", "KRW", "KRX:005930"), ("000660.KS", "SK Hynix", "KRW", "KRX:000660"),
    ("005380.KS", "Hyundai Motor", "KRW", "KRX:005380"), ("035420.KS", "NAVER", "KRW", "KRX:035420"),
    ("373220.KS", "LG Energy Sol.", "KRW", "KRX:373220"), ("2330.TW", "TSMC", "TWD", "TWSE:2330"),
    ("2317.TW", "Foxconn", "TWD", "TWSE:2317"), ("2454.TW", "MediaTek", "TWD", "TWSE:2454"),
    ("2308.TW", "Delta El.", "TWD", "TWSE:2308"), ("2382.TW", "Quanta Comp.", "TWD", "TWSE:2382"),
    ("RELIANCE.NS", "Reliance Ind.", "INR", "NSE:RELIANCE"), ("TCS.NS", "TCS India", "INR", "NSE:TCS"),
    ("HDFCBANK.NS", "HDFC Bank", "INR", "NSE:HDFCBANK"), ("INFY.NS", "Infosys", "INR", "NSE:INFY"),
    ("ICICIBANK.NS", "ICICI Bank", "INR", "NSE:ICICIBANK"), ("SBIN.NS", "State Bank IN", "INR", "NSE:SBIN"),
    ("D05.SI", "DBS Group", "SGD", "SGX:D05"), ("O39.SI", "OCBC Bank", "SGD", "SGX:O39"),
    ("U11.SI", "UOB Bank", "SGD", "SGX:U11"), ("BHP.AX", "BHP Group", "AUD", "ASX:BHP"),
]

CMD_ETFS = {"GLD", "SLV", "IAU", "USO", "UNG", "PPLT", "CPER", "DBC", "GSG", "SGOL", "SIVR"}

BENCHMARKS = {
    "SPY": "SPY",
    "XU100": "XU100.IS",
    "SX5E": "^STOXX50E",
    "DXY": "DX-Y.NYB",
    "AAXJ": "AAXJ",
    "NI225": "^N225",
}

FX_PAIRS = {
    "TRY": ("TRY=X", True), "EUR": ("EURUSD=X", False), "GBP": ("GBPUSD=X", False),
    "CHF": ("CHF=X", True), "DKK": ("DKK=X", True), "SEK": ("SEK=X", True),
    "JPY": ("JPY=X", True), "HKD": ("HKD=X", True), "KRW": ("KRW=X", True),
    "TWD": ("TWD=X", True), "INR": ("INR=X", True), "SGD": ("SGD=X", True),
    "AUD": ("AUDUSD=X", False),
}

def build_catalog():
    items = []
    for sym, name, ex in US_LIST:
        tv_sym = "NYSE:BRK.B" if sym == "BRK-B" else f"{ex}:{sym}"
        items.append({"s": sym, "y": sym, "n": name, "m": "US", "c": "USD", "tv": tv_sym, "idx": "SPY", "dxy": False, "tz": "America/New_York", "cls": 960})
    for sym, name, ex in ETF_LIST:
        is_cmd = sym in CMD_ETFS
        items.append({"s": sym, "y": sym, "n": name, "m": "ETF", "c": "USD", "tv": f"{ex}:{sym}", "idx": "DXY" if is_cmd else "SPY", "dxy": is_cmd, "tz": "America/New_York", "cls": 960})
    for sym in BIST_SYMS:
        items.append({"s": sym, "y": f"{sym}.IS", "n": sym, "m": "BIST", "c": "TRY", "tv": f"BIST:{sym}", "idx": "XU100", "dxy": False, "tz": "Europe/Istanbul", "cls": 1090})
    for ysym, name, cur, tv in EU_LIST:
        tz = "Europe/London" if cur == "GBX" else "Europe/Berlin"
        cls = 995 if cur == "GBX" else 1055
        items.append({"s": ysym.split(".")[0], "y": ysym, "n": name, "m": "EU", "c": cur, "tv": tv, "idx": "SX5E", "dxy": False, "tz": tz, "cls": cls})
    for ysym, name, cur, tv in ASIA_LIST:
        if cur == "JPY":
            tz, cls, idx = "Asia/Tokyo", 930, "NI225"
        elif cur == "INR":
            tz, cls, idx = "Asia/Kolkata", 930, "AAXJ"
        elif cur == "AUD":
            tz, cls, idx = "Australia/Sydney", 970, "AAXJ"
        elif cur == "KRW":
            tz, cls, idx = "Asia/Seoul", 930, "AAXJ"
        elif cur == "TWD":
            tz, cls, idx = "Asia/Taipei", 810, "AAXJ"
        else:
            tz, cls, idx = "Asia/Hong_Kong", 970, "AAXJ"
        items.append({"s": ysym.split(".")[0], "y": ysym, "n": name, "m": "ASIA", "c": cur, "tv": tv, "idx": idx, "dxy": False, "tz": tz, "cls": cls})
    return items

# ============================================================================
# 2. YARDIMCI FONKSİYONLAR, VERİ İNDİRME, RESAMPLE & AÇIK MUM KİLİDİ
# ============================================================================
def p_round(x, nd=0):
    if x is None or (isinstance(x, float) and (math.isnan(x) or math.isinf(x))):
        return None
    p = 10 ** nd
    v = math.floor(x * p + 0.5) / p if x >= 0 else -math.floor(-x * p + 0.5) / p
    return 0.0 if v == 0.0 else (int(v) if nd == 0 else v)

def fmt_pct(v):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "-"
    rv = p_round(v, 1)
    s = f"{rv:.1f}".rstrip("0").rstrip(".") if rv != 0 else "0"
    return ("+" if rv > 0 else "") + s + "%"

def fmt_usd(v):
    if v is None or math.isnan(v):
        return "-"
    if v >= 1e9:
        return f"${p_round(v / 1e9, 1):.1f}B".replace(".0B", "B")
    if v >= 1e7:
        return f"${int(p_round(v / 1e6, 0))}M"
    if v >= 1e6:
        return f"${p_round(v / 1e6, 1):.1f}M".replace(".0M", "M")
    return f"${int(p_round(v / 1e3, 0))}K"

def mtf_icon(st):
    return "▲" if st >= 2 else ("↗" if st == 1 else ("•" if st == 0 else ("↘" if st == -1 else "▼")))

def safe_tz(name):
    try:
        return ZoneInfo(name)
    except Exception:
        return timezone.utc

def is_last_bar_open(last_ts, tf, tz_name, cls_min):
    now_loc = datetime.now(safe_tz(tz_name))
    dow = now_loc.weekday()
    now_hm = now_loc.hour * 60 + now_loc.minute
    after_cls = now_hm >= cls_min
    is_wknd = dow >= 5
    bdate = pd.Timestamp(last_ts).date()
    ndate = now_loc.date()
    if tf == "1G":
        return (not is_wknd) and (bdate == ndate) and (not after_cls)
    if tf == "1H":
        same_wk = bdate.isocalendar()[:2] == ndate.isocalendar()[:2]
        return same_wk and (not is_wknd) and not (dow == 4 and after_cls)
    same_m = (bdate.year == ndate.year and bdate.month == ndate.month)
    if not same_m:
        return False
    last_dom = calendar.monthrange(ndate.year, ndate.month)[1]
    last_bday = last_dom
    while datetime(ndate.year, ndate.month, last_bday).weekday() >= 5:
        last_bday -= 1
    if ndate.day > last_bday or (ndate.day == last_bday and after_cls):
        return False
    return True

def clean_ohlcv(df):
    if df is None or df.empty:
        return None
    req = ["Open", "High", "Low", "Close", "Volume"]
    if not all(c in df.columns for c in req):
        return None
    out = df[req].copy()
    for c in req:
        out[c] = pd.to_numeric(out[c], errors="coerce")
    out = out.dropna(subset=["Open", "High", "Low", "Close"])
    out = out[(out["Close"] > 0) & (out["High"] >= out["Low"])]
    out["Volume"] = out["Volume"].fillna(0.0).clip(lower=0.0)
    if len(out) < 15:
        return None
    out.index = pd.to_datetime(out.index).tz_localize(None)
    return out[~out.index.duplicated(keep="last")].sort_index()

def resample_ohlcv(df, tf):
    if tf == "1G":
        return df
    agg = {"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}
    rule = "W-FRI" if tf == "1H" else "ME"
    try:
        res = df.resample(rule).agg(agg)
    except Exception:
        res = df.resample("W-FRI" if tf == "1H" else "M").agg(agg)
    return res.dropna(subset=["Open", "High", "Low", "Close"])

def download_batches(tickers, period="6y", batch_size=60):
    store = {}
    uniq = list(dict.fromkeys(tickers))
    for i in range(0, len(uniq), batch_size):
        batch = uniq[i:i + batch_size]
        try:
            raw = yf.download(batch, period=period, interval="1d", group_by="ticker", auto_adjust=False, threads=True, progress=False)
            if raw is None or raw.empty:
                continue
            if len(batch) == 1:
                cleaned = clean_ohlcv(raw.droplevel(0, axis=1) if isinstance(raw.columns, pd.MultiIndex) else raw)
                if cleaned is not None:
                    store[batch[0]] = cleaned
            else:
                top = raw.columns.get_level_values(0).unique() if isinstance(raw.columns, pd.MultiIndex) else []
                for t in batch:
                    if t in top:
                        cleaned = clean_ohlcv(raw[t])
                        if cleaned is not None:
                            store[t] = cleaned
        except Exception:
            pass
        time.sleep(0.25)
    return store

def fetch_fx_usd_rates():
    rates = {"USD": 1.0}
    fx_tickers = [v[0] for v in FX_PAIRS.values()]
    raw = download_batches(fx_tickers, period="1mo", batch_size=20)
    for cur, (ytkr, inv) in FX_PAIRS.items():
        df = raw.get(ytkr)
        if df is not None and len(df) > 0:
            px = float(df["Close"].iloc[-1])
            if px > 0:
                rates[cur] = (1.0 / px) if inv else px
    if "GBP" in rates:
        rates["GBX"] = rates["GBP"] * 0.01
    return rates

# ============================================================================
# 3. TEKNİK HESAPLAMALAR (WILDER ATR, MTF, ENDEKS REJİMİ, 200-SATIR FRVP)
# ============================================================================
def calc_sma_arr(arr, length):
    n = len(arr)
    out = np.full(n, np.nan, dtype=np.float64)
    if n < length:
        return out
    csum = np.cumsum(np.insert(arr, 0, 0.0))
    out[length - 1:] = (csum[length:] - csum[:-length]) / float(length)
    return out

def calc_atr_arr(h, l, c, length):
    n = len(c)
    out = np.full(n, np.nan, dtype=np.float64)
    if n < length:
        return out
    tr = np.empty(n, dtype=np.float64)
    tr[0] = h[0] - l[0]
    if n > 1:
        pc = c[:-1]
        tr[1:] = np.maximum(h[1:] - l[1:], np.maximum(np.abs(h[1:] - pc), np.abs(l[1:] - pc)))
    rma = np.mean(tr[:length])
    out[length - 1] = rma
    for i in range(length, n):
        rma = (rma * (length - 1) + tr[i]) / float(length)
        out[i] = rma
    return out

def calc_frvp(h, l, c, o, v, lo_52, hi_52, has_vol, row_size=200, va_pct=70.0):
    span = max(hi_52 - lo_52, 1e-8)
    rh = span / float(row_size)
    u_v = np.zeros(row_size, dtype=np.float64)
    d_v = np.zeros(row_size, dtype=np.float64)
    tot_v = 0.0
    for i in range(len(c)):
        eff_v = float(v[i]) if has_vol else 1.0
        if eff_v <= 0.0:
            continue
        bh, bl, bc, bo = float(h[i]), float(l[i]), float(c[i]), float(o[i])
        rng = bh - bl
        up_f = max(0.0, min(1.0, (bc - bl) / rng)) if rng > 0 else (1.0 if bc > bo else (0.0 if bc < bo else 0.5))
        dn_f = 1.0 - up_f
        r0 = max(0, min(row_size - 1, int(math.floor((bl - lo_52) / rh))))
        r1 = max(r0, min(row_size - 1, int(math.floor((bh - lo_52) / rh))))
        if rng <= 0:
            u_v[r0] += eff_v * up_f
            d_v[r0] += eff_v * dn_f
            tot_v += eff_v
        else:
            for r in range(r0, r1 + 1):
                rb = lo_52 + r * rh
                ovl = max(0.0, min(bh, rb + rh) - max(bl, rb))
                if ovl > 0:
                    vp = eff_v * (ovl / rng)
                    u_v[r] += vp * up_f
                    d_v[r] += vp * dn_f
                    tot_v += vp
    if tot_v <= 0:
        return None, None, None
    tv = u_v + d_v
    poc_i = int(np.argmax(tv))
    targ = tot_v * (va_pct / 100.0)
    acc = float(tv[poc_i])
    ui, li = poc_i, poc_i
    while acc < targ and (ui < row_size - 1 or li > 0):
        u1 = float(tv[ui + 1]) if ui + 1 < row_size else 0.0
        u2 = float(tv[ui + 2]) if ui + 2 < row_size else 0.0
        d1 = float(tv[li - 1]) if li - 1 >= 0 else 0.0
        d2 = float(tv[li - 2]) if li - 2 >= 0 else 0.0
        if (u1 + u2) == 0.0 and (d1 + d2) == 0.0:
            if ui < row_size - 1:
                ui += 1
            if li > 0:
                li -= 1
        elif (u1 + u2) >= (d1 + d2):
            if ui + 1 < row_size:
                ui += 1
                acc += u1
            if acc < targ and ui + 1 < row_size:
                ui += 1
                acc += u2
        else:
            if li - 1 >= 0:
                li -= 1
                acc += d1
            if acc < targ and li - 1 >= 0:
                li -= 1
                acc += d2
    return lo_52 + (poc_i + 0.5) * rh, lo_52 + (ui + 1) * rh, lo_52 + li * rh

def mtf_score_fn(c1, sf1, sf2, ss1, vw1, poc1):
    if c1 is None or sf1 is None or math.isnan(sf1):
        return 0
    has_ss = ss1 is not None and not math.isnan(ss1)
    sma_b2 = (c1 > sf1 and c1 > ss1) if has_ss else (c1 > sf1)
    sma_s2 = (c1 < sf1 and c1 < ss1) if has_ss else (c1 < sf1)
    sma_b1 = (c1 > ss1 or (c1 > sf1 and sf1 > sf2)) if has_ss else (c1 > sf1)
    abv_vw = vw1 is not None and c1 > vw1
    blw_vw = vw1 is not None and c1 < vw1
    abv_pc = poc1 is not None and c1 > poc1
    blw_pc = poc1 is not None and c1 < poc1
    if sma_b2 and abv_vw and abv_pc:
        return 2
    if sma_s2 and blw_vw and blw_pc:
        return -2
    bc = (2 if sma_b2 else (1 if sma_b1 else 0)) + int(abv_vw) + int(abv_pc)
    sc = (2 if sma_s2 else (1 if not sma_b1 else 0)) + int(blw_vw) + int(blw_pc)
    return 1 if bc > sc else (-1 if sc > bc else 0)

def calc_mtf_core(df, lf, ls, w_len, is_open):
    if df is None or len(df) < lf + 2:
        return 0
    c = df["Close"].to_numpy(dtype=np.float64)
    h = df["High"].to_numpy(dtype=np.float64)
    l = df["Low"].to_numpy(dtype=np.float64)
    v = df["Volume"].to_numpy(dtype=np.float64)
    sf = calc_sma_arr(c, lf)
    ss = calc_sma_arr(c, ls)
    ti = len(c) - 2 if (is_open and len(c) > 1) else len(c) - 1
    c1 = float(c[ti])
    sf1 = float(sf[ti]) if not math.isnan(sf[ti]) else None
    sf2 = float(sf[ti - 1]) if (ti >= 1 and not math.isnan(sf[ti - 1])) else sf1
    ss1 = float(ss[ti]) if not math.isnan(ss[ti]) else None
    s0 = max(0, ti - w_len + 1)
    hw, lw, cw, vw = h[s0:ti + 1], l[s0:ti + 1], c[s0:ti + 1], v[s0:ti + 1]
    w_arr = np.where(vw > 0, vw, 1.0)
    tp = (hw + lw + cw) / 3.0
    sum_w = float(np.sum(w_arr))
    vw1 = c1 + float(np.sum((tp - c1) * w_arr)) / sum_w if sum_w > 0 else c1
    p_hi, p_lo = float(np.max(hw)), float(np.min(lw))
    poc1 = vw1
    if p_hi > p_lo and sum_w > 0:
        bins = 48
        rh = (p_hi - p_lo) / bins
        bv = np.zeros(bins, dtype=np.float64)
        for k in range(len(hw)):
            hk, lk, wk = float(hw[k]), float(lw[k]), float(w_arr[k])
            rng = hk - lk
            r0 = max(0, min(bins - 1, int(math.floor((lk - p_lo) / rh))))
            r1 = max(r0, min(bins - 1, int(math.floor((hk - p_lo) / rh))))
            if rng <= 0:
                bv[r0] += wk
            else:
                for r in range(r0, r1 + 1):
                    rb = p_lo + r * rh
                    ov = max(0.0, min(hk, rb + rh) - max(lk, rb))
                    if ov > 0:
                        bv[r] += wk * (ov / rng)
        poc1 = p_lo + (int(np.argmax(bv)) + 0.5) * rh
    return mtf_score_fn(c1, sf1, sf2, ss1, vw1, poc1)

def calc_idx_pack(df_d, tf):
    df = resample_ohlcv(df_d, tf)
    if df is None or len(df) < 5:
        return None
    w_len = 12 if tf == "1A" else (52 if tf == "1H" else 252)
    lf = 12 if tf == "1A" else (10 if tf == "1H" else 50)
    ls = 36 if tf == "1A" else (40 if tf == "1H" else 200)
    rs_len = 12 if tf == "1A" else 20
    rs_mid = 24 if tf == "1A" else (52 if tf == "1H" else 63)
    c = df["Close"].to_numpy(dtype=np.float64)
    h = df["High"].to_numpy(dtype=np.float64)
    l = df["Low"].to_numpy(dtype=np.float64)
    o = df["Open"].to_numpy(dtype=np.float64)
    v = df["Volume"].to_numpy(dtype=np.float64)
    n = len(c)
    s0 = max(0, n - w_len)
    w_arr = np.where(v[s0:] > 0, v[s0:], 1.0)
    tp = (h[s0:] + l[s0:] + c[s0:]) / 3.0
    i_vwap = float(np.sum(tp * w_arr) / max(float(np.sum(w_arr)), 1e-9))
    sf = calc_sma_arr(c, lf)
    ss = calc_sma_arr(c, ls)
    i_sf = float(sf[-1]) if not math.isnan(sf[-1]) else None
    i_sf_p = float(sf[-2]) if (n > 1 and not math.isnan(sf[-2])) else None
    i_ss = float(ss[-1]) if not math.isnan(ss[-1]) else None
    cur = float(c[-1])
    c_12 = float(c[-1 - w_len]) if n > w_len else float(o[0])
    b_ch = ((cur - float(c[-2])) / float(c[-2])) * 100.0 if (n > 1 and c[-2] != 0) else None
    m_ch = ((cur - c_12) / c_12) * 100.0 if c_12 != 0 else None
    rs_ch = ((cur - float(c[-1 - rs_len])) / float(c[-1 - rs_len])) * 100.0 if (n > rs_len and c[-1 - rs_len] != 0) else None
    rs_m = ((cur - float(c[-1 - rs_mid])) / float(c[-1 - rs_mid])) * 100.0 if (n > rs_mid and c[-1 - rs_mid] != 0) else None
    reg = 0
    if i_sf is not None:
        sf_up = i_sf_p is not None and i_sf >= i_sf_p
        abv_vw, blw_vw = cur > i_vwap, cur < i_vwap
        sma_b2 = (cur > i_sf and cur > i_ss) if i_ss is not None else (cur > i_sf)
        sma_s2 = (cur < i_sf and cur < i_ss) if i_ss is not None else (cur < i_sf)
        sma_b1 = (cur > i_ss or (cur > i_sf and sf_up)) if i_ss is not None else (cur > i_sf)
        i_bc = (2 if sma_b2 else (1 if sma_b1 else 0)) + int(abv_vw)
        i_sc = (2 if sma_s2 else (1 if not sma_b1 else 0)) + int(blw_vw)
        reg = 2 if (sma_b2 and abv_vw) else (-2 if (sma_s2 and blw_vw) else (1 if i_bc > i_sc else (-1 if i_sc > i_bc else 0)))
    return {"c": cur, "b_ch": b_ch, "m_ch": m_ch, "rs_ch": rs_ch, "rs_mid": rs_m, "reg": reg}
# ============================================================================
# 4. KURUMSAL MASA 1:1 KARAR MOTORU (SEÇENEK A · MÜHÜRLÜ FİNAL)
# ============================================================================
def analyze_tf(df_d, tf, meta, idx_pack, usd_rate, mtf_w, mtf_m):
    df = resample_ohlcv(df_d, tf)
    if df is None or len(df) < 12:
        return None
    is_m, is_w, is_d = (tf == "1A"), (tf == "1H"), (tf == "1G")
    win_52 = 12 if is_m else (52 if is_w else 252)
    rvol_len = 12 if is_m else 20
    sma_f_len = 12 if is_m else (10 if is_w else 50)
    sma_s_len = 36 if is_m else (40 if is_w else 200)
    rs_len = 12 if is_m else 20
    rs_mid_len = 24 if is_m else (52 if is_w else 63)
    use_2c = is_d

    o = df["Open"].to_numpy(dtype=np.float64)
    h = df["High"].to_numpy(dtype=np.float64)
    l = df["Low"].to_numpy(dtype=np.float64)
    c = df["Close"].to_numpy(dtype=np.float64)
    v = df["Volume"].to_numpy(dtype=np.float64)
    n = len(c)
    last_open = is_last_bar_open(df.index[-1], tf, meta["tz"], meta["cls"])
    conf_end = (n - 2) if (last_open and n > 1) else (n - 1)

    s52 = max(0, n - win_52)
    hi_52 = float(np.max(h[s52:]))
    lo_52 = float(np.min(l[s52:]))
    close = float(c[-1])
    op_cur, hi_cur, lo_cur = float(o[-1]), float(h[-1]), float(l[-1])
    pos_52 = max(0.0, min(100.0, ((close - lo_52) / (hi_52 - lo_52)) * 100.0)) if hi_52 > lo_52 else 50.0

    atr14_a = calc_atr_arr(h, l, c, 14)
    atr5_a = calc_atr_arr(h, l, c, 5)
    atr20_a = calc_atr_arr(h, l, c, 20)
    atr14 = float(atr14_a[-1]) if not math.isnan(atr14_a[-1]) else close * 0.02
    atr_pct = (atr14 / max(close, 1e-9)) * 100.0
    touch_tol = min(max(atr14 * 0.25, close * 0.003), close * 0.015)

    vsma_raw = calc_sma_arr(v, rvol_len)
    cum_v = np.cumsum(v)
    vol_sma_a = np.zeros(n, dtype=np.float64)
    for i in range(n):
        p_sm = vsma_raw[i - 1] if (i > 0 and not math.isnan(vsma_raw[i - 1])) else 0.0
        r_sm = vsma_raw[i] if not math.isnan(vsma_raw[i]) else 0.0
        fb = ((cum_v[i] - v[i]) / float(i)) if i > 0 else v[i]
        vol_sma_a[i] = p_sm if p_sm > 0 else (r_sm if r_sm > 0 else fb)
    has_vol = vol_sma_a[-1] > 0
    rvol_a = np.where(vol_sma_a > 0, v / np.maximum(vol_sma_a, 1e-9), 1.0)

    rng_a = h - l
    clv_a = np.where(rng_a > 0, np.clip((c - l) / np.maximum(rng_a, 1e-9), 0.0, 1.0), np.where(c > o, 1.0, np.where(c < o, 0.0, 0.5)))
    brng_a = np.maximum(rng_a, 1e-9)
    lo_wk_a = (np.minimum(o, c) - l) / brng_a
    hi_wk_a = (h - np.maximum(o, c)) / brng_a

    vs5_a = calc_sma_arr(v, 5)
    vs20_a = calc_sma_arr(v, 20)
    atr5_p = float(atr5_a[-2]) if (n > 1 and not math.isnan(atr5_a[-2])) else None
    atr20_p = float(atr20_a[-2]) if (n > 1 and not math.isnan(atr20_a[-2])) else None
    vs5_p = float(vs5_a[-2]) if (n > 1 and not math.isnan(vs5_a[-2])) else None
    vs20_p = float(vs20_a[-2]) if (n > 1 and not math.isnan(vs20_a[-2])) else None
    vcp_ready = (atr5_p is not None and atr20_p is not None and atr20_p > 0 and (atr5_p / atr20_p < 0.80) and (not has_vol or (vs5_p is not None and vs20_p is not None and vs5_p < vs20_p * 0.90)))

    turn_a = calc_sma_arr(c * v, 20)
    avg_turn = float(turn_a[-1]) if not math.isnan(turn_a[-1]) else float(np.mean(c * v))
    liq_mult = 21.0 if is_m else (5.0 if is_w else 1.0)
    day_turn_usd = (avg_turn * usd_rate / liq_mult) if (usd_rate is not None and has_vol) else None
    is_illiquid = (has_vol and day_turn_usd is not None and day_turn_usd < 5e6)

    tf_ext_cap = 8.0 if is_m else (6.0 if is_w else 4.0)
    max_entry_dist = min(2.0 * atr_pct, tf_ext_cap)

    # Kapanmış mum durum makinesi (TradingView Bölüm 5 ile birebir)
    hi52_roll = pd.Series(h).rolling(win_52, min_periods=1).max().to_numpy()
    lo52_roll = pd.Series(l).rolling(win_52, min_periods=1).min().to_numpy()
    h52_wait = l52_wait = h52_brk = l52_brk = None
    h52_prev_abv = l52_prev_blw = False
    h52_sig_fast = h52_sig_2c = l52_sig_fast = l52_sig_2c = False
    confirm_c = confirm_o = confirm_h = confirm_l = None
    confirm_clv, confirm_rvol, confirm_lo_wk, confirm_hi_wk = 0.5, 1.0, 0.0, 0.0
    confirm_lo5 = confirm_hi5 = None
    cf_c, cf_pc, cf_o, cf_clv, cf_rv, cf_atr = [], [], [], [], [], []
    replay_start = max(0, conf_end - 12)
    for i in range(replay_start, conf_end + 1):
        prev_cc = confirm_c if i > replay_start else (float(c[i - 1]) if i > 0 else None)
        prev_h52_w, prev_l52_w = h52_wait, l52_wait
        ci, oi, hi_i, li_i = float(c[i]), float(o[i]), float(h[i]), float(l[i])
        clvi, rvi = float(clv_a[i]), float(rvol_a[i])
        atri = float(atr14_a[i]) if not math.isnan(atr14_a[i]) else ci * 0.01
        confirm_c, confirm_o, confirm_h, confirm_l = ci, oi, hi_i, li_i
        confirm_clv, confirm_rvol = clvi, rvi
        confirm_lo_wk, confirm_hi_wk = float(lo_wk_a[i]), float(hi_wk_a[i])
        confirm_lo5 = float(np.min(l[i - 5:i])) if i >= 5 else None
        confirm_hi5 = float(np.max(h[i - 5:i])) if i >= 5 else None
        ch52_p = float(hi52_roll[i - 1]) if i > 0 else float(hi52_roll[i])
        cl52_p = float(lo52_roll[i - 1]) if i > 0 else float(lo52_roll[i])
        c_acc = has_vol and rvi >= 1.5 and clvi >= 0.65 and ci >= oi
        c_dst = has_vol and rvi >= 1.5 and clvi <= 0.35 and ci <= oi
        c_grn = ci > oi and clvi >= 0.55
        c_red = ci < oi and clvi <= 0.45
        h52_2c_ok = use_2c and prev_h52_w is not None and ci > prev_h52_w and clvi >= 0.45 and not c_dst
        h52_1st_ok = ci > ch52_p and c_grn and not h52_prev_abv
        h52_sig_2c = h52_2c_ok
        h52_sig_fast = (not h52_2c_ok) and h52_1st_ok and (c_acc or not use_2c)
        h52_brk = prev_h52_w if h52_2c_ok else (ch52_p if h52_sig_fast else None)
        h52_wait = ch52_p if ((not h52_2c_ok) and h52_1st_ok and use_2c and not c_acc) else None
        h52_prev_abv = ci > ch52_p
        l52_2c_ok = use_2c and prev_l52_w is not None and ci < prev_l52_w and clvi <= 0.55 and not c_acc
        l52_1st_ok = ci < cl52_p and c_red and not l52_prev_blw
        l52_sig_2c = l52_2c_ok
        l52_sig_fast = (not l52_2c_ok) and l52_1st_ok and (c_dst or not use_2c)
        l52_brk = prev_l52_w if l52_2c_ok else (cl52_p if l52_sig_fast else None)
        l52_wait = cl52_p if ((not l52_2c_ok) and l52_1st_ok and use_2c and not c_dst) else None
        l52_prev_blw = ci < cl52_p
        cf_c.insert(0, ci); cf_pc.insert(0, prev_cc); cf_o.insert(0, oi)
        cf_clv.insert(0, clvi); cf_rv.insert(0, rvi); cf_atr.insert(0, atri)
        if len(cf_c) > 4:
            cf_c.pop(); cf_pc.pop(); cf_o.pop(); cf_clv.pop(); cf_rv.pop(); cf_atr.pop()

    conf_high_vol = has_vol and confirm_rvol >= 1.5
    conf_is_green = confirm_c is not None and confirm_c > confirm_o and confirm_clv >= 0.55
    conf_is_red = confirm_c is not None and confirm_c < confirm_o and confirm_clv <= 0.45
    conf_accum = conf_high_vol and confirm_clv >= 0.65 and confirm_c >= confirm_o
    conf_dist = conf_high_vol and confirm_clv <= 0.35 and confirm_c <= confirm_o
    conf_absrb_bull = conf_high_vol and confirm_clv >= 0.50 and confirm_lo_wk >= 0.30 and not conf_dist
    conf_absrb = conf_high_vol and not conf_accum and not conf_dist
    base_bull_swp = has_vol and confirm_lo_wk >= 0.35 and confirm_clv >= 0.60 and confirm_rvol >= 1.4
    base_bear_swp = has_vol and confirm_hi_wk >= 0.35 and confirm_clv <= 0.40 and confirm_rvol >= 1.4

    live_chg = ((close - confirm_c) / confirm_c) * 100.0 if (confirm_c and confirm_c > 0) else 0.0
    brake_thr = 3.0 if is_m else (2.5 if is_w else 1.5)
    live_red_brake = last_open and ((live_chg <= -brake_thr) or (close < op_cur and clv_a[-1] <= 0.30 and close < confirm_c))
    live_grn_brake = last_open and ((live_chg >= brake_thr) or (close > op_cur and clv_a[-1] >= 0.70 and close > confirm_c))

    def fast_at(lvl, is_up, k):
        if (not has_vol) or lvl is None or k < 0 or k >= len(cf_c):
            return False
        ck, pck, ok, clvk, rvk, atrk = cf_c[k], cf_pc[k], cf_o[k], cf_clv[k], cf_rv[k], cf_atr[k]
        if not (ck > lvl if is_up else ck < lvl):
            return False
        buf = min(lvl * 0.005, atrk * 0.25)
        vok = (rvk >= 1.5 and clvk >= 0.65 and ck >= lvl + buf and ck >= ok) if is_up else (rvk >= 1.5 and clvk <= 0.35 and ck <= lvl - buf and ck <= ok)
        fr = ((pck is not None and pck <= lvl) or ok <= lvl) if is_up else ((pck is not None and pck >= lvl) or ok >= lvl)
        return fr and vok

    def fresh_fast(lvl, is_up):
        if lvl is None or not cf_c:
            return False
        dir_ok = (cf_clv[0] >= 0.45 and not conf_dist) if is_up else (cf_clv[0] <= 0.55 and not conf_accum)
        return dir_ok and (close > lvl if is_up else close < lvl) and fast_at(lvl, is_up, 0)

    def fresh_brk(lvl, is_up):
        if lvl is None or not cf_c or not (close > lvl if is_up else close < lvl):
            return False
        if fresh_fast(lvl, is_up):
            return True
        if use_2c and len(cf_c) >= 2:
            c0, c1, o1, pc1, clv0 = cf_c[0], cf_c[1], cf_o[1], cf_pc[1], cf_clv[0]
            dir_ok = (c0 > lvl and c1 > lvl and clv0 >= 0.45 and not conf_dist) if is_up else (c0 < lvl and c1 < lvl and clv0 <= 0.55 and not conf_accum)
            fr1 = ((pc1 is not None and pc1 <= lvl) or o1 <= lvl) if is_up else ((pc1 is not None and pc1 >= lvl) or o1 >= lvl)
            return dir_ok and fr1 and not fast_at(lvl, is_up, 1)
        if not use_2c:
            c0, o0, pc0, clv0, atr0 = cf_c[0], cf_o[0], cf_pc[0], cf_clv[0], cf_atr[0]
            buf0 = min(lvl * 0.005, atr0 * 0.25)
            fr0 = ((pc0 is not None and pc0 <= lvl) or o0 <= lvl) if is_up else ((pc0 is not None and pc0 >= lvl) or o0 >= lvl)
            return (c0 >= lvl + buf0 and c0 >= o0 and clv0 >= 0.50 and fr0) if is_up else (c0 <= lvl - buf0 and c0 <= o0 and clv0 <= 0.50 and fr0)
        return False

    def wait_brk(lvl):
        if lvl is None or not cf_c:
            return 0
        c0, o0, pc0 = cf_c[0], cf_o[0], cf_pc[0]
        w_up_1g = use_2c and close > lvl and c0 > lvl and c0 >= o0 and ((pc0 is not None and pc0 <= lvl) or o0 <= lvl) and not fresh_brk(lvl, True)
        w_dn_1g = use_2c and close < lvl and c0 < lvl and c0 <= o0 and ((pc0 is not None and pc0 >= lvl) or o0 >= lvl) and not fresh_brk(lvl, False)
        w_up_lv = last_open and confirm_c is not None and confirm_c <= lvl and close > lvl and not fresh_brk(lvl, True)
        w_dn_lv = last_open and confirm_c is not None and confirm_c >= lvl and close < lvl and not fresh_brk(lvl, False)
        return 1 if (w_up_1g or w_up_lv) else (-1 if (w_dn_1g or w_dn_lv) else 0)

    # 52H GAP-CLV, VWAP ±2σ, SMA 50/200 & FRVP
    sf_a, ss_a = calc_sma_arr(c, sma_f_len), calc_sma_arr(c, sma_s_len)
    sma_fast = float(sf_a[-1]) if not math.isnan(sf_a[-1]) else None
    sma_slow = float(ss_a[-1]) if not math.isnan(ss_a[-1]) else None
    sma_slow_eff = sma_slow if sma_slow is not None else sma_fast

    ref_c = np.concatenate(([o[0]], c[:-1]))
    tr_hi, tr_lo = np.maximum(h, ref_c), np.minimum(l, ref_c)
    tr_rng = tr_hi - tr_lo
    clv_gap = np.where(tr_rng > 0, np.clip((c - tr_lo) / np.maximum(tr_rng, 1e-9), 0.0, 1.0), clv_a)
    up52 = float(np.sum(v[s52:] * clv_gap[s52:]))
    dn52 = float(np.sum(v[s52:] * (1.0 - clv_gap[s52:])))
    buy_pct_52w = (up52 / (up52 + dn52)) * 100.0 if (has_vol and (up52 + dn52) > 0) else None

    hlc3 = (h + l + c) / 3.0
    vw_w = np.where(v > 0, v, 1.0) if has_vol else np.ones(n, dtype=np.float64)
    def vwap_at(end_i):
        st = max(0, end_i - win_52 + 1)
        ww = vw_w[st:end_i + 1]
        tp = hlc3[st:end_i + 1]
        ws = max(float(np.sum(ww)), 1e-9)
        mean = float(np.sum(tp * ww) / ws)
        var = max(0.0, float(np.sum(((tp - mean) ** 2) * ww) / ws))
        return mean, math.sqrt(var)
    vwap_val, vwap_std = vwap_at(n - 1)
    vwap_prev, _ = vwap_at(max(0, n - 5))
    vwap_u1, vwap_d1 = vwap_val + vwap_std, vwap_val - vwap_std
    vwap_u2, vwap_d2 = vwap_val + 2.0 * vwap_std, vwap_val - 2.0 * vwap_std
    vwap_z = ((close - vwap_val) / vwap_std) if vwap_std > 0 else 0.0
    vwap_zr = p_round(vwap_z, 1)
    vwap_slp = ((vwap_val - vwap_prev) / vwap_prev) * 100.0 if vwap_prev > 0 else 0.0

    poc_lvl, vah_lvl, val_lvl = calc_frvp(h[s52:], l[s52:], c[s52:], o[s52:], v[s52:], lo_52, hi_52, has_vol, 200, 70.0)

    # 12 Seviye Tarama (Yapısal / Bant Ayrımlı)
    lv_p = [vwap_u2, vah_lvl, vwap_u1, poc_lvl, vwap_val, sma_fast, sma_slow, val_lvl, vwap_d1, vwap_d2, hi_52, lo_52]
    lv_n = ["VW +2σ", "VAH", "VW +1σ", "POC", "VWAP", "SMA 50", "SMA 200", "VAL", "VW -1σ", "VW -2σ", "52H Üst", "52H Alt"]
    lv_sn = ["+2σ", "VAH", "+1σ", "POC", "VWAP", "SMA50", "SMA200", "VAL", "-1σ", "-2σ", "52H↑", "52H↓"]
    lv_w = [1.2, 2.0, 1.5, 3.0, 3.0, 2.0, 3.0, 2.0, 1.5, 1.2, 2.5, 2.5]

    n_abv = n_blw = 0
    w_abv = w_blw = 0.0
    nr_res_d = nr_sup_d = cls_d = cls_str_d = 1e10
    nr_res_nm = nr_sup_nm = "Yok"
    nr_res_sn = nr_sup_sn = cls_sn = ""
    cls_p = cls_str_p = None
    fb_hit = fb_fast = fs_hit = fs_fast = bnd_b_hit = bnd_s_hit = swp_b_hit = swp_s_hit = False
    fb_sn = fs_sn = bnd_b_sn = bnd_s_sn = w2_sn = swp_b_sn = swp_s_sn = ""
    fb_d = fs_d = bnd_bd = bnd_sd = w2_d = swp_b_d = swp_s_d = 1e10
    fb_w = fs_w = bnd_bw = bnd_sw = w2_w = swp_bw = swp_sw = -1.0
    w2_dir = 0

    for i in range(12):
        p, nm, sn, w = lv_p[i], lv_n[i], lv_sn[i], lv_w[i]
        is_str = i in (1, 3, 4, 5, 6, 7)
        is_str_sr = is_str or i in (10, 11)
        if p is None:
            continue
        df_pct = (abs(close - p) / max(close, 1e-9)) * 100.0
        if df_pct < cls_d:
            cls_d, cls_sn, cls_p = df_pct, sn, p
        if is_str_sr and df_pct < cls_str_d:
            cls_str_d, cls_str_p = df_pct, p
        if base_bull_swp and confirm_l < p and confirm_c > p and close > p and (w > swp_bw or (w == swp_bw and df_pct < swp_b_d)):
            swp_b_hit, swp_b_sn, swp_b_d, swp_bw = True, sn, df_pct, w
        if base_bear_swp and confirm_h > p and confirm_c < p and close < p and (w > swp_sw or (w == swp_sw and df_pct < swp_s_d)):
            swp_s_hit, swp_s_sn, swp_s_d, swp_sw = True, sn, df_pct, w
        if close >= p:
            n_abv += 1; w_abv += w
            if p < close and is_str_sr and df_pct < nr_sup_d:
                nr_sup_d, nr_sup_nm, nr_sup_sn = df_pct, nm, sn
        else:
            n_blw += 1; w_blw += w
            if is_str_sr and df_pct < nr_res_d:
                nr_res_d, nr_res_nm, nr_res_sn = df_pct, nm, sn
        if i <= 9:
            ff_b = fresh_fast(p, True); fb = ff_b or fresh_brk(p, True)
            ff_s = fresh_fast(p, False); fs = ff_s or fresh_brk(p, False)
            if is_str:
                if fb and (w > fb_w or (w == fb_w and df_pct < fb_d)):
                    fb_hit, fb_fast, fb_sn, fb_d, fb_w = True, ff_b, sn, df_pct, w
                if fs and (w > fs_w or (w == fs_w and df_pct < fs_d)):
                    fs_hit, fs_fast, fs_sn, fs_d, fs_w = True, ff_s, sn, df_pct, w
                wd = wait_brk(p)
                if wd != 0 and (w > w2_w or (w == w2_w and df_pct < w2_d)):
                    w2_dir, w2_sn, w2_d, w2_w = wd, sn, df_pct, w
            else:
                if fb and (w > bnd_bw or (w == bnd_bw and df_pct < bnd_bd)):
                    bnd_b_hit, bnd_b_sn, bnd_bd, bnd_bw = True, sn, df_pct, w
                if fs and (w > bnd_sw or (w == bnd_sw and df_pct < bnd_sd)):
                    bnd_s_hit, bnd_s_sn, bnd_sd, bnd_sw = True, sn, df_pct, w

    h52_fresh = close >= hi_52 * 0.98 and not live_red_brake and not (last_open and close < op_cur and vwap_zr >= 2.0)
    l52_fresh = close <= lo_52 * 1.02 and not live_grn_brake and not (last_open and close > op_cur and vwap_zr <= -2.0)
    if h52_fresh and (h52_sig_fast or h52_sig_2c) and h52_brk is not None and close >= h52_brk:
        fb_hit, fb_fast, fb_sn, fb_d, fb_w = True, (h52_sig_fast and conf_accum), "52H↑", 0.0, 3.2
    elif h52_fresh and h52_wait is not None and close >= h52_wait and (w2_dir == 0 or 3.2 > w2_w):
        w2_dir, w2_sn, w2_d, w2_w = 1, "52H↑", 0.0, 3.2
    if l52_fresh and (l52_sig_fast or l52_sig_2c) and l52_brk is not None and close <= l52_brk:
        fs_hit, fs_fast, fs_sn, fs_d, fs_w = True, (l52_sig_fast and conf_dist), "52H↓", 0.0, 3.2
    elif l52_fresh and l52_wait is not None and close <= l52_wait and (w2_dir == 0 or 3.2 > w2_w):
        w2_dir, w2_sn, w2_d, w2_w = -1, "52H↓", 0.0, 3.2

    valid_bull_swp = base_bull_swp and (swp_b_hit or vwap_zr <= -1.0 or (confirm_lo5 is not None and confirm_l < confirm_lo5 and confirm_c > confirm_lo5))
    valid_bear_swp = base_bear_swp and (swp_s_hit or vwap_zr >= 1.0 or (confirm_hi5 is not None and confirm_h > confirm_hi5 and confirm_c < confirm_hi5))

    # Endeks, RS, 0-100 Skor & Tek Merkez Karar Motoru
    sym_bar_chg = ((close - float(c[-2])) / float(c[-2])) * 100.0 if (n > 1 and c[-2] != 0) else None
    sym_12m_chg = ((close - float(c[-1 - win_52])) / float(c[-1 - win_52])) * 100.0 if (n > win_52 and c[-1 - win_52] != 0) else None
    sym_rs_chg = ((close - float(c[-1 - rs_len])) / float(c[-1 - rs_len])) * 100.0 if (n > rs_len and c[-1 - rs_len] != 0) else sym_bar_chg
    sym_rs_mid = ((close - float(c[-1 - rs_mid_len])) / float(c[-1 - rs_mid_len])) * 100.0 if (n > rs_mid_len and c[-1 - rs_mid_len] != 0) else None

    eff_dxy = meta["dxy"]
    dxy_corr = -1 if eff_dxy else 1
    idx_ok = idx_pack is not None and (idx_pack["b_ch"] is not None or idx_pack["m_ch"] is not None)
    idx_b = idx_pack["b_ch"] if idx_pack else None
    idx_12 = idx_pack["m_ch"] if idx_pack else None
    idx_reg = idx_pack["reg"] if idx_pack else 0
    idx_rs = idx_pack["rs_ch"] if idx_pack else None
    idx_rsm = idx_pack["rs_mid"] if idx_pack else None

    eff_rs_diff = (sym_rs_chg - idx_rs) if (sym_rs_chg is not None and idx_rs is not None) else ((sym_bar_chg - idx_b) if (sym_bar_chg is not None and idx_b is not None) else None)
    mid_rs_diff = (sym_rs_mid - idx_rsm) if (sym_rs_mid is not None and idx_rsm is not None) else None
    rs_comp = (eff_rs_diff * 0.50 + mid_rs_diff * 0.50) if (eff_rs_diff is not None and mid_rs_diff is not None) else eff_rs_diff
    rs_thr = 1.5 if idx_rs is not None else 0.2
    eff_idx_reg = dxy_corr * idx_reg
    idx_reg_pos, idx_reg_neg, idx_reg_br = eff_idx_reg >= 1, eff_idx_reg <= -1, eff_idx_reg <= -2
    idx_12_neg = idx_12 is not None and (idx_12 > 0 if dxy_corr == -1 else idx_12 < 0)
    is_rs_lead = (sym_rs_chg is not None and sym_rs_chg >= 2.0 and (sym_rs_mid is None or sym_rs_mid >= 0.0)) if eff_dxy else (rs_comp is not None and rs_comp >= rs_thr and (eff_rs_diff is None or eff_rs_diff > 0.0))
    is_rs_weak = (sym_rs_chg is not None and sym_rs_chg <= -2.0 and (sym_rs_mid is None or sym_rs_mid <= 0.0)) if eff_dxy else (rs_comp is not None and rs_comp <= -rs_thr and (eff_rs_diff is None or eff_rs_diff < 0.0))
    idx_headw = idx_ok and (idx_reg_br or (not is_rs_lead and (idx_reg_neg or idx_12_neg or is_rs_weak)))
    idx_crash_b = idx_ok and idx_reg_br and not (is_rs_lead and (conf_accum or valid_bull_swp))

    kon_t = (f"{nr_sup_sn} / {nr_res_sn}" + (" Ort." if len(nr_sup_sn + nr_res_sn) > 6 else " Ortası")) if (nr_sup_sn and nr_res_sn) else ("52H↑ Üstü" if nr_sup_sn else ("52H↓ Altı" if nr_res_sn else "Açık Alan"))
    near_cls = cls_p is not None and ((lo_cur <= cls_p <= hi_cur) or cls_d <= 1.5 or abs(close - cls_p) <= touch_tol)
    near_str_cl = cls_str_p is not None and ((lo_cur <= cls_str_p <= hi_cur) or cls_str_d <= 1.5 or abs(close - cls_str_p) <= touch_tol)
    bull_win = fb_hit and ((not fs_hit) or fb_w > fs_w or (fb_w == fs_w and fb_d <= fs_d))
    bear_win = fs_hit and ((not fb_hit) or fs_w > fb_w or (fs_w == fb_w and fs_d < fb_d))

    ony_t, ony_c = "Onay Bekle", "n"
    if bull_win:
        ony_t, ony_c = fb_sn + " Üst" + (" ⚡" if fb_fast else ""), ("bf" if fb_fast else "b")
    elif bear_win:
        ony_t, ony_c = fs_sn + " Alt" + (" ⚡" if fs_fast else ""), ("sf" if fs_fast else "s")
    elif valid_bull_swp and swp_b_sn:
        ony_t, ony_c = swp_b_sn + " Süpür↑", "b"
    elif valid_bear_swp and swp_s_sn:
        ony_t, ony_c = swp_s_sn + " Süpür↓", "s"
    elif w2_dir == 1:
        ony_t, ony_c = w2_sn + " Üst Bekle", "w"
    elif w2_dir == -1:
        ony_t, ony_c = w2_sn + " Alt Bekle", "w"
    elif bnd_b_hit and not bnd_s_hit:
        ony_t, ony_c = bnd_b_sn + " Üst", "bs"
    elif bnd_s_hit and not bnd_b_hit:
        ony_t, ony_c = bnd_s_sn + " Alt", ("w" if bnd_s_sn in ("+2σ", "+1σ") else "ss")
    elif near_cls:
        ony_t, ony_c = cls_sn + " Onay Bekle", "t"

    bar_up_v = confirm_c is not None and ((confirm_c > confirm_o) or (confirm_c == confirm_o and confirm_clv >= 0.55))
    bar_dn_v = confirm_c is not None and ((confirm_c < confirm_o) or (confirm_c == confirm_o and confirm_clv <= 0.45))
    rvol_r = p_round(confirm_rvol, 1)
    r_tag, vol_c = "Denge", "n"
    if valid_bull_swp: r_tag, vol_c = "Süpür↑", "g"
    elif valid_bear_swp: r_tag, vol_c = "Süpür↓", "r"
    elif conf_accum: r_tag, vol_c = "Birikim", "g"
    elif conf_dist: r_tag, vol_c = "Dağıtım", "r"
    elif conf_absrb: r_tag, vol_c = "Emilim", "a"
    elif rvol_r >= 0.9:
        r_tag = "Alış" if bar_up_v else ("Satış" if bar_dn_v else "Denge")
        vol_c = "gs" if bar_up_v else ("rs" if bar_dn_v else "n")
    else:
        r_tag, vol_c = ("Zayıf↑" if bar_up_v else "Zayıf↓"), "n"
    vol_t = f"{rvol_r:.1f}x {r_tag}" + ("⚠" if is_illiquid else "") if has_vol else "Hacimsiz"
    if not has_vol:
        vol_c = "n"

    bp_i = int(p_round(max(0.0, min(100.0, buy_pct_52w)), 0)) if (has_vol and buy_pct_52w is not None) else 50
    has_bull_onay = (bull_win or valid_bull_swp) and not bear_win and not valid_bear_swp
    has_bear_onay = (bear_win or valid_bear_swp) and not bull_win and not valid_bull_swp
    wait_only = w2_dir != 0 and not has_bull_onay and not has_bear_onay
    abv_vw = close >= vwap_val
    abv_f = sma_fast is not None and close > sma_fast
    abv_s = sma_slow_eff is not None and close > sma_slow_eff
    is_overext = nr_sup_d < 1e9 and nr_sup_d > max_entry_dist and not near_str_cl and (abv_vw or abv_f)
    z_ext, z_prem = vwap_zr >= 2.0, (1.0 <= vwap_zr < 2.0)
    z_dip, z_disc = vwap_zr <= -2.0, (-2.0 < vwap_zr < -0.3)
    mtf_ok, mtf_bear = (mtf_w >= 1 and mtf_m >= 1), (mtf_w <= -1 and mtf_m <= -1)
    vcp_valid = vcp_ready and not is_overext and not z_dip and not z_ext and not mtf_bear and (abv_vw or abv_f or abv_s)

    p_mak = (10 if mtf_m >= 2 else 6 if mtf_m == 1 else 3 if mtf_m == 0 else 1 if mtf_m == -1 else 0) + (10 if mtf_w >= 2 else 6 if mtf_w == 1 else 3 if mtf_w == 0 else 1 if mtf_w == -1 else 0) + (9 if abv_s else 0) + (6 if abv_f else 0)
    p_yap = ((10.0 if vwap_slp >= 0 else 7.0) if abv_vw else 2.0) + (8.0 if (poc_lvl is not None and close >= poc_lvl) else 1.0) + ((w_abv / (w_abv + w_blw)) * 7.0 if (w_abv + w_blw) > 0 else 3.5) + (pos_52 / 100.0) * 5.0
    p_aki = min(25.0, (11.0 if bp_i >= 55 else 7.0 if bp_i >= 50 else 4.0 if bp_i >= 45 else 1.0) + (10.0 if (valid_bull_swp or conf_accum) else (0.0 if (valid_bear_swp or conf_dist) else (7.0 if conf_is_green else 3.0))) + ((4.0 if fb_fast else 3.0) if bull_win else (0.0 if bear_win else 2.0)) + (4.0 if (has_bull_onay and vcp_valid) else 0.0))
    p_rs = 5.0 if not idx_ok else ((10.0 if idx_reg_pos else 7.0) if is_rs_lead else ((0.0 if idx_reg_br else 2.0) if idx_headw else (7.0 if idx_reg_pos else 5.0)))
    skor = int(p_round(max(0.0, min(100.0, p_mak + p_yap + p_aki + p_rs)), 0))

    wall_thr = max(2.5 if is_m else (1.5 if is_w else 0.8), min(8.0 if is_m else (5.0 if is_w else 3.5), atr_pct * 0.85))
    clr_thr = max(6.0 if is_m else (4.0 if is_w else 2.5), min(18.0 if is_m else (12.0 if is_w else 9.0), atr_pct * 2.20))
    stop_cap = max(atr_pct * 1.5, 0.8)
    stop_pct = min(nr_sup_d, stop_cap) if nr_sup_d < 1e9 else stop_cap
    stop_is_atr = (nr_sup_d >= 1e9) or (nr_sup_d > stop_cap + 0.1)
    risk_pct = max(stop_pct, atr_pct * 0.75)
    rr_val = (nr_res_d / max(risk_pct, 0.25)) if nr_res_d < 1e9 else 99.0
    rr_ok_st, rr_bad = rr_val >= 1.8, (nr_res_d < 1e9 and rr_val < 1.2)
    vol_ok, vol_dead = (not has_vol or confirm_rvol >= 0.90), (has_vol and confirm_rvol < 0.85)
    g_ok, r_ok = (conf_is_green or valid_bull_swp or conf_accum), (conf_is_red or valid_bear_swp or conf_dist)
    res_w, sup_w = (nr_res_d <= wall_thr), (nr_sup_d <= wall_thr)
    clr_u5, clr_d5 = (nr_res_d >= clr_thr), (nr_sup_d >= clr_thr)
    major_bear_brk = bear_win and fs_sn in ("VWAP", "POC", "SMA50", "SMA200", "52H↓")
    hard_sell_trig = conf_dist or valid_bear_swp or major_bear_brk
    is_52h_lead = bull_win and fb_sn == "52H↑" and not has_bear_onay and g_ok and not live_red_brake and not conf_dist and abv_vw and abv_f and abv_s and mtf_ok and skor >= 72 and bp_i >= 52 and not is_overext and not rr_bad and vwap_zr < 3.0
    mid_rally_ok = (not abv_s) and abv_f and (abv_vw or (poc_lvl is not None and close >= poc_lvl)) and (conf_accum or valid_bull_swp) and mtf_w >= 0 and skor >= 55 and rr_val >= 1.5 and not res_w and not is_overext

    def buy_gate(tgt, is_dip):
        if is_illiquid: return "Sığ Tahta · İzle"
        if vol_dead: return "Zayıf Hacim · İzle"
        if (not is_dip) and idx_crash_b: return "Endeks Baskısı · İzle"
        if is_dip: return "Dip · Temkinli ⚠" if idx_reg_br else "Dip Dönüş · Pilot"
        return "Temkinli Al ⚠" if idx_headw else tgt

    def sell_gate(sc_thr, in_prem):
        if in_prem:
            return "Satış Başladı" if (bear_win and (hard_sell_trig or not sup_w)) else "Kâr Al ⚠"
        if hard_sell_trig or not sup_w:
            return "Güçlü Satış" if (clr_d5 and vol_ok and skor <= sc_thr and bp_i <= 48) else "Satış Başladı"
        return "Nakitte Kal" if skor <= 32 else "Destek İzle"

    k_lbl = "Denge · Bekle"
    if z_ext:
        if conf_dist or valid_bear_swp or conf_is_red or live_red_brake or has_bear_onay or bnd_s_hit:
            k_lbl = "Kâr Al ⚠"
        elif is_52h_lead:
            k_lbl = buy_gate("Güçlü Alım" if (fb_fast and is_rs_lead and vol_ok) else "Alım Başladı", False)
        else:
            k_lbl = "Aşırı Primli · Tut"
    elif wait_only:
        k_lbl = "Nakitte Kal" if (w2_dir == -1 and skor <= 35) else ("Trend Güçlü · Tut" if (w2_dir == 1 and skor >= 70 and abv_s and mtf_ok) else "Onay Bekle")
    elif z_prem:
        if (has_bear_onay or (conf_dist and not has_bull_onay)) and not conf_absrb_bull and not live_grn_brake:
            k_lbl = sell_gate(44, True)
        elif bnd_s_hit and not has_bull_onay and not conf_absrb_bull and not live_grn_brake:
            k_lbl = "Kâr Al ⚠" if bnd_s_sn == "+2σ" else "Düzeltme · İzle"
        elif live_red_brake or conf_is_red:
            k_lbl = "Düzeltme · İzle"
        elif is_52h_lead:
            k_lbl = "Direnç · Bekle" if res_w else buy_gate("Güçlü Alım" if (fb_fast and is_rs_lead and vol_ok) else "Alım Başladı", False)
        elif vwap_zr < 1.5 and has_bull_onay and g_ok and not live_red_brake and not res_w and not rr_bad and skor >= 68 and abv_vw and abv_f and abv_s and mtf_ok and bp_i >= 52:
            k_lbl = "Uzamış · Bekle" if is_overext else buy_gate("Alım Başladı", False)
        elif skor >= 68 and abv_s and mtf_ok:
            k_lbl = "Trend Güçlü · Tut"
    elif z_dip:
        if (valid_bull_swp or ((has_bull_onay or bnd_b_hit) and conf_accum)) and g_ok and not live_red_brake:
            k_lbl = "Direnç · Bekle" if (res_w or rr_bad) else ("Uzamış · Bekle" if is_overext else buy_gate("Dip Dönüş · Pilot", True))
        elif (has_bear_onay or (conf_dist and not has_bull_onay)) and r_ok and not live_grn_brake and not conf_absrb_bull:
            k_lbl = sell_gate(38, False)
        elif conf_absrb_bull or (sup_w and g_ok and not live_red_brake and (confirm_rvol >= 1.2 or skor > 35)):
            k_lbl = "Destek İzle"
        else:
            k_lbl = "Nakitte Kal" if skor <= 35 else "Destek İzle"
    elif z_disc:
        if (has_bear_onay or (conf_dist and not has_bull_onay)) and r_ok and not live_grn_brake and not conf_absrb_bull:
            k_lbl = sell_gate(40, False)
        elif has_bull_onay and g_ok and not live_red_brake:
            if res_w or rr_bad: k_lbl = "Direnç · Bekle"
            elif is_overext: k_lbl = "Uzamış · Bekle"
            elif mtf_bear: k_lbl = "Tepki · İzle"
            elif (abv_f or abv_s) and (conf_accum or valid_bull_swp) and mtf_w >= 0 and skor >= 55 and bp_i >= 50 and rr_val >= 1.5:
                k_lbl = buy_gate("Temkinli Al ⚠", False)
            else: k_lbl = "Tepki · İzle"
        elif skor <= 35 and not abv_s:
            k_lbl = "Nakitte Kal"
        elif sup_w or conf_absrb_bull:
            k_lbl = "Destek İzle"
    else:
        if (has_bear_onay or (conf_dist and not has_bull_onay)) and r_ok and not live_grn_brake and not conf_absrb_bull:
            k_lbl = sell_gate(44, False)
        elif has_bull_onay and g_ok and not live_red_brake:
            if res_w or rr_bad: k_lbl = "Direnç · Bekle"
            elif is_overext: k_lbl = "Trend Güçlü · Tut" if (skor >= 70 and abv_f and abv_s) else "Uzamış · Bekle"
            elif mtf_bear: k_lbl = "Tepki · İzle"
            elif skor >= 72 and abv_vw and abv_f and abv_s and mtf_ok and bp_i >= 52 and clr_u5 and rr_ok_st:
                k_lbl = buy_gate("Güçlü Alım", False)
            elif skor >= 58 and abv_vw and abv_f and abv_s and mtf_w >= 0 and bp_i >= 50:
                k_lbl = buy_gate("Alım Başladı", False)
            elif mid_rally_ok:
                k_lbl = buy_gate("Temkinli Al ⚠", False)
            elif skor >= 68 and abv_s:
                k_lbl = "Trend Güçlü · Tut"
            else:
                k_lbl = "Tepki · İzle"
        elif skor >= 70 and abv_s and mtf_ok:
            k_lbl = "Düzeltme · İzle" if (live_red_brake or conf_is_red) else "Trend Güçlü · Tut"
        elif skor <= 35 and not abv_s:
            k_lbl = "Nakitte Kal"
        elif sup_w or conf_absrb_bull:
            k_lbl = "Destek İzle"

    d_sma50 = ((close - sma_fast) / sma_fast) * 100.0 if (sma_fast and sma_fast > 0) else None
    d_sma200 = ((close - sma_slow) / sma_slow) * 100.0 if (sma_slow and sma_slow > 0) else None
    res_dr = p_round(nr_res_d, 1) if nr_res_d < 1e9 else None
    sup_dr = p_round(nr_sup_d, 1) if nr_sup_d < 1e9 else None
    stp_dr = p_round(stop_pct, 1)
    yapi_t = "VCP Hazır" if vcp_valid else ("Uzamış ⚠" if is_overext else ("Aşırı Prim" if z_ext else ("Aşırı İsk." if z_dip else "Normal")))
    pos_t = "Zirve" if pos_52 >= 97 else ("Dip" if pos_52 <= 3 else f"%{int(p_round(pos_52, 0))}")
    vw_dir = "↗" if vwap_slp > 0.12 else ("↘" if vwap_slp < -0.12 else "→")
    vw_zg = "Zrv" if z_ext else ("Prm" if z_prem else ("Dip" if z_dip else ("İsk" if z_disc else "Mrk")))
    vw_t = f"{'+' if vwap_zr > 0 else ''}{vwap_zr:.1f}σ {vw_zg} {vw_dir}"
    rr_s = "Açık" if nr_res_d >= 1e9 else ("9.9+R" if rr_val >= 9.9 else f"{p_round(rr_val, 1):.1f}R")
    res_t = f"{nr_res_nm} +{res_dr:.1f}%" if res_dr is not None else "Açık Alan"
    sup_t = f"{nr_sup_nm} -{sup_dr:.1f}%" if sup_dr is not None else f"Stop -{stp_dr:.1f}%"
    rs_t = (f"{'12A' if is_m else '20B'}: {fmt_pct(sym_rs_chg)}") if eff_dxy else ("RS: -" if rs_comp is None else (("Lider " if is_rs_lead else ("Zayıf " if is_rs_weak else "Paralel ")) + fmt_pct(rs_comp)))
    rs_st = (1 if (sym_rs_chg is not None and sym_rs_chg >= 0) else (-1 if sym_rs_chg is not None else 0)) if eff_dxy else (1 if is_rs_lead else (-1 if is_rs_weak else 0))

    return {
        "p": p_round(close, 4 if close < 10 else 2), "chg": p_round(sym_bar_chg, 1), "chg12": p_round(sym_12m_chg, 1),
        "k": k_lbl, "sc": skor, "ony": ony_t, "ony_c": ony_c, "vol": vol_t, "vol_c": vol_c, "rvol": rvol_r,
        "s50": p_round(d_sma50, 1), "s200": p_round(d_sma200, 1),
        "liq": (fmt_usd(day_turn_usd) + ("⚠" if is_illiquid else "")) if day_turn_usd is not None else "-",
        "liq_v": int(day_turn_usd) if day_turn_usd is not None else 0, "illiq": is_illiquid,
        "yapi": yapi_t, "vcp": vcp_valid, "oext": is_overext,
        "sev": f"{n_abv}Ü/{n_blw}A · {pos_t}", "sev_w": 1 if w_abv > w_blw else (-1 if w_blw > w_abv else 0),
        "pos52": int(p_round(pos_52, 0)), "kon": kon_t, "vw": vw_t, "vw_z": vwap_zr,
        "mtf": f"1H{mtf_icon(mtf_w)} 1A{mtf_icon(mtf_m)}", "mtf_w": mtf_w, "mtf_m": mtf_m,
        "bp": bp_i, "sp": 100 - bp_i, "res": res_t, "res_d": res_dr,
        "sup": sup_t, "sup_d": sup_dr, "stp": stp_dr, "stp_a": stop_is_atr,
        "rr": rr_s, "rr_v": p_round(min(rr_val, 99.0), 1), "atr": p_round(atr_pct, 1),
        "rs": rs_t, "rs_st": rs_st, "rs_v": p_round(sym_rs_chg if eff_dxy else rs_comp, 1),
        "idx": meta["idx"], "idx_c": p_round(idx_b, 1), "idx_12": p_round(idx_12, 1), "idx_r": eff_idx_reg,
        "swp": 1 if valid_bull_swp else (-1 if valid_bear_swp else 0), "open": last_open,
    }

def main():
    catalog = build_catalog()
    print(f"Kurumsal Masa taramasi basliyor: {len(catalog)} varlik...")
    fx_rates = fetch_fx_usd_rates()
    bench_raw = download_batches(list(BENCHMARKS.values()), period="6y", batch_size=10)
    idx_data = {}
    for k, ytkr in BENCHMARKS.items():
        df_b = bench_raw.get(ytkr)
        if df_b is not None:
            idx_data[k] = {tf: calc_idx_pack(df_b, tf) for tf in ("1G", "1H", "1A")}

    asset_raw = download_batches([x["y"] for x in catalog], period="6y", batch_size=60)
    results = []
    for meta in catalog:
        df_d = asset_raw.get(meta["y"])
        if df_d is None:
            continue
        df_w = resample_ohlcv(df_d, "1H")
        df_m = resample_ohlcv(df_d, "1A")
        w_open = is_last_bar_open(df_w.index[-1], "1H", meta["tz"], meta["cls"]) if df_w is not None and len(df_w) > 0 else False
        m_open = is_last_bar_open(df_m.index[-1], "1A", meta["tz"], meta["cls"]) if df_m is not None and len(df_m) > 0 else False
        mtf_w = calc_mtf_core(df_w, 10, 40, 52, w_open)
        mtf_m = calc_mtf_core(df_m, 12, 36, 12, m_open)
        usd_rate = fx_rates.get(meta["c"], 1.0 if meta["c"] == "USD" else None)
        tfs = {}
        for tf in ("1G", "1H", "1A"):
            ip = idx_data.get(meta["idx"], {}).get(tf)
            res = analyze_tf(df_d, tf, meta, ip, usd_rate, mtf_w, mtf_m)
            if res is not None:
                tfs[tf] = res
        if tfs:
            results.append({"s": meta["s"], "y": meta["y"], "n": meta["n"], "m": meta["m"], "c": meta["c"], "tv": meta["tv"], "tf": tfs})

    now_utc = datetime.now(timezone.utc)
    now_tr = now_utc.astimezone(safe_tz("Europe/Istanbul"))
    payload = {
        "updated_utc": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "updated_tr": now_tr.strftime("%d.%m.%Y %H:%M TR"),
        "count": len(results),
        "indices": {k: {tf: {"c": p_round(v["c"], 2), "b": p_round(v["b_ch"], 1), "m12": p_round(v["m_ch"], 1), "r": v["reg"]} for tf, v in tmap.items() if v} for k, tmap in idx_data.items()},
        "assets": results,
    }
    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
    print(f"Tamamlandi: {len(results)} / {len(catalog)} varlik data.json dosyasina yazildi.")

if __name__ == "__main__":
    main()    
