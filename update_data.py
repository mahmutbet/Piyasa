#!/usr/bin/env python3
"""
GlobalPiyasa - Kurumsal Yapi & FRVP PRO [v3.1] Veri & Karar Motoru
Sifir tahmin, %100 gercek OHLCV + Hacim verisi (Yahoo Finance):
- 3 Bagimsiz Zaman Dilimi: 1G (3Y gunluk), 1H (haftalik resample), 1A (10Y aylik)
- Yapisal Havuzlar (Ust-Orta-Alt) + Akilli Flip + Guncel Acilislar
- Guncel Periyodik FRVP (POC / VAH / VAL - CME %70 Deger Alani)
- Welford VWAP (1G & 1H: 12A VWAP · 1A: 10Y VWAP, ±1σ / ±2σ)
- 52H Dip-Zirve Konumu + Gap Korumali (close > close[1]) 52H Alici/Satici
- 20 Bar RVOL (1A'da 12 Bar) + Sifir Repaint Hibrit Onay + 5 Bar Taze ⚡ Kilidi
- Bolgesel Endeks (1B / 12A) + 20B RS (Lider / Paralel / Zayif) + v3.1 Karar Motoru
"""

import json
import math
import time
from datetime import datetime, timezone, timedelta
import numpy as np
import pandas as pd
import yfinance as yf

# Piyasa Pusulasi Gostergeleri (Makro Nabiz)
COMPASS_SYMBOLS = [
    ("SPY", "S&P 500", "ABD Genis Piyasa"),
    ("QQQ", "NASDAQ 100", "ABD Teknoloji"),
    ("^VIX", "VIX", "Korku Endeksi"),
    ("XU100.IS", "BIST 100", "Borsa Istanbul"),
    ("GC=F", "ONS ALTIN", "Guvenli Liman"),
    ("DX-Y.NYB", "DXY", "Dolar Endeksi"),
]

# Evrensel RS & Benchmark Haritasi (Her piyasa kendi ana endeksiyle olculur)
BENCHMARK_MAP = {
    "US": ("SPY", "SPY"),
    "ETF": ("SPY", "SPY"),
    "CMD": ("SPY", "SPY"),
    "BIST": ("XU100.IS", "XU100"),
    "EU": ("^STOXX50E", "SX5E"),
    "ASIA": ("^N225", "N225"),
    "FX": ("DX-Y.NYB", "DXY"),
}

# Borsa Uzantisina Gore Yerel Endeks Haritasi
SUFFIX_BENCHMARK_MAP = {
    ".L": ("^FTSE", "UKX"),
    ".SW": ("^SSMI", "SMI"),
    ".HK": ("^HSI", "HSI"),
    ".TW": ("^TWII", "TWII"),
    ".KS": ("^KS11", "KS11"),
    ".NS": ("^NSEI", "NIFTY"),
    ".AX": ("^AXJO", "ASX"),
}

# Piyasa bazli gunluk kapanis UTC saatleri (canli mum / sifir repaint tespiti icin)
MARKET_CLOSE_UTC = {
    "ASIA": 9,
    "BIST": 16,
    "EU": 17,
    "US": 21,
    "ETF": 21,
    "CMD": 22,
    "FX": 22,
}

