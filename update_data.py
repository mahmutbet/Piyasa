#!/usr/bin/env python3
"""
GlobalPiyasa - Kurumsal Masa APEX PRO [v7.1] Veri & Karar Motoru
RSI/EMA yok: Yapısal Havuzlar (Üst-Orta-Alt) + Akıllı Flip + FRVP (VAH/VAL/POC/nPOC)
+ Welford VWAP (±1σ-2σ) + A+ OB/Breaker + CLV Akış/VCP + Evrensel RS + CVaR
+ Periyot Bazlı LTF/CLV Alım-Satış Baskısı (1G / 1H / 1A / 3A / 6A / 12A)
"""

import json
import math
import time
from datetime import datetime, timezone, timedelta
import numpy as np
import pandas as pd
import yfinance as yf

# Piyasa Pusulası Göstergeleri (Makro Nabız)
COMPASS_SYMBOLS = [
    ("SPY", "S&P 500", "ABD Genis Piyasa"),
    ("QQQ", "NASDAQ 100", "ABD Teknoloji"),
    ("^VIX", "VIX", "Korku Endeksi"),
    ("XU100.IS", "BIST 100", "Borsa Istanbul"),
    ("GC=F", "ONS ALTIN", "Guvenli Liman"),
    ("DX-Y.NYB", "DXY", "Dolar Endeksi"),
]

# Evrensel RS & Benchmark Haritası (Her piyasa ve bölge kendi lideriyle ölçülür)
BENCHMARK_MAP = {
    "US": ("SPY", "SPY"),
    "ETF": ("SPY", "SPY"),
    "CMD": ("SPY", "SPY"),
    "BIST": ("XU100.IS", "XU100"),
    "EU": ("^STOXX50E", "SX5E"),
    "ASIA": ("^N225", "N225"),
    "FX": ("DX-Y.NYB", "DXY"),
}

