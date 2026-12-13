#!/usr/bin/env python3
"""
GlobalPiyasa - Kurumsal Yapi & FRVP PRO [v5.0] Veri & Karar Motoru
Sifir tahmin, %100 gercek OHLCV + Hacim verisi (Yahoo Finance, auto_adjust=False):
- TradingView v5.0 Anayasasiyla %100 Birebir 1G / 1H / 1A Cekirdegi
- Tamamlanmis Mum Kilidi (Hafta Sonu / Ay Ortasi %0 Sapma) + Canli Kirmizi/Yesil Fren
- 5 VWAP Bolgesi (Dip / Isk / Mrk / Prm / Zrv) + ATR14 Destekli Akilli Mesafe Kilidi
- Taze 1-2 Bar Kirilim & ⚡ + Seviye Isimli Likidite Supurme (Stop Avi) + VWAP Bantlari
- 200 Satir CLV FRVP (Guncel + ONC.12A / ONC.3A) + Welford VWAP (12A / 10Y) + ONC.12A VWAP
- Global Endeksler (SPY / XU100 / SX5E / AAXJ / NI225 / DXY) + 4 Sutunlu 0-100 Fon Puani
- Yonlu Yapisal R:R (↑/↓) + Coklu Zaman Dilimi (MTF 1A·1H·1G) + Piyasa Genisligi (Breadth)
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

# Evrensel RS & Endeks Haritasi (TradingView v5.0 ile %100 Birebir)
BENCHMARK_MAP = {
    "US": ("SPY", "SPY"),
    "ETF": ("SPY", "SPY"),
    "CMD": ("DX-Y.NYB", "DXY"),
    "BIST": ("XU100.IS", "XU100"),
    "EU": ("^STOXX50E", "SX5E"),
    "ASIA": ("AAXJ", "AAXJ"),
    "JPN": ("^N225", "NI225"),
    "FX": ("DX-Y.NYB", "DXY"),
}

# Emtia ETF'leri (TV v5.0 is_cmd_etf ile birebir -> DXY ters korelasyonlu)
CMD_ETF_SYMS = {"GLD", "SLV", "IAU", "USO", "UNG", "PPLT", "CPER", "DBC", "GSG", "SGOL", "SIVR"}

# Piyasa bazli gunluk kapanis UTC saatleri (Tamamlanmis mum / Acik mum ayirimi)
MARKET_HOURS_UTC = {
    "ASIA": (0, 9),
    "BIST": (7, 16),
    "EU": (7, 17),
    "US": (13, 21),
    "ETF": (13, 21),
    "CMD": (0, 22),
    "FX": (0, 22),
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


def resolve_benchmark(ysym: str, disp_sym: str, market: str, currency: str, benchmarks: dict):
    """TradingView v5.0 Endeks & Korelasyon Haritasiyla %100 Birebir."""
    if market == "FX":
        if ysym == "DX-Y.NYB":
            return None, "DXY", True, 0
        if ysym.endswith("USD=X"):
            return benchmarks.get("DX-Y.NYB"), "DXY", True, -1
        if ysym.startswith("USD"):
            return benchmarks.get("DX-Y.NYB"), "DXY", True, 1
        return benchmarks.get("DX-Y.NYB"), "DXY", True, 0

    if market == "CMD" or disp_sym.upper() in CMD_ETF_SYMS:
        return benchmarks.get("DX-Y.NYB"), "DXY", True, -1

    if market == "ASIA":
        if ysym.endswith(".T") or currency == "¥":
            bm_sym, bm_lbl = BENCHMARK_MAP["JPN"]
        else:
            bm_sym, bm_lbl = BENCHMARK_MAP["ASIA"]
        return benchmarks.get(bm_sym), bm_lbl, False, 1

    if market == "ETF" and currency == "€" and "^STOXX50E" in benchmarks:
        return benchmarks["^STOXX50E"], "SX5E", False, 1

    bm_sym, bm_lbl = BENCHMARK_MAP.get(market, ("SPY", "SPY"))
    if ysym == bm_sym:
        return None, bm_lbl, False, 1
    return benchmarks.get(bm_sym), bm_lbl, False, 1


def calc_pct(series: pd.Series, days: int) -> float:
    """Son gercek kapanisa gore belirtilen takvim gunu kadar gerideki fiyattan % degisim."""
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
        for col in ("Open", "High", "Low"):
            if col not in sub.columns:
                sub[col] = sub["Close"]
            else:
                sub[col] = sub[col].fillna(sub["Close"])
        if "Volume" not in sub.columns:
            sub["Volume"] = 0.0
        else:
            sub["Volume"] = sub["Volume"].fillna(0.0)
        return sub if len(sub) >= min_rows else None
    except Exception:
        return None


def resample_weekly(df_d: pd.DataFrame) -> pd.DataFrame | None:
    """Gunluk mumlardan TradingView ile birebir (haftanin ilk islem gunu tarihli) haftalik OHLCV uretir."""
    if df_d is None or len(df_d) < 10:
        return None
    tmp = df_d.copy()
    tmp["_wk"] = tmp.index - pd.to_timedelta(tmp.index.weekday, unit="D")
    tmp["_dt"] = tmp.index
    w = tmp.groupby("_wk", sort=True).agg(
        _dt=("_dt", "first"),
        Open=("Open", "first"),
        High=("High", "max"),
        Low=("Low", "min"),
        Close=("Close", "last"),
        Volume=("Volume", "sum"),
    )
    w = w.set_index("_dt").dropna(subset=["Close"])
    w.index.name = None
    return w if len(w) >= 6 else None


def build_monthly_clean(df_d: pd.DataFrame | None, df_m_sub: pd.DataFrame | None) -> pd.DataFrame | None:
    """Son 3 yilin aylik mumlarini temiz 1G verisinden uretir, 10Y VWAP icin eski 1A gecmisiyle birlestirir."""
    if df_d is None or len(df_d) < 10:
        return df_m_sub
    cols = ["Open", "High", "Low", "Close", "Volume"]
    m_d = df_d[cols].resample("MS").agg(
        {"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}
    ).dropna(subset=["Close"])
    if df_m_sub is not None and len(m_d) > 2:
        m_d = m_d.iloc[1:]
        cut_dt = m_d.index[0]
        old_m = df_m_sub[df_m_sub.index < cut_dt][cols]
        merged = pd.concat([old_m, m_d]).sort_index()
        return merged if len(merged) >= 6 else df_m_sub
    return m_d if len(m_d) >= 6 else df_m_sub


def is_last_bar_live(last_dt: pd.Timestamp, mode: str, market: str, now_utc: datetime) -> bool:
    """Son mumun henuz kapanmamis acik mum olup olmadigini kesin belirler (Sifir Repaint)."""
    _, close_h = MARKET_HOURS_UTC.get(market, (13, 21))
    is_24h = market in ("FX", "CMD")

    if mode == "1G":
        if last_dt.date() < now_utc.date():
            return False
        if now_utc.weekday() >= 5 and not is_24h:
            return False
        cur_h = now_utc.hour + now_utc.minute / 60.0
        return cur_h < close_h

    if mode == "1H":
        if last_dt.isocalendar()[:2] != now_utc.isocalendar()[:2]:
            return False
        wd = now_utc.weekday()
        cur_h = now_utc.hour + now_utc.minute / 60.0
        if wd >= 5 or (wd == 4 and cur_h >= close_h):
            return False
        return True

    if mode == "1A":
        if (last_dt.year != now_utc.year) or (last_dt.month != now_utc.month):
            return False
        next_m = datetime(
            now_utc.year + (1 if now_utc.month == 12 else 0),
            1 if now_utc.month == 12 else now_utc.month + 1,
            1,
            tzinfo=timezone.utc,
        )
        days_in_m = (next_m - datetime(now_utc.year, now_utc.month, 1, tzinfo=timezone.utc)).days
        if now_utc.day >= days_in_m and now_utc.hour >= close_h:
            return False
        if (days_in_m - now_utc.day) <= 2 and now_utc.weekday() >= 5 and not is_24h:
            return False
        return True

    return False


def calc_frvp_clv(h, l, c, o, v, has_vol: bool, rows: int = 200, va_pct: float = 0.70):
    """v5.0 200 Satir FRVP (CME %70 Deger Alani -> POC / VAH / VAL / POC Vol)."""
    n = len(c)
    if n < 1:
        return None, None, None, 0.0
    if n == 1:
        p = float(c[0])
        return p, float(h[0]), float(l[0]), float(v[0]) if has_vol else 1.0

    p_hi, p_lo = float(np.max(h)), float(np.min(l))
    span = p_hi - p_lo
    if span <= 1e-9:
        return p_lo, p_hi, p_lo, float(np.sum(v)) if has_vol else float(n)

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
        return (p_hi + p_lo) * 0.5, p_hi, p_lo, 0.0

    poc_i = int(np.argmax(tot_arr))
    max_rv = float(tot_arr[poc_i])
    targ = tot_v * va_pct
    acc = max_rv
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
    return poc_p, vah_p, val_p, max_rv


def calc_period_bounds(dates: pd.DatetimeIndex, active_tfs: tuple):
    """Takvim bazli mevcut & onceki donem sinirlarini bulur (cekirdek: 12A / 3A / 1A)."""
    keys_map = {
        "12A": [d.year for d in dates],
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


def calc_welford_vwap(hlc3, vols, start_idx: int, end_idx: int | None = None):
    """v5.0 Welford Agirlikli VWAP & Standart Sapma (sayisal tasma korumali)."""
    if end_idx is None:
        end_idx = len(hlc3) - 1
    seg_p = hlc3[start_idx : end_idx + 1]
    seg_v = np.where(vols[start_idx : end_idx + 1] > 0, vols[start_idx : end_idx + 1], 1.0)
    if len(seg_p) == 0:
        return np.array([]), np.array([])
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


def tbl_short_nm(s: str) -> str:
    return (
        s.replace("Flip Direnç", "F.Dir")
        .replace("Flip Destek", "F.Dst")
        .replace("Direnç", "Dir")
        .replace("Talep", "Tlp")
    )


def lvl_rank(nm: str) -> int:
    rk = 50 if ("12A" in nm or "10Y" in nm) else (40 if "6A" in nm else (30 if "3A" in nm else (20 if "1A" in nm else 15)))
    if "POC" in nm or "VWAP" in nm:
        rk += 5
    return rk
def run_v50_tf(
    sub: pd.DataFrame,
    mode: str,
    price_scale: float,
    decimals: int,
    market: str,
    bench_series: pd.Series | None,
    bench_lbl: str,
    eff_idx_dxy: bool,
    dxy_corr: int,
    now_utc: datetime,
) -> dict | None:
    """Kurumsal Yapi & FRVP PRO [v5.0] — TradingView v5.0 ile %100 Birebir 1G / 1H / 1A Motoru."""
    if sub is None or len(sub) < 6:
        return None

    c = sub["Close"].values.astype(float) * price_scale
    o = sub["Open"].values.astype(float) * price_scale
    h = sub["High"].values.astype(float) * price_scale
    l = sub["Low"].values.astype(float) * price_scale
    v = sub["Volume"].values.astype(float)
    dates = sub.index
    n = len(c)

    is_monthly = mode == "1A"
    is_weekly = mode == "1H"
    is_daily = mode == "1G"
    use_2candle = is_daily

    # Varsayilan acik cekirdek (6A ve 1H kapali)
    if is_daily:
        active_tfs = ("12A", "3A", "1A")
        lb_52h, rvol_len, rs_len, vw_tag = 252, 20, 20, "12A"
    elif is_weekly:
        active_tfs = ("12A", "3A")
        lb_52h, rvol_len, rs_len, vw_tag = 52, 20, 20, "12A"
    else:
        active_tfs = ("12A",)
        lb_52h, rvol_len, rs_len, vw_tag = 12, 12, 12, "10Y"

    # Tamamlanmis Mum Kilidi (Hafta sonu / ay ortasi %0 sapma)
    is_live_open = is_last_bar_live(dates[-1], mode, market, now_utc)
    conf_i = (n - 2) if (is_live_open and n >= 3) else (n - 1)
    conf_i2 = (conf_i - 1) if conf_i >= 1 else None

    close = float(c[-1])
    open_ = float(o[-1])
    high = float(h[-1])
    low = float(l[-1])

    # ATR 14 (Wilder RMA) + ATR14 Destekli Akilli Mesafe Tavani
    prev_c_arr = np.roll(c, 1)
    prev_c_arr[0] = c[0]
    tr_arr = np.maximum(h - l, np.maximum(np.abs(h - prev_c_arr), np.abs(l - prev_c_arr)))
    atr_arr = pd.Series(tr_arr).ewm(alpha=1.0 / 14.0, adjust=False, min_periods=1).mean().values
    atr14 = float(atr_arr[-1]) if atr_arr[-1] > 0 else close * 0.015
    touch_tol = min(max(atr14 * 0.20, close * 0.002), close * 0.015)

    tf_max_ext_pct = 8.0 if is_monthly else (6.0 if is_weekly else 4.0)
    atr_ext_pct = ((2.0 * atr14) / close) * 100.0 if close > 0 else tf_max_ext_pct
    max_entry_dist = min(atr_ext_pct, tf_max_ext_pct)

    # Gercek 20B/12B Hacim & CLV Serisi (Sifir Pace RVOL Tahmini)
    vol_s = pd.Series(v)
    vol_sma_raw = vol_s.rolling(rvol_len, min_periods=rvol_len).mean()
    vol_sma_prev = vol_sma_raw.shift(1)
    cum_vol = np.cumsum(v)
    vol_sma_arr = np.zeros(n, dtype=float)
    for i in range(n):
        pv = vol_sma_prev.iloc[i]
        rv_raw = vol_sma_raw.iloc[i]
        if not pd.isna(pv) and pv > 0:
            vol_sma_arr[i] = float(pv)
        elif not pd.isna(rv_raw) and rv_raw > 0:
            vol_sma_arr[i] = float(rv_raw)
        elif i > 0:
            vol_sma_arr[i] = float((cum_vol[i] - v[i]) / float(i))
        else:
            vol_sma_arr[i] = float(v[i])

    v_tail = v[-min(rvol_len, n):]
    min_v_req = min(8, max(3, int(len(v_tail) * 0.5)))
    has_vol = (market != "FX") and (vol_sma_arr[-1] > 0) and (int(np.count_nonzero(v_tail)) >= min_v_req)

    raw_rvol_arr = np.where(vol_sma_arr > 0, v / np.maximum(vol_sma_arr, 1e-12), 1.0)
    bar_rng_arr = h - l
    clv_arr = np.where(
        bar_rng_arr > 0,
        np.clip((c - l) / np.maximum(bar_rng_arr, 1e-12), 0.0, 1.0),
        np.where(c > o, 1.0, np.where(c < o, 0.0, 0.5)),
    )
    clv = float(clv_arr[-1])

    # Tamamlanmis Mum Kayitlari & Fitil Oranlari
    confirm_c = float(c[conf_i])
    confirm_c2 = float(c[conf_i2]) if conf_i2 is not None else None
    confirm_o = float(o[conf_i])
    confirm_h = float(h[conf_i])
    confirm_l = float(l[conf_i])
    confirm_clv = float(clv_arr[conf_i])
    confirm_rvol = float(raw_rvol_arr[conf_i]) if has_vol else 1.0
    confirm_atr = float(atr_arr[conf_i])
    conf_rng = max(confirm_h - confirm_l, 1e-9)
    confirm_lo_wick = (min(confirm_o, confirm_c) - confirm_l) / conf_rng
    confirm_hi_wick = (confirm_h - max(confirm_o, confirm_c)) / conf_rng
    confirm_lo5_prev = float(np.min(l[max(0, conf_i - 5):conf_i])) if conf_i >= 5 else None
    confirm_hi5_prev = float(np.max(h[max(0, conf_i - 5):conf_i])) if conf_i >= 5 else None

    conf_high_vol = has_vol and confirm_rvol >= 1.5
    conf_is_green = confirm_c > confirm_o and confirm_clv >= 0.55
    conf_is_red = confirm_c < confirm_o and confirm_clv <= 0.45
    conf_accum = conf_high_vol and confirm_clv >= 0.65 and confirm_c >= confirm_o
    conf_dist = conf_high_vol and confirm_clv <= 0.35 and confirm_c <= confirm_o
    conf_absrb_bull = conf_high_vol and confirm_clv >= 0.50 and confirm_lo_wick >= 0.30 and not conf_dist
    conf_absrb = conf_high_vol and not conf_accum and not conf_dist

    # Canli Kirmizi / Yesil Mum Freni
    live_chg_pct = ((close - confirm_c) / confirm_c) * 100.0 if confirm_c > 0 else 0.0
    live_brake_thr = 3.0 if is_monthly else (2.5 if is_weekly else 1.5)
    live_red_brake = is_live_open and ((live_chg_pct <= -live_brake_thr) or (close < open_ and clv <= 0.30 and close < confirm_c))
    live_grn_brake = is_live_open and ((live_chg_pct >= live_brake_thr) or (close > open_ and clv >= 0.70 and close > confirm_c))

    # Son 5 Tamamlanmis Mum Hafizasi (Taze 1-2 Bar Kirilim & ⚡ Tespiti)
    cf_hist = []
    for back in range(0, min(5, conf_i + 1)):
        k = conf_i - back
        pck = float(c[k - 1]) if k >= 1 else None
        cf_hist.append(
            (
                float(c[k]),
                pck,
                float(o[k]),
                float(h[k]),
                float(l[k]),
                float(clv_arr[k]),
                float(raw_rvol_arr[k]) if has_vol else 1.0,
                float(atr_arr[k]),
            )
        )

    def flip_brk_up(lvl, cc, cc2, co, cclv, crv, catr):
        if not use_2candle:
            return cc > lvl
        two_ok = (cc2 is not None) and (cc > lvl) and (cc2 > lvl)
        buf = min(lvl * 0.005, (catr if catr > 0 else lvl * 0.01) * 0.25)
        vol_ok = (crv >= 1.5 and cclv >= 0.65) if has_vol else (cclv >= 0.70 and cc >= lvl + buf * 1.5)
        return two_ok or ((cc >= lvl + buf) and (cc >= co) and vol_ok)

    def flip_brk_dn(lvl, cc, cc2, co, cclv, crv, catr):
        if not use_2candle:
            return cc < lvl
        two_ok = (cc2 is not None) and (cc < lvl) and (cc2 < lvl)
        buf = min(lvl * 0.005, (catr if catr > 0 else lvl * 0.01) * 0.25)
        vol_ok = (crv >= 1.5 and cclv <= 0.35) if has_vol else (cclv <= 0.30 and cc <= lvl - buf * 1.5)
        return two_ok or ((cc <= lvl - buf) and (cc <= co) and vol_ok)

    def is_bull_fast(lvl):
        if not use_2candle or lvl is None:
            return False
        buf = min(lvl * 0.005, (confirm_atr if confirm_atr > 0 else lvl * 0.01) * 0.25)
        vol_ok = (confirm_rvol >= 1.5 and confirm_clv >= 0.65) if has_vol else (confirm_clv >= 0.70 and confirm_c >= lvl + buf * 1.5)
        return confirm_c >= lvl + buf and confirm_c >= confirm_o and close > lvl and vol_ok

    def is_bear_fast(lvl):
        if not use_2candle or lvl is None:
            return False
        buf = min(lvl * 0.005, (confirm_atr if confirm_atr > 0 else lvl * 0.01) * 0.25)
        vol_ok = (confirm_rvol >= 1.5 and confirm_clv <= 0.35) if has_vol else (confirm_clv <= 0.30 and confirm_c <= lvl - buf * 1.5)
        return confirm_c <= lvl - buf and confirm_c <= confirm_o and close < lvl and vol_ok

    def is_bull_conf(lvl):
        if lvl is None:
            return False
        if use_2candle:
            return ((confirm_c2 is not None and confirm_c > lvl and confirm_c2 > lvl and close > lvl) or is_bull_fast(lvl))
        return confirm_c > lvl and close > lvl

    def is_bear_conf(lvl):
        if lvl is None:
            return False
        if use_2candle:
            return ((confirm_c2 is not None and confirm_c < lvl and confirm_c2 < lvl and close < lvl) or is_bear_fast(lvl))
        return confirm_c < lvl and close < lvl

    def is_fresh_fast_bull(lvl):
        if not use_2candle or not cf_hist or lvl is None or close <= lvl:
            return False
        for ck, pck, ok, hk, lk, clvk, rvk, atrk in cf_hist[:2]:
            if ck <= lvl:
                return False
            buf_k = min(lvl * 0.005, (atrk if atrk > 0 else lvl * 0.01) * 0.25)
            vok_k = (rvk >= 1.5 and clvk >= 0.65) if has_vol else (clvk >= 0.70 and ck >= lvl + buf_k * 1.5)
            from_b = (pck is not None and pck <= lvl) or (ok <= lvl) or (lk <= lvl * 1.003)
            if from_b and ck >= lvl + buf_k and ck >= ok and vok_k:
                return True
        return False

    def is_fresh_fast_bear(lvl):
        if not use_2candle or not cf_hist or lvl is None or close >= lvl:
            return False
        for ck, pck, ok, hk, lk, clvk, rvk, atrk in cf_hist[:2]:
            if ck >= lvl:
                return False
            buf_k = min(lvl * 0.005, (atrk if atrk > 0 else lvl * 0.01) * 0.25)
            vok_k = (rvk >= 1.5 and clvk <= 0.35) if has_vol else (clvk <= 0.30 and ck <= lvl - buf_k * 1.5)
            from_a = (pck is not None and pck >= lvl) or (ok >= lvl) or (hk >= lvl * 0.997)
            if from_a and ck <= lvl - buf_k and ck <= ok and vok_k:
                return True
        return False

    def is_fresh_bull_brk(lvl):
        if lvl is None or not is_bull_conf(lvl) or not cf_hist:
            return False
        if is_fresh_fast_bull(lvl):
            return True
        if use_2candle:
            if len(cf_hist) >= 2:
                c0 = cf_hist[0][0]
                c1, pc1, o1, _, l1, _, _, _ = cf_hist[1]
                if c0 > lvl and c1 > lvl and ((pc1 is not None and pc1 <= lvl) or o1 <= lvl or l1 <= lvl * 1.003):
                    return True
            if len(cf_hist) >= 3:
                c0, c1 = cf_hist[0][0], cf_hist[1][0]
                c2, pc2, o2, _, l2, _, _, _ = cf_hist[2]
                if c0 > lvl and c1 > lvl and c2 > lvl and ((pc2 is not None and pc2 <= lvl) or o2 <= lvl or l2 <= lvl * 1.003):
                    return True
        else:
            for ck, pck, ok, _, lk, _, _, _ in cf_hist[:2]:
                if ck <= lvl:
                    return False
                if (pck is not None and pck <= lvl) or ok <= lvl or lk <= lvl * 1.003:
                    return True
        return False

    def is_fresh_bear_brk(lvl):
        if lvl is None or not is_bear_conf(lvl) or not cf_hist:
            return False
        if is_fresh_fast_bear(lvl):
            return True
        if use_2candle:
            if len(cf_hist) >= 2:
                c0 = cf_hist[0][0]
                c1, pc1, o1, h1, _, _, _, _ = cf_hist[1]
                if c0 < lvl and c1 < lvl and ((pc1 is not None and pc1 >= lvl) or o1 >= lvl or h1 >= lvl * 0.997):
                    return True
            if len(cf_hist) >= 3:
                c0, c1 = cf_hist[0][0], cf_hist[1][0]
                c2, pc2, o2, h2, _, _, _, _ = cf_hist[2]
                if c0 < lvl and c1 < lvl and c2 < lvl and ((pc2 is not None and pc2 >= lvl) or o2 >= lvl or h2 >= lvl * 0.997):
                    return True
        else:
            for ck, pck, ok, hk, _, _, _, _ in cf_hist[:2]:
                if ck >= lvl:
                    return False
                if (pck is not None and pck >= lvl) or ok >= lvl or hk >= lvl * 0.997:
                    return True
        return False

    # Takvim sinirlari & Welford VWAP (1G/1H: 12A · 1A: 10Y) + Bagimsiz ONC.12A VWAP
    bounds = calc_period_bounds(dates, active_tfs)
    hlc3 = (h + l + c) / 3.0
    vw_vols = v if has_vol else np.ones(n, dtype=float)

    if is_monthly:
        cur_dec = dates[-1].year // 10
        vw_start = 0
        for idx_d in range(n - 1, -1, -1):
            if dates[idx_d].year // 10 != cur_dec:
                vw_start = idx_d + 1
                break
    else:
        vw_start = bounds["12A"][0]

    vw_arr, sd_arr = calc_welford_vwap(hlc3, vw_vols, vw_start)
    vwap_val = float(vw_arr[-1]) if len(vw_arr) > 0 else None
    stdev = float(sd_arr[-1]) if len(sd_arr) > 0 else 0.0
    vwap_z = ((close - vwap_val) / stdev) if (vwap_val is not None and stdev > 0) else 0.0
    vw_bars = len(vw_arr)
    vw_off = 4 if vw_bars >= 5 else max(0, min(vw_bars - 1, 4))
    vw_prev = float(vw_arr[-1 - vw_off]) if vw_bars >= 2 else vwap_val
    vwap_slp = (((vwap_val - vw_prev) / vw_prev) * 100.0) if (vw_bars >= 2 and vwap_val and vw_prev and vw_prev > 0) else 0.0

    # Tamamlanmis Mum VWAP & Bantlari (Stop Avi / Taze Kirilim Teyidi)
    c_vw_rel = conf_i - vw_start
    if 0 <= c_vw_rel < len(vw_arr):
        conf_vwap_val = float(vw_arr[c_vw_rel])
        conf_sd = float(sd_arr[c_vw_rel])
        conf_vwap_z = ((confirm_c - conf_vwap_val) / conf_sd) if conf_sd > 0 else 0.0
        conf_u1, conf_l1 = conf_vwap_val + conf_sd, conf_vwap_val - conf_sd
        conf_u2, conf_l2 = conf_vwap_val + 2.0 * conf_sd, conf_vwap_val - 2.0 * conf_sd
    else:
        conf_vwap_val, conf_vwap_z = vwap_val, vwap_z
        conf_u1 = (vwap_val + stdev) if vwap_val is not None else None
        conf_l1 = (vwap_val - stdev) if vwap_val is not None else None
        conf_u2 = (vwap_val + 2.0 * stdev) if vwap_val is not None else None
        conf_l2 = (vwap_val - 2.0 * stdev) if vwap_val is not None else None

    # Bagimsiz ONC.12A VWAP
    prev_vwap12_val = None
    _, _, p12_s, p12_e = bounds["12A"]
    if p12_s is not None and p12_e is not None and p12_e >= p12_s:
        pvw_arr, _ = calc_welford_vwap(hlc3, vw_vols, p12_s, p12_e)
        if len(pvw_arr) > 0:
            prev_vwap12_val = float(pvw_arr[-1])

    # Yuvarlanan 52H Konum (%0-100) + Gap Korumali CLV 52H Alici/Satici
    w52 = min(lb_52h, n)
    hi_52w = float(np.max(h[-w52:]))
    lo_52w = float(np.min(l[-w52:]))
    pos_52w = max(0.0, min(100.0, ((close - lo_52w) / (hi_52w - lo_52w)) * 100.0)) if hi_52w > lo_52w else 50.0
    dd_52w = ((close - hi_52w) / hi_52w) * 100.0 if hi_52w > 0 else 0.0
    up_52w = ((close - lo_52w) / lo_52w) * 100.0 if lo_52w > 0 else 999.0
    is_52w_high = pos_52w >= 97.0 or dd_52w >= -0.5
    is_52w_low = (not is_52w_high) and (pos_52w <= 3.0 or up_52w <= 2.0)

    buy_pct_52w = None
    if has_vol:
        s52 = max(0, n - w52)
        up_52_sum, dn_52_sum = 0.0, 0.0
        for i in range(s52, n):
            vi = float(v[i])
            if vi <= 0:
                continue
            ref_c = float(c[i - 1]) if i > 0 else float(o[i])
            tr_hi = max(float(h[i]), ref_c)
            tr_lo = min(float(l[i]), ref_c)
            clv_gap = max(0.0, min(1.0, (float(c[i]) - tr_lo) / (tr_hi - tr_lo))) if tr_hi > tr_lo else float(clv_arr[i])
            up_52_sum += vi * clv_gap
            dn_52_sum += vi * (1.0 - clv_gap)
        tot_52_v = up_52_sum + dn_52_sum
        if tot_52_v > 0:
            buy_pct_52w = (up_52_sum / tot_52_v) * 100.0

    # Endeks & Goreli Guc (RS) — TV v5.0 Birebir
    sym_bar_chg = ((close - float(c[-2])) / float(c[-2])) * 100.0 if n >= 2 and c[-2] != 0 else None
    sym_rs_chg = ((close - float(c[-1 - rs_len])) / float(c[-1 - rs_len])) * 100.0 if n > rs_len and c[-1 - rs_len] != 0 else sym_bar_chg
    idx_bar_chg, idx_12m_chg, idx_rs_chg = None, None, None
    if bench_series is not None and len(bench_series) >= 3:
        b_al = bench_series.reindex(dates, method="ffill").dropna()
        if len(b_al) >= 2:
            b_last = float(b_al.iloc[-1])
            b_prev = float(b_al.iloc[-2])
            if b_prev != 0:
                idx_bar_chg = ((b_last - b_prev) / b_prev) * 100.0
            b_12_idx = max(0, len(b_al) - 1 - lb_52h)
            b_12 = float(b_al.iloc[b_12_idx])
            if b_12 != 0:
                idx_12m_chg = ((b_last - b_12) / b_12) * 100.0
            if len(b_al) > rs_len:
                b_rs0 = float(b_al.iloc[-1 - rs_len])
                if b_rs0 != 0:
                    idx_rs_chg = ((b_last - b_rs0) / b_rs0) * 100.0

    rs_diff = (sym_bar_chg - idx_bar_chg) if (sym_bar_chg is not None and idx_bar_chg is not None) else None
    eff_rs_diff = (sym_rs_chg - idx_rs_chg) if (sym_rs_chg is not None and idx_rs_chg is not None) else rs_diff

    # ---- KURUMSAL CEKIRDEK SEVIYELERI & HAVUZLARI (TV v5.0 AGIRLIKLARIYLA BIREBIR) ----
    tf_weights = {
        "12A": (3.0, 2.0, True),
        "3A": (2.0, 1.5, True),
        "1A": (1.2, 0.0, False),
    }
    core_pools = []
    core_lvls = []
    p12_poc_val = None
    p12_valid = False

    for tf in active_tfs:
        w_main, w_va, need_prev_frvp = tf_weights[tf]
        cs, ce, ps, pe = bounds[tf]

        co = float(o[cs])
        core_lvls.append({"p": co, "nm": f"{tf} Aç", "w": w_main})

        poc_p, vah_p, val_p, _ = calc_frvp_clv(h[cs:ce + 1], l[cs:ce + 1], c[cs:ce + 1], o[cs:ce + 1], v[cs:ce + 1], has_vol, rows=200)
        if poc_p is not None:
            core_lvls.append({"p": poc_p, "nm": f"{tf} POC", "w": w_main})
            if w_va > 0:
                core_lvls.append({"p": vah_p, "nm": f"{tf} VAH", "w": w_va})
                core_lvls.append({"p": val_p, "nm": f"{tf} VAL", "w": w_va})

        if need_prev_frvp and ps is not None and pe is not None and pe >= ps:
            ppoc, pvah, pval, _ = calc_frvp_clv(h[ps:pe + 1], l[ps:pe + 1], c[ps:pe + 1], o[ps:pe + 1], v[ps:pe + 1], has_vol, rows=200)
            if ppoc is not None:
                poc_init_side = 1 if o[cs] > ppoc else (-1 if o[cs] < ppoc else 0)
                poc_mitigated = False
                conf_bars = 0
                for k in range(cs, conf_i + 1):
                    ck = float(c[k])
                    ck2 = float(c[k - 1]) if (conf_bars >= 1 and k >= 1) else None
                    conf_bars += 1
                    if poc_init_side == 0:
                        poc_init_side = 1 if ck > ppoc else (-1 if ck < ppoc else 0)
                    elif poc_init_side == 1:
                        if flip_brk_dn(ppoc, ck, ck2, float(o[k]), float(clv_arr[k]), float(raw_rvol_arr[k]) if has_vol else 1.0, float(atr_arr[k])):
                            poc_mitigated = True
                            break
                    elif poc_init_side == -1:
                        if flip_brk_up(ppoc, ck, ck2, float(o[k]), float(clv_arr[k]), float(raw_rvol_arr[k]) if has_vol else 1.0, float(atr_arr[k])):
                            poc_mitigated = True
                            break

                if tf == "12A":
                    p12_valid = True
                    p12_poc_val = ppoc

                if not poc_mitigated:
                    core_lvls.append({"p": ppoc, "nm": f"ÖNC.{tf} POC", "w": w_main})
                if w_va > 0:
                    core_lvls.append({"p": pvah, "nm": f"ÖNC.{tf} VAH", "w": w_va})
                    core_lvls.append({"p": pval, "nm": f"ÖNC.{tf} VAL", "w": w_va})

        if ps is not None and pe is not None and pe >= ps:
            po, pc = float(o[ps]), float(c[pe])
            ph, pl_ = float(np.max(h[ps:pe + 1])), float(np.min(l[ps:pe + 1]))
            b_top, b_bot = max(po, pc), min(po, pc)
            p_rng = max(ph - pl_, close * 0.0002)
            m_zh = max(close * 0.0002, p_rng * 0.02)
            u_bot = (ph - m_zh) if (ph - b_top) < m_zh else b_top
            d_top = (pl_ + m_zh) if (b_bot - pl_) < m_zh else b_bot
            m_val, e_val = (b_top + b_bot) * 0.5, (ph + pl_) * 0.5
            e_top, e_bot = max(m_val, e_val), min(m_val, e_val)
            if e_top - e_bot < close * 0.0001:
                e_top += close * 0.00005
                e_bot -= close * 0.00005

            protect_eq = tf == "12A"
            up_fl, up_dead, dn_fl, dn_dead, eq_dead = False, False, False, False, False
            run_h, run_l = -1e18, 1e18
            for k in range(cs, conf_i + 1):
                ck = float(c[k])
                ck2 = float(c[k - 1]) if k >= 1 else None
                ok_k, clvk = float(o[k]), float(clv_arr[k])
                rvk = float(raw_rvol_arr[k]) if has_vol else 1.0
                atrk = float(atr_arr[k])
                run_h = max(run_h, float(h[k]))
                run_l = min(run_l, float(l[k]))
                if not up_dead:
                    if not up_fl and flip_brk_up(ph, ck, ck2, ok_k, clvk, rvk, atrk):
                        up_fl = True
                    elif up_fl and flip_brk_dn(u_bot, ck, ck2, ok_k, clvk, rvk, atrk):
                        up_dead = True
                if not dn_dead:
                    if not dn_fl and flip_brk_dn(pl_, ck, ck2, ok_k, clvk, rvk, atrk):
                        dn_fl = True
                    elif dn_fl and flip_brk_up(d_top, ck, ck2, ok_k, clvk, rvk, atrk):
                        dn_dead = True
                if (not protect_eq) and (not eq_dead):
                    e_out = flip_brk_up(e_top, ck, ck2, ok_k, clvk, rvk, atrk) or flip_brk_dn(e_bot, ck, ck2, ok_k, clvk, rvk, atrk)
                    if (run_h > e_top and run_l < e_bot) and e_out:
                        eq_dead = True

            if not up_dead:
                core_pools.append({
                    "top": ph, "bot": u_bot,
                    "dir": 1 if up_fl else -1,
                    "base": f"{tf} {'Flip Destek' if up_fl else 'Direnç'}",
                    "w": w_main,
                })
            if not eq_dead:
                core_pools.append({
                    "top": e_top, "bot": e_bot,
                    "dir": 0,
                    "base": f"{tf} Orta",
                    "w": w_main * 0.6,
                })
            if not dn_dead:
                core_pools.append({
                    "top": d_top, "bot": pl_,
                    "dir": -1 if dn_fl else 1,
                    "base": f"{tf} {'Flip Direnç' if dn_fl else 'Talep'}",
                    "w": w_main,
                })

    if vwap_val is not None:
        core_lvls.append({"p": vwap_val, "nm": f"{vw_tag} VWAP", "w": 3.0})
    if prev_vwap12_val is not None:
        core_lvls.append({"p": prev_vwap12_val, "nm": "ÖNC.12A VWAP", "w": 3.0})

    # ---- v5.0 KURUMSAL MASA TARAMA & LİKİDİTE SÜPÜRME (STOP AVI) MOTORU ----
    base_bull_sweep = confirm_lo_wick >= 0.35 and confirm_clv >= 0.65 and (not has_vol or confirm_rvol >= 1.2)
    base_bear_sweep = confirm_hi_wick >= 0.35 and confirm_clv <= 0.35 and (not has_vol or confirm_rvol >= 1.2)

    n_abv, n_blw = 0, 0
    w_abv, w_blw = 0.0, 0.0
    nr_res_d, nr_res_nm, nr_res_p = 1e10, "Yok", None
    nr_sup_d, nr_sup_nm, nr_sup_p = 1e10, "Yok", None
    in_res_top_d, in_res_top_nm, in_res_top_p = 1e10, "", None
    in_sup_bot_d, in_sup_bot_nm, in_sup_bot_p = 1e10, "", None
    in_test, wait_2nd = False, False
    fresh_bull_brk, fresh_bear_brk = False, False
    fast_bull_brk, fast_bear_brk = False, False
    fresh_bull_nm, fresh_bear_nm = "", ""
    vwap_poc_cf = False
    in_sup_pool, in_res_pool = False, False
    swept_bull_lvl, swept_bear_lvl = False, False
    swept_bull_nm, swept_bear_nm = "", ""
    touch_cnt, best_t_rk, best_t_df, best_t_nm = 0, -1, 1e10, ""
    best_fb_rk, best_fs_rk, best_sb_rk, best_ss_rk = -1, -1, -1, -1

    for lv in core_lvls:
        p_lv, nm_lv, w_lv = lv["p"], lv["nm"], lv["w"]
        df = abs(close - p_lv)
        rk_l = lvl_rank(nm_lv)

        if base_bull_sweep and confirm_l < p_lv and confirm_c > p_lv and close > p_lv:
            swept_bull_lvl = True
            if rk_l > best_sb_rk:
                best_sb_rk, swept_bull_nm = rk_l, nm_lv
        if base_bear_sweep and confirm_h > p_lv and confirm_c < p_lv and close < p_lv:
            swept_bear_lvl = True
            if rk_l > best_ss_rk:
                best_ss_rk, swept_bear_nm = rk_l, nm_lv

        if vwap_val is not None and "POC" in nm_lv and abs(vwap_val - p_lv) / max(vwap_val, 1e-4) <= 0.006:
            vwap_poc_cf = True

        if close > p_lv:
            if w_lv > 0:
                n_abv += 1
                w_abv += w_lv
            pct_s = ((close - p_lv) / max(close, 1e-4)) * 100.0
            if pct_s < nr_sup_d:
                nr_sup_d, nr_sup_nm, nr_sup_p = pct_s, nm_lv, p_lv
        elif close < p_lv:
            if w_lv > 0:
                n_blw += 1
                w_blw += w_lv
            pct_r = ((p_lv - close) / max(close, 1e-4)) * 100.0
            if pct_r < nr_res_d:
                nr_res_d, nr_res_nm, nr_res_p = pct_r, nm_lv, p_lv

        if df <= max(touch_tol, p_lv * 0.003):
            in_test = True
            touch_cnt += 1
            if rk_l > best_t_rk or (rk_l == best_t_rk and df < best_t_df):
                best_t_rk, best_t_df, best_t_nm = rk_l, df, nm_lv

        bf_lv = is_fresh_fast_bull(p_lv)
        sf_lv = is_fresh_fast_bear(p_lv)
        br_lv = bf_lv or is_fresh_bull_brk(p_lv)
        sr_lv = sf_lv or is_fresh_bear_brk(p_lv)
        if bf_lv:
            fast_bull_brk = True
        if br_lv:
            fresh_bull_brk = True
            if rk_l > best_fb_rk:
                best_fb_rk, fresh_bull_nm = rk_l, nm_lv
        if sf_lv:
            fast_bear_brk = True
        if sr_lv:
            fresh_bear_brk = True
            if rk_l > best_fs_rk:
                best_fs_rk, fresh_bear_nm = rk_l, nm_lv

        if df <= atr14 * 3.0 and not bf_lv and not sf_lv and not is_bull_fast(p_lv) and not is_bear_fast(p_lv):
            btwn_live = (close > p_lv and confirm_c < p_lv) or (close < p_lv and confirm_c > p_lv)
            btwn_c2 = use_2candle and (confirm_c2 is not None) and (
                (confirm_c > p_lv and confirm_c2 <= p_lv) or (confirm_c < p_lv and confirm_c2 >= p_lv)
            )
            if btwn_live or btwn_c2:
                wait_2nd = True

    # VWAP ±1σ ve ±2σ Bantlari Uzerinden Taze Kirilim & Stop Avi Teyidi
    for idx_v, (vlp, vnm) in enumerate([(conf_l2, "VWAP -2σ"), (conf_l1, "VWAP -1σ"), (conf_u1, "VWAP +1σ"), (conf_u2, "VWAP +2σ")]):
        if vlp is None:
            continue
        rk_v = 45 if idx_v in (0, 3) else 35
        if base_bull_sweep and confirm_l < vlp and confirm_c > vlp and close > vlp:
            swept_bull_lvl = True
            if rk_v > best_sb_rk:
                best_sb_rk, swept_bull_nm = rk_v, vnm
        if base_bear_sweep and confirm_h > vlp and confirm_c < vlp and close < vlp:
            swept_bear_lvl = True
            if rk_v > best_ss_rk:
                best_ss_rk, swept_bear_nm = rk_v, vnm
        if idx_v <= 1:
            if is_fresh_fast_bull(vlp):
                fast_bull_brk, fresh_bull_brk = True, True
                if rk_v > best_fb_rk:
                    best_fb_rk, fresh_bull_nm = rk_v, vnm
            elif is_fresh_bull_brk(vlp):
                fresh_bull_brk = True
                if rk_v > best_fb_rk:
                    best_fb_rk, fresh_bull_nm = rk_v, vnm
        if is_fresh_fast_bear(vlp):
            fast_bear_brk, fresh_bear_brk = True, True
            if rk_v > best_fs_rk:
                best_fs_rk, fresh_bear_nm = rk_v, vnm
        elif is_fresh_bear_brk(vlp):
            fresh_bear_brk = True
            if rk_v > best_fs_rk:
                best_fs_rk, fresh_bear_nm = rk_v, vnm

    if base_bull_sweep and confirm_lo5_prev is not None and confirm_l < confirm_lo5_prev and confirm_c > confirm_lo5_prev and close > confirm_lo5_prev:
        if not swept_bull_lvl:
            swept_bull_lvl, swept_bull_nm = True, "5B Dip"
    if base_bear_sweep and confirm_hi5_prev is not None and confirm_h > confirm_hi5_prev and confirm_c < confirm_hi5_prev and close < confirm_hi5_prev:
        if not swept_bear_lvl:
            swept_bear_lvl, swept_bear_nm = True, "5B Zirve"

    hit_parts = []
    for p in core_pools:
        pt, pb, pd_, pbase, pw = p["top"], p["bot"], p["dir"], p["base"], p["w"]
        rk_p = 50 if pbase.startswith("12A") else (30 if pbase.startswith("3A") else 20)

        if base_bull_sweep and pd_ == 1 and confirm_l <= pt and confirm_c >= pb and close >= pb:
            swept_bull_lvl = True
            if rk_p > best_sb_rk:
                best_sb_rk, swept_bull_nm = rk_p, pbase
        if base_bear_sweep and pd_ == -1 and confirm_h >= pb and confirm_c <= pt and close <= pt:
            swept_bear_lvl = True
            if rk_p > best_ss_rk:
                best_ss_rk, swept_bear_nm = rk_p, pbase

        bf_p = is_fresh_fast_bull(pt)
        sf_p = is_fresh_fast_bear(pb)
        br_p = bf_p or is_fresh_bull_brk(pt)
        sr_p = sf_p or is_fresh_bear_brk(pb)
        if bf_p:
            fast_bull_brk = True
        if br_p:
            fresh_bull_brk = True
            if rk_p > best_fb_rk:
                best_fb_rk, fresh_bull_nm = rk_p, pbase
        if sf_p:
            fast_bear_brk = True
        if sr_p:
            fresh_bear_brk = True
            if rk_p > best_fs_rk:
                best_fs_rk, fresh_bear_nm = rk_p, pbase

        if pb <= close <= pt:
            in_test = True
            if pd_ == 1:
                in_sup_pool = True
                if pb < close:
                    ps_in = ((close - pb) / max(close, 1e-4)) * 100.0
                    if ps_in < in_sup_bot_d:
                        in_sup_bot_d, in_sup_bot_nm, in_sup_bot_p = ps_in, pbase, pb
            elif pd_ == -1:
                in_res_pool = True
                if pt > close:
                    pr_in = ((pt - close) / max(close, 1e-4)) * 100.0
                    if pr_in < in_res_top_d:
                        in_res_top_d, in_res_top_nm, in_res_top_p = pr_in, pbase, pt
            hit_parts.append((rk_p, tbl_short_nm(pbase)))
        elif pb > close:
            if pw > 0:
                n_blw += 1
                w_blw += pw
            pr = ((pb - close) / max(close, 1e-4)) * 100.0
            if pr < nr_res_d:
                nr_res_d, nr_res_nm, nr_res_p = pr, pbase, pb
            if (pb - close) <= atr14 * 3.0 and not sf_p and not is_bear_fast(pb):
                if (close < pb and confirm_c > pb) or (use_2candle and confirm_c2 is not None and confirm_c < pb and confirm_c2 >= pb):
                    wait_2nd = True
        elif pt < close:
            if pw > 0:
                n_abv += 1
                w_abv += pw
            ps_ = ((close - pt) / max(close, 1e-4)) * 100.0
            if ps_ < nr_sup_d:
                nr_sup_d, nr_sup_nm, nr_sup_p = ps_, pbase, pt
            if (close - pt) <= atr14 * 3.0 and not bf_p and not is_bull_fast(pt):
                if (close > pt and confirm_c < pt) or (use_2candle and confirm_c2 is not None and confirm_c > pt and confirm_c2 <= pt):
                    wait_2nd = True

    if in_res_top_d < nr_res_d:
        d_res_d, d_res_nm, d_res_p = in_res_top_d, in_res_top_nm, in_res_top_p
    else:
        d_res_d, d_res_nm, d_res_p = nr_res_d, nr_res_nm, nr_res_p

    if in_sup_bot_d < nr_sup_d:
        d_sup_d, d_sup_nm, d_sup_p = in_sup_bot_d, in_sup_bot_nm, in_sup_bot_p
    else:
        d_sup_d, d_sup_nm, d_sup_p = nr_sup_d, nr_sup_nm, nr_sup_p

    konum_tx = "Açık Alan"
    if hit_parts:
        hit_parts.sort(key=lambda x: -x[0])
        uniq_parts = []
        for _, nm_s in hit_parts:
            if nm_s not in uniq_parts:
                uniq_parts.append(nm_s)
        show_u = uniq_parts[:2]
        if len(uniq_parts) > 2:
            show_u[-1] += f" +{len(uniq_parts) - 2}"
        konum_tx = " · ".join(show_u)
    elif swept_bull_lvl and swept_bull_nm:
        konum_tx = "Süpür↑ " + tbl_short_nm(swept_bull_nm)
    elif swept_bear_lvl and swept_bear_nm:
        konum_tx = "Süpür↓ " + tbl_short_nm(swept_bear_nm)
    elif touch_cnt > 0:
        konum_tx = tbl_short_nm(best_t_nm) + (f" +{touch_cnt - 1}" if touch_cnt > 1 else "")
    elif fresh_bull_brk and fresh_bull_nm:
        konum_tx = "Kır↑ " + tbl_short_nm(fresh_bull_nm)
    elif fresh_bear_brk and fresh_bear_nm:
        konum_tx = "Kır↓ " + tbl_short_nm(fresh_bear_nm)
        # ---- v5.0 ONAY, 5 VWAP BOLGESI, 4 SUTUNLU PUAN & SIMETRIK KARAR MOTORU ----
    onay_tx = "Açık · Nötr"
    if in_test:
        onay_tx = "Testte"
    elif fast_bull_brk and not fast_bear_brk:
        onay_tx = "Üst Onay ⚡"
    elif fast_bear_brk and not fast_bull_brk:
        onay_tx = "Alt Onay ⚡"
    elif wait_2nd:
        onay_tx = "1/2 Bekle"
    elif fresh_bull_brk and not fresh_bear_brk:
        onay_tx = "Üst Onay"
    elif fresh_bear_brk and not fresh_bull_brk:
        onay_tx = "Alt Onay"
    elif nr_sup_p is not None and is_bull_conf(nr_sup_p) and (nr_res_d >= 1.5 or nr_sup_d < nr_res_d):
        onay_tx = "Üst Onay"
    elif nr_res_p is not None and is_bear_conf(nr_res_p) and (nr_sup_d >= 1.5 or nr_res_d < nr_sup_d):
        onay_tx = "Alt Onay"

    eff_rs_thr = 1.5 if idx_rs_chg is not None else 0.2
    dxy_rs_thr = 2.0 if n > rs_len else 0.5
    idx_data_ok = (idx_bar_chg is not None) or (idx_12m_chg is not None)
    idx_bar_neg = dxy_corr != 0 and idx_bar_chg is not None and (idx_bar_chg > 0 if dxy_corr == -1 else idx_bar_chg < 0)
    idx_12m_pos = dxy_corr != 0 and idx_12m_chg is not None and (idx_12m_chg < 0 if dxy_corr == -1 else idx_12m_chg > 0)
    idx_12m_neg = dxy_corr != 0 and idx_12m_chg is not None and (idx_12m_chg > 0 if dxy_corr == -1 else idx_12m_chg < 0)
    idx_rs_neg = dxy_corr != 0 and idx_rs_chg is not None and (idx_rs_chg > 0 if dxy_corr == -1 else idx_rs_chg < 0)
    is_rs_leader = (sym_rs_chg is not None and sym_rs_chg >= dxy_rs_thr) if eff_idx_dxy else (eff_rs_diff is not None and eff_rs_diff >= eff_rs_thr)
    is_rs_weak = (sym_rs_chg is not None and sym_rs_chg <= -dxy_rs_thr) if eff_idx_dxy else (eff_rs_diff is not None and eff_rs_diff <= -eff_rs_thr)
    idx_hard_dn = dxy_corr != 0 and idx_bar_chg is not None and (
        (idx_bar_chg >= 0.8 if dxy_corr == -1 else idx_bar_chg <= -0.8) if eff_idx_dxy else (idx_bar_chg <= -1.2)
    )
    idx_headwind = idx_data_ok and dxy_corr != 0 and not is_rs_leader and (
        (idx_12m_neg and (is_rs_weak or idx_bar_neg or idx_rs_neg))
        or (idx_hard_dn and (not idx_12m_pos or is_rs_weak))
        or (idx_rs_neg and is_rs_weak)
    )

    has_vw = vwap_val is not None
    z_dip = has_vw and vwap_z <= -2.0
    z_disc = has_vw and (-2.0 < vwap_z < -0.3)
    z_prem = has_vw and (1.0 <= vwap_z < 2.0)
    z_ext = has_vw and vwap_z >= 2.0

    valid_bull_sweep = base_bull_sweep and (swept_bull_lvl or (has_vw and conf_vwap_z <= -0.5)) and not in_res_pool
    valid_bear_sweep = base_bear_sweep and (swept_bear_lvl or (has_vw and conf_vwap_z >= 1.0) or is_52w_high)
    bp_i = int(round(max(0.0, min(100.0, buy_pct_52w)))) if (has_vol and buy_pct_52w is not None) else None

    # 1. Makro Capa (45 Puan)
    o12_val = float(o[bounds["12A"][0]])
    m_pts, m_max = 0.0, 0.0
    m_max += 14.0
    m_pts += 14.0 if is_bull_conf(o12_val) else (9.0 if close >= o12_val else (0.0 if is_bear_conf(o12_val) else 4.5))
    if has_vw:
        m_max += 16.0
        vw_p = (16.0 if vwap_slp > 0.05 else (13.0 if vwap_slp >= -0.05 else 9.0)) if close >= vwap_val else (6.0 if vwap_slp > 0.05 else 1.5)
        m_pts += vw_p
    if prev_vwap12_val is not None:
        m_max += 8.0
        m_pts += 8.0 if is_bull_conf(prev_vwap12_val) else (5.5 if close >= prev_vwap12_val else (0.0 if is_bear_conf(prev_vwap12_val) else 2.5))
    if p12_valid and p12_poc_val is not None:
        m_max += 7.0
        m_pts += 7.0 if close >= p12_poc_val else 1.0
    s_macro = (m_pts / m_max) * 45.0 if m_max > 0 else 22.5

    # 2. Orta Vade Yapi & 52H Konum (30 Puan)
    w_tot = w_abv + w_blw
    s_struct = ((w_abv / w_tot) * 20.0 if w_tot > 0 else 10.0) + (pos_52w / 100.0) * 10.0

    # 3. Tamamlanmis Akis & Konfirmasyon (15 Puan)
    bull_conf_ok = onay_tx in ("Üst Onay", "Üst Onay ⚡")
    bear_conf_ok = onay_tx in ("Alt Onay", "Alt Onay ⚡")
    fast_bull_ok = onay_tx == "Üst Onay ⚡"
    fast_bear_ok = onay_tx == "Alt Onay ⚡"
    s_flow = 7.5
    if fast_bull_ok:
        s_flow += 4.5
    elif bull_conf_ok:
        s_flow += 3.0
    elif fast_bear_ok:
        s_flow -= 4.5
    elif bear_conf_ok:
        s_flow -= 3.0
    if valid_bull_sweep or conf_accum:
        s_flow += 2.5
    elif valid_bear_sweep or conf_dist:
        s_flow -= 2.5
    if bp_i is not None:
        s_flow += 1.5 if bp_i >= 55 else (-1.5 if bp_i <= 45 else 0.0)
    s_flow = max(0.0, min(15.0, s_flow))

    # 4. Endeks & Goreli Guc RS (10 Puan)
    s_rs = 5.0
    if idx_data_ok:
        if is_rs_leader:
            s_rs = 10.0 if idx_12m_pos else 8.0
        elif idx_headwind:
            s_rs = 0.5 if is_rs_weak else 2.5
        elif is_rs_weak:
            s_rs = 2.0
        elif idx_12m_pos:
            s_rs = 7.0

    inst_score = int(round(max(0.0, min(100.0, s_macro + s_struct + s_flow + s_rs))))

    # ---- v5.0 5 VWAP BOLGESI + SIMETRIK ALIS/SATIS + CANLI FREN KARAR MOTORU ----
    abv_12o = close >= o12_val
    abv_vwap = (not has_vw) or (close >= vwap_val)
    blw_vwap = has_vw and (close < vwap_val)
    buyer_50 = (bp_i is None) or (bp_i >= 50)
    buyer_52 = (bp_i is None) or (bp_i >= 52)
    seller_52 = (bp_i is not None) and (bp_i <= 48)
    buyer_hot = (bp_i is not None) and (bp_i >= 70)
    maj_bull = w_abv >= w_blw
    maj_bear = w_blw > w_abv
    macro_bear = ((not abv_12o) or blw_vwap) and maj_bear and (pos_52w < 45.0 or inst_score < 40)

    conf_green_ok = conf_is_green or valid_bull_sweep or conf_accum
    conf_red_ok = conf_is_red or valid_bear_sweep or conf_dist
    conf_vol_ok = (not has_vol) or confirm_rvol >= 0.9 or fast_bull_brk or valid_bull_sweep
    conf_vol_bear = (not has_vol) or confirm_rvol >= 0.9 or fast_bear_brk or valid_bear_sweep
    trend_cont_green = confirm_c > confirm_o and confirm_clv >= 0.65 and not live_red_brake
    cur_bar_red_ext = close < open_ and clv <= 0.45

    has_fresh_bull = fresh_bull_brk or fast_bull_brk or valid_bull_sweep
    has_fresh_bear = fresh_bear_brk or fast_bear_brk or valid_bear_sweep
    dist_or_sweep_dn = conf_dist or valid_bear_sweep or fast_bear_brk
    absrb_block_sell = conf_absrb_bull and not conf_dist and not valid_bear_sweep

    near_sup_entry = d_sup_d <= max_entry_dist
    res_wall = d_res_d < 2.0
    sup_wall = d_sup_d < 2.0
    clear_up_5 = d_res_d >= 5.0
    clear_dn_5 = d_sup_d >= 5.0
    at_sup_zone = in_sup_pool or d_sup_d <= 1.5 or z_dip or (z_disc and vwap_z <= -1.0)
    at_res_zone = in_res_pool or d_res_d <= 1.5

    karar_lbl = "Denge · Bekle"
    if z_ext:
        if dist_or_sweep_dn or conf_is_red or live_red_brake or cur_bar_red_ext or bear_conf_ok or (is_52w_high and not trend_cont_green) or (at_res_zone and not trend_cont_green):
            karar_lbl = "Kâr Al ⚠"
        else:
            karar_lbl = "Aşırı Primli · Tut"
    elif z_prem:
        if absrb_block_sell and at_sup_zone:
            karar_lbl = "Destek İzle"
        elif (at_res_zone or in_res_pool or buyer_hot) and (dist_or_sweep_dn or (bear_conf_ok and has_fresh_bear)) and not absrb_block_sell and not live_grn_brake:
            karar_lbl = "Satış Başladı" if (bear_conf_ok and has_fresh_bear and not at_sup_zone) else "Kâr Al ⚠"
        elif live_red_brake or conf_is_red:
            if bear_conf_ok and has_fresh_bear and conf_red_ok and not live_grn_brake and not absrb_block_sell:
                karar_lbl = "Satış Başladı"
            else:
                karar_lbl = "Düzeltme · Destek İzle"
        elif vwap_z < 1.5 and has_fresh_bull and bull_conf_ok and conf_green_ok and not live_red_brake and near_sup_entry and not res_wall and not in_res_pool and inst_score >= 60 and buyer_52 and conf_vol_ok:
            karar_lbl = "Temkinli Al ⚠" if (idx_headwind and inst_score < 72) else "Alım Başladı"
        elif inst_score >= 68 and maj_bull and abv_12o:
            karar_lbl = "Trend Güçlü · Tut"
        elif wait_2nd or in_test:
            karar_lbl = "Onay Bekle"
    elif z_dip:
        if (valid_bull_sweep or (conf_accum and (has_fresh_bull or at_sup_zone))) and conf_green_ok and not live_red_brake and (pos_52w <= 35.0 or is_52w_low or in_sup_pool):
            karar_lbl = "Direnç · Bekle" if res_wall else "Dip Dönüş · Alım"
        elif absrb_block_sell or (at_sup_zone and conf_green_ok and not live_red_brake):
            karar_lbl = "Destek İzle"
        elif bear_conf_ok and has_fresh_bear and conf_red_ok and not live_grn_brake and not absrb_block_sell:
            karar_lbl = "Güçlü Satış" if (clear_dn_5 and seller_52 and inst_score <= 42) else "Satış Başladı"
        elif inst_score <= 35 or macro_bear or is_52w_low:
            karar_lbl = "Nakitte Kal"
        else:
            karar_lbl = "Destek İzle"
    elif z_disc:
        if absrb_block_sell and at_sup_zone:
            karar_lbl = "Destek İzle"
        elif not live_grn_brake and not absrb_block_sell and ((bear_conf_ok and has_fresh_bear and conf_red_ok) or (dist_or_sweep_dn and (at_res_zone or vwap_z >= -0.6))):
            if clear_dn_5 and seller_52 and inst_score <= 44 and conf_vol_bear:
                karar_lbl = "Güçlü Satış"
            elif sup_wall and not dist_or_sweep_dn:
                karar_lbl = "Destek İzle"
            else:
                karar_lbl = "Satış Başladı"
        elif not live_red_brake and conf_green_ok and ((bull_conf_ok and has_fresh_bull and conf_vol_ok) or valid_bull_sweep):
            if res_wall or in_res_pool:
                karar_lbl = "Direnç · Bekle"
            elif not near_sup_entry:
                karar_lbl = "Tepki · İzle"
            elif inst_score >= 50 and buyer_50:
                karar_lbl = "Temkinli Al ⚠" if (idx_headwind and inst_score < 68) else "Alım Başladı"
            else:
                karar_lbl = "Tepki · İzle"
        elif (inst_score <= 32 or macro_bear) and not valid_bull_sweep and not in_sup_pool:
            karar_lbl = "Nakitte Kal"
        elif at_sup_zone and not in_res_pool and (in_test or wait_2nd or conf_absrb_bull):
            karar_lbl = "Destek İzle"
        elif wait_2nd or in_test:
            karar_lbl = "Onay Bekle"
    else:
        if absrb_block_sell and at_sup_zone:
            karar_lbl = "Destek İzle"
        elif not live_grn_brake and not absrb_block_sell and ((bear_conf_ok and has_fresh_bear and conf_red_ok) or (dist_or_sweep_dn and (at_res_zone or blw_vwap))):
            if clear_dn_5 and seller_52 and inst_score <= 46 and conf_vol_bear:
                karar_lbl = "Güçlü Satış"
            elif sup_wall and not dist_or_sweep_dn:
                karar_lbl = "Destek İzle"
            else:
                karar_lbl = "Satış Başladı"
        elif not live_red_brake and conf_green_ok and ((bull_conf_ok and has_fresh_bull and conf_vol_ok) or valid_bull_sweep):
            if res_wall or in_res_pool:
                karar_lbl = "Direnç · Bekle"
            elif inst_score < 50 and not valid_bull_sweep:
                karar_lbl = "Tepki · İzle"
            elif not near_sup_entry:
                karar_lbl = "Trend Güçlü · Tut" if (inst_score >= 70 and maj_bull and abv_vwap) else "Denge · Bekle"
            elif idx_headwind and inst_score < 72:
                karar_lbl = "Temkinli Al ⚠"
            elif inst_score >= 60 and buyer_52 and abv_vwap and clear_up_5:
                karar_lbl = "Güçlü Alım"
            elif inst_score >= 58 and buyer_50:
                karar_lbl = "Alım Başladı"
            else:
                karar_lbl = "Onay Bekle"
        elif inst_score >= 70 and maj_bull and abv_12o and abv_vwap and buyer_52:
            karar_lbl = "Düzeltme · Destek İzle" if (live_red_brake or conf_is_red) else "Trend Güçlü · Tut"
        elif (inst_score <= 32 or macro_bear) and not in_sup_pool and not valid_bull_sweep:
            karar_lbl = "Nakitte Kal"
        elif at_sup_zone and not in_res_pool and (in_test or wait_2nd or conf_absrb_bull or live_red_brake):
            karar_lbl = "Destek İzle"
        elif wait_2nd or in_test:
            karar_lbl = "Onay Bekle"

    # Kategori (buy / hold / pot / wait / trim / sell)
    if karar_lbl in ("Güçlü Alım", "Alım Başladı", "Dip Dönüş · Alım"):
        k_cat = "buy"
    elif karar_lbl in ("Trend Güçlü · Tut", "Aşırı Primli · Tut"):
        k_cat = "hold"
    elif karar_lbl in ("Destek İzle", "Temkinli Al ⚠", "Düzeltme · Destek İzle"):
        k_cat = "pot"
    elif karar_lbl in ("Kâr Al ⚠", "Satış Başladı"):
        k_cat = "trim"
    elif karar_lbl in ("Güçlü Satış", "Nakitte Kal"):
        k_cat = "sell"
    else:
        k_cat = "wait"

    # Yonlu Yapisal Risk/Odul (R:R↑ / R:R↓ — TV v5.0 ile %100 Birebir)
    is_bear_rr = karar_lbl in ("Satış Başladı", "Güçlü Satış", "Kâr Al ⚠", "Nakitte Kal")
    rr_val = None
    rr_tx = "-"
    if is_bear_rr:
        if d_res_d < 1e9:
            if d_sup_d >= 1e9:
                rr_val, rr_tx = 99.0, "R:R↓ ∞"
            else:
                rr_val = round(d_sup_d / max(d_res_d, 0.1), 1)
                rr_tx = f"R:R↓ {'10x+' if rr_val >= 10.0 else f'{rr_val:.1f}x'}{'⚠' if rr_val < 1.0 else ''}"
    else:
        if d_sup_d < 1e9:
            if d_res_d >= 1e9:
                rr_val, rr_tx = 99.0, "R:R↑ ∞"
            else:
                rr_val = round(d_res_d / max(d_sup_d, 0.1), 1)
                rr_tx = f"R:R↑ {'10x+' if rr_val >= 10.0 else f'{rr_val:.1f}x'}{'⚠' if rr_val < 1.0 else ''}"

    # Gorsel Metinler (TV v5.0 Tablosuyla %100 Birebir)
    pos_52_txt = "52H:Zirve" if is_52w_high else ("52H:Dip" if is_52w_low else f"52H:%{int(round(pos_52w))}")
    vw_dir = "↗" if vwap_slp > 0.12 else ("↘" if vwap_slp < -0.12 else "→")
    vw_ztag = "Zrv" if z_ext else ("Prm" if z_prem else ("Dip" if z_dip else ("İsk" if z_disc else "Mrk")))
    if not has_vol:
        vol_lbl = "Hacimsiz"
    elif valid_bull_sweep:
        vol_lbl = "Süpür↑"
    elif valid_bear_sweep:
        vol_lbl = "Süpür↓"
    elif conf_accum:
        vol_lbl = "Birikim"
    elif conf_dist:
        vol_lbl = "Dağıtım"
    elif conf_absrb:
        vol_lbl = "Emilim"
    elif confirm_rvol >= 0.9:
        vol_lbl = "Normal"
    else:
        vol_lbl = "Zayıf"

    if eff_idx_dxy:
        dxy_lbl = "12A" if is_monthly else "20B"
        rs_val = round(sym_rs_chg, 1) if sym_rs_chg is not None else None
        rs_txt = f"{bench_lbl} {dxy_lbl}: {'+' if rs_val > 0 else ''}{rs_val}%" if rs_val is not None else f"{bench_lbl}: -"
    else:
        rs_val = round(eff_rs_diff, 1) if eff_rs_diff is not None else None
        if rs_val is None:
            rs_txt = f"{bench_lbl} RS: -"
        elif rs_val >= eff_rs_thr:
            rs_txt = f"{bench_lbl} Lider +{rs_val}%"
        elif rs_val <= -eff_rs_thr:
            rs_txt = f"{bench_lbl} Zayıf {rs_val}%"
        else:
            rs_txt = f"{bench_lbl} Paralel {'+' if rs_val > 0 else ''}{rs_val}%"

    return {
        "k": karar_lbl,
        "sc": inst_score,
        "kc": k_cat,
        "sw": 1 if valid_bull_sweep else (-1 if valid_bear_sweep else 0),
        "o": onay_tx,
        "kn": konum_tx,
        "au": n_abv,
        "aa": n_blw,
        "p52": int(round(pos_52w)),
        "p52t": pos_52_txt,
        "b52": bp_i,
        "vw": round(vwap_val, decimals) if vwap_val is not None else None,
        "vz": round(vwap_z, 1),
        "vzt": vw_ztag,
        "vd": vw_dir,
        "vs": 1 if vwap_poc_cf else 0,
        "vl": f"{vw_tag} VWAP",
        "rv": round(confirm_rvol, 1) if has_vol else 0.0,
        "lv": 1 if is_live_open else 0,
        "vf": vol_lbl,
        "rs": rs_val,
        "rst": rs_txt,
        "ib": round(idx_bar_chg, 1) if idx_bar_chg is not None else None,
        "i12": round(idx_12m_chg, 1) if idx_12m_chg is not None else None,
        "sup": round(d_sup_p, decimals) if (d_sup_d < 1e9 and d_sup_p is not None) else None,
        "snm": tbl_short_nm(d_sup_nm) if d_sup_d < 1e9 else "Yok",
        "supd": round(d_sup_d, 1) if d_sup_d < 1e9 else None,
        "res": round(d_res_p, decimals) if (d_res_d < 1e9 and d_res_p is not None) else None,
        "rnm": tbl_short_nm(d_res_nm) if d_res_d < 1e9 else "Yok",
        "resd": round(d_res_d, 1) if d_res_d < 1e9 else None,
        "rr": rr_val,
        "rrt": rr_tx,
        "rrd": -1 if is_bear_rr else 1,
    }


def calc_mtf_summary(tfs: dict) -> dict:
    """Coklu Zaman Dilimi (1A · 1H · 1G) Hiza Rozeti (Karar motoruna dokunmaz)."""
    bull_c, bear_c, tot_c = 0, 0, 0
    dirs = {}
    for k in ("1A", "1H", "1G"):
        d = tfs.get(k)
        if not d:
            continue
        tot_c += 1
        sc = d.get("sc", 50)
        kc = d.get("kc", "wait")
        if kc in ("buy", "hold") or sc >= 58:
            bull_c += 1
            dirs[k] = 1
        elif kc in ("sell", "trim") or sc <= 42:
            bear_c += 1
            dirs[k] = -1
        else:
            dirs[k] = 0

    if tot_c == 0:
        return {"t": "-", "c": "neut", "b": 0, "s": 0, "n": 0}
    if bull_c == tot_c:
        return {"t": f"{tot_c}/{tot_c} Boğa", "c": "bull", "b": bull_c, "s": bear_c, "n": tot_c}
    if bear_c == tot_c:
        return {"t": f"{tot_c}/{tot_c} Ayı", "c": "bear", "b": bull_c, "s": bear_c, "n": tot_c}
    if dirs.get("1A") == 1 and dirs.get("1H") == 1 and dirs.get("1G", 0) <= 0:
        return {"t": "1A·1H Boğa / 1G Çek.", "c": "pull", "b": bull_c, "s": bear_c, "n": tot_c}
    if bull_c > bear_c:
        return {"t": f"{bull_c}/{tot_c} Boğa", "c": "bull_s", "b": bull_c, "s": bear_c, "n": tot_c}
    if bear_c > bull_c:
        return {"t": f"{bear_c}/{tot_c} Ayı", "c": "bear_s", "b": bull_c, "s": bear_c, "n": tot_c}
    return {"t": "Karışık", "c": "neut", "b": bull_c, "s": bear_c, "n": tot_c}


def calc_market_breadth(results: list) -> dict:
    """Piyasa Genisligi (Market Breadth) Ust Seridi — 1G bazli gercek ozet."""
    mkts = {}
    tot = {"n": 0, "bull": 0, "buy": 0, "sw": 0, "trim": 0, "sell": 0}
    for it in results:
        g = it.get("tfs", {}).get("1G")
        if not g:
            continue
        m = it["m"]
        if m not in mkts:
            mkts[m] = {"n": 0, "bull": 0, "buy": 0, "sw": 0, "trim": 0, "sell": 0}
        for box in (mkts[m], tot):
            box["n"] += 1
            if g["sc"] >= 55 or g["kc"] in ("buy", "hold"):
                box["bull"] += 1
            if g["kc"] == "buy":
                box["buy"] += 1
            if g.get("sw", 0) != 0:
                box["sw"] += 1
            if g["kc"] == "trim":
                box["trim"] += 1
            if g["kc"] == "sell":
                box["sell"] += 1

    out = {"all": {**tot, "bp": int(round((tot["bull"] / tot["n"]) * 100)) if tot["n"] else 0}, "m": {}}
    for m, box in mkts.items():
        out["m"][m] = {**box, "bp": int(round((box["bull"] / box["n"]) * 100)) if box["n"] else 0}
    return out


def build_compass_and_benchmarks():
    """Piyasa Pusulasi + Tum Global Endekslerin 3Y Gunluk & 10Y Aylik serilerini ceker."""
    comp_tickers = [x[0] for x in COMPASS_SYMBOLS]
    all_bm = comp_tickers + [v[0] for v in BENCHMARK_MAP.values()]
    bm_tickers = sorted(list(set(all_bm)))
    bm_daily, bm_weekly, bm_monthly = {}, {}, {}
    items = []
    vix_val, spy_chg = 18.0, 0.0

    try:
        df_d = yf.download(tickers=bm_tickers, period="3y", interval="1d", group_by="ticker", auto_adjust=False, threads=True, progress=False)
        df_m = yf.download(tickers=bm_tickers, period="10y", interval="1mo", group_by="ticker", auto_adjust=False, threads=True, progress=False)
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
        mood, code = "Satış Baskısı / Temkinli", "bear"
    elif vix_val <= 18.5 and spy_chg >= 0.35:
        mood, code = "Risk İştahı Yüksek", "bull"
    else:
        mood, code = "Dengeli / Seçici Piyasa", "neutral"

    return {"mood": mood, "code": code, "items": items}, bm_daily, bm_weekly, bm_monthly


def main():
    meta_map = {item[0]: item for item in ASSETS}
    all_tickers = [item[0] for item in ASSETS]
    chunk_size = 40
    results = []
    now_utc = datetime.now(timezone.utc)

    print("Piyasa Pusulasi ve Global Endeksler (v5.0 • SPY/XU100/SX5E/AAXJ/NI225/DXY) cekiliyor...")
    compass_data, bm_d, bm_w, bm_m = build_compass_and_benchmarks()

    print(f"Toplam {len(all_tickers)} varlik icin Kurumsal Yapi & FRVP PRO [v5.0] (1G / 1H / 1A) verisi cekiliyor...")
    for i in range(0, len(all_tickers), chunk_size):
        chunk = all_tickers[i : i + chunk_size]
        print(f"Grup {i // chunk_size + 1}: {len(chunk)} sembol isleniyor...")
        try:
            df_d = yf.download(tickers=chunk, period="3y", interval="1d", group_by="ticker", auto_adjust=False, threads=True, progress=False)
        except Exception as e:
            print(f"1G indirme hatasi (Grup {i // chunk_size + 1}): {e}")
            continue

        try:
            df_m = yf.download(tickers=chunk, period="10y", interval="1mo", group_by="ticker", auto_adjust=False, threads=True, progress=False)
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
            sub_m_raw = extract_sub_df(df_m, ysym, single, min_rows=6) if df_m is not None else None
            sub_m = build_monthly_clean(sub_d, sub_m_raw)

            b_ser_d, b_lbl, eff_dxy, dxy_corr = resolve_benchmark(ysym, disp_sym, market, currency, bm_d)
            b_ser_w, _, _, _ = resolve_benchmark(ysym, disp_sym, market, currency, bm_w)
            b_ser_m, _, _, _ = resolve_benchmark(ysym, disp_sym, market, currency, bm_m)

            tfs = {}
            try:
                tfs["1G"] = run_v50_tf(sub_d, "1G", price_scale, decimals, market, b_ser_d, b_lbl, eff_dxy, dxy_corr, now_utc)
            except Exception as e:
                print(f"v5.0 1G uyarisi ({disp_sym}): {e}")
            try:
                if sub_w is not None:
                    tfs["1H"] = run_v50_tf(sub_w, "1H", price_scale, decimals, market, b_ser_w, b_lbl, eff_dxy, dxy_corr, now_utc)
            except Exception as e:
                print(f"v5.0 1H uyarisi ({disp_sym}): {e}")
            try:
                if sub_m is not None:
                    tfs["1A"] = run_v50_tf(sub_m, "1A", price_scale, decimals, market, b_ser_m, b_lbl, eff_dxy, dxy_corr, now_utc)
            except Exception as e:
                print(f"v5.0 1A uyarisi ({disp_sym}): {e}")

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
                "mtf": calc_mtf_summary(tfs),
                "tfs": tfs,
            }
            results.append(item)

        time.sleep(1.0)

    print(f"Kurumsal Yapi & FRVP PRO [v5.0] tamamlandi: {len(results)} / {len(all_tickers)} varlik.")
    if len(results) < 20:
        print("UYARI: Cok az veri cekilebildi, mevcut data.json korunuyor.")
        return

    now_tr = now_utc + timedelta(hours=3)
    payload = {
        "updated_at": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "updated_tr": now_tr.strftime("%d.%m.%Y %H:%M"),
        "updated_hm": now_tr.strftime("%H:%M"),
        "source": "Kurumsal Yapı & FRVP PRO [v5.0] • Yahoo Finance",
        "count": len(results),
        "compass": compass_data,
        "breadth": calc_market_breadth(results),
        "assets": results,
    }
    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(sanitize_json(payload), f, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    print(f"data.json basariyla yazildi ({now_tr.strftime('%d.%m.%Y %H:%M')} TSI).")


if __name__ == "__main__":
    main()