# (Yahoo Sembol, Ekranda Gorunen Sembol, Ad, Sektor, Piyasa, Para Birimi, TradingView Sembol)
ASSETS = [
    # ==================== ABD (US - 100 DEV HISSE) ====================
    ("AAPL", "AAPL", "Apple Inc.", "Teknoloji", "US", "$", "NASDAQ:AAPL"),
    ("MSFT", "MSFT", "Microsoft Corp.", "Teknoloji", "US", "$", "NASDAQ:MSFT"),
    ("NVDA", "NVDA", "NVIDIA Corp.", "Yari Iletken", "US", "$", "NASDAQ:NVDA"),
    ("AMZN", "AMZN", "Amazon.com Inc.", "E-Ticaret", "US", "$", "NASDAQ:AMZN"),
    ("GOOGL", "GOOGL", "Alphabet Inc.", "Teknoloji", "US", "$", "NASDAQ:GOOGL"),
    ("META", "META", "Meta Platforms", "Sosyal Medya", "US", "$", "NASDAQ:META"),
    ("TSLA", "TSLA", "Tesla Inc.", "Otomotiv", "US", "$", "NASDAQ:TSLA"),
    ("AVGO", "AVGO", "Broadcom Inc.", "Yari Iletken", "US", "$", "NASDAQ:AVGO"),
    ("BRK-B", "BRK.B", "Berkshire Hathaway", "Holding", "US", "$", "NYSE:BRK.B"),
    ("LLY", "LLY", "Eli Lilly and Co.", "Saglik", "US", "$", "NYSE:LLY"),
    ("JPM", "JPM", "JPMorgan Chase", "Bankacilik", "US", "$", "NYSE:JPM"),
    ("V", "V", "Visa Inc.", "Finans", "US", "$", "NYSE:V"),
    ("MA", "MA", "Mastercard Inc.", "Finans", "US", "$", "NYSE:MA"),
    ("WMT", "WMT", "Walmart Inc.", "Perakende", "US", "$", "NYSE:WMT"),
    ("XOM", "XOM", "Exxon Mobil", "Enerji", "US", "$", "NYSE:XOM"),
    ("UNH", "UNH", "UnitedHealth Group", "Saglik", "US", "$", "NYSE:UNH"),
    ("COST", "COST", "Costco Wholesale", "Perakende", "US", "$", "NASDAQ:COST"),
    ("ORCL", "ORCL", "Oracle Corp.", "Yazilim", "US", "$", "NYSE:ORCL"),
    ("NFLX", "NFLX", "Netflix Inc.", "Medya", "US", "$", "NASDAQ:NFLX"),
    ("HD", "HD", "Home Depot", "Perakende", "US", "$", "NYSE:HD"),
    ("PG", "PG", "Procter & Gamble", "Tuketim", "US", "$", "NYSE:PG"),
    ("JNJ", "JNJ", "Johnson & Johnson", "Saglik", "US", "$", "NYSE:JNJ"),
    ("ABBV", "ABBV", "AbbVie Inc.", "Saglik", "US", "$", "NYSE:ABBV"),
    ("BAC", "BAC", "Bank of America", "Bankacilik", "US", "$", "NYSE:BAC"),
    ("KO", "KO", "Coca-Cola Co.", "Icecek", "US", "$", "NYSE:KO"),
    ("PEP", "PEP", "PepsiCo Inc.", "Icecek", "US", "$", "NASDAQ:PEP"),
    ("CRM", "CRM", "Salesforce Inc.", "Yazilim", "US", "$", "NYSE:CRM"),
    ("AMD", "AMD", "Advanced Micro Devices", "Yari Iletken", "US", "$", "NASDAQ:AMD"),
    ("CVX", "CVX", "Chevron Corp.", "Enerji", "US", "$", "NYSE:CVX"),
    ("TMUS", "TMUS", "T-Mobile US", "Telekom", "US", "$", "NASDAQ:TMUS"),
    ("CSCO", "CSCO", "Cisco Systems", "Ag Teknolojisi", "US", "$", "NASDAQ:CSCO"),
    ("MCD", "MCD", "McDonald's Corp.", "Gida", "US", "$", "NYSE:MCD"),
    ("ADBE", "ADBE", "Adobe Inc.", "Yazilim", "US", "$", "NASDAQ:ADBE"),
    ("WFC", "WFC", "Wells Fargo", "Bankacilik", "US", "$", "NYSE:WFC"),
    ("LIN", "LIN", "Linde plc", "Kimya", "US", "$", "NASDAQ:LIN"),
    ("QCOM", "QCOM", "Qualcomm Inc.", "Yari Iletken", "US", "$", "NASDAQ:QCOM"),
    ("TXN", "TXN", "Texas Instruments", "Yari Iletken", "US", "$", "NASDAQ:TXN"),
    ("IBM", "IBM", "IBM Corp.", "Teknoloji", "US", "$", "NYSE:IBM"),
    ("GE", "GE", "GE Aerospace", "Havacilik", "US", "$", "NYSE:GE"),
    ("CAT", "CAT", "Caterpillar Inc.", "Sanayi", "US", "$", "NYSE:CAT"),
    ("GS", "GS", "Goldman Sachs", "Finans", "US", "$", "NYSE:GS"),
    ("MS", "MS", "Morgan Stanley", "Finans", "US", "$", "NYSE:MS"),
    ("DIS", "DIS", "Walt Disney Co.", "Medya", "US", "$", "NYSE:DIS"),
    ("INTC", "INTC", "Intel Corp.", "Yari Iletken", "US", "$", "NASDAQ:INTC"),
    ("UBER", "UBER", "Uber Technologies", "Ulasim", "US", "$", "NYSE:UBER"),
    ("PLTR", "PLTR", "Palantir Technologies", "Yapay Zeka", "US", "$", "NASDAQ:PLTR"),
    ("NOW", "NOW", "ServiceNow Inc.", "Yazilim", "US", "$", "NYSE:NOW"),
    ("ISRG", "ISRG", "Intuitive Surgical", "Medikal", "US", "$", "NASDAQ:ISRG"),
    ("BKNG", "BKNG", "Booking Holdings", "Turizm", "US", "$", "NASDAQ:BKNG"),
    ("BA", "BA", "Boeing Co.", "Havacilik", "US", "$", "NYSE:BA"),
    ("NKE", "NKE", "Nike Inc.", "Giyim", "US", "$", "NYSE:NKE"),
    ("SBUX", "SBUX", "Starbucks Corp.", "Gida", "US", "$", "NASDAQ:SBUX"),
    ("PYPL", "PYPL", "PayPal Holdings", "Fintek", "US", "$", "NASDAQ:PYPL"),
    ("COIN", "COIN", "Coinbase Global", "Kripto Borsa", "US", "$", "NASDAQ:COIN"),
    ("MSTR", "MSTR", "MicroStrategy", "Yazilim / BTC", "US", "$", "NASDAQ:MSTR"),
    ("MU", "MU", "Micron Technology", "Yari Iletken", "US", "$", "NASDAQ:MU"),
    ("ARM", "ARM", "Arm Holdings", "Yari Iletken", "US", "$", "NASDAQ:ARM"),
    ("PANW", "PANW", "Palo Alto Networks", "Siber Guvenlik", "US", "$", "NASDAQ:PANW"),
    ("CRWD", "CRWD", "CrowdStrike", "Siber Guvenlik", "US", "$", "NASDAQ:CRWD"),
    ("ABNB", "ABNB", "Airbnb Inc.", "Turizm", "US", "$", "NASDAQ:ABNB"),
    ("SHOP", "SHOP", "Shopify Inc.", "E-Ticaret", "US", "$", "NASDAQ:SHOP"),
    ("LMT", "LMT", "Lockheed Martin", "Savunma", "US", "$", "NYSE:LMT"),
    ("RTX", "RTX", "RTX Corp.", "Savunma", "US", "$", "NYSE:RTX"),
    ("PFE", "PFE", "Pfizer Inc.", "Saglik", "US", "$", "NYSE:PFE"),
    ("F", "F", "Ford Motor Co.", "Otomotiv", "US", "$", "NYSE:F"),
    ("AMAT", "AMAT", "Applied Materials", "Yari Iletken", "US", "$", "NASDAQ:AMAT"),
    ("LRCX", "LRCX", "Lam Research", "Yari Iletken", "US", "$", "NASDAQ:LRCX"),
    ("KLAC", "KLAC", "KLA Corporation", "Yari Iletken", "US", "$", "NASDAQ:KLAC"),
    ("SNPS", "SNPS", "Synopsys Inc.", "Yazilim", "US", "$", "NASDAQ:SNPS"),
    ("CDNS", "CDNS", "Cadence Design", "Yazilim", "US", "$", "NASDAQ:CDNS"),
    ("BLK", "BLK", "BlackRock Inc.", "Finans", "US", "$", "NYSE:BLK"),
    ("SPGI", "SPGI", "S&P Global Inc.", "Finans", "US", "$", "NYSE:SPGI"),
    ("AXP", "AXP", "American Express", "Finans", "US", "$", "NYSE:AXP"),
    ("SCHW", "SCHW", "Charles Schwab", "Finans", "US", "$", "NYSE:SCHW"),
    ("C", "C", "Citigroup Inc.", "Bankacilik", "US", "$", "NYSE:C"),
    ("HON", "HON", "Honeywell Intl.", "Sanayi", "US", "$", "NASDAQ:HON"),
    ("UNP", "UNP", "Union Pacific", "Lojistik", "US", "$", "NYSE:UNP"),
    ("DE", "DE", "Deere & Company", "Tarim / Sanayi", "US", "$", "NYSE:DE"),
    ("COP", "COP", "ConocoPhillips", "Enerji", "US", "$", "NYSE:COP"),
    ("SLB", "SLB", "SLB (Schlumberger)", "Enerji", "US", "$", "NYSE:SLB"),
    ("LOW", "LOW", "Lowe's Companies", "Perakende", "US", "$", "NYSE:LOW"),
    ("TJX", "TJX", "TJX Companies", "Perakende", "US", "$", "NYSE:TJX"),
    ("TGT", "TGT", "Target Corporation", "Perakende", "US", "$", "NYSE:TGT"),
    ("NEE", "NEE", "NextEra Energy", "Enerji", "US", "$", "NYSE:NEE"),
    ("SO", "SO", "Southern Company", "Enerji", "US", "$", "NYSE:SO"),
    ("AMT", "AMT", "American Tower", "GYO / Altyapi", "US", "$", "NYSE:AMT"),
    ("PLD", "PLD", "Prologis Inc.", "GYO / Lojistik", "US", "$", "NYSE:PLD"),
    ("GILD", "GILD", "Gilead Sciences", "Saglik", "US", "$", "NASDAQ:GILD"),
    ("REGN", "REGN", "Regeneron Pharma", "Saglik", "US", "$", "NASDAQ:REGN"),
    ("VRTX", "VRTX", "Vertex Pharma", "Saglik", "US", "$", "NASDAQ:VRTX"),
    ("SYK", "SYK", "Stryker Corp.", "Medikal", "US", "$", "NYSE:SYK"),
    ("BMY", "BMY", "Bristol-Myers Squibb", "Saglik", "US", "$", "NYSE:BMY"),
    ("PM", "PM", "Philip Morris Intl.", "Tuketim", "US", "$", "NYSE:PM"),
    ("T", "T", "AT&T Inc.", "Telekom", "US", "$", "NYSE:T"),
    ("VZ", "VZ", "Verizon Comm.", "Telekom", "US", "$", "NYSE:VZ"),
    ("NDAQ", "NDAQ", "Nasdaq Inc.", "Finans / Borsa", "US", "$", "NASDAQ:NDAQ"),
    ("SNDK", "SNDK", "Sandisk Corp.", "Yari Iletken", "US", "$", "NASDAQ:SNDK"),
    ("SPCX", "SPCX", "Space Exploration Tech.", "Uzay / Havacilik", "US", "$", "NASDAQ:SPCX"),
    ("IONQ", "IONQ", "IonQ Inc.", "Kuantum Tek.", "US", "$", "NYSE:IONQ"),
    ("NGS", "NGS", "Natural Gas Services", "Enerji", "US", "$", "NYSE:NGS"),

    # ==================== FON / ETF (ABD & AVRUPA - 25 FON) ====================
    ("SPY", "SPY", "SPDR S&P 500 ETF", "ABD Endeks", "ETF", "$", "AMEX:SPY"),
    ("VOO", "VOO", "Vanguard S&P 500 ETF", "ABD Endeks", "ETF", "$", "AMEX:VOO"),
    ("QQQM", "QQQM", "Invesco NASDAQ 100 ETF", "ABD Teknoloji", "ETF", "$", "NASDAQ:QQQM"),
    ("DIA", "DIA", "SPDR Dow Jones ETF", "ABD Endeks", "ETF", "$", "AMEX:DIA"),
    ("SCHD", "SCHD", "Schwab US Dividend ETF", "ABD Temettu", "ETF", "$", "AMEX:SCHD"),
    ("SPMO", "SPMO", "Invesco S&P 500 Momentum", "ABD Momentum", "ETF", "$", "AMEX:SPMO"),
    ("GLD", "GLD", "SPDR Gold Shares", "Altin ETF", "ETF", "$", "AMEX:GLD"),
    ("QQQ", "QQQ", "Invesco QQQ Trust", "ABD Teknoloji", "ETF", "$", "NASDAQ:QQQ"),
    ("SMH", "SMH", "VanEck Semiconductor ETF", "Yari Iletken", "ETF", "$", "NASDAQ:SMH"),
    ("SOXX", "SOXX", "iShares Semiconductor", "Yari Iletken", "ETF", "$", "NASDAQ:SOXX"),
    ("IWM", "IWM", "iShares Russell 2000", "ABD Kucuk Olcek", "ETF", "$", "AMEX:IWM"),
    ("TLT", "TLT", "iShares 20+ Yr Treasury", "ABD Tahvil", "ETF", "$", "NASDAQ:TLT"),
    ("XLK", "XLK", "Technology Select SPDR", "ABD Teknoloji", "ETF", "$", "AMEX:XLK"),
    ("XLF", "XLF", "Financial Select SPDR", "ABD Finans", "ETF", "$", "AMEX:XLF"),
    ("XLE", "XLE", "Energy Select SPDR", "ABD Enerji", "ETF", "$", "AMEX:XLE"),
    ("XLV", "XLV", "Health Care Select SPDR", "ABD Saglik", "ETF", "$", "AMEX:XLV"),
    ("SLV", "SLV", "iShares Silver Trust", "Gumus ETF", "ETF", "$", "AMEX:SLV"),
    ("VGK", "VGK", "Vanguard FTSE Europe ETF", "Avrupa Endeks", "ETF", "$", "AMEX:VGK"),
    ("EZU", "EZU", "iShares MSCI Eurozone", "Euro Bolgesi", "ETF", "$", "AMEX:EZU"),
    ("FEZ", "FEZ", "SPDR EURO STOXX 50", "Avrupa Devleri", "ETF", "$", "AMEX:FEZ"),
    ("VWCE.DE", "VWCE", "Vanguard FTSE All-World", "Avrupa / Global", "ETF", "€", "XETR:VWCE"),
    ("EUNL.DE", "EUNL", "iShares Core MSCI World", "Avrupa / Global", "ETF", "€", "XETR:EUNL"),
    ("EXS1.DE", "EXS1", "iShares Core DAX ETF", "Almanya DAX", "ETF", "€", "XETR:EXS1"),
    ("SXRV.DE", "SXRV", "iShares NASDAQ 100 EU", "Avrupa / Nasdaq", "ETF", "€", "XETR:SXRV"),
    ("SXR8.DE", "SXR8", "iShares Core S&P 500 EU", "Avrupa / S&P500", "ETF", "€", "XETR:SXR8"),

    # ==================== BIST 100 (TURKIYE - 95 HISSE) ====================
    ("THYAO.IS", "THYAO", "Turk Hava Yollari", "Havacilik", "BIST", "₺", "BIST:THYAO"),
    ("ASELS.IS", "ASELS", "Aselsan", "Savunma", "BIST", "₺", "BIST:ASELS"),
    ("GARAN.IS", "GARAN", "Garanti BBVA", "Bankacilik", "BIST", "₺", "BIST:GARAN"),
    ("AKBNK.IS", "AKBNK", "Akbank", "Bankacilik", "BIST", "₺", "BIST:AKBNK"),
    ("ISCTR.IS", "ISCTR", "Is Bankasi (C)", "Bankacilik", "BIST", "₺", "BIST:ISCTR"),
    ("YKBNK.IS", "YKBNK", "Yapi Kredi", "Bankacilik", "BIST", "₺", "BIST:YKBNK"),
    ("KCHOL.IS", "KCHOL", "Koc Holding", "Holding", "BIST", "₺", "BIST:KCHOL"),
    ("SAHOL.IS", "SAHOL", "Sabanci Holding", "Holding", "BIST", "₺", "BIST:SAHOL"),
    ("TUPRS.IS", "TUPRS", "Tupras", "Enerji", "BIST", "₺", "BIST:TUPRS"),
    ("BIMAS.IS", "BIMAS", "BIM Magazalar", "Perakende", "BIST", "₺", "BIST:BIMAS"),
    ("EREGL.IS", "EREGL", "Erdemir", "Demir Celik", "BIST", "₺", "BIST:EREGL"),
    ("SISE.IS", "SISE", "Sisecam", "Cam / Sanayi", "BIST", "₺", "BIST:SISE"),
    ("FROTO.IS", "FROTO", "Ford Otosan", "Otomotiv", "BIST", "₺", "BIST:FROTO"),
    ("TOASO.IS", "TOASO", "Tofas Oto", "Otomotiv", "BIST", "₺", "BIST:TOASO"),
    ("TCELL.IS", "TCELL", "Turkcell", "Telekom", "BIST", "₺", "BIST:TCELL"),
    ("TTKOM.IS", "TTKOM", "Turk Telekom", "Telekom", "BIST", "₺", "BIST:TTKOM"),
    ("ENKAI.IS", "ENKAI", "Enka Insaat", "Insaat", "BIST", "₺", "BIST:ENKAI"),
    ("PGSUS.IS", "PGSUS", "Pegasus", "Havacilik", "BIST", "₺", "BIST:PGSUS"),
    ("MGROS.IS", "MGROS", "Migros", "Perakende", "BIST", "₺", "BIST:MGROS"),
    ("AEFES.IS", "AEFES", "Anadolu Efes", "Icecek", "BIST", "₺", "BIST:AEFES"),
    ("ARCLK.IS", "ARCLK", "Arcelik", "Beyaz Esya", "BIST", "₺", "BIST:ARCLK"),
    ("ASTOR.IS", "ASTOR", "Astor Enerji", "Enerji", "BIST", "₺", "BIST:ASTOR"),
    ("EKGYO.IS", "EKGYO", "Emlak Konut GYO", "GYO", "BIST", "₺", "BIST:EKGYO"),
    ("GUBRF.IS", "GUBRF", "Gubre Fabrikalari", "Kimya", "BIST", "₺", "BIST:GUBRF"),
    ("HEKTS.IS", "HEKTS", "Hektas", "Tarim Kimya", "BIST", "₺", "BIST:HEKTS"),
    ("SASA.IS", "SASA", "Sasa Polyester", "Kimya", "BIST", "₺", "BIST:SASA"),
    ("PETKM.IS", "PETKM", "Petkim", "Petrokimya", "BIST", "₺", "BIST:PETKM"),
    ("KOZAL.IS", "KOZAL", "Koza Altin", "Madencilik", "BIST", "₺", "BIST:KOZAL"),
    ("KOZAA.IS", "KOZAA", "Koza Anadolu Metal", "Madencilik", "BIST", "₺", "BIST:KOZAA"),
    ("KRDMD.IS", "KRDMD", "Kardemir (D)", "Demir Celik", "BIST", "₺", "BIST:KRDMD"),
    ("TAVHL.IS", "TAVHL", "TAV Havalimanlari", "Havacilik", "BIST", "₺", "BIST:TAVHL"),
    ("DOAS.IS", "DOAS", "Dogus Otomotiv", "Otomotiv", "BIST", "₺", "BIST:DOAS"),
    ("TTRAK.IS", "TTRAK", "Turk Traktor", "Otomotiv", "BIST", "₺", "BIST:TTRAK"),
    ("ULKER.IS", "ULKER", "Ulker Biskuvi", "Gida", "BIST", "₺", "BIST:ULKER"),
    ("VESTL.IS", "VESTL", "Vestel", "Elektronik", "BIST", "₺", "BIST:VESTL"),
    ("ZOREN.IS", "ZOREN", "Zorlu Enerji", "Enerji", "BIST", "₺", "BIST:ZOREN"),
    ("ODAS.IS", "ODAS", "Odas Elektrik", "Enerji", "BIST", "₺", "BIST:ODAS"),
    ("ALARK.IS", "ALARK", "Alarko Holding", "Holding", "BIST", "₺", "BIST:ALARK"),
    ("BRSAN.IS", "BRSAN", "Borusan Boru", "Sanayi", "BIST", "₺", "BIST:BRSAN"),
    ("CCOLA.IS", "CCOLA", "Coca-Cola Icecek", "Icecek", "BIST", "₺", "BIST:CCOLA"),
    ("CIMSA.IS", "CIMSA", "Cimsa", "Cimento", "BIST", "₺", "BIST:CIMSA"),
    ("DOHOL.IS", "DOHOL", "Dogan Holding", "Holding", "BIST", "₺", "BIST:DOHOL"),
    ("EGEEN.IS", "EGEEN", "Ege Endustri", "Otomotiv Yan", "BIST", "₺", "BIST:EGEEN"),
    ("ENJSA.IS", "ENJSA", "Enerjisa", "Enerji", "BIST", "₺", "BIST:ENJSA"),
    ("GESAN.IS", "GESAN", "Girisim Elektrik", "Enerji", "BIST", "₺", "BIST:GESAN"),
    ("HALKB.IS", "HALKB", "Halkbank", "Bankacilik", "BIST", "₺", "BIST:HALKB"),
    ("VAKBN.IS", "VAKBN", "Vakifbank", "Bankacilik", "BIST", "₺", "BIST:VAKBN"),
    ("TSKB.IS", "TSKB", "TSKB", "Bankacilik", "BIST", "₺", "BIST:TSKB"),
    ("ISMEN.IS", "ISMEN", "Is Yatirim", "Finans", "BIST", "₺", "BIST:ISMEN"),
    ("KONTR.IS", "KONTR", "Kontrolmatik", "Teknoloji", "BIST", "₺", "BIST:KONTR"),
    ("KCAER.IS", "KCAER", "Kocaer Celik", "Demir Celik", "BIST", "₺", "BIST:KCAER"),
    ("MAVI.IS", "MAVI", "Mavi Giyim", "Perakende", "BIST", "₺", "BIST:MAVI"),
    ("MIATK.IS", "MIATK", "MIA Teknoloji", "Yazilim", "BIST", "₺", "BIST:MIATK"),
    ("OYAKC.IS", "OYAKC", "Oyak Cimento", "Cimento", "BIST", "₺", "BIST:OYAKC"),
    ("OTKAR.IS", "OTKAR", "Otokar", "Savunma / Oto", "BIST", "₺", "BIST:OTKAR"),
    ("SKBNK.IS", "SKBNK", "Sekerbank", "Bankacilik", "BIST", "₺", "BIST:SKBNK"),
    ("SOKM.IS", "SOKM", "Sok Marketler", "Perakende", "BIST", "₺", "BIST:SOKM"),
    ("TKFEN.IS", "TKFEN", "Tekfen Holding", "Holding", "BIST", "₺", "BIST:TKFEN"),
    ("TURSG.IS", "TURSG", "Turkiye Sigorta", "Sigorta", "BIST", "₺", "BIST:TURSG"),
    ("YEOTK.IS", "YEOTK", "YEO Teknoloji", "Enerji Tek.", "BIST", "₺", "BIST:YEOTK"),
    ("AGHOL.IS", "AGHOL", "Anadolu Grubu Hol.", "Holding", "BIST", "₺", "BIST:AGHOL"),
    ("AKSA.IS", "AKSA", "Aksa Akrilik", "Kimya", "BIST", "₺", "BIST:AKSA"),
    ("AKSEN.IS", "AKSEN", "Aksa Enerji", "Enerji", "BIST", "₺", "BIST:AKSEN"),
    ("BERA.IS", "BERA", "Bera Holding", "Holding", "BIST", "₺", "BIST:BERA"),
    ("BTCIM.IS", "BTCIM", "Baticim", "Cimento", "BIST", "₺", "BIST:BTCIM"),
    ("CWENE.IS", "CWENE", "CW Enerji", "Gunes Enerjisi", "BIST", "₺", "BIST:CWENE"),
    ("EUPWR.IS", "EUPWR", "Europower Enerji", "Enerji", "BIST", "₺", "BIST:EUPWR"),
    ("SMRTG.IS", "SMRTG", "Smart Gunes", "Gunes Enerjisi", "BIST", "₺", "BIST:SMRTG"),
    ("TABGD.IS", "TABGD", "TAB Gida", "Gida", "BIST", "₺", "BIST:TABGD"),
    ("ANHYT.IS", "ANHYT", "Anadolu Hayat", "Sigorta", "BIST", "₺", "BIST:ANHYT"),
    ("CLEBI.IS", "CLEBI", "Celebi Hava", "Havacilik", "BIST", "₺", "BIST:CLEBI"),
    ("ALFAS.IS", "ALFAS", "Alfa Solar", "Gunes Enerjisi", "BIST", "₺", "BIST:ALFAS"),
    ("REEDR.IS", "REEDR", "Reeder Teknoloji", "Teknoloji", "BIST", "₺", "BIST:REEDR"),
    ("SDTTR.IS", "SDTTR", "SDT Uzay Savunma", "Savunma", "BIST", "₺", "BIST:SDTTR"),
    ("MPARK.IS", "MPARK", "MLP Saglik", "Saglik", "BIST", "₺", "BIST:MPARK"),
    ("ANSGR.IS", "ANSGR", "Anadolu Sigorta", "Sigorta", "BIST", "₺", "BIST:ANSGR"),
    ("AGESA.IS", "AGESA", "AgeSA Hayat", "Sigorta", "BIST", "₺", "BIST:AGESA"),
    ("AKFYE.IS", "AKFYE", "Akfen Yenilenebilir", "Enerji", "BIST", "₺", "BIST:AKFYE"),
    ("BIOEN.IS", "BIOEN", "Biotrend Enerji", "Enerji", "BIST", "₺", "BIST:BIOEN"),
    ("BRYAT.IS", "BRYAT", "Borusan Yatirim", "Holding", "BIST", "₺", "BIST:BRYAT"),
    ("BUCIM.IS", "BUCIM", "Bursa Cimento", "Cimento", "BIST", "₺", "BIST:BUCIM"),
    ("CANTE.IS", "CANTE", "Can2 Termik", "Enerji", "BIST", "₺", "BIST:CANTE"),
    ("ECILC.IS", "ECILC", "Eczacibasi Ilac", "Saglik", "BIST", "₺", "BIST:ECILC"),
    ("ENERY.IS", "ENERY", "Enerya Enerji", "Enerji", "BIST", "₺", "BIST:ENERY"),
    ("EUREN.IS", "EUREN", "Europen Endustri", "Sanayi", "BIST", "₺", "BIST:EUREN"),
    ("GLYHO.IS", "GLYHO", "Global Yatirim Hol.", "Holding", "BIST", "₺", "BIST:GLYHO"),
    ("ISGYO.IS", "ISGYO", "Is GYO", "GYO", "BIST", "₺", "BIST:ISGYO"),
    ("KARSN.IS", "KARSN", "Karsan Otomotiv", "Otomotiv", "BIST", "₺", "BIST:KARSN"),
    ("KAYSE.IS", "KAYSE", "Kayseri Seker", "Gida", "BIST", "₺", "BIST:KAYSE"),
    ("KLSER.IS", "KLSER", "Kaleseramik", "Insaat Malz.", "BIST", "₺", "BIST:KLSER"),
    ("LOGO.IS", "LOGO", "Logo Yazilim", "Yazilim", "BIST", "₺", "BIST:LOGO"),
    ("NTHOL.IS", "NTHOL", "Net Holding", "Turizm / Hol.", "BIST", "₺", "BIST:NTHOL"),
    ("QUAGR.IS", "QUAGR", "QUA Granite", "Insaat Malz.", "BIST", "₺", "BIST:QUAGR"),
    ("SELEC.IS", "SELEC", "Selcuk Ecza", "Saglik", "BIST", "₺", "BIST:SELEC"),
    ("TRGYO.IS", "TRGYO", "Torunlar GYO", "GYO", "BIST", "₺", "BIST:TRGYO"),

    # ==================== PARITE (FOREX - 20 PARITE) ====================
    ("EURUSD=X", "EUR/USD", "Euro / ABD Dolari", "Major Parite", "FX", "", "FX:EURUSD"),
    ("GBPUSD=X", "GBP/USD", "Sterlin / ABD Dolari", "Major Parite", "FX", "", "FX:GBPUSD"),
    ("USDJPY=X", "USD/JPY", "ABD Dolari / Yen", "Major Parite", "FX", "", "FX:USDJPY"),
    ("USDCHF=X", "USD/CHF", "ABD Dolari / Frank", "Major Parite", "FX", "", "FX:USDCHF"),
    ("AUDUSD=X", "AUD/USD", "Avustralya D. / USD", "Major Parite", "FX", "", "FX:AUDUSD"),
    ("USDCAD=X", "USD/CAD", "ABD Dolari / Kanada D.", "Major Parite", "FX", "", "FX:USDCAD"),
    ("NZDUSD=X", "NZD/USD", "Yeni Zelanda D. / USD", "Major Parite", "FX", "", "FX:NZDUSD"),
    ("USDTRY=X", "USD/TRY", "ABD Dolari / Turk Lirasi", "TRY Parite", "FX", "₺", "FX:USDTRY"),
    ("EURTRY=X", "EUR/TRY", "Euro / Turk Lirasi", "TRY Parite", "FX", "₺", "FX:EURTRY"),
    ("GBPTRY=X", "GBP/TRY", "Sterlin / Turk Lirasi", "TRY Parite", "FX", "₺", "FX:GBPTRY"),
    ("CHFTRY=X", "CHF/TRY", "Isvicre Frangi / TL", "TRY Parite", "FX", "₺", "FX:CHFTRY"),
    ("EURGBP=X", "EUR/GBP", "Euro / Sterlin", "Capraz Parite", "FX", "", "FX:EURGBP"),
    ("EURJPY=X", "EUR/JPY", "Euro / Japon Yeni", "Capraz Parite", "FX", "", "FX:EURJPY"),
    ("GBPJPY=X", "GBP/JPY", "Sterlin / Japon Yeni", "Capraz Parite", "FX", "", "FX:GBPJPY"),
    ("EURCHF=X", "EUR/CHF", "Euro / Isvicre Frangi", "Capraz Parite", "FX", "", "FX:EURCHF"),
    ("AUDJPY=X", "AUD/JPY", "Avustralya D. / Yen", "Capraz Parite", "FX", "", "FX:AUDJPY"),
    ("CADJPY=X", "CAD/JPY", "Kanada D. / Yen", "Capraz Parite", "FX", "", "FX:CADJPY"),
    ("EURAUD=X", "EUR/AUD", "Euro / Avustralya D.", "Capraz Parite", "FX", "", "FX:EURAUD"),
    ("USDCNY=X", "USD/CNY", "ABD Dolari / Cin Yuani", "Asya Parite", "FX", "", "FX:USDCNH"),
    ("DX-Y.NYB", "DXY", "ABD Dolar Endeksi", "Endeks", "FX", "", "TVC:DXY"),

    # ==================== EMTIA (COMMODITIES - 15 EMTIA) ====================
    ("GC=F", "XAU/USD", "Ons Altin (Vadeli)", "Degerli Metal", "CMD", "$", "OANDA:XAUUSD"),
    ("SI=F", "XAG/USD", "Ons Gumus (Vadeli)", "Degerli Metal", "CMD", "$", "OANDA:XAGUSD"),
    ("PL=F", "PLATIN", "Ons Platin", "Degerli Metal", "CMD", "$", "TVC:PLATINUM"),
    ("PA=F", "PALADYUM", "Ons Paladyum", "Degerli Metal", "CMD", "$", "TVC:PALLADIUM"),
    ("HG=F", "BAKIR", "Bakir (Copper)", "Sanayi Metali", "CMD", "$", "COMEX:HG1!"),
    ("CL=F", "WTI", "WTI Ham Petrol", "Enerji", "CMD", "$", "TVC:USOIL"),
    ("BZ=F", "BRENT", "Brent Petrol", "Enerji", "CMD", "$", "TVC:UKOIL"),
    ("NG=F", "DOGALGAZ", "Dogalgaz (Natural Gas)", "Enerji", "CMD", "$", "NYMEX:NG1!"),
    ("ZW=F", "BUGDAY", "Bugday (Wheat)", "Tarim", "CMD", "$", "CBOT:ZW1!"),
    ("ZC=F", "MISIR", "Misir (Corn)", "Tarim", "CMD", "$", "CBOT:ZC1!"),
    ("ZS=F", "SOYA", "Soya Fasulyesi", "Tarim", "CMD", "$", "CBOT:ZS1!"),
    ("KC=F", "KAHVE", "Kahve (Coffee)", "Tarim", "CMD", "$", "ICEUS:KC1!"),
    ("SB=F", "SEKER", "Seker (Sugar)", "Tarim", "CMD", "$", "ICEUS:SB1!"),
    ("CC=F", "KAKAO", "Kakao (Cocoa)", "Tarim", "CMD", "$", "ICEUS:CC1!"),
    ("CT=F", "PAMUK", "Pamuk (Cotton)", "Tarim", "CMD", "$", "ICEUS:CT1!"),

    # ==================== AVRUPA (EUROPE - 50 DEV HISSE) ====================
    ("ASML.AS", "ASML", "ASML Holding", "Yari Iletken", "EU", "€", "EURONEXT:ASML"),
    ("SAP.DE", "SAP", "SAP SE", "Yazilim", "EU", "€", "XETR:SAP"),
    ("MC.PA", "MC", "LVMH Moet Hennessy", "Luks Tuketim", "EU", "€", "EURONEXT:MC"),
    ("NOVO-B.CO", "NOVO-B", "Novo Nordisk", "Saglik", "EU", "kr", "OMXCOP:NOVO_B"),
    ("NESN.SW", "NESN", "Nestle S.A.", "Gida", "EU", "CHF ", "SIX:NESN"),
    ("ROG.SW", "ROG", "Roche Holding", "Saglik", "EU", "CHF ", "SIX:ROG"),
    ("NOVN.SW", "NOVN", "Novartis AG", "Saglik", "EU", "CHF ", "SIX:NOVN"),
    ("OR.PA", "OR", "L'Oreal S.A.", "Kozmetik", "EU", "€", "EURONEXT:OR"),
    ("RMS.PA", "RMS", "Hermes International", "Luks Tuketim", "EU", "€", "EURONEXT:RMS"),
    ("SIE.DE", "SIE", "Siemens AG", "Sanayi", "EU", "€", "XETR:SIE"),
    ("ALV.DE", "ALV", "Allianz SE", "Sigorta", "EU", "€", "XETR:ALV"),
    ("DTE.DE", "DTE", "Deutsche Telekom", "Telekom", "EU", "€", "XETR:DTE"),
    ("RHM.DE", "RHM", "Rheinmetall AG", "Savunma", "EU", "€", "XETR:RHM"),
    ("AIR.PA", "AIR", "Airbus SE", "Havacilik", "EU", "€", "EURONEXT:AIR"),
    ("TTE.PA", "TTE", "TotalEnergies", "Enerji", "EU", "€", "EURONEXT:TTE"),
    ("SAN.PA", "SAN", "Sanofi", "Saglik", "EU", "€", "EURONEXT:SAN"),
    ("SU.PA", "SU", "Schneider Electric", "Enerji Tek.", "EU", "€", "EURONEXT:SU"),
    ("BNP.PA", "BNP", "BNP Paribas", "Bankacilik", "EU", "€", "EURONEXT:BNP"),
    ("BMW.DE", "BMW", "BMW AG", "Otomotiv", "EU", "€", "XETR:BMW"),
    ("MBG.DE", "MBG", "Mercedes-Benz Group", "Otomotiv", "EU", "€", "XETR:MBG"),
    ("VOW3.DE", "VOW3", "Volkswagen AG", "Otomotiv", "EU", "€", "XETR:VOW3"),
    ("ADS.DE", "ADS", "Adidas AG", "Giyim", "EU", "€", "XETR:ADS"),
    ("BAS.DE", "BAS", "BASF SE", "Kimya", "EU", "€", "XETR:BAS"),
    ("AZN.L", "AZN", "AstraZeneca", "Saglik", "EU", "£", "LSE:AZN"),
    ("SHEL.L", "SHEL", "Shell plc", "Enerji", "EU", "£", "LSE:SHEL"),
    ("HSBA.L", "HSBA", "HSBC Holdings", "Bankacilik", "EU", "£", "LSE:HSBA"),
    ("ULVR.L", "ULVR", "Unilever plc", "Tuketim", "EU", "£", "LSE:ULVR"),
    ("BP.L", "BP", "BP p.l.c.", "Enerji", "EU", "£", "LSE:BP"),
    ("RIO.L", "RIO", "Rio Tinto", "Madencilik", "EU", "£", "LSE:RIO"),
    ("UBSG.SW", "UBSG", "UBS Group AG", "Bankacilik", "EU", "CHF ", "SIX:UBSG"),
    ("RACE.MI", "RACE", "Ferrari N.V.", "Otomotiv", "EU", "€", "MIL:RACE"),
    ("UCG.MI", "UCG", "UniCredit S.p.A.", "Bankacilik", "EU", "€", "MIL:UCG"),
    ("SAN.MC", "SAN.MC", "Banco Santander", "Bankacilik", "EU", "€", "BME:SAN"),
    ("ITX.MC", "ITX", "Inditex (Zara)", "Perakende", "EU", "€", "BME:ITX"),
    ("ADYEN.AS", "ADYEN", "Adyen N.V.", "Fintek", "EU", "€", "EURONEXT:ADYEN"),
    ("SAF.PA", "SAF", "Safran S.A.", "Havacilik / Sav.", "EU", "€", "EURONEXT:SAF"),
    ("EL.PA", "EL", "EssilorLuxottica", "Medikal / Optik", "EU", "€", "EURONEXT:EL"),
    ("SGO.PA", "SGO", "Saint-Gobain", "Insaat Malz.", "EU", "€", "EURONEXT:SGO"),
    ("IFX.DE", "IFX", "Infineon Tech.", "Yari Iletken", "EU", "€", "XETR:IFX"),
    ("MUV2.DE", "MUV2", "Munich Re", "Sigorta", "EU", "€", "XETR:MUV2"),
    ("DB1.DE", "DB1", "Deutsche Borse", "Finans", "EU", "€", "XETR:DB1"),
    ("IBE.MC", "IBE", "Iberdrola S.A.", "Enerji", "EU", "€", "BME:IBE"),
    ("BBVA.MC", "BBVA", "BBVA Bank", "Bankacilik", "EU", "€", "BME:BBVA"),
    ("ENEL.MI", "ENEL", "Enel S.p.A.", "Enerji", "EU", "€", "MIL:ENEL"),
    ("ISP.MI", "ISP", "Intesa Sanpaolo", "Bankacilik", "EU", "€", "MIL:ISP"),
    ("GSK.L", "GSK", "GSK plc", "Saglik", "EU", "£", "LSE:GSK"),
    ("DGE.L", "DGE", "Diageo plc", "Icecek", "EU", "£", "LSE:DGE"),
    ("REL.L", "REL", "RELX plc", "Veri / Analitik", "EU", "£", "LSE:REL"),
    ("ABB.SW", "ABB", "ABB Ltd", "Otomasyon", "EU", "CHF ", "SIX:ABBN"),
    ("ZURN.SW", "ZURN", "Zurich Insurance", "Sigorta", "EU", "CHF ", "SIX:ZURN"),

    # ==================== ASYA (ASIA - 45 DEV HISSE) ====================
    ("2330.TW", "TSMC", "Taiwan Semiconductor", "Yari Iletken", "ASIA", "NT$", "TWSE:2330"),
    ("005930.KS", "SAMSUNG", "Samsung Electronics", "Teknoloji", "ASIA", "₩", "KRX:005930"),
    ("000660.KS", "SKHYNIX", "SK Hynix Inc.", "Yari Iletken", "ASIA", "₩", "KRX:000660"),
    ("005380.KS", "HYUNDAI", "Hyundai Motor", "Otomotiv", "ASIA", "₩", "KRX:005380"),
    ("7203.T", "TOYOTA", "Toyota Motor Corp.", "Otomotiv", "ASIA", "¥", "TSE:7203"),
    ("6758.T", "SONY", "Sony Group Corp.", "Teknoloji", "ASIA", "¥", "TSE:6758"),
    ("9984.T", "SOFTBANK", "SoftBank Group", "Teknoloji Hol.", "ASIA", "¥", "TSE:9984"),
    ("8035.T", "TOKYOELEC", "Tokyo Electron", "Yari Iletken", "ASIA", "¥", "TSE:8035"),
    ("6861.T", "KEYENCE", "Keyence Corp.", "Otomasyon", "ASIA", "¥", "TSE:6861"),
    ("8306.T", "MUFG", "Mitsubishi UFJ", "Bankacilik", "ASIA", "¥", "TSE:8306"),
    ("7974.T", "NINTENDO", "Nintendo Co.", "Oyun", "ASIA", "¥", "TSE:7974"),
    ("9983.T", "FASTRET", "Fast Retailing (Uniqlo)", "Perakende", "ASIA", "¥", "TSE:9983"),
    ("0700.HK", "TENCENT", "Tencent Holdings", "Teknoloji", "ASIA", "HK$", "HKEX:700"),
    ("9988.HK", "BABA.HK", "Alibaba Group", "E-Ticaret", "ASIA", "HK$", "HKEX:9988"),
    ("3690.HK", "MEITUAN", "Meituan", "E-Ticaret", "ASIA", "HK$", "HKEX:3690"),
    ("1810.HK", "XIAOMI", "Xiaomi Corp.", "Teknoloji", "ASIA", "HK$", "HKEX:1810"),
    ("1211.HK", "BYD", "BYD Company", "Otomotiv / EV", "ASIA", "HK$", "HKEX:1211"),
    ("9618.HK", "JD.HK", "JD.com Inc.", "E-Ticaret", "ASIA", "HK$", "HKEX:9618"),
    ("2317.TW", "FOXCONN", "Hon Hai Precision", "Elektronik", "ASIA", "NT$", "TWSE:2317"),
    ("2454.TW", "MEDIATEK", "MediaTek Inc.", "Yari Iletken", "ASIA", "NT$", "TWSE:2454"),
    ("RELIANCE.NS", "RELIANCE", "Reliance Industries", "Holding / Enerji", "ASIA", "₹", "NSE:RELIANCE"),
    ("TCS.NS", "TCS", "Tata Consultancy", "Yazilim", "ASIA", "₹", "NSE:TCS"),
    ("INFY.NS", "INFY", "Infosys Ltd.", "Yazilim", "ASIA", "₹", "NSE:INFY"),
    ("HDFCBANK.NS", "HDFCBANK", "HDFC Bank", "Bankacilik", "ASIA", "₹", "NSE:HDFCBANK"),
    ("BHP.AX", "BHP", "BHP Group", "Madencilik", "ASIA", "A$", "ASX:BHP"),
    ("CBA.AX", "CBA", "Commonwealth Bank", "Bankacilik", "ASIA", "A$", "ASX:CBA"),
    ("6857.T", "ADVANTEST", "Advantest Corp.", "Yari Iletken", "ASIA", "¥", "TSE:6857"),
    ("6501.T", "HITACHI", "Hitachi Ltd.", "Sanayi / Tek.", "ASIA", "¥", "TSE:6501"),
    ("4063.T", "SHINETSU", "Shin-Etsu Chemical", "Kimya / Cip", "ASIA", "¥", "TSE:4063"),
    ("6098.T", "RECRUIT", "Recruit Holdings", "Teknoloji", "ASIA", "¥", "TSE:6098"),
    ("4568.T", "DAIICHISAN", "Daiichi Sankyo", "Saglik", "ASIA", "¥", "TSE:4568"),
    ("4502.T", "TAKEDA", "Takeda Pharma", "Saglik", "ASIA", "¥", "TSE:4502"),
    ("9432.T", "NTT", "Nippon Telegraph", "Telekom", "ASIA", "¥", "TSE:9432"),
    ("8058.T", "MITSUBISHI", "Mitsubishi Corp.", "Holding", "ASIA", "¥", "TSE:8058"),
    ("9999.HK", "NETEASE", "NetEase Inc.", "Oyun / Tek.", "ASIA", "HK$", "HKEX:9999"),
    ("2318.HK", "PINGAN", "Ping An Insurance", "Sigorta", "ASIA", "HK$", "HKEX:2318"),
    ("0941.HK", "CHINAMOB", "China Mobile", "Telekom", "ASIA", "HK$", "HKEX:941"),
    ("000270.KS", "KIA", "Kia Corporation", "Otomotiv", "ASIA", "₩", "KRX:000270"),
    ("035420.KS", "NAVER", "NAVER Corp.", "Teknoloji", "ASIA", "₩", "KRX:035420"),
    ("ICICIBANK.NS", "ICICIBANK", "ICICI Bank", "Bankacilik", "ASIA", "₹", "NSE:ICICIBANK"),
    ("BHARTIARTL.NS", "AIRTEL", "Bharti Airtel", "Telekom", "ASIA", "₹", "NSE:BHARTIARTL"),
    ("LT.NS", "LT", "Larsen & Toubro", "Insaat / San.", "ASIA", "₹", "NSE:LT"),
    ("CSL.AX", "CSL", "CSL Limited", "Biyoteknoloji", "ASIA", "A$", "ASX:CSL"),
    ("MQG.AX", "MACQUARIE", "Macquarie Group", "Finans", "ASIA", "A$", "ASX:MQG"),
    ("RIO.AX", "RIO.AX", "Rio Tinto (ASX)", "Madencilik", "ASIA", "A$", "ASX:RIO"),
]
def sanitize_json(obj):
    """NaN / Inf degerlerin data.json dosyasini bozmasini engeller."""
    if isinstance(obj, float):
        return None if (math.isnan(obj) or math.isinf(obj)) else obj
    if isinstance(obj, np.floating):
        val = float(obj)
        return None if (math.isnan(val) or math.isinf(val)) else val
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, dict):
        return {k: sanitize_json(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [sanitize_json(x) for x in obj]
    return obj


def resolve_benchmark(ysym: str, market: str, currency: str, benchmarks: dict):
    """Her piyasa ve borsa uzantisini kendi gercek endeksine baglar."""
    if market == "FX":
        if ysym == "DX-Y.NYB":
            return None, "", "self"
        if ysym.endswith("USD=X"):
            return benchmarks.get("DX-Y.NYB"), "DXY", "usd_q"
        if ysym.startswith("USD"):
            return benchmarks.get("DX-Y.NYB"), "DXY", "usd_b"
        return None, "", "cross"

    for suf, (bsym, blbl) in SUFFIX_BENCHMARK_MAP.items():
        if ysym.endswith(suf):
            if ysym == bsym:
                return None, "", "self"
            if bsym in benchmarks:
                return benchmarks[bsym], blbl, "std"

    if market == "ETF" and currency == "€" and "^STOXX50E" in benchmarks:
        return benchmarks["^STOXX50E"], "SX5E", "std"

    bm_sym, bm_lbl = BENCHMARK_MAP.get(market, ("SPY", "SPY"))
    if ysym == bm_sym:
        return None, "", "self"
    return benchmarks.get(bm_sym), bm_lbl, "std"


def calc_pct(series: pd.Series, days: int) -> float:
    """Son kapanisa gore belirtilen takvim gunu kadar gerideki fiyattan gercek % degisim."""
    if series is None or len(series) < 2:
        return 0.0
    last_val = float(series.iloc[-1])
    if math.isnan(last_val) or last_val == 0:
        return 0.0
    if days == 1:
        prev_val = float(series.iloc[-2])
    else:
        target_dt = series.index[-1] - pd.Timedelta(days=days)
        past = series[series.index <= target_dt]
        prev_val = float(past.iloc[-1]) if len(past) > 0 else float(series.iloc[0])
    if math.isnan(prev_val) or prev_val == 0:
        return 0.0
    return round(((last_val - prev_val) / prev_val) * 100.0, 2)


def extract_sub_df(df: pd.DataFrame, ticker: str, single: bool, min_rows: int = 5) -> pd.DataFrame | None:
    if df is None or df.empty:
        return None
    try:
        if single:
            if isinstance(df.columns, pd.MultiIndex):
                sub = df[ticker].copy() if ticker in df.columns.get_level_values(0) else df.copy()
                if isinstance(sub.columns, pd.MultiIndex):
                    sub.columns = [c[0] for c in sub.columns]
            else:
                sub = df.copy()
        else:
            if isinstance(df.columns, pd.MultiIndex) and ticker in df.columns.get_level_values(0):
                sub = df[ticker].copy()
            else:
                return None
        if "Close" not in sub.columns:
            return None
        sub = sub.dropna(subset=["Close"]).sort_index()
        if getattr(sub.index, "tz", None) is not None:
            sub.index = sub.index.tz_localize(None)
        return sub if len(sub) >= min_rows else None
    except Exception:
        return None


def resample_weekly(df_d: pd.DataFrame) -> pd.DataFrame | None:
    """Gunluk mumlardan gercek haftalik (W-FRI) OHLCV uretir."""
    if df_d is None or len(df_d) < 10:
        return None
    agg = {"Open": "first", "High": "max", "Low": "min", "Close": "last"}
    if "Volume" in df_d.columns:
        agg["Volume"] = "sum"
    w = df_d.resample("W-FRI").agg(agg).dropna(subset=["Close"])
    return w if len(w) >= 6 else None


def is_last_bar_live(last_dt: pd.Timestamp, mode: str, market: str, now_utc: datetime) -> bool:
    """Son mumun henuz kapanmamis canli mum olup olmadigini belirler (Sifir Repaint)."""
    if mode == "1G":
        if last_dt.date() < now_utc.date():
            return False
        close_h = MARKET_CLOSE_UTC.get(market, 21)
        return now_utc.hour < close_h
    if mode == "1H":
        return last_dt.isocalendar()[:2] == now_utc.isocalendar()[:2] and now_utc.weekday() < 5
    if mode == "1A":
        return last_dt.year == now_utc.year and last_dt.month == now_utc.month
    return False


def calc_frvp(h, l, c, o, v, has_vol: bool, rows: int = 80, va_pct: float = 0.70):
    """CME %70 Deger Alani + Hacim Profili (POC / VAH / VAL)."""
    n = len(c)
    if n < 2:
        p = float(c[-1]) if n == 1 else 0.0
        return p, p, p
    p_hi, p_lo = float(np.max(h)), float(np.min(l))
    span = p_hi - p_lo
    if span <= 1e-9:
        return p_lo, p_hi, p_lo
    rh = span / rows
    tot_arr = np.zeros(rows, dtype=float)
    eff_v = np.where(v > 0, v, 0.0) if has_vol else np.ones(n, dtype=float)

    for i in range(n):
        ev = float(eff_v[i])
        if ev <= 0:
            continue
        hi, lo = float(h[i]), float(l[i])
        br = hi - lo
        r0 = max(0, min(rows - 1, int(math.floor((lo - p_lo) / rh))))
        r1 = max(r0, min(rows - 1, int(math.floor((hi - p_lo) / rh))))
        if br <= 0 or r0 == r1:
            tot_arr[r0] += ev
        else:
            for r in range(r0, r1 + 1):
                rb = p_lo + r * rh
                ovl = max(0.0, min(hi, rb + rh) - max(lo, rb))
                if ovl > 0:
                    tot_arr[r] += ev * (ovl / br)

    tot_v = float(np.sum(tot_arr))
    if tot_v <= 0:
        return (p_hi + p_lo) * 0.5, p_hi, p_lo

    poc_i = int(np.argmax(tot_arr))
    targ = tot_v * va_pct
    acc = float(tot_arr[poc_i])
    ui, li = poc_i, poc_i
    while acc < targ and (ui < rows - 1 or li > 0):
        u1 = float(tot_arr[ui + 1]) if ui + 1 < rows else 0.0
        u2 = float(tot_arr[ui + 2]) if ui + 2 < rows else 0.0
        d1 = float(tot_arr[li - 1]) if li - 1 >= 0 else 0.0
        d2 = float(tot_arr[li - 2]) if li - 2 >= 0 else 0.0
        if (u1 + u2) == 0.0 and (d1 + d2) == 0.0:
            if ui < rows - 1:
                ui += 1
            if li > 0:
                li -= 1
        elif (u1 + u2) >= (d1 + d2):
            if ui + 1 < rows:
                ui += 1
                acc += u1
            if acc < targ and ui + 1 < rows:
                ui += 1
                acc += u2
        else:
            if li - 1 >= 0:
                li -= 1
                acc += d1
            if acc < targ and li - 1 >= 0:
                li -= 1
                acc += d2

    poc_p = p_lo + (poc_i + 0.5) * rh
    vah_p = p_lo + (ui + 1) * rh
    val_p = p_lo + li * rh
    return poc_p, vah_p, val_p


def calc_period_bounds(dates: pd.DatetimeIndex, active_tfs: tuple):
    """Takvim bazli donem sinirlarini (mevcut & onceki) bulur."""
    keys_map = {
        "12A": [d.year for d in dates],
        "6A": [(d.year, 1 if d.month <= 6 else 2) for d in dates],
        "3A": [(d.year, (d.month - 1) // 3) for d in dates],
        "1A": [(d.year, d.month) for d in dates],
    }
    bounds = {}
    n = len(dates)
    for tf in active_tfs:
        ks = keys_map[tf]
        cur_k = ks[-1]
        cur_s = n - 1
        while cur_s > 0 and ks[cur_s - 1] == cur_k:
            cur_s -= 1
        prev_s, prev_e = None, None
        if cur_s > 0:
            prev_e = cur_s - 1
            prev_k = ks[prev_e]
            prev_s = prev_e
            while prev_s > 0 and ks[prev_s - 1] == prev_k:
                prev_s -= 1
        bounds[tf] = (cur_s, n - 1, prev_s, prev_e)
    return bounds


def calc_welford_vwap(hlc3, vols, start_idx: int):
    """Welford agirlikli VWAP, standart sapma ve egim."""
    seg_p = hlc3[start_idx:]
    seg_v = np.where(vols[start_idx:] > 0, vols[start_idx:], 1.0)
    mean = float(seg_p[0])
    m2 = 0.0
    sum_v = float(seg_v[0])
    means = [mean]
    stds = [0.0]
    for i in range(1, len(seg_p)):
        p = float(seg_p[i])
        w = float(seg_v[i])
        sum_v += w
        d1 = p - mean
        mean += (w / sum_v) * d1
        d2 = p - mean
        m2 += w * d1 * d2
        means.append(mean)
        stds.append(math.sqrt(m2 / sum_v) if (sum_v > 0 and m2 > 0) else 0.0)
    return np.array(means), np.array(stds)


def run_v31_tf(sub: pd.DataFrame, mode: str, price_scale: float, decimals: int,
               market: str, bench_series: pd.Series | None, bench_lbl: str,
               fx_mode: str, now_utc: datetime) -> dict | None:
    """Kurumsal Yapi & FRVP PRO [v3.1] — Tek Zaman Dilimi (1G / 1H / 1A) Motoru."""
    if sub is None or len(sub) < 6:
        return None

    c = sub["Close"].values.astype(float) * price_scale
    o = (sub["Open"].values.astype(float) if "Open" in sub.columns else sub["Close"].values.astype(float)) * price_scale
    h = (sub["High"].values.astype(float) if "High" in sub.columns else sub["Close"].values.astype(float)) * price_scale
    l = (sub["Low"].values.astype(float) if "Low" in sub.columns else sub["Close"].values.astype(float)) * price_scale
    v = sub["Volume"].fillna(0.0).values.astype(float) if "Volume" in sub.columns else np.zeros(len(c))
    dates = sub.index
    n = len(c)

    live_bar = is_last_bar_live(dates[-1], mode, market, now_utc)
    conf_i = (n - 2) if (live_bar and n >= 3) else (n - 1)
    conf_i2 = max(0, conf_i - 1)

    close = float(c[-1])
    open_ = float(o[-1])
    high = float(h[-1])
    low = float(l[-1])
    confirm_c = float(c[conf_i])
    confirm_c2 = float(c[conf_i2])

    # Zaman dilimine gore aktif yapilar (v3.1 auto_tf_mode ile %100 esit)
    if mode == "1G":
        active_tfs = ("12A", "6A", "3A", "1A")
        lb_52h, lb_vol, lb_rs, vw_lbl = 252, 20, 20, "12A VWAP"
    elif mode == "1H":
        active_tfs = ("12A", "6A", "3A")
        lb_52h, lb_vol, lb_rs, vw_lbl = 52, 20, 20, "12A VWAP"
    else:
        active_tfs = ("12A",)
        lb_52h, lb_vol, lb_rs, vw_lbl = 12, 12, 12, "10Y VWAP"

    # Hacim, 20 Bar RVOL & Kurumsal Akis (1A'da 12 Bar)
    vol_s = pd.Series(v)
    vol_sma_arr = vol_s.rolling(lb_vol, min_periods=4).mean().shift(1).fillna(
        vol_s.rolling(lb_vol, min_periods=1).mean()
    ).fillna(0.0).values
    v_tail = v[-min(lb_vol, n):]
    min_v_req = min(8, max(3, int(len(v_tail) * 0.5)))
    has_vol = (market != "FX") and (float(vol_sma_arr[-1]) > 0) and (float(np.count_nonzero(v_tail)) >= min_v_req)
    rvol = round(float(v[-1]) / float(vol_sma_arr[-1]), 2) if has_vol else 0.0
    high_rvol = has_vol and rvol >= 1.5

    rng_arr = np.maximum(h - l, 1e-9)
    clv_arr = np.where(h > l, np.clip((c - l) / rng_arr, 0.0, 1.0), np.where(c >= o, 1.0, 0.0))
    clv = float(clv_arr[-1])
    br_last = max(high - low, 1e-9)
    low_wick = (min(open_, close) - low) / br_last
    up_wick = (high - max(open_, close)) / br_last

    inst_accum = high_rvol and clv >= 0.65 and close >= open_
    inst_dist = high_rvol and clv <= 0.35 and close <= open_
    sweep_up = has_vol and rvol >= 1.2 and low_wick >= 0.45 and clv >= 0.60
    sweep_dn = has_vol and rvol >= 1.2 and up_wick >= 0.45 and clv <= 0.40
    inst_absrb = high_rvol and not inst_accum and not inst_dist

    if not has_vol:
        vol_lbl = "Hacimsiz"
    elif sweep_up:
        vol_lbl = "Supur↑"
    elif sweep_dn:
        vol_lbl = "Supur↓"
    elif inst_accum:
        vol_lbl = "Birikim"
    elif inst_dist:
        vol_lbl = "Dagitim"
    elif inst_absrb:
        vol_lbl = "Emilim"
    elif rvol >= 0.9:
        vol_lbl = "Normal"
    else:
        vol_lbl = "Zayif"

    # 52H Konum (%0-100) & Gap Korumali (close > close[1]) 52H Alici/Satici Hacim Dengesi
    w52 = min(lb_52h, n)
    hi_52 = float(np.max(h[-w52:]))
    lo_52 = float(np.min(l[-w52:]))
    pos_52 = int(round(max(0.0, min(100.0, ((close - lo_52) / (hi_52 - lo_52)) * 100.0)))) if (hi_52 > lo_52) else 50
    pos_52_txt = "Zirve" if pos_52 >= 98 else ("Dip" if pos_52 <= 2 else f"%{pos_52}")

    b52 = None
    if has_vol:
        s52 = max(1, n - w52)
        buy_v, sell_v = 0.0, 0.0
        for i in range(s52, n):
            vi = float(v[i])
            if vi <= 0:
                continue
            if c[i] > c[i - 1]:
                buy_v += vi
            elif c[i] < c[i - 1]:
                sell_v += vi
            else:
                if c[i] >= o[i]:
                    buy_v += vi * 0.5
                    sell_v += vi * 0.5
                else:
                    sell_v += vi * 0.5
                    buy_v += vi * 0.5
        if (buy_v + sell_v) > 0:
            b52 = int(max(0, min(100, round((buy_v / (buy_v + sell_v)) * 100.0))))

    # Takvim Sinirlari & Welford VWAP (1G/1H: 12A · 1A: 10Y)
    bounds = calc_period_bounds(dates, active_tfs)
    hlc3 = (h + l + c) / 3.0
    if mode == "1A":
        vw_start = max(0, n - 120)
    else:
        vw_start = bounds["12A"][0]
    vw_arr, sd_arr = calc_welford_vwap(hlc3, v if has_vol else np.ones(n), vw_start)
    vwap_val = float(vw_arr[-1])
    stdev = float(sd_arr[-1])
    vwap_z = round((close - vwap_val) / stdev, 1) if stdev > 0 else 0.0
    slp_lb = min(len(vw_arr) - 1, 5 if mode != "1A" else 3)
    vw_prev = float(vw_arr[-1 - slp_lb]) if slp_lb > 0 else vwap_val
    vwap_slp = ((vwap_val - vw_prev) / vw_prev) * 100.0 if vw_prev > 0 else 0.0
    vw_dir = "↗" if vwap_slp > 0.10 else ("↘" if vwap_slp < -0.10 else "→")
    vw_star = (abs(vwap_z) <= 0.35 and vwap_slp > 0.05) or (vwap_z >= 0.0 and vwap_z <= 1.2 and vwap_slp > 0.15)

    # ATR 14 (yaklasim toleransi icin)
    prev_c_arr = np.roll(c, 1)
    prev_c_arr[0] = c[0]
    tr = np.maximum(h - l, np.maximum(np.abs(h - prev_c_arr), np.abs(l - prev_c_arr)))
    atr14 = float(pd.Series(tr).rolling(14, min_periods=1).mean().iloc[-1])
    if atr14 <= 0:
        atr14 = close * 0.015
    near_tol = min(max(atr14 * 0.30, close * 0.004), close * 0.020)

    # Kurumsal Yapilar: Havuzlar + Akilli Flip, Guncel Acilislar, Guncel FRVP
    pools = []
    lines = []
    for tf in active_tfs:
        cs, ce, ps, pe = bounds[tf]
        co = float(o[cs])
        lines.append((co, f"{tf} Ac."))

        poc, vah, val = calc_frvp(h[cs:ce + 1], l[cs:ce + 1], c[cs:ce + 1], o[cs:ce + 1], v[cs:ce + 1], has_vol, rows=80)
        lines.append((poc, f"{tf} POC"))
        lines.append((vah, f"{tf} VAH"))
        lines.append((val, f"{tf} VAL"))

        if ps is not None and pe is not None and pe >= ps + 1:
            po, pc = float(o[ps]), float(c[pe])
            ph, pl_ = float(np.max(h[ps:pe + 1])), float(np.min(l[ps:pe + 1]))
            bt, bb = max(po, pc), min(po, pc)
            prng = max(ph - pl_, 1e-6)
            mzh = max(prng * 0.02, close * 0.0005)
            ub = (ph - mzh) if (ph - bt) < mzh else bt
            dt = (pl_ + mzh) if (bb - pl_) < mzh else bb
            m_val, e_val = (bt + bb) * 0.5, (ph + pl_) * 0.5
            e_top, e_bot = max(m_val, e_val), min(m_val, e_val)
            if e_top - e_bot < close * 0.0002:
                e_top += close * 0.0001
                e_bot -= close * 0.0001

            protect_eq = (tf == "12A")
            up_fl, up_dead, dn_fl, dn_dead, eq_dead = False, False, False, False, False
            run_h, run_l = -1e18, 1e18
            for k in range(cs, conf_i + 1):
                ck = float(c[k])
                run_h = max(run_h, float(h[k]))
                run_l = min(run_l, float(l[k]))
                if not up_dead:
                    if not up_fl and ck > ph:
                        up_fl = True
                    elif up_fl and ck < ub:
                        up_dead = True
                if not dn_dead:
                    if not dn_fl and ck < pl_:
                        dn_fl = True
                    elif dn_fl and ck > dt:
                        dn_dead = True
                if (not protect_eq) and (not eq_dead):
                    if (run_h > e_top and run_l < e_bot) and (ck > e_top or ck < e_bot):
                        eq_dead = True

            if not up_dead:
                pools.append({"t": ph, "b": ub, "d": 1 if up_fl else -1, "nm": f"{tf} {'F.Dst' if up_fl else 'Dir'}"})
            if not eq_dead:
                pools.append({"t": e_top, "b": e_bot, "d": 0, "nm": f"{tf} Orta"})
            if not dn_dead:
                pools.append({"t": dt, "b": pl_, "d": -1 if dn_fl else 1, "nm": f"{tf} {'F.Dir' if dn_fl else 'Talep'}"})

    # Aktif Seviye Sayimi (Ust / Alt), Konum ve En Yakin Destek / Direnc
    abv_cnt, blw_cnt = 0, 0
    in_zones = []
    in_sup_z, in_res_z = False, False
    n_sup, n_sup_nm = None, ""
    n_res, n_res_nm = None, ""

    for pl in pools:
        mid = (pl["t"] + pl["b"]) * 0.5
        if close >= mid:
            abv_cnt += 1
        else:
            blw_cnt += 1
        if pl["b"] <= close <= pl["t"]:
            in_zones.append(pl["nm"])
            if pl["d"] == 1 or (pl["d"] == 0 and confirm_c >= pl["t"]):
                in_sup_z = True
            elif pl["d"] == -1 or (pl["d"] == 0 and confirm_c <= pl["b"]):
                in_res_z = True
        elif pl["t"] < close:
            if n_sup is None or pl["t"] > n_sup:
                n_sup, n_sup_nm = pl["t"], pl["nm"]
        elif pl["b"] > close:
            if n_res is None or pl["b"] < n_res:
                n_res, n_res_nm = pl["b"], pl["nm"]

    for lv, lnm in lines:
        if close >= lv:
            abv_cnt += 1
        else:
            blw_cnt += 1
        if lv < close * 0.999 and (n_sup is None or lv > n_sup):
            n_sup, n_sup_nm = lv, lnm
        elif lv > close * 1.001 and (n_res is None or lv < n_res):
            n_res, n_res_nm = lv, lnm

    konum_txt = " · ".join(in_zones[:2]) if in_zones else "Acik Alan"

    # Akilli Hibrit Onay + 1G'de 5 Bar Taze ⚡ Kilidi (Sifir Repaint)
    def check_level_onay(ref_lvl: float | None, is_sup: bool):
        if ref_lvl is None or ref_lvl <= 0:
            return None
        if mode == "1G":
            # 5 barlik taze ⚡ hafizasi (sadece onayli kapanis mumlari)
            for back in range(0, min(5, conf_i)):
                idx = conf_i - back
                if idx < 1:
                    break
                loc_rv = (float(v[idx]) / float(vol_sma_arr[idx])) if (has_vol and vol_sma_arr[idx] > 0) else 0.0
                if is_sup:
                    if c[idx] > ref_lvl and c[idx - 1] <= ref_lvl * 1.002 and loc_rv >= 1.5 and clv_arr[idx] >= 0.55 and confirm_c > ref_lvl:
                        return "Ust Onay ⚡"
                else:
                    if c[idx] < ref_lvl and c[idx - 1] >= ref_lvl * 0.998 and loc_rv >= 1.5 and clv_arr[idx] <= 0.45 and confirm_c < ref_lvl:
                        return "Alt Onay ⚡"
            if is_sup and confirm_c > ref_lvl:
                return "Ust Onay" if confirm_c2 > ref_lvl else "1/2 Bekle"
            if (not is_sup) and confirm_c < ref_lvl:
                return "Alt Onay" if confirm_c2 < ref_lvl else "1/2 Bekle"
        else:
            if is_sup and confirm_c > ref_lvl:
                return "Ust Onay"
            if (not is_sup) and confirm_c < ref_lvl:
                return "Alt Onay"
        return None

    at_sup_near = in_sup_z or (n_sup is not None and (close - n_sup) <= near_tol)
    at_res_near = in_res_z or (n_res is not None and (n_res - close) <= near_tol)

    onay_txt = "Notr"
    if in_zones:
        onay_txt = "Testte"
    else:
        up_o = check_level_onay(n_sup, True)
        dn_o = check_level_onay(n_res, False)
        if up_o and (n_res is None or (n_sup is not None and (close - n_sup) <= (n_res - close))):
            onay_txt = up_o
        elif dn_o:
            onay_txt = dn_o
        elif up_o:
            onay_txt = up_o

    # Bolgesel Endeks (1B / 12A) + 20B (1A'da 12A) Goreli Guc (RS)
    rs_diff = None
    rs_txt = ""
    if bench_series is not None and fx_mode not in ("cross", "self") and len(bench_series) >= 15:
        b_al = bench_series.reindex(dates, method="ffill").dropna()
        if len(b_al) > lb_rs:
            a_al = pd.Series(c, index=dates).reindex(b_al.index)
            a0, a1 = float(a_al.iloc[-1 - lb_rs]), float(a_al.iloc[-1])
            b0, b1 = float(b_al.iloc[-1 - lb_rs]), float(b_al.iloc[-1])
            if a0 > 0 and b0 > 0:
                a_ret = ((a1 - a0) / a0) * 100.0
                b_ret = ((b1 - b0) / b0) * 100.0
                diff = (a_ret + b_ret) if fx_mode == "usd_q" else (a_ret - b_ret)
                rs_diff = round(diff, 1)
                rs_lbl = "Lider" if rs_diff >= 1.5 else ("Zayif" if rs_diff <= -1.5 else "Paralel")
                rs_txt = f"{bench_lbl} {rs_lbl} {'+' if rs_diff > 0 else ''}{rs_diff}%"

    # v3.1 Cok Katmanli KARAR Motoru (Risk Korumasi Ustte, Firsat Altta)
    tot_lvl = max(1, abv_cnt + blw_cnt)
    lvl_ratio = abv_cnt / tot_lvl
    struct_bull = (lvl_ratio >= 0.55) and (close >= vwap_val)
    struct_bear = (lvl_ratio <= 0.35) and (close < vwap_val)
    b52_bull = (b52 is None) or (b52 >= 51)
    b52_bear = (b52 is not None) and (b52 <= 47)
    vol_bull = (not has_vol) or inst_accum or sweep_up or (rvol >= 1.15 and close > open_)
    vol_bear = has_vol and (inst_dist or sweep_dn)
    is_up_onay = onay_txt.startswith("Ust Onay")
    is_dn_onay = onay_txt.startswith("Alt Onay")

    if vwap_z >= 2.0 or (pos_52 >= 96 and vwap_z >= 1.5):
        karar, k_cat = "Kar Al ⚠", "trim"
    elif (struct_bear and (is_dn_onay or vol_bear)) or (is_dn_onay and vol_bear):
        karar, k_cat = "Satis Basladi", "sell"
    elif struct_bear or (b52_bear and close < vwap_val and not is_up_onay) or (lvl_ratio <= 0.25 and not vol_bull):
        karar, k_cat = "Nakitte Kal", "sell"
    elif struct_bull and is_up_onay and vol_bull and b52_bull and not at_res_near:
        karar, k_cat = ("Alim Guclu" if (pos_52 >= 60 and (rs_diff is None or rs_diff >= 0)) else "Alim Basladi"), "buy"
    elif is_up_onay and (inst_accum or sweep_up) and close >= vwap_val and not at_res_near:
        karar, k_cat = "Alim Basladi", "buy"
    elif at_sup_near and close >= vwap_val * 0.985 and not vol_bear and (b52 is None or b52 >= 49):
        karar, k_cat = "Destek Izle", "watch"
    elif at_res_near:
        karar, k_cat = "Direnc · Bekle", "wait"
    elif onay_txt in ("Testte", "1/2 Bekle") or (struct_bull and not vol_bull):
        karar, k_cat = "Onay Bekle", "wait"
    elif close < vwap_val and (sweep_up or inst_accum):
        karar, k_cat = "Tepki · Bekle", "wait"
    elif b52_bear or (rs_diff is not None and rs_diff <= -3.0):
        karar, k_cat = "Temkinli · Bekle", "wait"
    else:
        karar, k_cat = "Denge · Bekle", "wait"

    return {
        "k": karar,
        "kc": k_cat,
        "o": onay_txt,
        "kn": konum_txt,
        "au": abv_cnt,
        "aa": blw_cnt,
        "p52": pos_52,
        "p52t": pos_52_txt,
        "b52": b52,
        "vw": round(vwap_val, decimals),
        "vz": vwap_z,
        "vd": vw_dir,
        "vs": 1 if vw_star else 0,
        "vl": vw_lbl,
        "rv": rvol,
        "vf": vol_lbl,
        "rs": rs_diff,
        "rst": rs_txt,
        "sup": round(n_sup, decimals) if n_sup is not None else None,
        "snm": n_sup_nm or "Destek",
        "res": round(n_res, decimals) if n_res is not None else None,
        "rnm": n_res_nm or "Acik Alan",
    }


def build_compass_and_benchmarks():
    """Piyasa Pusulasi + Tum Bolgesel Endekslerin 3Y Gunluk & 10Y Aylik serilerini ceker."""
    comp_tickers = [x[0] for x in COMPASS_SYMBOLS]
    all_bm = comp_tickers + [v[0] for v in BENCHMARK_MAP.values()] + [v[0] for v in SUFFIX_BENCHMARK_MAP.values()]
    bm_tickers = sorted(list(set(all_bm)))
    bm_daily, bm_weekly, bm_monthly = {}, {}, {}
    items = []
    vix_val, spy_chg = 18.0, 0.0

    try:
        df_d = yf.download(tickers=bm_tickers, period="3y", interval="1d", group_by="ticker", auto_adjust=True, threads=True, progress=False)
        df_m = yf.download(tickers=bm_tickers, period="10y", interval="1mo", group_by="ticker", auto_adjust=True, threads=True, progress=False)
        single = len(bm_tickers) == 1
        for sym in bm_tickers:
            sub_d = extract_sub_df(df_d, sym, single)
            if sub_d is not None:
                bm_daily[sym] = sub_d["Close"].dropna()
                sub_w = resample_weekly(sub_d)
                if sub_w is not None:
                    bm_weekly[sym] = sub_w["Close"].dropna()
            sub_m = extract_sub_df(df_m, sym, single)
            if sub_m is not None:
                bm_monthly[sym] = sub_m["Close"].dropna()

        for ysym, label, desc in COMPASS_SYMBOLS:
            s = bm_daily.get(ysym)
            if s is None or len(s) < 2:
                continue
            val = float(s.iloc[-1])
            chg = calc_pct(s, 1)
            if ysym == "^VIX":
                vix_val = val
            if ysym == "SPY":
                spy_chg = chg
            items.append({"s": label, "d": desc, "p": round(val, 2), "c": chg})
    except Exception as e:
        print(f"Pusula/Benchmark hatasi: {e}")

    if vix_val >= 24.0 or spy_chg <= -1.2:
        mood, code = "Satis Baskisi / Temkinli", "bear"
    elif vix_val <= 18.5 and spy_chg >= 0.35:
        mood, code = "Risk Istahi Yuksek", "bull"
    else:
        mood, code = "Dengeli / Secici Piyasa", "neutral"

    return {"mood": mood, "code": code, "items": items}, bm_daily, bm_weekly, bm_monthly


def main():
    meta_map = {item[0]: item for item in ASSETS}
    all_tickers = [item[0] for item in ASSETS]
    chunk_size = 40
    results = []
    now_utc = datetime.now(timezone.utc)

    print("Piyasa Pusulasi ve Bolgesel Endeksler (3Y 1G + 10Y 1A) cekiliyor...")
    compass_data, bm_d, bm_w, bm_m = build_compass_and_benchmarks()

    print(f"Toplam {len(all_tickers)} varlik icin v3.1 (1G / 1H / 1A) verisi cekiliyor...")
    for i in range(0, len(all_tickers), chunk_size):
        chunk = all_tickers[i : i + chunk_size]
        print(f"Grup {i // chunk_size + 1}: {len(chunk)} sembol isleniyor...")
        try:
            df_d = yf.download(tickers=chunk, period="3y", interval="1d", group_by="ticker", auto_adjust=True, threads=True, progress=False)
        except Exception as e:
            print(f"1G indirme hatasi (Grup {i // chunk_size + 1}): {e}")
            continue

        try:
            df_m = yf.download(tickers=chunk, period="10y", interval="1mo", group_by="ticker", auto_adjust=True, threads=True, progress=False)
        except Exception as e:
            print(f"1A indirme uyarisi (Grup {i // chunk_size + 1}): {e}")
            df_m = None

        single = len(chunk) == 1
        for ysym in chunk:
            sub_d = extract_sub_df(df_d, ysym, single, min_rows=10)
            if sub_d is None:
                continue
            _, disp_sym, name, sector, market, currency, tv_sym = meta_map[ysym]
            close_raw = sub_d["Close"].dropna()
            last_price = float(close_raw.iloc[-1])
            if math.isnan(last_price) or last_price <= 0:
                continue

            price_scale = 0.01 if (ysym.endswith(".L") and last_price > 200) else 1.0
            last_price *= price_scale
            series = close_raw * price_scale
            decimals = 4 if (market == "FX" and last_price < 10) else (3 if market == "FX" else 2)

            sub_w = resample_weekly(sub_d)
            sub_m = extract_sub_df(df_m, ysym, single, min_rows=6) if df_m is not None else None

            b_ser_d, b_lbl, fx_mode = resolve_benchmark(ysym, market, currency, bm_d)
            b_ser_w, _, _ = resolve_benchmark(ysym, market, currency, bm_w)
            b_ser_m, _, _ = resolve_benchmark(ysym, market, currency, bm_m)

            tfs = {}
            try:
                tfs["1G"] = run_v31_tf(sub_d, "1G", price_scale, decimals, market, b_ser_d, b_lbl, fx_mode, now_utc)
            except Exception as e:
                print(f"v3.1 1G uyarisi ({disp_sym}): {e}")
            try:
                if sub_w is not None:
                    tfs["1H"] = run_v31_tf(sub_w, "1H", price_scale, decimals, market, b_ser_w, b_lbl, fx_mode, now_utc)
            except Exception as e:
                print(f"v3.1 1H uyarisi ({disp_sym}): {e}")
            try:
                if sub_m is not None:
                    tfs["1A"] = run_v31_tf(sub_m, "1A", price_scale, decimals, market, b_ser_m, b_lbl, fx_mode, now_utc)
            except Exception as e:
                print(f"v3.1 1A uyarisi ({disp_sym}): {e}")

            if not tfs.get("1G"):
                continue

            item = {
                "s": disp_sym,
                "n": name,
                "sec": sector,
                "m": market,
                "cur": currency,
                "tv": tv_sym,
                "p": round(last_price, decimals),
                "c24": calc_pct(series, 1),
                "c1w": calc_pct(series, 7),
                "c1m": calc_pct(series, 30),
                "c3m": calc_pct(series, 90),
                "c6m": calc_pct(series, 180),
                "c12m": calc_pct(series, 365),
                "tfs": tfs,
            }
            results.append(item)

        time.sleep(1.0)

    print(f"Kurumsal Yapi & FRVP PRO [v3.1] tamamlandi: {len(results)} / {len(all_tickers)} varlik.")
    if len(results) < 20:
        print("UYARI: Cok az veri cekilebildi, mevcut data.json korunuyor.")
        return

    now_tr = now_utc + timedelta(hours=3)
    payload = {
        "updated_at": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "updated_tr": now_tr.strftime("%d.%m.%Y %H:%M"),
        "updated_hm": now_tr.strftime("%H:%M"),
        "source": "Kurumsal Yapi & FRVP PRO [v3.1] • Yahoo Finance",
        "count": len(results),
        "compass": compass_data,
        "assets": results,
    }
    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(sanitize_json(payload), f, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    print(f"data.json basariyla yazildi ({now_tr.strftime('%d.%m.%Y %H:%M')} TSI).")


if __name__ == "__main__":
    main()