# Borsa Uzantısına Göre Yerel Endeks Haritası (TradingView v7.1 ile %100 Eşit)
SUFFIX_BENCHMARK_MAP = {
    ".L": ("^FTSE", "UKX"),
    ".SW": ("^SSMI", "SMI"),
    ".HK": ("^HSI", "HSI"),
    ".TW": ("^TWII", "TWII"),
    ".KS": ("^KS11", "KS11"),
    ".NS": ("^NSEI", "NIFTY"),
    ".AX": ("^AXJO", "ASX"),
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
    # Eklenen 5 Ozel ABD Hissesi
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
    """TradingView v7.1 ile %100 esit benchmark ve Forex RS modu cozumleyici."""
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
    """Son kapanisa gore belirtilen gun sayisi kadar gerideki fiyattan yuzde degisim."""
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


def calc_clv_buy_pct(h: np.ndarray, l: np.ndarray, c: np.ndarray, o: np.ndarray, v: np.ndarray) -> int | None:
    """Dolar/hacim agirlikli kurumsal CLV alim yuzdesi (0-100)."""
    if len(c) == 0:
        return None
    vol = np.where(np.isfinite(v) & (v > 0), v, 0.0)
    if float(np.sum(vol)) <= 0.0:
        return None
    rng = np.maximum(h - l, 1e-9)
    clv = np.where(h > l, np.clip((c - l) / rng, 0.0, 1.0), np.where(c > o, 1.0, np.where(c < o, 0.0, 0.5)))
    hlc3 = np.maximum((h + l + c) / 3.0, 1e-9)
    flow = vol * hlc3
    tot = float(np.sum(flow))
    if tot <= 0.0:
        return None
    buy = float(np.sum(flow * clv))
    return int(max(0, min(100, round((buy / tot) * 100.0))))


def calc_period_buy_sell(sub: pd.DataFrame, sub_intra: pd.DataFrame | None, price_scale: float, market: str):
    """1G, 1H, 1A, 3A, 6A, 12A icin gercek hacim tabanli Alim/Satis yuzdeleri."""
    if market == "FX" or sub is None or "Volume" not in sub.columns:
        return None, "none"

    c = sub["Close"].values.astype(float) * price_scale
    o = (sub["Open"].values.astype(float) if "Open" in sub.columns else sub["Close"].values.astype(float)) * price_scale
    h = (sub["High"].values.astype(float) if "High" in sub.columns else sub["Close"].values.astype(float)) * price_scale
    l = (sub["Low"].values.astype(float) if "Low" in sub.columns else sub["Close"].values.astype(float)) * price_scale
    v = sub["Volume"].fillna(0.0).values.astype(float)
    dates = sub.index

    v_tail = v[-min(20, len(v)):]
    min_req = min(10, max(3, int(len(v_tail) * 0.5)))
    if float(np.count_nonzero(v_tail)) < min_req or float(np.sum(v_tail)) <= 0:
        return None, "none"

    bs = {}
    used_ltf = False

    # 1G ve 1H icin once 60dk LTF verisi dene (TradingView LTF hassasiyeti)
    if sub_intra is not None and "Volume" in sub_intra.columns and len(sub_intra) >= 2:
        ic = sub_intra["Close"].values.astype(float) * price_scale
        io = (sub_intra["Open"].values.astype(float) if "Open" in sub_intra.columns else sub_intra["Close"].values.astype(float)) * price_scale
        ih = (sub_intra["High"].values.astype(float) if "High" in sub_intra.columns else sub_intra["Close"].values.astype(float)) * price_scale
        il = (sub_intra["Low"].values.astype(float) if "Low" in sub_intra.columns else sub_intra["Close"].values.astype(float)) * price_scale
        iv = sub_intra["Volume"].fillna(0.0).values.astype(float)

        last_day = sub_intra.index[-1].date()
        day_mask = np.array([dt.date() == last_day for dt in sub_intra.index])
        if int(np.sum(day_mask)) >= 2:
            b1d = calc_clv_buy_pct(ih[day_mask], il[day_mask], ic[day_mask], io[day_mask], iv[day_mask])
            if b1d is not None:
                bs["c24"] = b1d
                used_ltf = True

        if len(ic) >= 5:
            b1w = calc_clv_buy_pct(ih, il, ic, io, iv)
            if b1w is not None:
                bs["c1w"] = b1w

    # 1G yedek (gunluk son hacimli bar)
    if "c24" not in bs:
        idx = len(c) - 1
        if v[idx] <= 0 and idx >= 1 and v[idx - 1] > 0:
            idx = idx - 1
        bs["c24"] = calc_clv_buy_pct(h[idx:idx + 1], l[idx:idx + 1], c[idx:idx + 1], o[idx:idx + 1], v[idx:idx + 1])

    # 1H (yedek), 1A, 3A, 6A, 12A gunluk pencereler
    last_dt = dates[-1]
    for key, days in (("c1w", 7), ("c1m", 30), ("c3m", 90), ("c6m", 180), ("c12m", 365)):
        if key in bs:
            continue
        mask = dates > (last_dt - pd.Timedelta(days=days))
        if int(np.sum(mask)) == 0:
            mask = np.zeros(len(dates), dtype=bool)
            mask[-1] = True
        bs[key] = calc_clv_buy_pct(h[mask], l[mask], c[mask], o[mask], v[mask])

    return bs, ("ltf" if used_ltf else "clv")


def calc_frvp(h, l, c, o, v, has_vol: bool, rows: int = 90, va_pct: float = 0.70, calc_shift: bool = False):
    """CME %70 Deger Alani + CLV Emilim Hacim Dagitimi (Tek Gecisli · Sifir Oz-Yineleme Sikismasi)."""
    n = len(c)
    if n < 2:
        p = float(c[-1]) if n == 1 else 0.0
        return p, p, p, 0.0, False, 0
    p_hi, p_lo = float(np.max(h)), float(np.min(l))
    span = p_hi - p_lo
    if span <= 1e-9:
        return p_lo, p_hi, p_lo, 0.0, False, 0
    rh = span / rows
    uv = np.zeros(rows, dtype=float)
    dv = np.zeros(rows, dtype=float)
    eff_v = np.where(v > 0, v, 0.0) if has_vol else np.ones(n, dtype=float)

    for i in range(n):
        ev = float(eff_v[i])
        if ev <= 0:
            continue
        hi, lo, cl, op = float(h[i]), float(l[i]), float(c[i]), float(o[i])
        br = hi - lo
        uf = max(0.0, min(1.0, (cl - lo) / br)) if br > 0 else (1.0 if cl > op else (0.0 if cl < op else 0.5))
        df_ = 1.0 - uf
        r0 = max(0, min(rows - 1, int(math.floor((lo - p_lo) / rh))))
        r1 = max(r0, min(rows - 1, int(math.floor((hi - p_lo) / rh))))
        if br <= 0 or r0 == r1:
            uv[r0] += ev * uf
            dv[r0] += ev * df_
        else:
            for r in range(r0, r1 + 1):
                rb = p_lo + r * rh
                ovl = max(0.0, min(hi, rb + rh) - max(lo, rb))
                if ovl > 0:
                    vp = ev * (ovl / br)
                    uv[r] += vp * uf
                    dv[r] += vp * df_

    tot_arr = uv + dv
    tot_v = float(np.sum(tot_arr))
    if tot_v <= 0:
        mid = (p_hi + p_lo) * 0.5
        return mid, p_hi, p_lo, 0.0, False, 0

    poc_i = int(np.argmax(tot_arr))
    avg_rv = tot_v / rows
    delta_pct = float(((np.sum(uv) - np.sum(dv)) / tot_v) * 100.0) if has_vol else 0.0

    # CME %70 Value Area genisletme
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

    # LVN kontrolu
    last_c = float(c[-1])
    cr = max(0, min(rows - 1, int(math.floor((last_c - p_lo) / rh))))
    lv_avg = float(np.mean(tot_arr[max(0, cr - 1):min(rows, cr + 2)]))
    in_lvn = (lv_avg > 0) and (lv_avg <= avg_rv * 0.45)

    # POC gocu (yalnizca calc_shift=True istendiginde tek seferlik calisir)
    p_shift = 0
    if calc_shift and n >= 12:
        cut = max(3, int(n * 0.70))
        e_poc, _, _, _, _, _ = calc_frvp(h[:cut], l[:cut], c[:cut], o[:cut], v[:cut], has_vol, rows=rows, va_pct=va_pct, calc_shift=False)
        diff_rows = (poc_p - e_poc) / rh
        p_shift = 1 if diff_rows >= 2.0 else (-1 if diff_rows <= -2.0 else 0)

    return poc_p, vah_p, val_p, delta_pct, in_lvn, p_shift


def calc_period_bounds(dates: pd.DatetimeIndex):
    """Takvim bazli 12A, 6A, 3A, 1A mevcut ve onceki donem indeks araliklarini bulur."""
    keys_map = {
        "12A": [d.year for d in dates],
        "6A": [(d.year, 1 if d.month <= 6 else 2) for d in dates],
        "3A": [(d.year, (d.month - 1) // 3) for d in dates],
        "1A": [(d.year, d.month) for d in dates],
    }
    bounds = {}
    n = len(dates)
    for tf, ks in keys_map.items():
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


def scan_apex_obs(h, l, c, o, v, clv_arr, atr_arr, vol_sma_arr, has_vol: bool,
                  anchor_levels: list, vw_lb1, vw_ub1, vw_lb2, vw_ub2, vw_start: int,
                  pools: list, min_score: int = 6):
    """v7.1 Kesin Dis Koridor (VAL Alti/VAH Ustu & VWAP ±1σ-2σ) + Yakinlik Oncelikli A+ OB/Breaker Tarayici."""
    n = len(c)
    if n < 25:
        return []
    close = float(c[-1])
    obs = []
    scan_start = max(21, n - 150)

    def in_pool(ct, cb, d):
        for pl in pools:
            if pl["d"] == d or pl["d"] == 0:
                pad = (pl["t"] - pl["b"]) * 0.15 + cb * 0.004
                if cb <= pl["t"] + pad and ct >= pl["b"] - pad:
                    return True
        return False

    def is_mitigated_50(idx, ct, cb, is_bull):
        if idx + 2 >= n:
            return False
        mid = (ct + cb) * 0.5
        left = (c[idx + 1] > ct) if is_bull else (c[idx + 1] < cb)
        for m in range(idx + 2, n):
            if is_bull:
                if l[m] > ct:
                    left = True
                elif left and l[m] <= mid:
                    return True
            else:
                if h[m] < cb:
                    left = True
                elif left and h[m] >= mid:
                    return True
        return False

    # 1. VAL / VAH Seviyelerinden OB & Breaker (Kesin Dis Sinir)
    for lvl, l_nm, l_kd in anchor_levels:
        if lvl is None or lvl <= 0:
            continue
        best_b, best_b_sc = None, -1
        best_s, best_s_sc = None, -1
        best_bk, best_bk_sc = None, -1
        best_sbk, best_sbk_sc = None, -1

        for idx in range(scan_start, n - 1):
            r_i = max(float(h[idx] - l[idx]), 1e-6)
            atr_i = float(atr_arr[idx]) if atr_arr[idx] > 0 else r_i
            p_sh8 = float(np.max(h[idx - 8:idx]))
            p_sl8 = float(np.min(l[idx - 8:idx]))
            p_sh20 = float(np.max(h[idx - 20:idx]))
            p_sl20 = float(np.min(l[idx - 20:idx]))
            loc_v = float(vol_sma_arr[idx])
            pk_v = max(float(v[idx]), float(v[idx + 1]))
            is_rv = has_vol and loc_v > 0 and pk_v >= loc_v * 1.40
            after_c = c[idx + 1:]

            # Alim OB & Satis Breaker (Kesin VAL Alti)
            if l_kd == 1:
                is_opp = (c[idx] <= o[idx]) or ((min(o[idx], c[idx]) - l[idx]) >= r_i * 0.35)
                imp1 = (c[idx + 1] > o[idx + 1]) and (c[idx + 1] > max(o[idx], c[idx])) and (clv_arr[idx + 1] >= 0.58)
                imp2 = (idx + 2 < n) and (c[idx + 2] > o[idx + 2]) and (c[idx + 2] > h[idx]) and (l[idx + 1] >= l[idx]) and (clv_arr[idx + 2] >= 0.62)
                near_v = (l[idx] <= lvl and h[idx] >= lvl * 0.970) or (c[idx] <= lvl)
                if is_opp and (imp1 or imp2) and near_v:
                    cb = float(l[idx])
                    ct = float(o[idx]) if c[idx] <= o[idx] else float(max(o[idx], c[idx]))
                    if ct <= cb:
                        ct = float(h[idx])
                    if (ct - cb) > atr_i * 1.6 and (min(o[idx], c[idx]) - l[idx]) >= r_i * 0.35:
                        ct = min(ct, cb + r_i * 0.55)
                    is_br = bool(np.min(after_c) < cb)
                    ip = in_pool(ct, cb, 1)
                    sw = (l[idx] < p_sl20 and (c[idx] > p_sl20 or c[idx + 1] > p_sl20)) or (l[idx] < lvl * 0.9985 and (c[idx] > lvl or c[idx + 1] > lvl) and (min(o[idx], c[idx]) - l[idx]) >= r_i * 0.28)
                    ms = bool(np.max(h[idx + 1:min(n, idx + 6)]) > p_sh8)
                    fg = (idx + 2 < n and l[idx + 2] > h[idx])
                    dp = fg or (abs(c[idx + 1] - o[idx + 1]) > r_i * 1.25 and c[idx + 1] > h[idx])
                    sc = min(10, 2 + (2 if ip else 0) + (2 if sw else 0) + (2 if dp else 0) + (1 if is_rv else 0) + (1 if ms else 0))
                    if not is_br and sc >= min_score and not is_mitigated_50(idx, ct, cb, True) and sc > best_b_sc:
                        best_b_sc = sc
                        best_b = {"idx": idx, "t": ct, "b": cb, "d": 1, "nm": f"{l_nm} Alim OB", "sc": sc, "prio": 3 if ip else 2, "sfp": 1 if (sw and n - 1 - idx <= 2) else 0, "brk": False, "lev_only": False}
                    elif is_br and (ms or is_rv) and sc >= min_score and sc > best_sbk_sc:
                        br_pos = int(np.argmax(after_c < cb))
                        re_br = bool(np.any(after_c[br_pos + 1:] > ct)) if br_pos + 1 < len(after_c) else False
                        if not re_br:
                            best_sbk_sc = sc
                            best_sbk = {"idx": idx, "t": ct, "b": cb, "d": -1, "nm": f"{l_nm} Satis Brk", "sc": sc, "prio": 2, "sfp": 0, "brk": True, "lev_only": True}

            # Ust Arz OB & Alim Breaker (Kesin VAH Ustu)
            if l_kd == -1:
                is_opp = (c[idx] >= o[idx]) or ((h[idx] - max(o[idx], c[idx])) >= r_i * 0.35)
                imp1 = (c[idx + 1] < o[idx + 1]) and (c[idx + 1] < min(o[idx], c[idx])) and (clv_arr[idx + 1] <= 0.42)
                imp2 = (idx + 2 < n) and (c[idx + 2] < o[idx + 2]) and (c[idx + 2] < l[idx]) and (h[idx + 1] <= h[idx]) and (clv_arr[idx + 2] <= 0.38)
                near_v = (h[idx] >= lvl and l[idx] <= lvl * 1.030) or (c[idx] >= lvl)
                if is_opp and (imp1 or imp2) and near_v:
                    ct = float(h[idx])
                    cb = float(o[idx]) if c[idx] >= o[idx] else float(min(o[idx], c[idx]))
                    if cb >= ct:
                        cb = float(l[idx])
                    if (ct - cb) > atr_i * 1.6 and (h[idx] - max(o[idx], c[idx])) >= r_i * 0.35:
                        cb = max(cb, ct - r_i * 0.55)
                    is_br = bool(np.max(after_c) > ct)
                    ip = in_pool(ct, cb, -1)
                    sw = (h[idx] > p_sh20 and (c[idx] < p_sh20 or c[idx + 1] < p_sh20)) or (h[idx] > lvl * 1.0015 and (c[idx] < lvl or c[idx + 1] < lvl) and (h[idx] - max(o[idx], c[idx])) >= r_i * 0.28)
                    ms = bool(np.min(l[idx + 1:min(n, idx + 6)]) < p_sl8)
                    fg = (idx + 2 < n and h[idx + 2] < l[idx])
                    dp = fg or (abs(c[idx + 1] - o[idx + 1]) > r_i * 1.25 and c[idx + 1] < l[idx])
                    sc = min(10, 2 + (2 if ip else 0) + (2 if sw else 0) + (2 if dp else 0) + (1 if is_rv else 0) + (1 if ms else 0))
                    if not is_br and sc >= min_score and not is_mitigated_50(idx, ct, cb, False) and sc > best_s_sc:
                        best_s_sc = sc
                        best_s = {"idx": idx, "t": ct, "b": cb, "d": -1, "nm": f"{l_nm} Arz OB", "sc": sc, "prio": 3 if ip else 2, "sfp": -1 if (sw and n - 1 - idx <= 2) else 0, "brk": False, "lev_only": False}
                    elif is_br and (ms or is_rv) and sc >= min_score and sc > best_bk_sc:
                        br_pos = int(np.argmax(after_c > ct))
                        re_br = bool(np.any(after_c[br_pos + 1:] < cb)) if br_pos + 1 < len(after_c) else False
                        if not re_br:
                            best_bk_sc = sc
                            best_bk = {"idx": idx, "t": ct, "b": cb, "d": 1, "nm": f"{l_nm} Alim Brk", "sc": sc, "prio": 2, "sfp": 0, "brk": True, "lev_only": False}

        for cand in (best_b, best_s, best_bk, best_sbk):
            if cand is not None:
                obs.append(cand)

    # 2. VWAP ±1σ-2σ Koridor OB Taramasi (Kesin Dis Sinir + 1-2 Bar Kopus)
    vw_len = len(vw_lb1)
    if vw_len >= 6:
        vb, vb_sc = None, -1
        vs, vs_sc = None, -1
        for k in range(4, vw_len - 1):
            idx = vw_start + k
            if idx < 21 or idx >= n - 1:
                continue
            r_i = max(float(h[idx] - l[idx]), 1e-6)
            atr_i = float(atr_arr[idx]) if atr_arr[idx] > 0 else r_i
            p_sh8 = float(np.max(h[idx - 8:idx]))
            p_sl8 = float(np.min(l[idx - 8:idx]))
            p_sh20 = float(np.max(h[idx - 20:idx]))
            p_sl20 = float(np.min(l[idx - 20:idx]))
            loc_v = float(vol_sma_arr[idx])
            pk_v = max(float(v[idx]), float(v[idx + 1]))
            is_rv = has_vol and loc_v > 0 and pk_v >= loc_v * 1.35
            after_c = c[idx + 1:]

            if l[idx] <= vw_lb1[k]:
                is_opp = (c[idx] <= o[idx]) or ((min(o[idx], c[idx]) - l[idx]) >= r_i * 0.35)
                imp1 = (c[idx + 1] > o[idx + 1]) and (c[idx + 1] > max(o[idx], c[idx])) and (clv_arr[idx + 1] >= 0.58)
                imp2 = (idx + 2 < n) and (c[idx + 2] > o[idx + 2]) and (c[idx + 2] > h[idx]) and (l[idx + 1] >= l[idx]) and (clv_arr[idx + 2] >= 0.62)
                if is_opp and (imp1 or imp2):
                    cb = float(l[idx])
                    ct = float(o[idx]) if c[idx] <= o[idx] else float(max(o[idx], c[idx]))
                    if ct <= cb:
                        ct = float(h[idx])
                    if (ct - cb) > atr_i * 1.6 and (min(o[idx], c[idx]) - l[idx]) >= r_i * 0.35:
                        ct = min(ct, cb + r_i * 0.55)
                    if float(np.min(after_c)) >= cb and not is_mitigated_50(idx, ct, cb, True):
                        at2 = l[idx] <= vw_lb2[k] * 1.005
                        ip = in_pool(ct, cb, 1)
                        sw = (at2 and (c[idx] >= vw_lb2[k] or c[idx + 1] > vw_lb2[k])) or (l[idx] < vw_lb1[k] and c[idx + 1] > vw_lb1[k]) or (l[idx] < p_sl20 and (c[idx] > p_sl20 or c[idx + 1] > p_sl20))
                        ms = bool(np.max(h[idx + 1:min(n, idx + 6)]) > p_sh8)
                        dp = (idx + 2 < n and l[idx + 2] > h[idx]) or (abs(c[idx + 1] - o[idx + 1]) > r_i * 1.25 and c[idx + 1] > h[idx])
                        sc = (2 if at2 else 1) + (2 if ip else 0) + (2 if sw else 0) + (2 if dp else 0) + (1 if is_rv else 0) + (1 if ms else 0)
                        if sc >= min_score and sc > vb_sc:
                            vb_sc = sc
                            vb = {"idx": idx, "t": ct, "b": cb, "d": 1, "nm": f"3A {'-2σ' if at2 else '-1σ'} OB", "sc": sc, "prio": 3 if at2 else 2, "sfp": 0, "brk": False, "lev_only": False}

            if h[idx] >= vw_ub1[k]:
                is_opp = (c[idx] >= o[idx]) or ((h[idx] - max(o[idx], c[idx])) >= r_i * 0.35)
                imp1 = (c[idx + 1] < o[idx + 1]) and (c[idx + 1] < min(o[idx], c[idx])) and (clv_arr[idx + 1] <= 0.42)
                imp2 = (idx + 2 < n) and (c[idx + 2] < o[idx + 2]) and (c[idx + 2] < l[idx]) and (h[idx + 1] <= h[idx]) and (clv_arr[idx + 2] <= 0.38)
                if is_opp and (imp1 or imp2):
                    ct = float(h[idx])
                    cb = float(o[idx]) if c[idx] >= o[idx] else float(min(o[idx], c[idx]))
                    if cb >= ct:
                        cb = float(l[idx])
                    if (ct - cb) > atr_i * 1.6 and (h[idx] - max(o[idx], c[idx])) >= r_i * 0.35:
                        cb = max(cb, ct - r_i * 0.55)
                    if float(np.max(after_c)) <= ct and not is_mitigated_50(idx, ct, cb, False):
                        at2 = h[idx] >= vw_ub2[k] * 0.995
                        ip = in_pool(ct, cb, -1)
                        sw = (at2 and (c[idx] <= vw_ub2[k] or c[idx + 1] < vw_ub2[k])) or (h[idx] > vw_ub1[k] and c[idx + 1] < vw_ub1[k]) or (h[idx] > p_sh20 and (c[idx] < p_sh20 or c[idx + 1] < p_sh20))
                        ms = bool(np.min(l[idx + 1:min(n, idx + 6)]) < p_sl8)
                        dp = (idx + 2 < n and h[idx + 2] < l[idx]) or (abs(c[idx + 1] - o[idx + 1]) > r_i * 1.25 and c[idx + 1] < l[idx])
                        sc = (2 if at2 else 1) + (2 if ip else 0) + (2 if sw else 0) + (2 if dp else 0) + (1 if is_rv else 0) + (1 if ms else 0)
                        if sc >= min_score and sc > vs_sc:
                            vs_sc = sc
                            vs = {"idx": idx, "t": ct, "b": cb, "d": -1, "nm": f"3A {'+2σ' if at2 else '+1σ'} OB", "sc": sc, "prio": 3 if at2 else 2, "sfp": 0, "brk": False, "lev_only": False}

        if vb:
            obs.append(vb)
        if vs:
            obs.append(vs)

    # Ust / Alt kota: TradingView v7.1 yakinlik + skor oncelikli maks 3'er OB
    def pri_key(z):
        mid = (z["t"] + z["b"]) * 0.5
        return (z["sc"] - min(2.5, (abs(mid - close) / max(close, 1e-6)) * 5.0), z["idx"])

    bulls = sorted([x for x in obs if x["d"] == 1], key=pri_key, reverse=True)[:3]
    bears_std = sorted([x for x in obs if x["d"] == -1 and not x["lev_only"]], key=pri_key, reverse=True)[:3]
    bears_sbk = sorted([x for x in obs if x["d"] == -1 and x["lev_only"]], key=pri_key, reverse=True)[:2]
    return bulls + bears_std + bears_sbk


def run_apex_pro(sub: pd.DataFrame, price_scale: float, decimals: int, market: str,
                 bench_series: pd.Series | None, bench_lbl: str, fx_mode: str = "std",
                 sub_intra: pd.DataFrame | None = None) -> dict:
    """Kurumsal Masa APEX PRO [v7.1] Tam Analiz & Cift Modlu Karar Motoru."""
    c = (sub["Close"].values.astype(float)) * price_scale
    o = (sub["Open"].values.astype(float) if "Open" in sub.columns else sub["Close"].values.astype(float)) * price_scale
    h = (sub["High"].values.astype(float) if "High" in sub.columns else sub["Close"].values.astype(float)) * price_scale
    l = (sub["Low"].values.astype(float) if "Low" in sub.columns else sub["Close"].values.astype(float)) * price_scale
    v = sub["Volume"].fillna(0.0).values.astype(float) if "Volume" in sub.columns else np.zeros(len(c))
    dates = sub.index
    n = len(c)

    close = float(c[-1])
    open_ = float(o[-1])
    high = float(h[-1])
    low = float(l[-1])
    confirm_c = float(c[-2]) if n >= 2 else close

    # Hacim & CLV & RVOL (Kisa gecmis / yeni halka arz korumali)
    vol_s = pd.Series(v)
    vol_sma_s = vol_s.rolling(20, min_periods=5).mean().shift(1).fillna(vol_s.rolling(20, min_periods=1).mean())
    vol_sma_arr = vol_sma_s.fillna(0.0).values
    vol_sma = float(vol_sma_arr[-1])
    v_tail = v[-min(20, n):]
    min_v_req = min(10, max(3, int(len(v_tail) * 0.5)))
    has_vol = (market != "FX") and (vol_sma > 0) and (float(np.count_nonzero(v_tail)) >= min_v_req)
    rvol = round(float(v[-1]) / vol_sma, 2) if has_vol else 1.0
    high_rvol = has_vol and rvol >= 1.5

    rng_arr = np.maximum(h - l, 1e-9)
    clv_arr = np.where(h > l, np.clip((c - l) / rng_arr, 0.0, 1.0), np.where(c > o, 1.0, np.where(c < o, 0.0, 0.5)))
    clv = float(clv_arr[-1])
    inst_accum = high_rvol and clv >= 0.65 and close >= open_
    inst_dist = high_rvol and clv <= 0.35 and close <= open_
    inst_absrb = high_rvol and not inst_accum and not inst_dist

    bar_up_v = v * clv_arr
    bar_dn_v = v * (1.0 - clv_arr)
    up_20 = pd.Series(bar_up_v).rolling(20, min_periods=5).sum()
    dn_20 = pd.Series(bar_dn_v).rolling(20, min_periods=5).sum()
    ud_ratio = float(up_20.iloc[-1] / dn_20.iloc[-1]) if (has_vol and dn_20.iloc[-1] > 0) else (2.0 if (has_vol and up_20.iloc[-1] > 0) else 1.0)
    delta_20_s = ((up_20 - dn_20) / (up_20 + dn_20).replace(0, np.nan) * 100.0).fillna(0.0).values

    # Periyot bazli Alim/Satis oranlari (60dk LTF + Gunluk CLV)
    bs_ratios, bs_type = calc_period_buy_sell(sub, sub_intra, price_scale, market)

    # ATR 14 & VCP
    prev_c_arr = np.roll(c, 1)
    prev_c_arr[0] = c[0]
    tr = np.maximum(h - l, np.maximum(np.abs(h - prev_c_arr), np.abs(l - prev_c_arr)))
    atr_arr = pd.Series(tr).rolling(14, min_periods=1).mean().values
    atr14 = float(atr_arr[-1]) if atr_arr[-1] > 0 else close * 0.015
    atr_base50 = float(pd.Series(atr_arr).rolling(50, min_periods=10).mean().iloc[-1])
    atr_ratio = (atr14 / atr_base50) if atr_base50 > 0 else 1.0
    vcp_coiled = bool(np.min(atr_arr[max(0, n - 10):] / max(atr_base50, 1e-9)) <= 0.85) if n >= 20 else False
    bo_hi15 = float(np.max(h[max(0, n - 16):n - 1])) if n >= 16 else high
    bo_lo15 = float(np.min(l[max(0, n - 16):n - 1])) if n >= 16 else low
    touch_tol = min(max(atr14 * 0.20, close * 0.002), close * 0.015)

    # Dagitim Gunu Sayaci (25 bar), VDU & Pocket Pivot
    dist_days = 0
    if has_vol and n >= 2:
        w_start = max(1, n - 25)
        for i in range(w_start, n):
            if c[i] <= c[i - 1] * 0.998 and v[i] > v[i - 1] and v[i] >= vol_sma_arr[i] * 0.95:
                dist_days += 1
    dist_warn_d = has_vol and dist_days >= 4
    dist_heavy_d = has_vol and dist_days >= 5

    vdu_recent = False
    is_pocket_pivot = False
    if has_vol and n >= 12:
        dn_v = np.where((c < o) | (c < prev_c_arr), v, 0.0)
        max_dn10 = float(np.max(dn_v[n - 11:n - 1]))
        is_pocket_pivot = (close > open_) and (clv >= 0.55) and (max_dn10 > 0) and (v[-1] > max_dn10) and (rvol >= 0.95)
        for k in range(max(11, n - 5), n):
            min_v10 = float(np.min(v[k - 10:k]))
            if min_v10 > 0 and v[k] <= min_v10 and (h[k] - l[k]) <= atr_arr[k] * 0.90:
                vdu_recent = True
                break

    # Takvim Donemleri (12A / 6A / 3A / 1A)
    bounds = calc_period_bounds(dates)
    hlc3 = (h + l + c) / 3.0

    # Welford 3A VWAP (±1σ, ±2σ) & 12A Yapisal VWAP
    s_3m = bounds["3A"][0]
    vw_arr, sd_arr = calc_welford_vwap(hlc3, v if has_vol else np.ones(n), s_3m)
    vwap_val = float(vw_arr[-1])
    stdev = float(sd_arr[-1])
    vwap_z = (close - vwap_val) / stdev if stdev > 0 else 0.0
    vwap_prev = float(vw_arr[max(0, len(vw_arr) - 5)])
    vwap_slp = ((vwap_val - vwap_prev) / vwap_prev) * 100.0 if vwap_prev > 0 else 0.0
    upper_b1, lower_b1 = vw_arr + sd_arr, vw_arr - sd_arr
    upper_b2, lower_b2 = vw_arr + 2.0 * sd_arr, vw_arr - 2.0 * sd_arr

    s_12m = bounds["12A"][0]
    v12_arr, _ = calc_welford_vwap(hlc3, v if has_vol else np.ones(n), s_12m)
    vwap_12m = float(v12_arr[-1])
    v12_bars = len(v12_arr)
    vwap_12m_prev = float(v12_arr[max(0, v12_bars - 11)])

    # Gizli Balina 20 Bar CLV Delta Uyumsuzlugu
    delta_div_bull, delta_div_bear = False, False
    if has_vol and n >= 21:
        if np.min(l[-10:]) < np.min(l[-20:-10]) * 0.995 and np.min(delta_20_s[-10:]) > np.min(delta_20_s[-20:-10]) + 4.0 and (vwap_z <= -0.4 or clv >= 0.50):
            delta_div_bull = True
        if np.max(h[-10:]) > np.max(h[-20:-10]) * 1.005 and np.max(delta_20_s[-10:]) < np.max(delta_20_s[-20:-10]) - 4.0 and (vwap_z >= 0.4 or clv <= 0.50):
            delta_div_bear = True

    # FRVP (12A, 6A, 3A, 1A) + Ust-Orta-Alt Havuzlar + Onceki Sabit Seviyeler & Bakir nPOC
    poc_bull_cnt, poc_bear_cnt, poc_neu_cnt = 0, 0, 0
    all_levels = []
    anchor_ob_lvls = []
    pools = []
    prev_val_lvls = []
    prev_vah_lvls = []
    v12_vah, v12_val, p12_poc, p12_vah, p12_val = None, None, None, None, None
    anc_vah, anc_val, panc_vah, panc_val = None, None, None, None
    anc_delta, anc_lvn, anc_psh = 0.0, False, 0
    npoc_hit_bar = False
    opn_up, opn_cnt, opn_sum = 0, 0, 0
    curr_opens = {}

    hi3 = float(np.max(h[max(0, n - 3):]))
    lo3 = float(np.min(l[max(0, n - 3):]))
    br_last = max(high - low, 1e-6)

    for tf in ("12A", "6A", "3A", "1A"):
        cs, ce, ps, pe = bounds[tf]
        co = float(o[cs])
        curr_opens[tf] = co
        opn_cnt += 1
        if close >= co:
            opn_up += 1
            opn_sum += 1
        else:
            opn_sum -= 1
        all_levels.append((co, f"{tf} Ac.", tf in ("12A", "6A", "3A")))

        poc, vah, val, dlt, ilvn, psh = calc_frvp(
            h[cs:ce + 1], l[cs:ce + 1], c[cs:ce + 1], o[cs:ce + 1], v[cs:ce + 1],
            has_vol, rows=90, calc_shift=(tf == "3A")
        )
        is_touch = abs(close - poc) <= max(touch_tol, poc * 0.003) or (low <= poc <= high)
        if not is_touch:
            if confirm_c > poc and close > poc:
                poc_bull_cnt += 1
            elif confirm_c < poc and close < poc:
                poc_bear_cnt += 1
            else:
                poc_neu_cnt += 1
        else:
            poc_neu_cnt += 1
        all_levels.append((poc, f"{tf} POC", True))
        all_levels.append((vah, f"{tf} VAH", True))
        all_levels.append((val, f"{tf} VAL", True))
        anchor_ob_lvls.append((val, f"{tf} VAL", 1))
        anchor_ob_lvls.append((vah, f"{tf} VAH", -1))

        if tf == "12A":
            v12_vah, v12_val = vah, val
        if tf == "3A":
            anc_vah, anc_val, anc_delta, anc_lvn, anc_psh = vah, val, dlt, ilvn, psh

        if ps is not None and pe is not None and pe >= ps + 2:
            ppoc, pvah, pval, _, _, _ = calc_frvp(
                h[ps:pe + 1], l[ps:pe + 1], c[ps:pe + 1], o[ps:pe + 1], v[ps:pe + 1],
                has_vol, rows=90, calc_shift=False
            )
            if tf == "12A":
                p12_poc, p12_vah, p12_val = ppoc, pvah, pval
            if tf == "3A":
                panc_vah, panc_val = pvah, pval
            prev_val_lvls.append(pval)
            prev_vah_lvls.append(pvah)
            anchor_ob_lvls.append((pval, f"{tf} O.VAL", 1))
            anchor_ob_lvls.append((pvah, f"{tf} O.VAH", -1))

            cur_seg_h, cur_seg_l = h[cs:], l[cs:]
            if len(cur_seg_h) >= 2:
                touched_prev = bool(np.any((cur_seg_l[:-1] <= ppoc) & (cur_seg_h[:-1] >= ppoc)))
                if not touched_prev:
                    if low <= ppoc <= high:
                        npoc_hit_bar = True
                    else:
                        all_levels.append((ppoc, f"O.{tf} POC", True))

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
            for k in range(cs, n - 1):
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
                u_rc = (not up_fl) and hi3 >= ub and close < ub and (high > ph or (high - max(open_, close)) >= br_last * 0.25)
                u_fc = up_fl and lo3 <= ph and close > ph and (low < ub or (min(open_, close) - low) >= br_last * 0.25)
                pools.append({"t": ph, "b": ub, "d": 1 if up_fl else -1, "nm": f"{tf} {'Flip Dst' if up_fl else 'Direnc'}", "prio": 2 if tf in ("12A", "6A") else 1, "sfp": 1 if u_fc else (-1 if u_rc else 0), "lev_only": False})
            if not eq_dead:
                e_fr = not (float(np.min(l[cs:])) <= e_top and float(np.max(h[cs:])) >= e_bot)
                e_dc = (not e_fr) and lo3 <= e_top and close > e_top and (min(open_, close) - low) >= br_last * 0.25
                e_uc = (not e_fr) and hi3 >= e_bot and close < e_bot and (high - max(open_, close)) >= br_last * 0.25
                pools.append({"t": e_top, "b": e_bot, "d": 0, "nm": f"{tf} Orta", "prio": 2 if tf == "12A" else 1, "sfp": 1 if e_dc else (-1 if e_uc else 0), "lev_only": False})
            if not dn_dead:
                d_rc = (not dn_fl) and lo3 <= dt and close > dt and (low < pl_ or (min(open_, close) - low) >= br_last * 0.25)
                d_fc = dn_fl and hi3 >= pl_ and close < pl_ and (high > dt or (high - max(open_, close)) >= br_last * 0.25)
                pools.append({"t": dt, "b": pl_, "d": -1 if dn_fl else 1, "nm": f"{tf} {'Flip Dir' if dn_fl else 'Talep'}", "prio": 2 if tf in ("12A", "6A") else 1, "sfp": -1 if d_fc else (1 if d_rc else 0), "lev_only": False})

    # A+ Kurumsal OB / Breaker Taramasi (v7.1)
    obs = scan_apex_obs(h, l, c, o, v, clv_arr, atr_arr, vol_sma_arr, has_vol,
                        anchor_ob_lvls, lower_b1, upper_b1, lower_b2, upper_b2, s_3m, pools, min_score=6)
    zones_all = pools + obs

    # Evrensel RS, Benchmark Trendi & Asimetrik Beta (TradingView v7.1 ile %100 Esit)
    rs_alpha, rs_new_high, rs_early_bo = None, False, False
    bench_bull, bench_bear = False, False
    beta_up, beta_dn = None, None
    is_fx = (market == "FX")

    if bench_series is not None and fx_mode not in ("cross", "self") and len(bench_series) >= 30:
        b_aligned = bench_series.reindex(dates, method="ffill").dropna()
        if len(b_aligned) >= 25:
            a_aligned = pd.Series(c, index=dates).reindex(b_aligned.index)
            ratio_raw = (a_aligned * b_aligned) if fx_mode == "usd_q" else (a_aligned / b_aligned)
            ratio = ratio_raw.replace([np.inf, -np.inf], np.nan).dropna()
            if len(ratio) >= 22:
                rs_sma = float(ratio.iloc[-20:].mean())
                if rs_sma > 0:
                    rs_alpha = round(((float(ratio.iloc[-1]) - rs_sma) / rs_sma) * 100.0, 1)
                lb_rs = min(63, len(ratio))
                r_hi = float(ratio.iloc[-lb_rs:].max())
                p_hi = float(a_aligned.iloc[-lb_rs:].max())
                rs_new_high = (rs_alpha is not None and rs_alpha >= 0.5) and (r_hi > 0) and (float(ratio.iloc[-1]) >= r_hi * 0.995)
                rs_early_bo = rs_new_high and (p_hi > 0) and (close < p_hi * 0.985)

            b_last = float(b_aligned.iloc[-1])
            b_3m_s = b_aligned[b_aligned.index >= dates[bounds["3A"][0]]]
            b_1m_s = b_aligned[b_aligned.index >= dates[bounds["1A"][0]]]
            b_o3 = float(b_3m_s.iloc[0]) if len(b_3m_s) > 0 else b_last
            b_o1 = float(b_1m_s.iloc[0]) if len(b_1m_s) > 0 else b_last
            if not is_fx:
                bench_bull = (b_last >= b_o3) and (b_last >= b_o1)
                bench_bear = (b_last < b_o3) and (b_last < b_o1)

            if not is_fx and len(b_aligned) >= 35:
                br_s = b_aligned.pct_change().iloc[-60:].values * 100.0
                ar_s = a_aligned.pct_change().iloc[-60:].values * 100.0
                valid = np.isfinite(br_s) & np.isfinite(ar_s)
                bx, ay = br_s[valid], ar_s[valid]
                up_m, dn_m = bx > 0, bx < 0
                if np.sum(up_m) >= 5 and np.var(bx[up_m]) > 1e-4:
                    beta_up = float(np.clip(np.cov(bx[up_m], ay[up_m], ddof=0)[0, 1] / np.var(bx[up_m]), -3.0, 5.0))
                if np.sum(dn_m) >= 5 and np.var(bx[dn_m]) > 1e-4:
                    beta_dn = float(np.clip(np.cov(bx[dn_m], ay[dn_m], ddof=0)[0, 1] / np.var(bx[dn_m]), -3.0, 5.0))

    has_rs = rs_alpha is not None
    has_beta = (beta_up is not None) and (beta_dn is not None)
    beta_asym = (beta_up - beta_dn) if has_beta else 0.0
    beta_weak = has_beta and (beta_dn > max(0.5, beta_up * 1.25))

    # Portfoy Risk Motoru (Realized Vol, %95 CVaR, Sortino, Drawdown)
    bars_yr = 252.0
    log_rets = np.diff(np.log(np.maximum(c, 1e-9)))
    simp_rets = np.diff(c) / np.maximum(c[:-1], 1e-9) * 100.0
    rvol_20 = float(np.std(log_rets[-20:], ddof=1) * math.sqrt(bars_yr) * 100.0) if len(log_rets) >= 20 else 20.0
    rvol_60 = float(np.std(log_rets[-60:], ddof=1) * math.sqrt(bars_yr) * 100.0) if len(log_rets) >= 40 else rvol_20
    vol_stress = (rvol_20 / rvol_60) if rvol_60 > 0.5 else 1.0
    vol_hi_strs = vol_stress >= 1.30
    vol_ext_strs = vol_stress >= 1.50
    stress_damp = 0.55 if vol_stress >= 1.45 else (0.75 if vol_stress >= 1.30 else 1.0)
    spot_vt_pct = int(round(max(5.0, min(100.0, (20.0 / max(rvol_20, 1.0)) * 100.0 * stress_damp))))

    cvar_95 = None
    if len(simp_rets) >= 20:
        sr = np.sort(simp_rets[-200:])
        tail_n = max(1, int(math.floor(len(sr) * 0.05)))
        cvar_95 = round(float(np.mean(sr[:tail_n])), 1)
    cvar_abs = abs(cvar_95) if (cvar_95 is not None and cvar_95 < 0) else None
    cvar_max_lev = max(1.0, min(5.0, (25.0 / cvar_abs) * stress_damp)) if (cvar_abs and cvar_abs > 0.1) else 5.0

    sortino_val = None
    if len(log_rets) >= 20:
        lr60 = log_rets[-60:]
        avg_lr = float(np.mean(lr60))
        dn_sq = np.where(lr60 < 0, lr60 * lr60, 0.0)
        dn_dev = math.sqrt(float(np.mean(dn_sq)))
        sortino_val = round(max(-6.0, min(10.0, (avg_lr / dn_dev) * math.sqrt(bars_yr))) if dn_dev > 1e-5 else (10.0 if avg_lr > 0 else 0.0), 1)

    roll_peak = float(np.max(h[max(0, n - 252):]))
    dd_pct = round(((close - roll_peak) / roll_peak) * 100.0, 1) if roll_peak > 0 else 0.0

    # Faz Tespiti (F1/F2/F3/F4) & AMT Deger Alani Gocu
    eff_v12_ref = vwap_12m if (v12_bars >= 10 or p12_poc is None) else p12_poc
    eff_vah12 = v12_vah if (v12_bars >= 10 or p12_vah is None) else p12_vah
    eff_val12 = v12_val if (v12_bars >= 10 or p12_val is None) else p12_val

    va_mig = 0
    if anc_vah and anc_val and panc_vah and panc_val:
        if anc_val > panc_vah or (anc_vah > panc_vah and anc_val > panc_val and close > panc_vah):
            va_mig = 1
        elif anc_vah < panc_val or (anc_val < panc_val and anc_vah < panc_vah and close < panc_val):
            va_mig = -1

    above_vwap = close >= vwap_val
    abv_v12 = close >= eff_v12_ref
    v12_up = vwap_12m > vwap_12m_prev * 1.001
    v12_dn = vwap_12m < vwap_12m_prev * 0.999
    abv_12o = close >= curr_opens.get("12A", eff_v12_ref)
    abv_1o = close >= curr_opens.get("1A", vwap_val)
    abv_va12 = (eff_vah12 is not None) and (close > eff_vah12)
    blw_va12 = (eff_val12 is not None) and (close < eff_val12)

    if abv_v12 and above_vwap and (v12_up or abv_va12 or abv_12o):
        inst_stage = 2
    elif (not abv_v12) and (not above_vwap) and (v12_dn or blw_va12 or not abv_12o):
        inst_stage = 4
    elif (abv_v12 and not above_vwap) or ((not v12_up) and abv_12o and not above_vwap):
        inst_stage = 3
    else:
        inst_stage = 1

    # VA Konumu & 80% Kurali
    va_s, va_pts = "VA·D", 0.0
    lvn_ic = ("🕳" if anc_lvn else "") + ("↗" if va_mig == 1 else ("↘" if va_mig == -1 else ""))
    if eff_vah12 and eff_val12:
        sw_ch10 = float(np.max(c[max(0, n - 11):n - 1])) if n >= 11 else close
        sw_cl10 = float(np.min(c[max(0, n - 11):n - 1])) if n >= 11 else close
        if close > eff_vah12:
            va_s, va_pts = "VAH↑" + lvn_ic, 6.0
        elif close < eff_val12:
            va_s, va_pts = "VAL↓" + lvn_ic, -6.0
        elif sw_cl10 < eff_val12 and confirm_c > eff_val12:
            va_s, va_pts = "80%↑" + lvn_ic, 5.0
        elif sw_ch10 > eff_vah12 and confirm_c < eff_vah12:
            va_s, va_pts = "80%↓" + lvn_ic, -5.0
        else:
            va_s, va_pts = "VA·D" + lvn_ic, 0.0

    # Bagimsiz 4 Sutun Skoru (-100 .. +100)
    tot_poc = max(1, poc_bull_cnt + poc_bear_cnt + poc_neu_cnt)
    p_val_raw = ((poc_bull_cnt - poc_bear_cnt) / tot_poc) * 6.0 + (anc_psh * 2.0) + (va_mig * 3.0) + va_pts
    p_val_raw += (5.0 + (1.5 if vwap_slp > 0.12 else 0.0)) if above_vwap else (-5.0 - (1.5 if vwap_slp < -0.12 else 0.0))
    p_val_raw += (opn_sum / max(1, opn_cnt)) * 1.5
    p_val = max(-25.0, min(25.0, p_val_raw))

    ud_pts = min(8.0, (ud_ratio - 1.0) * 16.0) if ud_ratio >= 1.0 else max(-8.0, -((1.0 / max(ud_ratio, 0.1)) - 1.0) * 16.0)
    dl_pts = max(-8.0, min(8.0, (anc_delta / 8.0) * 8.0))
    br_flw = 5.0 if inst_accum else (-5.0 if inst_dist else ((2.5 if clv >= 0.55 else (-2.5 if clv <= 0.45 else 0.0)) if inst_absrb else 0.0))
    p_flow = max(-25.0, min(25.0, ud_pts + dl_pts + br_flw + (3.0 if delta_div_bull else (-3.0 if delta_div_bear else 0.0)) - (4.0 if dist_heavy_d else (2.0 if dist_warn_d else 0.0)))) if has_vol else 0.0

    p_rs_b = (17.0 if (rs_early_bo or rs_new_high) else max(-17.0, min(17.0, (rs_alpha / 3.0) * 17.0))) if has_rs else 0.0
    p_beta = max(-8.0, min(8.0, beta_asym * 12.0)) if (has_rs and has_beta) else 0.0
    p_rs = max(-25.0, min(25.0, p_rs_b + p_beta)) if has_rs else 0.0

    p_srt = max(-12.0, min(12.0, sortino_val * 5.0)) if sortino_val is not None else 0.0
    p_vstr = -7.0 if vol_ext_strs else (-4.0 if vol_hi_strs else (4.0 if vol_stress <= 0.95 else 1.0))
    p_dd = 4.0 if dd_pct >= -10.0 else (-4.0 if dd_pct <= -30.0 else 0.0)
    p_bn = 4.0 if bench_bull else (-4.0 if bench_bear else 0.0)
    p_risk = max(-25.0, min(25.0, p_srt + p_vstr + p_dd + p_bn))

    act_max = 50.0 + (25.0 if has_vol else 0.0) + (25.0 if has_rs else 0.0)
    net_pts = ((p_val + p_flow + p_rs + p_risk) / act_max) * 100.0
    net_sc = int(round(max(-100.0, min(100.0, net_pts))))
    abs_sc = abs(net_sc)
    b_dir = 1 if net_pts >= 30 else (-1 if net_pts <= -30 else 0)

    def arw(x):
        return "▲" if x >= 6 else ("▼" if x <= -6 else "·")
    pil_tx = f"D{arw(p_val)} A{'-' if not has_vol else arw(p_flow)} R{'-' if not has_rs else arw(p_rs)} K{arw(p_risk)}"

    # Dis SFP Tespiti (VWAP ±2σ + O.VAL / O.VAH + Onceki Bar Devam Onayi)
    ext_sfp_b = (lower_b2[-1] > 0 and low < lower_b2[-1] and close > lower_b2[-1]) or any(low < pv * 0.998 and close > pv for pv in prev_val_lvls)
    ext_sfp_s = (upper_b2[-1] > 0 and high > upper_b2[-1] and close < upper_b2[-1]) or any(high > pv * 1.002 and close < pv for pv in prev_vah_lvls)
    if n >= 2:
        lb2_p1 = float(lower_b2[-2]) if len(lower_b2) >= 2 else 0.0
        ub2_p1 = float(upper_b2[-2]) if len(upper_b2) >= 2 else 0.0
        ext_b_p1 = (lb2_p1 > 0 and l[-2] < lb2_p1 and c[-2] > lb2_p1) or any(l[-2] < pv * 0.998 and c[-2] > pv for pv in prev_val_lvls)
        ext_s_p1 = (ub2_p1 > 0 and h[-2] > ub2_p1 and c[-2] < ub2_p1) or any(h[-2] > pv * 1.002 and c[-2] < pv for pv in prev_vah_lvls)
        if ext_b_p1 and close >= l[-2]:
            ext_sfp_b = True
        if ext_s_p1 and close <= h[-2]:
            ext_sfp_s = True

    min_tgt_d = min(max(atr14 * 0.55, close * 0.018), close * 0.045)
    sup_prox = max(atr14 * 0.35, close * 0.008)
    s_buf = max(atr14 * 0.40, close * 0.008)
    max_sl_d = max(atr14 * 2.2, close * 0.08)
    rs_leader = rs_early_bo or rs_new_high
    risk_blk = vol_ext_strs or (beta_weak and not rs_leader)
    mkt_caution = (bench_bear and not is_fx and not rs_leader) or risk_blk
    sh_caution = (bench_bull and not is_fx and (rs_alpha is None or rs_alpha > -1.0)) or vol_ext_strs
    bear_reg = (b_dir == -1) or (inst_stage == 4)

    def eval_mode(is_lev: bool):
        z_list = zones_all if is_lev else [z for z in zones_all if not z.get("lev_only")]
        imm_res_e, t_res_e, n_res_s, t_res_nm = None, None, None, ""
        imm_sup_e, n_sup_e, n_sup_s, n_sup_nm = None, None, None, ""
        kale_sup_b, kale_res_t = None, None
        in_sup, in_sup_b, in_res, in_res_t = False, None, False, None
        b_sfp, s_sfp = ext_sfp_b, ext_sfp_s
        on_sup, on_sl_l, on_rwall, on_rs_l = False, None, False, None

        for z in z_list:
            pt, pb, pd_, sn, ppr = z["t"], z["b"], z["d"], z["nm"], z["prio"]
            if z["sfp"] == 1:
                b_sfp = True
            elif z["sfp"] == -1:
                s_sfp = True
            can_r = (pd_ <= 0) or (confirm_c < pb)
            can_s = (pd_ >= 0) or (confirm_c > pt)
            if pb <= close <= pt:
                if pd_ == 1 or (pd_ == 0 and confirm_c > pt):
                    in_sup = True
                    in_sup_b = pb if in_sup_b is None else max(in_sup_b, pb)
                elif pd_ == -1 or (pd_ == 0 and confirm_c < pb):
                    in_res = True
                    in_res_t = pt if in_res_t is None else min(in_res_t, pt)
            elif pb > close and can_r:
                if imm_res_e is None or pb < imm_res_e:
                    imm_res_e, n_res_s = pb, pt
                if ppr >= 2 and (pb - close) <= atr14 * 2.5 and (kale_res_t is None or pt < kale_res_t):
                    kale_res_t = pt
                if (pb - close) >= min_tgt_d and (t_res_e is None or pb < t_res_e):
                    t_res_e, t_res_nm = pb, sn
            elif pt < close and can_s:
                if imm_sup_e is None or pt > imm_sup_e:
                    imm_sup_e = pt
                if ppr >= 2 and (close - pt) <= atr14 * 2.5 and (kale_sup_b is None or pb > kale_sup_b):
                    kale_sup_b = pb
                if n_sup_e is None or pt > n_sup_e:
                    n_sup_e, n_sup_s, n_sup_nm = pt, pb, sn

        for lk, lnm, is_mj in all_levels:
            if abs(close - lk) <= sup_prox and lk <= close * 1.003 and (confirm_c >= lk * 0.995 or close > open_):
                on_sup = True
                on_sl_l = lk if on_sl_l is None else max(on_sl_l, lk)
            if abs(close - lk) <= sup_prox and lk >= close * 0.997 and is_mj and (confirm_c <= lk * 1.005 or close < open_):
                on_rs_l = lk if on_rs_l is None else min(on_rs_l, lk)
            if abs(close - lk) <= close * 0.002 and confirm_c < lk * 0.998 and is_mj:
                on_rwall = True
            if lk > close * 1.0015 and is_mj:
                if imm_res_e is None or lk < imm_res_e:
                    imm_res_e, n_res_s = lk, lk
                if (lk - close) >= min_tgt_d and (t_res_e is None or lk < t_res_e):
                    t_res_e, t_res_nm = lk, lnm
            elif lk < close * 0.999 and (n_sup_e is None or lk > n_sup_e):
                n_sup_e, n_sup_s, n_sup_nm = lk, lk, lnm

        at_sup = in_sup or on_sup or (n_sup_e is not None and (close - n_sup_e) <= max(atr14 * 0.75, close * 0.012)) or (vwap_val - atr14 * 0.5 <= close <= vwap_val + atr14 * 0.75) or (low <= lower_b1[-1] * 1.004 and close >= open_)
        at_res = in_res or on_rwall or (on_rs_l is not None) or (imm_res_e is not None and (imm_res_e - close) <= max(atr14 * 0.75, close * 0.012)) or (high >= upper_b1[-1] * 0.996 and close <= open_)
        nr_res = in_res or on_rwall or (imm_res_e is not None and (imm_res_e - close) <= atr14 * 0.55)
        nr_sup = in_sup or on_sup or (imm_sup_e is not None and (close - imm_sup_e) <= atr14 * 0.55)

        vcp_bo = (not bear_reg) and (net_pts >= 22) and (vwap_z < 2.0) and (close > bo_hi15) and (close > open_) and (clv >= 0.65) and (not has_vol or rvol >= 1.45) and (not has_rs or rs_leader or rs_alpha >= 0.5) and (vcp_coiled or abv_va12)
        pkt_buy = (not bear_reg) and is_pocket_pivot and (at_sup or vdu_recent or vwap_z <= 0.3) and (not nr_res) and (vwap_z < 1.5)
        absrb_buy = (not bear_reg) and (vwap_z <= -1.6 or in_sup or at_sup) and high_rvol and (clv >= 0.60) and (close >= open_) and (not nr_res)
        whale_buy = (not bear_reg) and delta_div_bull and (at_sup or vwap_z <= -1.0)
        dist_warn = (s_sfp and (in_res or nr_res or vwap_z >= 1.0 or (has_vol and rvol >= 1.2))) or (inst_dist and (in_res or nr_res or vwap_z >= 1.3)) or (delta_div_bear and (in_res or vwap_z >= 1.4)) or (dist_heavy_d and vwap_z >= 0.5)
        trim_zone = (vwap_z >= 2.0) or (in_res and vwap_z >= 1.60 and clv <= 0.60) or (npoc_hit_bar and vwap_z >= 1.35 and clv <= 0.55)

        cash_off = (not is_lev) and bear_reg
        short_reg = is_lev and (bear_reg or (inst_stage == 3 and net_pts <= -15))
        rr_v, stop_pct, open_sp = None, None, False

        if short_reg:
            sl_lvl = (on_rs_l + s_buf) if on_rs_l is not None else ((n_res_s + s_buf) if n_res_s is not None else None)
            sl_zone = (in_res_t + s_buf) if in_res else ((kale_res_t + s_buf) if kale_res_t is not None else None)
            if sl_zone and (sl_zone - close) <= max_sl_d:
                sl_l = sl_zone
            elif sl_lvl and (sl_lvl - close) <= max_sl_d:
                sl_l = sl_lvl
            else:
                sl_l = sl_zone or (close + atr14 * 1.5)
            s_tgt = n_sup_e if (n_sup_e is not None and (close - n_sup_e) >= min_tgt_d) else None
            open_sp = s_tgt is None
            if sl_l > close and (sl_l - close) > close * 0.002:
                stop_pct = round(((sl_l - close) / close) * 100.0, 1)
                if s_tgt and s_tgt < close:
                    rr_v = round((close - s_tgt) / (sl_l - close), 1)
        elif not cash_off:
            sl_kale = (kale_sup_b - s_buf) if (kale_sup_b and (close - kale_sup_b) <= max_sl_d) else None
            sl_lvl = (on_sl_l - s_buf) if (on_sup and on_sl_l) else ((n_sup_s - s_buf) if n_sup_s else None)
            sl_zone = (in_sup_b - s_buf) if (in_sup and in_sup_b) else sl_kale
            if sl_zone and (close - sl_zone) <= max_sl_d:
                sl_l = sl_zone
            elif sl_lvl and (close - sl_lvl) <= max_sl_d:
                sl_l = sl_lvl
            else:
                sl_l = sl_zone or sl_lvl or (close - atr14 * 1.5)
            open_sp = t_res_e is None
            if close > sl_l and (close - sl_l) > close * 0.002:
                stop_pct = round(((close - sl_l) / close) * 100.0, 1)
                if t_res_e and t_res_e > close:
                    rr_v = round((t_res_e - close) / (close - sl_l), 1)

        rr_ok = open_sp or (rr_v is not None and rr_v >= 2.0)
        half_sz = (sh_caution if short_reg else mkt_caution) or vol_hi_strs or (atr_ratio >= 1.35) or (b_dir == 0) or dist_warn_d or (stop_pct is not None and stop_pct > 10.0)
        short_bd = short_reg and (not above_vwap) and (vwap_z > -2.0) and (close < bo_lo15) and (close < open_) and (clv <= 0.35) and (not has_vol or rvol >= 1.35)

        act, grp = "⚖ DENGE·BEKLE", "neu"
        if short_reg:
            if vwap_z <= -2.0 or (b_sfp and in_sup):
                act, grp = "💰 SHORT KAR AL", "wait"
            elif s_sfp and (at_res or vwap_z >= 0.3):
                act, grp = ("🔻 SFP·RISK⚠" if sh_caution else "🔻 TEPE SFP SHORT"), "bear"
            elif inst_dist and at_res and not nr_sup:
                act, grp = ("🔻 DAG·RISK⚠" if sh_caution else "🔻 DAGITIM SHORT"), "bear"
            elif short_bd and not nr_sup:
                act, grp = ("🔻 KIR·RISK⚠" if sh_caution else "🔻 KIRILIM SHORT"), "bear"
            elif at_res and rr_ok and not nr_sup:
                act, grp = ("⚠ S·RISK⚠" if sh_caution else "🔻 A+ DIRENC SHORT"), "bear"
            else:
                act, grp = "⏳ TEPKI BEKLE", "bear"
        elif cash_off:
            act, grp = ("⚠ DIP SFP·TEMKIN", "wait") if b_sfp else ("🛑 NAKITTE KAL", "bear")
        elif dist_warn:
            act, grp = "⚠ DAGITIM RISKI", "bear"
        elif trim_zone:
            act, grp = "💰 KADEMELI KAR AL", "bear"
        elif b_dir == 1:
            if b_sfp:
                act, grp = ("🎯 SFP·RISK⚠" if mkt_caution else "🎯 DIP SFP ALIM"), "bull"
            elif absrb_buy:
                act, grp = ("💎 EMIL·RISK⚠" if mkt_caution else "💎 EMILIM ALIM"), "bull"
            elif vcp_bo:
                act, grp = ("🚀 KIR·RISK⚠" if mkt_caution else "🚀 KIRILIM ALIM"), "bull"
            elif pkt_buy:
                act, grp = ("⚡ PKT·RISK⚠" if mkt_caution else "⚡ POCKET PIVOT"), "bull"
            elif at_sup and rr_ok and not nr_res:
                act, grp = ("⚠ A+·RISK⚠" if mkt_caution else "✅ A+ DESTEK ALIM"), "bull"
            elif whale_buy:
                act, grp = ("⚡ BAL·RISK⚠" if mkt_caution else "⚡ BALINA TOPLAMA"), "bull"
            elif nr_res:
                act, grp = "⚠ DIRENCTE·BEKLE", "wait"
            elif at_sup:
                act, grp = "⏳ R:R DUSUK", "wait"
            else:
                act, grp = "⏳ CEKILME BEKLE", "wait"
        else:
            if vcp_bo:
                act, grp = ("🚀 KIR·RISK⚠" if mkt_caution else "🚀 KIRILIM ALIM"), "bull"
            elif b_sfp:
                act, grp = ("🎯 SFP·RISK⚠" if mkt_caution else "🎯 DIP SFP ALIM"), "bull"
            elif pkt_buy:
                act, grp = ("⚡ PKT·RISK⚠" if mkt_caution else "⚡ POCKET PIVOT"), "bull"
            elif absrb_buy:
                act, grp = ("💎 EMIL·RISK⚠" if mkt_caution else "💎 EMILIM ALIM"), "bull"
            elif whale_buy:
                act, grp = ("⚡ BAL·RISK⚠" if mkt_caution else "⚡ BALINA TOPLAMA"), "bull"

        verd = (f"GUCLU BOGA {abs_sc}·A+" if net_pts >= 65 else
                (f"BOGA {abs_sc}·A" if net_pts >= 30 else
                 ((f"GUCLU AYI {abs_sc}" if is_lev else f"AYI·RISK OFF {abs_sc}") if net_pts <= -65 else
                  ((f"AYI·SHORT {abs_sc}" if is_lev else f"ZAYIF·NAKIT {abs_sc}") if net_pts <= -30 else f"DENGE {abs_sc}·B"))))

        if cash_off:
            boyut = "Nakit %0"
        elif is_lev:
            raw_l = (1.5 / stop_pct) if (stop_pct and stop_pct > 0.1) else 1.0
            eff_l = max(0.2, min(cvar_max_lev, raw_l * (0.5 if half_sz else 1.0)))
            boyut = f"{eff_l:.1f}x · %1.5R" + (" [½]" if half_sz else "")
        else:
            eff_w = int(round(max(5.0, spot_vt_pct * (0.5 if half_sz else 1.0))))
            boyut = f"Spot %{eff_w}" + (" [½]" if half_sz else "")

        return verd, act, grp, rr_v, stop_pct, boyut, n_sup_e, n_sup_nm, t_res_e, t_res_nm

    sp_v, sp_a, sp_g, sp_r, sp_s, sp_b, sup_p, sup_nm, res_p, res_nm = eval_mode(False)
    lv_v, lv_a, lv_g, lv_r, lv_s, lv_b, _, _, _, _ = eval_mode(True)

    flw_lbl = "-" if not has_vol else ("Birk" if inst_accum else ("Dagt" if inst_dist else ("Emil" if inst_absrb else ("Nrm" if rvol >= 0.9 else "Zyf"))))

    return {
        "sc": net_sc,
        "fg": inst_stage,
        "mtf": f"12{'▲' if abv_v12 else '▼'} 3{'▲' if above_vwap else '▼'} 1{'▲' if abv_1o else '▼'}",
        "vz": round(vwap_z, 1),
        "vs": "↗" if vwap_slp > 0.12 else ("↘" if vwap_slp < -0.12 else "→"),
        "va": va_s,
        "pil": pil_tx,
        "rv": rvol if has_vol else 0,
        "flw": flw_lbl,
        "dd": dist_days if has_vol else 0,
        "dw": 1 if dist_warn_d else 0,
        "div": 1 if delta_div_bull else (-1 if delta_div_bear else 0),
        "rs": rs_alpha,
        "rsl": bench_lbl if has_rs else "",
        "rsh": 1 if rs_leader else 0,
        "srt": sortino_val,
        "cv": cvar_95,
        "dr": dd_pct,
        "sup": round(sup_p, decimals) if sup_p is not None else None,
        "snm": sup_nm or "Destek",
        "res": round(res_p, decimals) if res_p is not None else None,
        "rnm": res_nm or "Acik Alan",
        "sp_v": sp_v, "sp_a": sp_a, "sp_g": sp_g, "sp_r": sp_r, "sp_s": sp_s, "sp_b": sp_b,
        "lv_v": lv_v, "lv_a": lv_a, "lv_g": lv_g, "lv_r": lv_r, "lv_s": lv_s, "lv_b": lv_b,
        "bs": bs_ratios,
        "bs_t": bs_type,
    }


def build_compass_and_benchmarks():
    """Hem Piyasa Pusulasini hem Tum Bolgesel Evrensel RS Benchmark serilerini ceker."""
    comp_tickers = [x[0] for x in COMPASS_SYMBOLS]
    all_bm = comp_tickers + [v[0] for v in BENCHMARK_MAP.values()] + [v[0] for v in SUFFIX_BENCHMARK_MAP.values()]
    bm_tickers = sorted(list(set(all_bm)))
    benchmarks = {}
    items = []
    vix_val, spy_chg = 18.0, 0.0

    try:
        df = yf.download(
            tickers=bm_tickers,
            period="2y",
            interval="1d",
            group_by="ticker",
            auto_adjust=True,
            threads=True,
            progress=False,
        )
        single = len(bm_tickers) == 1
        for sym in bm_tickers:
            sub = extract_sub_df(df, sym, single)
            if sub is not None:
                benchmarks[sym] = sub["Close"].dropna()

        for ysym, label, desc in COMPASS_SYMBOLS:
            s = benchmarks.get(ysym)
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

    return {"mood": mood, "code": code, "items": items}, benchmarks


def main():
    meta_map = {item[0]: item for item in ASSETS}
    all_tickers = [item[0] for item in ASSETS]
    chunk_size = 40
    results = []

    print("Piyasa Pusulasi ve Tum Bolgesel Evrensel RS Benchmarklari cekiliyor...")
    compass_data, benchmarks = build_compass_and_benchmarks()

    print(f"Toplam {len(all_tickers)} varlik icin 2 yillik APEX PRO v7.1 verisi cekiliyor...")
    for i in range(0, len(all_tickers), chunk_size):
        chunk = all_tickers[i : i + chunk_size]
        print(f"Grup {i // chunk_size + 1}: {len(chunk)} sembol isleniyor...")
        try:
            df = yf.download(
                tickers=chunk,
                period="2y",
                interval="1d",
                group_by="ticker",
                auto_adjust=True,
                threads=True,
                progress=False,
            )
        except Exception as e:
            print(f"Indirme hatasi (Grup {i // chunk_size + 1}): {e}")
            continue

        # 1G ve 1H yuksek hassasiyetli LTF (60dk) alim/satis hacim verisi (FX haric)
        df_intra = None
        non_fx_chunk = [t for t in chunk if meta_map[t][4] != "FX"]
        if non_fx_chunk:
            try:
                df_intra = yf.download(
                    tickers=non_fx_chunk,
                    period="5d",
                    interval="60m",
                    group_by="ticker",
                    auto_adjust=True,
                    threads=True,
                    progress=False,
                )
            except Exception as e:
                print(f"60dk LTF uyarisi (Grup {i // chunk_size + 1}, gunluk CLV kullanilacak): {e}")
                df_intra = None

        single = len(chunk) == 1
        single_intra = len(non_fx_chunk) == 1
        for ysym in chunk:
            sub = extract_sub_df(df, ysym, single)
            if sub is None:
                continue
            _, disp_sym, name, sector, market, currency, tv_sym = meta_map[ysym]
            close_raw = sub["Close"].dropna()
            last_price = float(close_raw.iloc[-1])
            if math.isnan(last_price) or last_price <= 0:
                continue

            price_scale = 0.01 if (ysym.endswith(".L") and last_price > 200) else 1.0
            last_price *= price_scale
            series = close_raw * price_scale
            decimals = 4 if (market == "FX" and last_price < 10) else (3 if market == "FX" else 2)

            bm_series, bm_lbl, fx_mode = resolve_benchmark(ysym, market, currency, benchmarks)
            sub_intra = extract_sub_df(df_intra, ysym, single_intra, min_rows=2) if (df_intra is not None and market != "FX") else None

            try:
                apex = run_apex_pro(
                    sub, price_scale, decimals, market, bm_series, bm_lbl,
                    fx_mode=fx_mode, sub_intra=sub_intra
                )
            except Exception as e:
                print(f"APEX analiz uyarisi ({disp_sym}): {e}")
                apex = {
                    "sc": 0, "fg": 1, "sp_v": "DENGE 0·B", "sp_a": "⚖ DENGE·BEKLE", "sp_g": "neu",
                    "lv_v": "DENGE 0·B", "lv_a": "⚖ DENGE·BEKLE", "lv_g": "neu", "bs": None, "bs_t": "none"
                }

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
            }
            item.update(apex)
            results.append(item)

        time.sleep(1.2)

    print(f"APEX PRO v7.1 tamamlandi: {len(results)} / {len(all_tickers)} varlik.")
    if len(results) < 20:
        print("UYARI: Cok az veri cekilebildi, mevcut data.json korunuyor.")
        return

    now_utc = datetime.now(timezone.utc)
    now_tr = now_utc + timedelta(hours=3)
    payload = {
        "updated_at": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "updated_tr": now_tr.strftime("%d.%m.%Y %H:%M"),
        "updated_hm": now_tr.strftime("%H:%M"),
        "source": "APEX PRO v7.1 • Yahoo Finance",
        "count": len(results),
        "compass": compass_data,
        "assets": results,
    }
    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(sanitize_json(payload), f, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    print(f"data.json basariyla yazildi ({now_tr.strftime('%d.%m.%Y %H:%M')} TSI).")


if __name__ == "__main__":
    main()
