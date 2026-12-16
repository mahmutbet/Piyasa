#!/usr/bin/env python3
"""
GlobalPiyasa - Kurumsal Masa (12 Seviye Tek Merkez Karar Motoru)
%100 Gercek Borsa OHLCV + Hacim (Yahoo Finance, auto_adjust=False):
- Nihai TradingView Kurumsal Masa Pine Script v6 ile Birebir 1G / 1H / 1A Motoru
- Yapisal Seviye (VAH/POC/VWAP/SMA50/SMA200/VAL/52H) & Bant (±1σ/±2σ) Ayrimli Karar Motoru
- 5d Gunluk + 60m Saatlik Taze Kapanis Yamasi (Sifir Eksik Gun) + Gercek Borsa Saat Dilimleri
- 1H ve 1A icin Gunluk LTF 200 Satir FRVP + 11 Doviz Kurlu Gercek USD Likidite ($5M Kalkan)
"""

import json
import math
import time
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
import yfinance as yf

# Piyasa Pusulasi Gostergeleri (Makro Nabiz - Ust Bar)
COMPASS_SYMBOLS = [
    ("SPY", "S&P 500", "ABD Genis Piyasa"),
    ("QQQ", "NASDAQ 100", "ABD Teknoloji"),
    ("^VIX", "VIX", "Korku Endeksi"),
    ("XU100.IS", "BIST 100", "Borsa Istanbul"),
    ("GC=F", "ONS ALTIN", "Guvenli Liman"),
    ("DX-Y.NYB", "DXY", "Dolar Endeksi"),
]

# Global Endeks & RS Haritasi (TradingView Kurumsal Masa ile Birebir)
BENCHMARK_MAP = {
    "US": ("SPY", "SPY"),
    "ETF": ("SPY", "SPY"),
    "BIST": ("XU100.IS", "XU100"),
    "EU": ("^STOXX50E", "SX5E"),
    "ASIA": ("AAXJ", "AAXJ"),
    "JPN": ("^N225", "NI225"),
    "DXY": ("DX-Y.NYB", "DXY"),
}

# Kurumsal Emtia ETF'leri (DXY Ters Korelasyonlu: dxy_corr = -1)
CMD_ETF_SYMS = {"GLD", "SLV", "IAU", "USO", "UNG", "PPLT", "CPER", "DBC", "GSG", "SGOL", "SIVR"}

# Gercek Dolar Likidite Donusumu Icin FX Haritasi: (Yahoo FX Sembol, direct_to_usd)
FX_MAP = {
    "€": ("EURUSD=X", True),
    "£": ("GBPUSD=X", True),
    "A$": ("AUDUSD=X", True),
    "₺": ("USDTRY=X", False),
    "CHF ": ("USDCHF=X", False),
    "kr": ("USDDKK=X", False),
    "NT$": ("USDTWD=X", False),
    "₩": ("USDKRW=X", False),
    "¥": ("USDJPY=X", False),
    "HK$": ("USDHKD=X", False),
    "₹": ("USDINR=X", False),
}

MIN_LIQ_M = 5.0  # $5M Sig Tahta Kalkani (Pine Script varsayilan)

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

    # ==================== FON / ETF & EMTIA ETF (30 KURUMSAL FON) ====================
    ("SPY", "SPY", "SPDR S&P 500 ETF", "ABD Endeks", "ETF", "$", "AMEX:SPY"),
    ("VOO", "VOO", "Vanguard S&P 500 ETF", "ABD Endeks", "ETF", "$", "AMEX:VOO"),
    ("QQQM", "QQQM", "Invesco NASDAQ 100 ETF", "ABD Teknoloji", "ETF", "$", "NASDAQ:QQQM"),
    ("DIA", "DIA", "SPDR Dow Jones ETF", "ABD Endeks", "ETF", "$", "AMEX:DIA"),
    ("SCHD", "SCHD", "Schwab US Dividend ETF", "ABD Temettu", "ETF", "$", "AMEX:SCHD"),
    ("SPMO", "SPMO", "Invesco S&P 500 Momentum", "ABD Momentum", "ETF", "$", "AMEX:SPMO"),
    ("GLD", "GLD", "SPDR Gold Shares", "Altin ETF", "ETF", "$", "AMEX:GLD"),
    ("SLV", "SLV", "iShares Silver Trust", "Gumus ETF", "ETF", "$", "AMEX:SLV"),
    ("USO", "USO", "United States Oil Fund", "Petrol ETF", "ETF", "$", "AMEX:USO"),
    ("CPER", "CPER", "US Copper Index Fund", "Bakir ETF", "ETF", "$", "AMEX:CPER"),
    ("UNG", "UNG", "United States Natural Gas", "Dogalgaz ETF", "ETF", "$", "AMEX:UNG"),
    ("PPLT", "PPLT", "abrdn Physical Platinum", "Platin ETF", "ETF", "$", "AMEX:PPLT"),
    ("DBC", "DBC", "Invesco DB Commodity", "Genis Emtia ETF", "ETF", "$", "AMEX:DBC"),
    ("QQQ", "QQQ", "Invesco QQQ Trust", "ABD Teknoloji", "ETF", "$", "NASDAQ:QQQ"),
    ("SMH", "SMH", "VanEck Semiconductor ETF", "Yari Iletken", "ETF", "$", "NASDAQ:SMH"),
    ("SOXX", "SOXX", "iShares Semiconductor", "Yari Iletken", "ETF", "$", "NASDAQ:SOXX"),
    ("IWM", "IWM", "iShares Russell 2000", "ABD Kucuk Olcek", "ETF", "$", "AMEX:IWM"),
    ("TLT", "TLT", "iShares 20+ Yr Treasury", "ABD Tahvil", "ETF", "$", "NASDAQ:TLT"),
    ("XLK", "XLK", "Technology Select SPDR", "ABD Teknoloji", "ETF", "$", "AMEX:XLK"),
    ("XLF", "XLF", "Financial Select SPDR", "ABD Finans", "ETF", "$", "AMEX:XLF"),
    ("XLE", "XLE", "Energy Select SPDR", "ABD Enerji", "ETF", "$", "AMEX:XLE"),
    ("XLV", "XLV", "Health Care Select SPDR", "ABD Saglik", "ETF", "$", "AMEX:XLV"),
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


def p_round(x: float, nd: int = 0) -> float:
    m = 10.0 ** nd
    return math.copysign(math.floor(abs(x) * m + 0.5) / m, x)


def fmt_pct(v: float | None) -> str:
    if v is None or math.isnan(v):
        return "-"
    r = p_round(v, 1)
    s = f"{r:.1f}".rstrip("0").rstrip(".") if abs(r) >= 10 else f"{r:.1f}"
    if s in ("-0", "-0.0"):
        s = "0"
    return f"+{s}%" if r > 0 else f"{s}%"


def fmt_usd(v: float | None) -> str:
    if v is None or math.isnan(v) or v <= 0:
        return "-"
    if v >= 1e9:
        return f"${p_round(v / 1e9, 1):.1f}B"
    if v >= 1e7:
        return f"${int(p_round(v / 1e6, 0))}M"
    if v >= 1e6:
        return f"${p_round(v / 1e6, 1):.1f}M"
    return f"${int(p_round(v / 1e3, 0))}K"


def mtf_icon(st: int) -> str:
    return "▲" if st >= 2 else ("↗" if st == 1 else ("•" if st == 0 else ("↘" if st == -1 else "▼")))


def sanitize_json(obj):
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


def calc_pct(series: pd.Series, days: int) -> float:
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


def get_market_schedule(ysym: str, market: str = "", currency: str = "") -> tuple[str, float, float]:
    """Borsa bazli gercek saat dilimi (yaz/kis saati dahil) ve acilis/kapanis saati."""
    if ysym.endswith(".IS") or market == "BIST":
        return "Europe/Istanbul", 10.0, 18.17
    if ysym.endswith(".L"):
        return "Europe/London", 8.0, 16.5
    if ysym.endswith(".SW"):
        return "Europe/Zurich", 9.0, 17.5
    if ysym.endswith(".CO"):
        return "Europe/Copenhagen", 9.0, 17.0
    if ysym.endswith((".DE", ".PA", ".AS", ".MI", ".MC")) or ysym == "^STOXX50E" or market == "EU" or currency == "€":
        return "Europe/Berlin", 9.0, 17.5
    if ysym.endswith(".T") or ysym == "^N225":
        return "Asia/Tokyo", 9.0, 15.5
    if ysym.endswith(".KS"):
        return "Asia/Seoul", 9.0, 15.5
    if ysym.endswith(".TW"):
        return "Asia/Taipei", 9.0, 13.5
    if ysym.endswith(".HK"):
        return "Asia/Hong_Kong", 9.5, 16.0
    if ysym.endswith(".NS"):
        return "Asia/Kolkata", 9.25, 15.5
    if ysym.endswith(".AX"):
        return "Australia/Sydney", 10.0, 16.0
    return "America/New_York", 9.5, 16.0


def safe_zone(tz_name: str):
    try:
        return ZoneInfo(tz_name)
    except Exception:
        return timezone.utc


def extract_sub_df(df: pd.DataFrame, ticker: str, single: bool, min_rows: int = 5, normalize_idx: bool = True) -> pd.DataFrame | None:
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
        if normalize_idx:
            sub.index = sub.index.normalize()
        sub = sub[~sub.index.duplicated(keep="last")]
        sub = sub[sub["Close"] > 0]
        for col in ("Open", "High", "Low"):
            sub[col] = sub["Close"] if col not in sub.columns else sub[col].fillna(sub["Close"])
        sub.loc[sub["Open"] <= 0, "Open"] = sub.loc[sub["Open"] <= 0, "Close"]
        sub.loc[sub["Low"] <= 0, "Low"] = sub.loc[sub["Low"] <= 0, "Close"]
        sub["High"] = np.maximum(sub["High"], np.maximum(sub["Open"], sub["Close"]))
        sub["Low"] = np.minimum(sub["Low"], np.minimum(sub["Open"], sub["Close"]))
        sub["Volume"] = 0.0 if "Volume" not in sub.columns else sub["Volume"].fillna(0.0).clip(lower=0.0)
        return sub[["Open", "High", "Low", "Close", "Volume"]] if len(sub) >= min_rows else None
    except Exception:
        return None


def extract_intraday_as_daily(df_60m: pd.DataFrame | None, ticker: str, single: bool, tz_name: str) -> pd.DataFrame | None:
    """60dk mumlari yerel borsa saatine gore gunluk OHLCV'ye cevirir (Yahoo 3y eksigini kapatir)."""
    if df_60m is None or df_60m.empty:
        return None
    try:
        if single:
            if isinstance(df_60m.columns, pd.MultiIndex):
                sub = df_60m[ticker].copy() if ticker in df_60m.columns.get_level_values(0) else df_60m.copy()
                if isinstance(sub.columns, pd.MultiIndex):
                    sub.columns = [c[0] for c in sub.columns]
            else:
                sub = df_60m.copy()
        else:
            if isinstance(df_60m.columns, pd.MultiIndex) and ticker in df_60m.columns.get_level_values(0):
                sub = df_60m[ticker].copy()
            else:
                return None
        if "Close" not in sub.columns:
            return None
        sub = sub.dropna(subset=["Close"]).sort_index()
        sub = sub[sub["Close"] > 0]
        if sub.empty:
            return None
        tz = safe_zone(tz_name)
        idx = sub.index
        idx = idx.tz_localize(timezone.utc).tz_convert(tz) if getattr(idx, "tz", None) is None else idx.tz_convert(tz)
        sub = sub.copy()
        sub["_d"] = idx.normalize().tz_localize(None)
        for col in ("Open", "High", "Low"):
            sub[col] = sub["Close"] if col not in sub.columns else sub[col].fillna(sub["Close"])
        sub["Volume"] = 0.0 if "Volume" not in sub.columns else sub["Volume"].fillna(0.0).clip(lower=0.0)
        agg = sub.groupby("_d", sort=True).agg(
            Open=("Open", "first"), High=("High", "max"), Low=("Low", "min"),
            Close=("Close", "last"), Volume=("Volume", "sum"),
        )
        agg.index.name = None
        agg["High"] = np.maximum(agg["High"], np.maximum(agg["Open"], agg["Close"]))
        agg["Low"] = np.minimum(agg["Low"], np.minimum(agg["Open"], agg["Close"]))
        return agg[agg["Close"] > 0] if len(agg) > 0 else None
    except Exception:
        return None


def merge_fresh_daily(base_d: pd.DataFrame | None, fresh_5d: pd.DataFrame | None, fresh_60m_d: pd.DataFrame | None) -> pd.DataFrame | None:
    """3y verisinin uzerine 5d gunluk ve 60m saatlik son islem gununu birlestirir (sifir bayat kapanis)."""
    if base_d is None or base_d.empty:
        return None
    out = base_d.copy()
    if fresh_5d is not None and not fresh_5d.empty:
        last_dt = out.index[-1]
        for dt, row in fresh_5d.iterrows():
            if dt >= last_dt and float(row["Close"]) > 0:
                out.loc[dt] = row
    if fresh_60m_d is not None and not fresh_60m_d.empty:
        out = out.sort_index()
        last_dt = out.index[-1]
        last_c = float(out["Close"].iloc[-1])
        for dt, row in fresh_60m_d.iterrows():
            rc = float(row["Close"])
            if rc <= 0 or not (0.5 <= (rc / max(last_c, 1e-6)) <= 2.0):
                continue
            if dt > last_dt:
                out.loc[dt] = row
                last_c = rc
            elif dt == last_dt and float(out.loc[dt, "Volume"]) <= 0 and float(row["Volume"]) > 0:
                out.loc[dt] = row
    return out.sort_index()


def resample_weekly(df_d: pd.DataFrame) -> pd.DataFrame | None:
    if df_d is None or len(df_d) < 10:
        return None
    tmp = df_d.copy()
    tmp["_wk"] = tmp.index - pd.to_timedelta(tmp.index.weekday, unit="D")
    tmp["_dt"] = tmp.index
    w = tmp.groupby("_wk", sort=True).agg(
        _dt=("_dt", "first"), Open=("Open", "first"), High=("High", "max"),
        Low=("Low", "min"), Close=("Close", "last"), Volume=("Volume", "sum"),
    ).set_index("_dt").dropna(subset=["Close"])
    w.index.name = None
    return w if len(w) >= 6 else None


def build_monthly_clean(df_d: pd.DataFrame | None, df_m_sub: pd.DataFrame | None) -> pd.DataFrame | None:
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


def is_last_bar_live(last_dt: pd.Timestamp, mode: str, market: str, now_utc: datetime, ysym: str = "", currency: str = "") -> bool:
    """Yerel borsa saat dilimiyle kesin acik/kapali mum tespiti (Sifir Repaint)."""
    tz_name, open_h, close_h = get_market_schedule(ysym, market, currency)
    now_loc = now_utc.astimezone(safe_zone(tz_name))
    cur_h = now_loc.hour + now_loc.minute / 60.0

    if mode == "1G":
        if last_dt.date() < now_loc.date() or now_loc.weekday() >= 5:
            return False
        return cur_h < close_h

    if mode == "1H":
        if last_dt.isocalendar()[:2] != now_loc.isocalendar()[:2]:
            return False
        wd = now_loc.weekday()
        return not (wd >= 5 or (wd == 4 and cur_h >= close_h))

    if mode == "1A":
        if (last_dt.year, last_dt.month) != (now_loc.year, now_loc.month):
            return False
        next_m = datetime(now_loc.year + (1 if now_loc.month == 12 else 0), 1 if now_loc.month == 12 else now_loc.month + 1, 1, tzinfo=now_loc.tzinfo)
        last_bday = next_m - timedelta(days=1)
        while last_bday.weekday() >= 5:
            last_bday -= timedelta(days=1)
        if now_loc.date() > last_bday.date():
            return False
        if now_loc.date() == last_bday.date() and cur_h >= close_h:
            return False
        return True

    return False
    def resolve_benchmark(ysym: str, disp_sym: str, market: str, currency: str, benchmarks: dict):
    """Kurumsal Masa Pine Script Endeks & DXY Korelasyon Haritasiyla Birebir."""
    if disp_sym.upper() in CMD_ETF_SYMS:
        return benchmarks.get("DX-Y.NYB"), "DXY", True, -1
    if market == "ASIA":
        bm_sym, bm_lbl = BENCHMARK_MAP["JPN"] if (ysym.endswith(".T") or currency == "¥") else BENCHMARK_MAP["ASIA"]
        return benchmarks.get(bm_sym), bm_lbl, False, 1
    if market == "ETF" and (currency == "€" or ysym.endswith(".DE")) and "^STOXX50E" in benchmarks:
        return benchmarks["^STOXX50E"], "SX5E", False, 1
    bm_sym, bm_lbl = BENCHMARK_MAP.get(market, ("SPY", "SPY"))
    return benchmarks.get(bm_sym), bm_lbl, False, 1


def calc_frvp_52w(h, l, c, v, has_vol: bool, rows: int = 200, va_pct: float = 0.70, p_hi_in: float | None = None, p_lo_in: float | None = None):
    """Kurumsal Masa 200 Satir 52H FRVP (CME %70 Deger Alani -> POC / VAH / VAL)."""
    n = len(c)
    if n < 1:
        return None, None, None
    if n == 1:
        return float(c[0]), float(h[0]), float(l[0])

    p_hi = max(float(np.max(h)), p_hi_in) if p_hi_in is not None else float(np.max(h))
    p_lo = min(float(np.min(l)), p_lo_in) if p_lo_in is not None else float(np.min(l))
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

    return p_lo + (poc_i + 0.5) * rh, p_lo + (ui + 1) * rh, p_lo + li * rh


def calc_rolling_vwap_at(h, l, c, v, has_vol: bool, end_idx: int, win_len: int):
    """Yuvarlanan 52H VWAP ve Standart Sapma (Pine Script Section 6 ile Birebir)."""
    s_idx = max(0, end_idx - win_len + 1)
    hlc = (h[s_idx : end_idx + 1] + l[s_idx : end_idx + 1] + c[s_idx : end_idx + 1]) / 3.0
    if len(hlc) == 0:
        return None, 0.0
    v_seg = v[s_idx : end_idx + 1]
    w = np.where(v_seg > 0, v_seg, 0.0) if (has_vol and float(np.sum(v_seg)) > 0) else np.ones(len(hlc), dtype=float)
    w_sum = float(np.sum(w))
    if w_sum <= 0:
        return float(hlc[-1]), 0.0
    ref = float(hlc[0])
    d = hlc - ref
    mean_d = float(np.sum(d * w)) / w_sum
    m2_d = float(np.sum(d * d * w)) / w_sum
    return ref + mean_d, math.sqrt(max(0.0, m2_d - mean_d * mean_d))


def calc_mtf_score(c1, sf1, sf2, ss1, vw1, poc1) -> int:
    if c1 is None or sf1 is None:
        return 0
    sma_b2 = (c1 > sf1) if ss1 is None else (c1 > sf1 and c1 > ss1)
    sma_s2 = (c1 < sf1) if ss1 is None else (c1 < sf1 and c1 < ss1)
    sma_b1 = (c1 > sf1) if ss1 is None else (c1 > ss1 or (c1 > sf1 and sf2 is not None and sf1 > sf2))
    abv_vw = vw1 is not None and c1 > vw1
    blw_vw = vw1 is not None and c1 < vw1
    abv_pc = poc1 is not None and c1 > poc1
    blw_pc = poc1 is not None and c1 < poc1
    if sma_b2 and abv_vw and abv_pc:
        return 2
    if sma_s2 and blw_vw and blw_pc:
        return -2
    bc = (2 if sma_b2 else (1 if sma_b1 else 0)) + (1 if abv_vw else 0) + (1 if abv_pc else 0)
    sc = (2 if sma_s2 else (1 if not sma_b1 else 0)) + (1 if blw_vw else 0) + (1 if blw_pc else 0)
    return 1 if bc > sc else (-1 if sc > bc else 0)


def calc_mtf_state(sub: pd.DataFrame | None, lf: int, ls: int, w_len: int, is_open: bool, price_scale: float) -> int:
    """Pine Script f_mtf_core ile %100 Birebir (1H ve 1A MTF Rejimi)."""
    if sub is None or len(sub) < lf:
        return 0
    c = sub["Close"].values.astype(float) * price_scale
    h = sub["High"].values.astype(float) * price_scale
    l = sub["Low"].values.astype(float) * price_scale
    v = sub["Volume"].values.astype(float)
    n = len(c)
    end_i = (n - 2) if (is_open and n >= 2) else (n - 1)
    if end_i < lf - 1:
        return 0

    c1 = float(c[end_i])
    sf1 = float(np.mean(c[end_i - lf + 1 : end_i + 1]))
    sf2 = float(np.mean(c[end_i - lf : end_i])) if end_i >= lf else sf1
    ss1 = float(np.mean(c[end_i - ls + 1 : end_i + 1])) if end_i >= ls - 1 else None

    s_idx = max(0, end_i - w_len + 1)
    hw, lw, cw, vw = h[s_idx : end_i + 1], l[s_idx : end_i + 1], c[s_idx : end_i + 1], v[s_idx : end_i + 1]
    wk = np.where(vw > 0, vw, 1.0)
    sum_w = float(np.sum(wk))
    vw1 = c1 + float(np.sum((((hw + lw + cw) / 3.0) - c1) * wk)) / sum_w if sum_w > 0 else c1

    p_hi, p_lo = float(np.max(hw)), float(np.min(lw))
    span = p_hi - p_lo
    poc1 = vw1
    if span > 0 and sum_w > 0:
        bins = 48
        rh = span / bins
        bv = np.zeros(bins, dtype=float)
        for k in range(len(hw)):
            hk, lk, w_k = float(hw[k]), float(lw[k]), float(wk[k])
            rng = hk - lk
            r0 = max(0, min(bins - 1, int(math.floor((lk - p_lo) / rh))))
            r1 = max(r0, min(bins - 1, int(math.floor((hk - p_lo) / rh))))
            if rng <= 0 or r0 == r1:
                bv[r0] += w_k
            else:
                for r in range(r0, r1 + 1):
                    rb = p_lo + r * rh
                    ov = max(0.0, min(hk, rb + rh) - max(lk, rb))
                    if ov > 0:
                        bv[r] += w_k * (ov / rng)
        poc1 = p_lo + (int(np.argmax(bv)) + 0.5) * rh

    return calc_mtf_score(c1, sf1, sf2, ss1, vw1, poc1)


def calc_benchmark_metrics(bm_df: pd.DataFrame | None, dates: pd.DatetimeIndex, lf: int, ls: int, w_len: int, rs_len: int, rs_mid_len: int):
    """Pine Script f_idx_metrics + RS hizalamasi ile Birebir."""
    if bm_df is None or len(bm_df) < 3:
        return None, None, 0, None, None

    b_sub = bm_df.reindex(dates, method="ffill").dropna(subset=["Close"])
    if len(b_sub) < 2:
        return None, None, 0, None, None

    bc = b_sub["Close"].values.astype(float)
    bh = b_sub["High"].values.astype(float)
    bl = b_sub["Low"].values.astype(float)
    bo = b_sub["Open"].values.astype(float)
    bv = b_sub["Volume"].values.astype(float)
    bn = len(bc)

    idx_bar_chg = ((bc[-1] - bc[-2]) / bc[-2]) * 100.0 if bc[-2] != 0 else None
    c_12 = bc[-1 - w_len] if bn > w_len else bo[0]
    idx_12m_chg = ((bc[-1] - c_12) / c_12) * 100.0 if c_12 != 0 else None
    idx_rs_chg = ((bc[-1] - bc[-1 - rs_len]) / bc[-1 - rs_len]) * 100.0 if (bn > rs_len and bc[-1 - rs_len] != 0) else None
    idx_rs_mid = ((bc[-1] - bc[-1 - rs_mid_len]) / bc[-1 - rs_mid_len]) * 100.0 if (bn > rs_mid_len and bc[-1 - rs_mid_len] != 0) else None

    i_sf = float(np.mean(bc[-lf:])) if bn >= lf else None
    i_sf_prev = float(np.mean(bc[-lf - 1 : -1])) if bn >= lf + 1 else i_sf
    i_ss = float(np.mean(bc[-ls:])) if bn >= ls else None
    has_bv = float(np.sum(bv[-min(w_len, bn):])) > 0
    i_vwap, _ = calc_rolling_vwap_at(bh, bl, bc, bv, has_bv, bn - 1, w_len)

    if i_sf is None:
        idx_reg = 0
    else:
        sf_up = i_sf_prev is not None and i_sf >= i_sf_prev
        abv_vw = i_vwap is not None and bc[-1] > i_vwap
        blw_vw = i_vwap is not None and bc[-1] < i_vwap
        sma_b2 = (bc[-1] > i_sf) if i_ss is None else (bc[-1] > i_sf and bc[-1] > i_ss)
        sma_s2 = (bc[-1] < i_sf) if i_ss is None else (bc[-1] < i_sf and bc[-1] < i_ss)
        sma_b1 = (bc[-1] > i_sf) if i_ss is None else (bc[-1] > i_ss or (bc[-1] > i_sf and sf_up))
        i_bc = (2 if sma_b2 else (1 if sma_b1 else 0)) + (1 if abv_vw else 0)
        i_sc = (2 if sma_s2 else (1 if not sma_b1 else 0)) + (1 if blw_vw else 0)
        idx_reg = 2 if (sma_b2 and abv_vw) else (-2 if (sma_s2 and blw_vw) else (1 if i_bc > i_sc else (-1 if i_sc > i_bc else 0)))

    return idx_bar_chg, idx_12m_chg, idx_reg, idx_rs_chg, idx_rs_mid


def run_kurumsal_tf(
    sub: pd.DataFrame,
    mode: str,
    price_scale: float,
    decimals: int,
    market: str,
    bm_df: pd.DataFrame | None,
    bench_lbl: str,
    eff_idx_dxy: bool,
    dxy_corr: int,
    usd_rate: float | None,
    mtf_w: int,
    mtf_m: int,
    now_utc: datetime,
    ltf_df: pd.DataFrame | None = None,
    ysym: str = "",
    currency: str = "",
) -> dict | None:
    """Nihai Kurumsal Masa Pine Script v6 — %100 Birebir 1G / 1H / 1A Karar Motoru."""
    if sub is None or len(sub) < 6:
        return None

    c = sub["Close"].values.astype(float) * price_scale
    o = sub["Open"].values.astype(float) * price_scale
    h = sub["High"].values.astype(float) * price_scale
    l = sub["Low"].values.astype(float) * price_scale
    v = sub["Volume"].values.astype(float)
    dates = sub.index
    n = len(c)

    is_tf_m, is_tf_w, is_tf_d = (mode == "1A"), (mode == "1H"), (mode == "1G")
    win_52 = 12 if is_tf_m else (52 if is_tf_w else 252)
    rvol_len = 12 if is_tf_m else 20
    sma_f_len = 12 if is_tf_m else (10 if is_tf_w else 50)
    sma_s_len = 36 if is_tf_m else (40 if is_tf_w else 200)
    rs_len = 12 if is_tf_m else 20
    rs_mid_len = 24 if is_tf_m else (52 if is_tf_w else 63)
    use_2c_conf = is_tf_d

    is_last_bar_open = is_last_bar_live(dates[-1], mode, market, now_utc, ysym, currency)
    conf_i = (n - 2) if (is_last_bar_open and n >= 2) else (n - 1)
    close, open_, high, low = float(c[-1]), float(o[-1]), float(h[-1]), float(l[-1])

    # ATR 14 / 5 / 20 (Wilder RMA)
    prev_c_arr = np.roll(c, 1)
    prev_c_arr[0] = c[0]
    tr_s = pd.Series(np.maximum(h - l, np.maximum(np.abs(h - prev_c_arr), np.abs(l - prev_c_arr))))
    atr14_arr = tr_s.ewm(alpha=1.0 / 14.0, adjust=False, min_periods=1).mean().values
    atr5_arr = tr_s.ewm(alpha=1.0 / 5.0, adjust=False, min_periods=1).mean().values
    atr20_arr = tr_s.ewm(alpha=1.0 / 20.0, adjust=False, min_periods=1).mean().values

    atr14 = float(atr14_arr[-1]) if atr14_arr[-1] > 0 else close * 0.02
    atr5_prev = float(atr5_arr[-2]) if n >= 6 else None
    atr20_prev = float(atr20_arr[-2]) if n >= 21 else None
    atr_pct = (atr14 / max(close, 1e-4)) * 100.0
    touch_tol = min(max(atr14 * 0.25, close * 0.003), close * 0.015)

    # Hacim Ortalamasi ([1]) & CLV
    v_s = pd.Series(v)
    v_sma_raw = v_s.rolling(rvol_len, min_periods=rvol_len).mean()
    v_sma_prev = v_sma_raw.shift(1)
    cum_v = np.cumsum(v)
    vol_sma_arr = np.zeros(n, dtype=float)
    for i in range(n):
        pv, rv_raw = v_sma_prev.iloc[i], v_sma_raw.iloc[i]
        if not pd.isna(pv) and pv > 0:
            vol_sma_arr[i] = float(pv)
        elif not pd.isna(rv_raw) and rv_raw > 0:
            vol_sma_arr[i] = float(rv_raw)
        elif i > 0:
            vol_sma_arr[i] = float((cum_v[i] - v[i]) / float(i))
        else:
            vol_sma_arr[i] = float(v[i])

    has_vol = vol_sma_arr[-1] > 0 and int(np.count_nonzero(v[-min(rvol_len, n):])) >= 3
    raw_rvol_arr = np.where(vol_sma_arr > 0, v / np.maximum(vol_sma_arr, 1e-12), 1.0)
    bar_rng_arr = h - l
    clv_arr = np.where(
        bar_rng_arr > 0,
        np.clip((c - l) / np.maximum(bar_rng_arr, 1e-12), 0.0, 1.0),
        np.where(c > o, 1.0, np.where(c < o, 0.0, 0.5)),
    )
    clv = float(clv_arr[-1])
    safe_rng = np.maximum(bar_rng_arr, 1e-9)
    lo_wick_arr = (np.minimum(o, c) - l) / safe_rng
    hi_wick_arr = (h - np.maximum(o, c)) / safe_rng

    # VCP Daralma & Gercek USD Likidite
    vs5_prev = float(np.mean(v[-6:-1])) if n >= 6 else None
    vs20_prev = float(np.mean(v[-21:-1])) if n >= 21 else None
    vcp_ready = (
        atr5_prev is not None and atr20_prev is not None and atr20_prev > 0
        and (atr5_prev / atr20_prev < 0.80)
        and (not has_vol or (vs5_prev is not None and vs20_prev is not None and vs5_prev < vs20_prev * 0.90))
    )
    avg_turn = float(np.mean(c[-min(20, n):] * v[-min(20, n):])) if has_vol else None
    liq_tf_mult = 21.0 if is_tf_m else (5.0 if is_tf_w else 1.0)
    day_turn_usd = (avg_turn * usd_rate / liq_tf_mult) if (avg_turn is not None and usd_rate is not None) else None
    is_illiquid = MIN_LIQ_M > 0.0 and has_vol and day_turn_usd is not None and day_turn_usd < (MIN_LIQ_M * 1e6)
    max_entry_dist = min(2.0 * atr_pct, 8.0 if is_tf_m else (6.0 if is_tf_w else 4.0))

    # Yuvarlanan 52H Zirve / Dip & 52H Kirilim Hafizasi
    hi_52_s = pd.Series(h).rolling(win_52, min_periods=1).max().values
    lo_52_s = pd.Series(l).rolling(win_52, min_periods=1).min().values
    hi_52, lo_52 = float(hi_52_s[-1]), float(lo_52_s[-1])
    pos_52 = max(0.0, min(100.0, ((close - lo_52) / (hi_52 - lo_52)) * 100.0)) if hi_52 > lo_52 else 50.0

    h52_wait_lvl, l52_wait_lvl, h52_brk_lvl, l52_brk_lvl = None, None, None, None
    h52_prev_abv, l52_prev_blw = False, False
    h52_sig_fast, h52_sig_2c, l52_sig_fast, l52_sig_2c = False, False, False, False

    for k in range(max(0, conf_i - 30), conf_i + 1):
        prev_h52_w, prev_l52_w = h52_wait_lvl, l52_wait_lvl
        ck, ok_, clvk = float(c[k]), float(o[k]), float(clv_arr[k])
        rvk = float(raw_rvol_arr[k]) if has_vol else 1.0
        ch52_p = float(hi_52_s[k - 1]) if k > 0 else float(hi_52_s[0])
        cl52_p = float(lo_52_s[k - 1]) if k > 0 else float(lo_52_s[0])
        c_acc_now = has_vol and rvk >= 1.5 and clvk >= 0.65 and ck >= ok_
        c_dst_now = has_vol and rvk >= 1.5 and clvk <= 0.35 and ck <= ok_
        c_grn_now = ck > ok_ and clvk >= 0.55
        c_red_now = ck < ok_ and clvk <= 0.45

        h52_2c_ok = use_2c_conf and prev_h52_w is not None and ck > prev_h52_w and clvk >= 0.45 and not c_dst_now
        h52_1st_ok = ck > ch52_p and c_grn_now and not h52_prev_abv
        h52_sig_2c, h52_sig_fast = h52_2c_ok, ((not h52_2c_ok) and h52_1st_ok and (c_acc_now or not use_2c_conf))
        h52_brk_lvl = prev_h52_w if h52_2c_ok else (ch52_p if h52_sig_fast else None)
        h52_wait_lvl = ch52_p if ((not h52_2c_ok) and h52_1st_ok and use_2c_conf and not c_acc_now) else None
        h52_prev_abv = ck > ch52_p

        l52_2c_ok = use_2c_conf and prev_l52_w is not None and ck < prev_l52_w and clvk <= 0.55 and not c_acc_now
        l52_1st_ok = ck < cl52_p and c_red_now and not l52_prev_blw
        l52_sig_2c, l52_sig_fast = l52_2c_ok, ((not l52_2c_ok) and l52_1st_ok and (c_dst_now or not use_2c_conf))
        l52_brk_lvl = prev_l52_w if l52_2c_ok else (cl52_p if l52_sig_fast else None)
        l52_wait_lvl = cl52_p if ((not l52_2c_ok) and l52_1st_ok and use_2c_conf and not c_dst_now) else None
        l52_prev_blw = ck < cl52_p

    confirm_c, confirm_o, confirm_h, confirm_l = float(c[conf_i]), float(o[conf_i]), float(h[conf_i]), float(l[conf_i])
    confirm_clv, confirm_rvol = float(clv_arr[conf_i]), (float(raw_rvol_arr[conf_i]) if has_vol else 1.0)
    confirm_lo_wick, confirm_hi_wick = float(lo_wick_arr[conf_i]), float(hi_wick_arr[conf_i])
    confirm_lo5 = float(np.min(l[conf_i - 5 : conf_i])) if conf_i >= 5 else None
    confirm_hi5 = float(np.max(h[conf_i - 5 : conf_i])) if conf_i >= 5 else None

    cf = []
    for back in range(min(4, conf_i + 1)):
        k = conf_i - back
        cf.append({
            "c": float(c[k]), "pc": float(c[k - 1]) if k >= 1 else None, "o": float(o[k]),
            "clv": float(clv_arr[k]), "rv": float(raw_rvol_arr[k]) if has_vol else 1.0, "atr": float(atr14_arr[k]),
        })

    conf_high_vol = has_vol and confirm_rvol >= 1.5
    conf_is_green = confirm_c > confirm_o and confirm_clv >= 0.55
    conf_is_red = confirm_c < confirm_o and confirm_clv <= 0.45
    conf_accum = conf_high_vol and confirm_clv >= 0.65 and confirm_c >= confirm_o
    conf_dist = conf_high_vol and confirm_clv <= 0.35 and confirm_c <= confirm_o
    conf_absrb_bull = conf_high_vol and confirm_clv >= 0.50 and confirm_lo_wick >= 0.30 and not conf_dist
    conf_absrb = conf_high_vol and not conf_accum and not conf_dist
    base_bull_swp = has_vol and confirm_lo_wick >= 0.35 and confirm_clv >= 0.60 and confirm_rvol >= 1.4
    base_bear_swp = has_vol and confirm_hi_wick >= 0.35 and confirm_clv <= 0.40 and confirm_rvol >= 1.4

    live_chg_pct = ((close - confirm_c) / confirm_c) * 100.0 if confirm_c > 0 else 0.0
    live_brake_thr = 3.0 if is_tf_m else (2.5 if is_tf_w else 1.5)
    live_red_brake = is_last_bar_open and ((live_chg_pct <= -live_brake_thr) or (close < open_ and clv <= 0.30 and close < confirm_c))
    live_grn_brake = is_last_bar_open and ((live_chg_pct >= live_brake_thr) or (close > open_ and clv >= 0.70 and close > confirm_c))

    def f_fast_at(lvl, is_up: bool, k: int) -> bool:
        if not has_vol or k < 0 or k >= len(cf) or lvl is None:
            return False
        it = cf[k]
        ck, pck, ok_, clvk, rvk, atrk = it["c"], it["pc"], it["o"], it["clv"], it["rv"], it["atr"]
        if not (ck > lvl if is_up else ck < lvl):
            return False
        buf = min(lvl * 0.005, (atrk if atrk > 0 else lvl * 0.01) * 0.25)
        vok = (rvk >= 1.5 and clvk >= 0.65 and ck >= lvl + buf and ck >= ok_) if is_up else (rvk >= 1.5 and clvk <= 0.35 and ck <= lvl - buf and ck <= ok_)
        frm = ((pck is not None and pck <= lvl) or ok_ <= lvl) if is_up else ((pck is not None and pck >= lvl) or ok_ >= lvl)
        return frm and vok

    def f_fresh_fast(lvl, is_up: bool) -> bool:
        if not cf or lvl is None:
            return False
        last_ok = (cf[0]["clv"] >= 0.45 and not conf_dist) if is_up else (cf[0]["clv"] <= 0.55 and not conf_accum)
        return last_ok and (close > lvl if is_up else close < lvl) and f_fast_at(lvl, is_up, 0)

    def f_fresh_brk(lvl, is_up: bool) -> bool:
        if lvl is None or not cf or not (close > lvl if is_up else close < lvl):
            return False
        if f_fresh_fast(lvl, is_up):
            return True
        if use_2c_conf and len(cf) >= 2:
            c0, clv0 = cf[0]["c"], cf[0]["clv"]
            c1, o1, pc1 = cf[1]["c"], cf[1]["o"], cf[1]["pc"]
            dir_ok = (c0 > lvl and c1 > lvl and clv0 >= 0.45 and not conf_dist) if is_up else (c0 < lvl and c1 < lvl and clv0 <= 0.55 and not conf_accum)
            fr1 = ((pc1 is not None and pc1 <= lvl) or o1 <= lvl) if is_up else ((pc1 is not None and pc1 >= lvl) or o1 >= lvl)
            return dir_ok and fr1 and not f_fast_at(lvl, is_up, 1)
        if not use_2c_conf:
            c0, o0, pc0, clv0 = cf[0]["c"], cf[0]["o"], cf[0]["pc"], cf[0]["clv"]
            fr0 = ((pc0 is not None and pc0 <= lvl) or o0 <= lvl) if is_up else ((pc0 is not None and pc0 >= lvl) or o0 >= lvl)
            return (c0 > lvl and c0 >= o0 and clv0 >= 0.50 and fr0) if is_up else (c0 < lvl and c0 <= o0 and clv0 <= 0.50 and fr0)
        return False

    def f_wait_brk(lvl) -> int:
        if lvl is None or not cf:
            return 0
        c0, o0, pc0 = cf[0]["c"], cf[0]["o"], cf[0]["pc"]
        w_up_1g = use_2c_conf and close > lvl and c0 > lvl and c0 >= o0 and ((pc0 is not None and pc0 <= lvl) or o0 <= lvl) and not f_fresh_brk(lvl, True)
        w_dn_1g = use_2c_conf and close < lvl and c0 < lvl and c0 <= o0 and ((pc0 is not None and pc0 >= lvl) or o0 >= lvl) and not f_fresh_brk(lvl, False)
        w_up_lv = is_last_bar_open and confirm_c <= lvl and close > lvl and not f_fresh_brk(lvl, True)
        w_dn_lv = is_last_bar_open and confirm_c >= lvl and close < lvl and not f_fresh_brk(lvl, False)
        return 1 if (w_up_1g or w_up_lv) else (-1 if (w_dn_1g or w_dn_lv) else 0)

    # SMA 50/200, Gap-CLV 52H Alici/Satici, Yuvarlanan 52H VWAP & LTF FRVP
    sma_fast = float(np.mean(c[-sma_f_len:])) if n >= sma_f_len else None
    sma_slow = float(np.mean(c[-sma_s_len:])) if n >= sma_s_len else None
    sma_slow_eff = sma_slow if sma_slow is not None else sma_fast

    s52 = max(0, n - win_52)
    buy_pct_52w = None
    if has_vol:
        up_52, dn_52 = 0.0, 0.0
        for i in range(s52, n):
            vi = float(v[i])
            if vi <= 0:
                continue
            ref_c = float(c[i - 1]) if i > 0 else float(o[i])
            tr_hi, tr_lo = max(float(h[i]), ref_c), min(float(l[i]), ref_c)
            clv_g = max(0.0, min(1.0, (float(c[i]) - tr_lo) / (tr_hi - tr_lo))) if tr_hi > tr_lo else float(clv_arr[i])
            up_52 += vi * clv_g
            dn_52 += vi * (1.0 - clv_g)
        if (up_52 + dn_52) > 0:
            buy_pct_52w = (up_52 / (up_52 + dn_52)) * 100.0

    vwap_val, vwap_std = calc_rolling_vwap_at(h, l, c, v, has_vol, n - 1, win_52)
    vwap_prev, _ = calc_rolling_vwap_at(h, l, c, v, has_vol, max(0, n - 5), win_52)
    vwap_u1 = (vwap_val + vwap_std) if vwap_val is not None else None
    vwap_d1 = (vwap_val - vwap_std) if vwap_val is not None else None
    vwap_u2 = (vwap_val + 2.0 * vwap_std) if vwap_val is not None else None
    vwap_d2 = (vwap_val - 2.0 * vwap_std) if vwap_val is not None else None
    vwap_z = ((close - vwap_val) / vwap_std) if (vwap_val is not None and vwap_std > 0) else 0.0
    vwap_zr = p_round(vwap_z, 1)
    vwap_slp = ((vwap_val - vwap_prev) / vwap_prev) * 100.0 if (vwap_val and vwap_prev and vwap_prev > 0) else 0.0

    # 1H ve 1A icin Gunluk LTF Hassasiyetli 200 Satir FRVP
    use_ltf_win = None
    if ltf_df is not None and mode in ("1H", "1A"):
        cand = ltf_df[ltf_df.index >= dates[s52]]
        if len(cand) >= max(5, n - s52):
            use_ltf_win = cand
    if use_ltf_win is not None:
        poc_lvl, vah_lvl, val_lvl = calc_frvp_52w(
            use_ltf_win["High"].values.astype(float) * price_scale,
            use_ltf_win["Low"].values.astype(float) * price_scale,
            use_ltf_win["Close"].values.astype(float) * price_scale,
            use_ltf_win["Volume"].values.astype(float),
            has_vol, rows=200, p_hi_in=hi_52, p_lo_in=lo_52,
        )
    else:
        poc_lvl, vah_lvl, val_lvl = calc_frvp_52w(h[s52:], l[s52:], c[s52:], v[s52:], has_vol, rows=200, p_hi_in=hi_52, p_lo_in=lo_52)

    # 12 Kurumsal Seviye (Yapisal / Bant Ayrimli — Pine Section 8 ile %100 Birebir)
    levels = [
        (vwap_u2, "VW +2σ", "+2σ", 1.2), (vah_lvl, "VAH", "VAH", 2.0), (vwap_u1, "VW +1σ", "+1σ", 1.5),
        (poc_lvl, "POC", "POC", 3.0), (vwap_val, "VWAP", "VWAP", 3.0), (sma_fast, "SMA 50", "SMA50", 2.0),
        (sma_slow, "SMA 200", "SMA200", 3.0), (val_lvl, "VAL", "VAL", 2.0), (vwap_d1, "VW -1σ", "-1σ", 1.5),
        (vwap_d2, "VW -2σ", "-2σ", 1.2), (hi_52, "52H Üst", "52H↑", 2.5), (lo_52, "52H Alt", "52H↓", 2.5),
    ]

    n_abv, n_blw, w_abv, w_blw = 0, 0, 0.0, 0.0
    nr_res_d, nr_res_nm, nr_res_sn, nr_res_p = 1e10, "Yok", "", None
    nr_sup_d, nr_sup_nm, nr_sup_sn, nr_sup_p = 1e10, "Yok", "", None
    cls_d, cls_sn, cls_p = 1e10, "", None
    fb_hit, fb_fast, fb_sn, fb_d, fb_w = False, False, "", 1e10, -1.0
    fs_hit, fs_fast, fs_sn, fs_d, fs_w = False, False, "", 1e10, -1.0
    bnd_b_hit, bnd_b_sn, bnd_bd, bnd_bw = False, "", 1e10, -1.0
    bnd_s_hit, bnd_s_sn, bnd_sd, bnd_sw = False, "", 1e10, -1.0
    w2_dir, w2_sn, w2_d, w2_w = 0, "", 1e10, -1.0
    swp_b_hit, swp_b_sn, swp_b_d, swp_bw = False, "", 1e10, -1.0
    swp_s_hit, swp_s_sn, swp_s_d, swp_sw = False, "", 1e10, -1.0

    for i, (p, nm, sn, w) in enumerate(levels):
        if p is None:
            continue
        is_str = i in (1, 3, 4, 5, 6, 7)
        df_pct = (abs(close - p) / max(close, 1e-4)) * 100.0
        if df_pct < cls_d:
            cls_d, cls_sn, cls_p = df_pct, sn, p
        if base_bull_swp and confirm_l < p and confirm_c > p and close > p and (w > swp_bw or (w == swp_bw and df_pct < swp_b_d)):
            swp_b_hit, swp_b_sn, swp_b_d, swp_bw = True, sn, df_pct, w
        if base_bear_swp and confirm_h > p and confirm_c < p and close < p and (w > swp_sw or (w == swp_sw and df_pct < swp_s_d)):
            swp_s_hit, swp_s_sn, swp_s_d, swp_sw = True, sn, df_pct, w
        if close >= p:
            n_abv += 1
            w_abv += w
            if p < close and df_pct < nr_sup_d:
                nr_sup_d, nr_sup_nm, nr_sup_sn, nr_sup_p = df_pct, nm, sn, p
        else:
            n_blw += 1
            w_blw += w
            if df_pct < nr_res_d:
                nr_res_d, nr_res_nm, nr_res_sn, nr_res_p = df_pct, nm, sn, p
        if i <= 9:
            ff_b, ff_s = f_fresh_fast(p, True), f_fresh_fast(p, False)
            fb, fs = ff_b or f_fresh_brk(p, True), ff_s or f_fresh_brk(p, False)
            if is_str:
                if fb and (w > fb_w or (w == fb_w and df_pct < fb_d)):
                    fb_hit, fb_fast, fb_sn, fb_d, fb_w = True, ff_b, sn, df_pct, w
                if fs and (w > fs_w or (w == fs_w and df_pct < fs_d)):
                    fs_hit, fs_fast, fs_sn, fs_d, fs_w = True, ff_s, sn, df_pct, w
                wd = f_wait_brk(p)
                if wd != 0 and (w > w2_w or (w == w2_w and df_pct < w2_d)):
                    w2_dir, w2_sn, w2_d, w2_w = wd, sn, df_pct, w
            else:
                if fb and (w > bnd_bw or (w == bnd_bw and df_pct < bnd_bd)):
                    bnd_b_hit, bnd_b_sn, bnd_bd, bnd_bw = True, sn, df_pct, w
                if fs and (w > bnd_sw or (w == bnd_sw and df_pct < bnd_sd)):
                    bnd_s_hit, bnd_s_sn, bnd_sd, bnd_sw = True, sn, df_pct, w

    h52_fresh = close >= hi_52 * 0.98 and not live_red_brake and not (is_last_bar_open and close < open_ and vwap_zr >= 2.0)
    l52_fresh = close <= lo_52 * 1.02 and not live_grn_brake and not (is_last_bar_open and close > open_ and vwap_zr <= -2.0)
    if h52_fresh and (h52_sig_fast or h52_sig_2c) and h52_brk_lvl is not None and close >= h52_brk_lvl:
        fb_hit, fb_fast, fb_sn, fb_d, fb_w = True, (h52_sig_fast and conf_accum), "52H↑", 0.0, 3.2
    elif h52_fresh and h52_wait_lvl is not None and close >= h52_wait_lvl and (w2_dir == 0 or 3.2 > w2_w):
        w2_dir, w2_sn, w2_d, w2_w = 1, "52H↑", 0.0, 3.2
    if l52_fresh and (l52_sig_fast or l52_sig_2c) and l52_brk_lvl is not None and close <= l52_brk_lvl:
        fs_hit, fs_fast, fs_sn, fs_d, fs_w = True, (l52_sig_fast and conf_dist), "52H↓", 0.0, 3.2
    elif l52_fresh and l52_wait_lvl is not None and close <= l52_wait_lvl and (w2_dir == 0 or 3.2 > w2_w):
        w2_dir, w2_sn, w2_d, w2_w = -1, "52H↓", 0.0, 3.2

    valid_bull_swp = base_bull_swp and (swp_b_hit or vwap_zr <= -1.0 or (confirm_lo5 is not None and confirm_l < confirm_lo5 and confirm_c > confirm_lo5))
    valid_bear_swp = base_bear_swp and (swp_s_hit or vwap_zr >= 1.0 or (confirm_hi5 is not None and confirm_h > confirm_hi5 and confirm_c < confirm_hi5))

    # Endeks Rejimi & Cift Pencereli RS
    idx_bar_chg, idx_12m_chg, idx_reg, idx_rs_chg, idx_rs_mid = calc_benchmark_metrics(bm_df, dates, sma_f_len, sma_s_len, win_52, rs_len, rs_mid_len)
    sym_bar_chg = ((close - float(c[-2])) / float(c[-2])) * 100.0 if n >= 2 and c[-2] != 0 else None
    sym_rs_chg = ((close - float(c[-1 - rs_len])) / float(c[-1 - rs_len])) * 100.0 if (n > rs_len and c[-1 - rs_len] != 0) else sym_bar_chg
    sym_rs_mid = ((close - float(c[-1 - rs_mid_len])) / float(c[-1 - rs_mid_len])) * 100.0 if (n > rs_mid_len and c[-1 - rs_mid_len] != 0) else None
    eff_rs_diff = (sym_rs_chg - idx_rs_chg) if (sym_rs_chg is not None and idx_rs_chg is not None) else ((sym_bar_chg - idx_bar_chg) if (sym_bar_chg is not None and idx_bar_chg is not None) else None)
    mid_rs_diff = (sym_rs_mid - idx_rs_mid) if (sym_rs_mid is not None and idx_rs_mid is not None) else None
    rs_comp = (eff_rs_diff * 0.50 + mid_rs_diff * 0.50) if (eff_rs_diff is not None and mid_rs_diff is not None) else eff_rs_diff

    rs_thr = 1.5 if idx_rs_chg is not None else 0.2
    idx_ok = (idx_bar_chg is not None) or (idx_12m_chg is not None)
    eff_idx_reg = dxy_corr * idx_reg
    idx_reg_pos = dxy_corr != 0 and eff_idx_reg >= 1
    idx_reg_neg = dxy_corr != 0 and eff_idx_reg <= -1
    idx_reg_bear = dxy_corr != 0 and eff_idx_reg <= -2
    idx_b_pos = dxy_corr != 0 and idx_bar_chg is not None and (idx_bar_chg < 0 if dxy_corr == -1 else idx_bar_chg > 0)
    idx_12_neg = dxy_corr != 0 and idx_12m_chg is not None and (idx_12m_chg > 0 if dxy_corr == -1 else idx_12m_chg < 0)
    is_rs_lead = (sym_rs_chg is not None and sym_rs_chg >= 2.0 and (sym_rs_mid is None or sym_rs_mid >= 0.0)) if eff_idx_dxy else (rs_comp is not None and rs_comp >= rs_thr and (eff_rs_diff is None or eff_rs_diff > 0.0))
    is_rs_weak = (sym_rs_chg is not None and sym_rs_chg <= -2.0 and (sym_rs_mid is None or sym_rs_mid <= 0.0)) if eff_idx_dxy else (rs_comp is not None and rs_comp <= -rs_thr and (eff_rs_diff is None or eff_rs_diff < 0.0))
    idx_headw = idx_ok and dxy_corr != 0 and (idx_reg_bear or (not is_rs_lead and (idx_reg_neg or idx_12_neg or is_rs_weak)))

    # Konum, Onay, Hacim, Yapi & VCP
    if nr_sup_sn and nr_res_sn:
        kon_t = f"{nr_sup_sn} / {nr_res_sn}{' Ort.' if len(nr_sup_sn + nr_res_sn) > 6 else ' Ortası'}"
    elif nr_sup_sn:
        kon_t = "52H↑ Üstü"
    elif nr_res_sn:
        kon_t = "52H↓ Altı"
    else:
        kon_t = "Açık Alan"

    near_cls = cls_p is not None and ((low <= cls_p <= high) or cls_d <= 1.5 or abs(close - cls_p) <= touch_tol)
    bull_win = fb_hit and (not fs_hit or fb_w > fs_w or (fb_w == fs_w and fb_d <= fs_d))
    bear_win = fs_hit and (not fb_hit or fs_w > fb_w or (fs_w == fb_w and fs_d < fb_d))

    ony_t, ony_c = "Onay Bekle", "n"
    if bull_win:
        ony_t, ony_c = f"{fb_sn} Üst{' ⚡' if fb_fast else ''}", ("bf" if fb_fast else "b")
    elif bear_win:
        ony_t, ony_c = f"{fs_sn} Alt{' ⚡' if fs_fast else ''}", ("sf" if fs_fast else "s")
    elif valid_bull_swp and swp_b_sn:
        ony_t, ony_c = f"{swp_b_sn} Süpür↑", "b"
    elif valid_bear_swp and swp_s_sn:
        ony_t, ony_c = f"{swp_s_sn} Süpür↓", "s"
    elif w2_dir == 1:
        ony_t, ony_c = f"{w2_sn} Üst Bekle", "w"
    elif w2_dir == -1:
        ony_t, ony_c = f"{w2_sn} Alt Bekle", "w"
    elif bnd_b_hit and not bnd_s_hit:
        ony_t, ony_c = f"{bnd_b_sn} Üst", "bs"
    elif bnd_s_hit and not bnd_b_hit:
        ony_t, ony_c = f"{bnd_s_sn} Alt", ("w" if bnd_s_sn in ("+2σ", "+1σ") else "ss")
    elif near_cls:
        ony_t, ony_c = f"{cls_sn} Onay Bekle", "t"

    bar_up_v = (confirm_c > confirm_o) or (confirm_c == confirm_o and confirm_clv >= 0.55)
    bar_dn_v = (confirm_c < confirm_o) or (confirm_c == confirm_o and confirm_clv <= 0.45)
    rvol_r = p_round(confirm_rvol, 1)
    if valid_bull_swp:
        r_tag, vol_c = "Süpür↑", "g"
    elif valid_bear_swp:
        r_tag, vol_c = "Süpür↓", "r"
    elif conf_accum:
        r_tag, vol_c = "Birikim", "g"
    elif conf_dist:
        r_tag, vol_c = "Dağıtım", "r"
    elif conf_absrb:
        r_tag, vol_c = "Emilim", "a"
    elif rvol_r >= 0.9:
        r_tag = "Alış" if bar_up_v else ("Satış" if bar_dn_v else "Denge")
        vol_c = "gs" if bar_up_v else ("rs" if bar_dn_v else "n")
    else:
        r_tag, vol_c = ("Zayıf↑" if bar_up_v else "Zayıf↓"), "n"
    vol_t = f"{rvol_r:.1f}x {r_tag}{'⚠' if is_illiquid else ''}" if has_vol else "Hacimsiz"
    if not has_vol:
        vol_c = "n"

    bp_i = int(p_round(max(0.0, min(100.0, buy_pct_52w)), 0)) if (has_vol and buy_pct_52w is not None) else 50
    has_bull_onay = (bull_win or valid_bull_swp) and not bear_win and not valid_bear_swp
    has_bear_onay = (bear_win or valid_bear_swp) and not bull_win and not valid_bull_swp
    wait_only = w2_dir != 0 and not has_bull_onay and not has_bear_onay
    abv_vw = vwap_val is not None and close >= vwap_val
    abv_f = sma_fast is not None and close > sma_fast
    abv_s = sma_slow_eff is not None and close > sma_slow_eff
    is_overext = nr_sup_d < 1e9 and nr_sup_d > max_entry_dist and not near_cls and (abv_vw or abv_f)
    z_ext, z_prem, z_dip, z_disc = vwap_zr >= 2.0, (1.0 <= vwap_zr < 2.0), vwap_zr <= -2.0, (-2.0 < vwap_zr < -0.3)
    mtf_ok, mtf_bear = (mtf_w >= 1 and mtf_m >= 1), (mtf_w <= -1 and mtf_m <= -1)
    vcp_valid = vcp_ready and not is_overext and not z_dip and not z_ext and not mtf_bear and (abv_vw or abv_f or abv_s)

    # 4 Sutunlu 0-100 Kurumsal Skor (Pine Section 8 ile %100 Birebir)
    p_mak = (
        (10 if mtf_m >= 2 else (6 if mtf_m == 1 else (3 if mtf_m == 0 else (1 if mtf_m == -1 else 0))))
        + (10 if mtf_w >= 2 else (6 if mtf_w == 1 else (3 if mtf_w == 0 else (1 if mtf_w == -1 else 0))))
        + (9 if abv_s else 0) + (6 if abv_f else 0)
    )
    p_yap = (
        ((10 if vwap_slp >= 0 else 7) if abv_vw else 2)
        + (8 if (poc_lvl is not None and close >= poc_lvl) else 1)
        + ((w_abv / (w_abv + w_blw)) * 7.0 if (w_abv + w_blw) > 0 else 3.5)
        + (pos_52 / 100.0) * 5.0
    )
    p_aki = min(
        25.0,
        (11 if bp_i >= 55 else (7 if bp_i >= 50 else (4 if bp_i >= 45 else 1)))
        + (10 if (valid_bull_swp or conf_accum) else (0 if (valid_bear_swp or conf_dist) else (7 if conf_is_green else 3)))
        + ((4 if fb_fast else 3) if bull_win else (0 if bear_win else 2))
        + (4 if (has_bull_onay and vcp_valid) else 0),
    )
    p_rs = 5 if not idx_ok else ((10 if idx_reg_pos else 7) if is_rs_lead else ((0 if idx_reg_bear else 2) if idx_headw else (7 if idx_reg_pos else 5)))
    skor = int(p_round(max(0.0, min(100.0, p_mak + p_yap + p_aki + p_rs)), 0))

    # R:R · ATR & Tek Merkez Karar Motoru (Nihai Pine Script ile %100 Birebir)
    wall_thr = max(2.5 if is_tf_m else (1.5 if is_tf_w else 0.8), min(8.0 if is_tf_m else (5.0 if is_tf_w else 3.5), atr_pct * 0.85))
    clr_thr = max(6.0 if is_tf_m else (4.0 if is_tf_w else 2.5), min(18.0 if is_tf_m else (12.0 if is_tf_w else 9.0), atr_pct * 2.20))
    risk_pct = max(nr_sup_d, atr_pct * 0.75) if nr_sup_d < 1e9 else max(atr_pct * 1.5, 0.5)
    rr_val = (nr_res_d / max(risk_pct, 0.25)) if nr_res_d < 1e9 else 99.0
    rr_ok_st, rr_bad = rr_val >= 1.8, (nr_res_d < 1e9 and rr_val < 1.2)
    vol_ok, vol_weak = (not has_vol or rvol_r >= 0.9), (has_vol and rvol_r < 0.9)
    g_ok, r_ok = (conf_is_green or valid_bull_swp or conf_accum), (conf_is_red or valid_bear_swp or conf_dist)
    res_w, sup_w, clr_u5, clr_d5 = (nr_res_d <= wall_thr), (nr_sup_d <= wall_thr), (nr_res_d >= clr_thr), (nr_sup_d >= clr_thr)
    buy_caut = idx_headw or is_illiquid or vol_weak
    is_52h_lead = (
        bull_win and fb_sn == "52H↑" and not has_bear_onay and g_ok and not live_red_brake
        and not conf_dist and abv_f and abv_s and mtf_ok and skor >= 72 and bp_i >= 52
        and not is_overext and not rr_bad and vwap_zr < 3.0
    )

    k_lbl = "Denge · Bekle"
    if z_ext:
        if conf_dist or valid_bear_swp or conf_is_red or live_red_brake or has_bear_onay or bnd_s_hit:
            k_lbl = "Kâr Al ⚠"
        elif is_52h_lead:
            k_lbl = "Temkinli Al ⚠" if buy_caut else ("Güçlü Alım" if (fb_fast and is_rs_lead and vol_ok) else "Alım Başladı")
        else:
            k_lbl = "Aşırı Primli · Tut"
    elif wait_only:
        if w2_dir == -1 and skor <= 35:
            k_lbl = "Nakitte Kal"
        elif w2_dir == 1 and skor >= 70 and abv_s and mtf_ok:
            k_lbl = "Trend Güçlü · Tut"
        else:
            k_lbl = "Onay Bekle"
    elif z_prem:
        if (has_bear_onay or (conf_dist and not has_bull_onay)) and not conf_absrb_bull and not live_grn_brake:
            k_lbl = "Satış Başladı" if (bear_win and not sup_w) else "Kâr Al ⚠"
        elif bnd_s_hit and not has_bull_onay and not conf_absrb_bull and not live_grn_brake:
            k_lbl = "Kâr Al ⚠" if bnd_s_sn == "+2σ" else "Düzeltme · İzle"
        elif live_red_brake or conf_is_red:
            k_lbl = "Düzeltme · İzle"
        elif is_52h_lead:
            k_lbl = "Direnç · Bekle" if res_w else ("Temkinli Al ⚠" if buy_caut else ("Güçlü Alım" if (fb_fast and is_rs_lead and vol_ok) else "Alım Başladı"))
        elif vwap_zr < 1.5 and has_bull_onay and g_ok and not live_red_brake and not res_w and not rr_bad and skor >= 68 and abv_f and abv_s and mtf_ok and bp_i >= 52:
            k_lbl = "Uzamış · Bekle" if is_overext else ("Temkinli Al ⚠" if buy_caut else "Alım Başladı")
        elif skor >= 68 and abv_s and mtf_ok:
            k_lbl = "Trend Güçlü · Tut"
    elif z_dip:
        if (valid_bull_swp or ((has_bull_onay or bnd_b_hit) and conf_accum)) and g_ok and not live_red_brake:
            k_lbl = "Direnç · Bekle" if (res_w or rr_bad) else ("Uzamış · Bekle" if is_overext else ("Dip · Temkinli ⚠" if (is_illiquid or idx_reg_bear or vol_weak) else "Dip Dönüş · Pilot"))
        elif (has_bear_onay or (conf_dist and not has_bull_onay)) and r_ok and not live_grn_brake and not conf_absrb_bull:
            k_lbl = ("Nakitte Kal" if skor <= 32 else "Destek İzle") if sup_w else ("Güçlü Satış" if (clr_d5 and vol_ok and skor <= 38 and bp_i <= 48) else "Satış Başladı")
        elif conf_absrb_bull or (sup_w and g_ok and not live_red_brake and (confirm_rvol >= 1.2 or skor > 35)):
            k_lbl = "Destek İzle"
        else:
            k_lbl = "Nakitte Kal" if skor <= 35 else "Destek İzle"
    elif z_disc:
        if (has_bear_onay or (conf_dist and not has_bull_onay)) and r_ok and not live_grn_brake and not conf_absrb_bull:
            k_lbl = ("Nakitte Kal" if skor <= 32 else "Destek İzle") if sup_w else ("Güçlü Satış" if (clr_d5 and vol_ok and skor <= 40 and bp_i <= 48) else "Satış Başladı")
        elif has_bull_onay and g_ok and not live_red_brake:
            k_lbl = "Direnç · Bekle" if (res_w or rr_bad) else ("Uzamış · Bekle" if is_overext else ("Tepki · İzle" if mtf_bear else (("Temkinli Al ⚠" if buy_caut else "Alım Başladı") if (skor >= 55 and bp_i >= 50) else "Tepki · İzle")))
        elif skor <= 35 and not abv_s:
            k_lbl = "Nakitte Kal"
        elif sup_w or conf_absrb_bull:
            k_lbl = "Destek İzle"
    else:
        if (has_bear_onay or (conf_dist and not has_bull_onay)) and r_ok and not live_grn_brake and not conf_absrb_bull:
            k_lbl = "Destek İzle" if sup_w else ("Güçlü Satış" if (clr_d5 and vol_ok and skor <= 44 and bp_i <= 48) else "Satış Başladı")
        elif has_bull_onay and g_ok and not live_red_brake:
            if res_w or rr_bad:
                k_lbl = "Direnç · Bekle"
            elif is_overext:
                k_lbl = "Trend Güçlü · Tut" if (skor >= 70 and abv_f and abv_s) else "Uzamış · Bekle"
            elif mtf_bear:
                k_lbl = "Tepki · İzle"
            elif skor >= 72 and abv_f and abv_s and mtf_ok and bp_i >= 52 and clr_u5 and rr_ok_st and not buy_caut:
                k_lbl = "Güçlü Alım"
            elif skor >= 58 and abv_s and bp_i >= 50:
                k_lbl = "Temkinli Al ⚠" if buy_caut else "Alım Başladı"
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

    k_cat = (
        "buy" if k_lbl in ("Güçlü Alım", "Alım Başladı", "Temkinli Al ⚠", "Dip Dönüş · Pilot", "Dip · Temkinli ⚠") else
        "hold" if k_lbl in ("Trend Güçlü · Tut", "Aşırı Primli · Tut") else
        "pot" if k_lbl in ("Destek İzle", "Düzeltme · İzle", "Tepki · İzle") else
        "trim" if k_lbl in ("Kâr Al ⚠", "Satış Başladı") else
        "sell" if k_lbl in ("Güçlü Satış", "Nakitte Kal") else "wait"
    )

    d_sma50 = p_round(((close - sma_fast) / sma_fast) * 100.0, 1) if (sma_fast is not None and sma_fast > 0) else None
    d_sma200 = p_round(((close - sma_slow) / sma_slow) * 100.0, 1) if (sma_slow is not None and sma_slow > 0) else None
    liq_t = f"{fmt_usd(day_turn_usd)}{'⚠' if is_illiquid else ''}" if (has_vol and day_turn_usd is not None) else "-"
    yapi_t = "VCP Hazır" if vcp_valid else ("Uzamış ⚠" if is_overext else ("Aşırı Prim" if z_ext else ("Aşırı İsk." if z_dip else "Normal")))
    yapi_c = ("g" if (abv_vw and abv_s) else "a") if vcp_valid else ("o" if is_overext else ("r" if z_ext else ("g" if z_dip else "n")))
    pos_t = "Zirve" if pos_52 >= 97 else ("Dip" if pos_52 <= 3 else f"%{int(p_round(pos_52, 0))}")
    vw_dir = "↗" if vwap_slp > 0.12 else ("↘" if vwap_slp < -0.12 else "→")
    vw_zg = "Zrv" if z_ext else ("Prm" if z_prem else ("Dip" if z_dip else ("İsk" if z_disc else "Mrk")))
    rr_s = "Açık" if nr_res_d >= 1e9 else ("9.9+R" if rr_val >= 9.9 else f"{p_round(rr_val, 1):.1f}R")

    if eff_idx_dxy:
        rs_val = p_round(sym_rs_chg, 1) if sym_rs_chg is not None else None
        rs_t = f"{'12A' if is_tf_m else '20B'}: {fmt_pct(sym_rs_chg)}"
        rs_c = "n" if sym_rs_chg is None else ("g" if sym_rs_chg >= 0 else "r")
    else:
        rs_val = p_round(rs_comp, 1) if rs_comp is not None else None
        rs_t, rs_c = ("RS: -", "n") if rs_comp is None else ((f"Lider {fmt_pct(rs_comp)}", "g") if is_rs_lead else ((f"Zayıf {fmt_pct(rs_comp)}", "r") if is_rs_weak else (f"Paralel {fmt_pct(rs_comp)}", "n")))

    return {
        "k": k_lbl, "sc": skor, "kc": k_cat, "sw": 1 if valid_bull_swp else (-1 if valid_bear_swp else 0),
        "vcp": 1 if vcp_valid else 0, "o": ony_t, "oc": ony_c, "kn": kon_t,
        "s50": d_sma50, "s200": d_sma200, "liq": liq_t, "ill": 1 if is_illiquid else 0,
        "yap": yapi_t, "yapc": yapi_c, "au": n_abv, "aa": n_blw, "wa": p_round(w_abv, 1), "wb": p_round(w_blw, 1),
        "p52": int(p_round(pos_52, 0)), "p52t": pos_t, "b52": bp_i if (has_vol and buy_pct_52w is not None) else None,
        "vw": round(vwap_val, decimals) if vwap_val is not None else None, "vz": vwap_zr, "vzt": vw_zg, "vd": vw_dir,
        "mw": mtf_w, "mm": mtf_m, "mtft": f"1H{mtf_icon(mtf_w)} 1A{mtf_icon(mtf_m)}",
        "rv": rvol_r if has_vol else 0.0, "vf": r_tag if has_vol else "Hacimsiz", "vt": vol_t, "vc": vol_c,
        "bm": bench_lbl, "ib": p_round(idx_bar_chg, 1) if idx_bar_chg is not None else None,
        "ibp": 0 if (idx_bar_chg is None or dxy_corr == 0) else (1 if idx_b_pos else -1),
        "i12": p_round(idx_12m_chg, 1) if idx_12m_chg is not None else None, "ir": eff_idx_reg if dxy_corr != 0 else 0,
        "rs": rs_val, "rst": rs_t, "rsc": rs_c,
        "sup": round(nr_sup_p, decimals) if (nr_sup_d < 1e9 and nr_sup_p is not None) else None,
        "snm": nr_sup_nm if nr_sup_d < 1e9 else "Yok", "supd": p_round(nr_sup_d, 1) if nr_sup_d < 1e9 else None,
        "res": round(nr_res_p, decimals) if (nr_res_d < 1e9 and nr_res_p is not None) else None,
        "rnm": nr_res_nm if nr_res_d < 1e9 else "Yok", "resd": p_round(nr_res_d, 1) if nr_res_d < 1e9 else None,
        "rr": p_round(rr_val, 1) if nr_res_d < 1e9 else 99.0, "rrs": rr_s, "atr": p_round(atr_pct, 1),
    }


def calc_market_breadth(results: list) -> dict:
    mkts = {}
    tot = {"n": 0, "bull": 0, "buy": 0, "sw": 0, "vcp": 0, "trim": 0, "sell": 0}
    for it in results:
        g = it.get("tfs", {}).get("1G")
        if not g:
            continue
        m = it["m"]
        if m not in mkts:
            mkts[m] = {"n": 0, "bull": 0, "buy": 0, "sw": 0, "vcp": 0, "trim": 0, "sell": 0}
        for box in (mkts[m], tot):
            box["n"] += 1
            if g["sc"] >= 55 or g["kc"] in ("buy", "hold"):
                box["bull"] += 1
            if g["kc"] == "buy":
                box["buy"] += 1
            if g.get("sw", 0) != 0:
                box["sw"] += 1
            if g.get("vcp", 0) == 1:
                box["vcp"] += 1
            if g["kc"] == "trim":
                box["trim"] += 1
            if g["kc"] == "sell":
                box["sell"] += 1
    out = {"all": {**tot, "bp": int(p_round((tot["bull"] / tot["n"]) * 100, 0)) if tot["n"] else 0}, "m": {}}
    for m, box in mkts.items():
        out["m"][m] = {**box, "bp": int(p_round((box["bull"] / box["n"]) * 100, 0)) if box["n"] else 0}
    return out


def build_compass_benchmarks_fx():
    """Piyasa Pusulasi + Taze Yamali Global Endeksler + 11 Doviz Kuru."""
    comp_tickers = [x[0] for x in COMPASS_SYMBOLS]
    bm_tickers = sorted(list(set(comp_tickers + [v[0] for v in BENCHMARK_MAP.values()])))
    fx_tickers = sorted(list(set(v[0] for v in FX_MAP.values())))
    bm_d, bm_w, bm_m, fx_rates, items = {}, {}, {}, {"$": 1.0}, []
    vix_val, spy_chg = 18.0, 0.0

    try:
        df_d = yf.download(tickers=bm_tickers, period="3y", interval="1d", group_by="ticker", auto_adjust=False, prepost=False, threads=True, progress=False)
        df_5d = yf.download(tickers=bm_tickers, period="5d", interval="1d", group_by="ticker", auto_adjust=False, prepost=False, threads=True, progress=False)
        df_60m = yf.download(tickers=bm_tickers, period="5d", interval="60m", group_by="ticker", auto_adjust=False, prepost=False, threads=True, progress=False)
        df_m = yf.download(tickers=bm_tickers, period="10y", interval="1mo", group_by="ticker", auto_adjust=False, prepost=False, threads=True, progress=False)
        single = len(bm_tickers) == 1
        for sym in bm_tickers:
            tz_name, _, _ = get_market_schedule(sym)
            sub_d = merge_fresh_daily(
                extract_sub_df(df_d, sym, single),
                extract_sub_df(df_5d, sym, single, min_rows=1),
                extract_intraday_as_daily(df_60m, sym, single, tz_name),
            )
            sub_m_raw = extract_sub_df(df_m, sym, single)
            if sub_d is not None:
                bm_d[sym] = sub_d
                sub_w = resample_weekly(sub_d)
                if sub_w is not None:
                    bm_w[sym] = sub_w
            sub_m = build_monthly_clean(sub_d, sub_m_raw)
            if sub_m is not None:
                bm_m[sym] = sub_m

        for ysym, label, desc in COMPASS_SYMBOLS:
            bdf = bm_d.get(ysym)
            if bdf is None or len(bdf) < 2:
                continue
            s = bdf["Close"].dropna()
            val, chg = float(s.iloc[-1]), calc_pct(s, 1)
            if ysym == "^VIX":
                vix_val = val
            if ysym == "SPY":
                spy_chg = chg
            items.append({"s": label, "d": desc, "p": round(val, 2), "c": chg})
    except Exception as e:
        print(f"Pusula/Benchmark hatasi: {e}")

    try:
        df_fx = yf.download(tickers=fx_tickers, period="5d", interval="1d", group_by="ticker", auto_adjust=False, prepost=False, threads=True, progress=False)
        single_fx = len(fx_tickers) == 1
        for cur, (fxsym, direct) in FX_MAP.items():
            sub_fx = extract_sub_df(df_fx, fxsym, single_fx, min_rows=1)
            if sub_fx is not None and len(sub_fx) > 0:
                rate = float(sub_fx["Close"].iloc[-1])
                if rate > 0 and not math.isnan(rate):
                    fx_rates[cur] = rate if direct else (1.0 / rate)
    except Exception as e:
        print(f"Doviz kuru uyarisi: {e}")

    mood, code = ("Satış Baskısı / Temkinli", "bear") if (vix_val >= 24.0 or spy_chg <= -1.2) else (("Risk İştahı Yüksek", "bull") if (vix_val <= 18.5 and spy_chg >= 0.35) else ("Dengeli / Seçici Piyasa", "neutral"))
    return {"mood": mood, "code": code, "items": items}, bm_d, bm_w, bm_m, fx_rates


def main():
    meta_map = {item[0]: item for item in ASSETS}
    all_tickers = [item[0] for item in ASSETS]
    chunk_size = 40
    results = []
    now_utc = datetime.now(timezone.utc)

    print("Piyasa Pusulasi, Taze Global Endeksler ve 11 Doviz Kuru cekiliyor...")
    compass_data, bm_d, bm_w, bm_m, fx_rates = build_compass_benchmarks_fx()

    print(f"Toplam {len(all_tickers)} varlik icin Nihai Kurumsal Masa (1G / 1H / 1A + LTF FRVP) isleniyor...")
    for i in range(0, len(all_tickers), chunk_size):
        chunk = all_tickers[i : i + chunk_size]
        print(f"Grup {i // chunk_size + 1}: {len(chunk)} sembol isleniyor...")
        try:
            df_d = yf.download(tickers=chunk, period="3y", interval="1d", group_by="ticker", auto_adjust=False, prepost=False, threads=True, progress=False)
        except Exception as e:
            print(f"1G indirme hatasi (Grup {i // chunk_size + 1}): {e}")
            continue
        try:
            df_5d = yf.download(tickers=chunk, period="5d", interval="1d", group_by="ticker", auto_adjust=False, prepost=False, threads=True, progress=False)
        except Exception:
            df_5d = None
        try:
            df_60m = yf.download(tickers=chunk, period="5d", interval="60m", group_by="ticker", auto_adjust=False, prepost=False, threads=True, progress=False)
        except Exception:
            df_60m = None
        try:
            df_m = yf.download(tickers=chunk, period="10y", interval="1mo", group_by="ticker", auto_adjust=False, prepost=False, threads=True, progress=False)
        except Exception:
            df_m = None

        single = len(chunk) == 1
        for ysym in chunk:
            _, disp_sym, name, sector, market, currency, tv_sym = meta_map[ysym]
            tz_name, _, _ = get_market_schedule(ysym, market, currency)
            sub_d = merge_fresh_daily(
                extract_sub_df(df_d, ysym, single, min_rows=10),
                extract_sub_df(df_5d, ysym, single, min_rows=1) if df_5d is not None else None,
                extract_intraday_as_daily(df_60m, ysym, single, tz_name) if df_60m is not None else None,
            )
            if sub_d is None or len(sub_d) < 10:
                continue

            close_raw = sub_d["Close"].dropna()
            last_price = float(close_raw.iloc[-1])
            if math.isnan(last_price) or last_price <= 0:
                continue

            price_scale = 0.01 if (ysym.endswith(".L") and last_price > 200) else 1.0
            last_price *= price_scale
            series = close_raw * price_scale
            decimals = 3 if last_price < 1.0 else 2
            usd_rate = fx_rates.get(currency)

            sub_w = resample_weekly(sub_d)
            sub_m_raw = extract_sub_df(df_m, ysym, single, min_rows=6) if df_m is not None else None
            sub_m = build_monthly_clean(sub_d, sub_m_raw)

            is_w_open = is_last_bar_live(sub_w.index[-1], "1H", market, now_utc, ysym, currency) if sub_w is not None else False
            is_m_open = is_last_bar_live(sub_m.index[-1], "1A", market, now_utc, ysym, currency) if sub_m is not None else False
            mtf_w = calc_mtf_state(sub_w, 10, 40, 52, is_w_open, price_scale)
            mtf_m = calc_mtf_state(sub_m, 12, 36, 12, is_m_open, price_scale)

            b_df_d, b_lbl, eff_dxy, dxy_corr = resolve_benchmark(ysym, disp_sym, market, currency, bm_d)
            b_df_w, _, _, _ = resolve_benchmark(ysym, disp_sym, market, currency, bm_w)
            b_df_m, _, _, _ = resolve_benchmark(ysym, disp_sym, market, currency, bm_m)

            tfs = {}
            try:
                tfs["1G"] = run_kurumsal_tf(sub_d, "1G", price_scale, decimals, market, b_df_d, b_lbl, eff_dxy, dxy_corr, usd_rate, mtf_w, mtf_m, now_utc, None, ysym, currency)
            except Exception as e:
                print(f"1G uyarisi ({disp_sym}): {e}")
            try:
                if sub_w is not None:
                    tfs["1H"] = run_kurumsal_tf(sub_w, "1H", price_scale, decimals, market, b_df_w, b_lbl, eff_dxy, dxy_corr, usd_rate, mtf_w, mtf_m, now_utc, sub_d, ysym, currency)
            except Exception as e:
                print(f"1H uyarisi ({disp_sym}): {e}")
            try:
                if sub_m is not None:
                    tfs["1A"] = run_kurumsal_tf(sub_m, "1A", price_scale, decimals, market, b_df_m, b_lbl, eff_dxy, dxy_corr, usd_rate, mtf_w, mtf_m, now_utc, sub_d, ysym, currency)
            except Exception as e:
                print(f"1A uyarisi ({disp_sym}): {e}")

            if not tfs.get("1G"):
                continue

            results.append({
                "s": disp_sym, "n": name, "sec": sector, "m": market, "cur": currency, "tv": tv_sym,
                "dt": sub_d.index[-1].strftime("%d.%m"),
                "p": round(last_price, decimals),
                "c24": calc_pct(series, 1), "c1w": calc_pct(series, 7), "c1m": calc_pct(series, 30),
                "c3m": calc_pct(series, 90), "c6m": calc_pct(series, 180), "c12m": calc_pct(series, 365),
                "tfs": tfs,
            })

        time.sleep(1.0)

    print(f"Kurumsal Masa tamamlandi: {len(results)} / {len(all_tickers)} varlik.")
    if len(results) < 20:
        print("UYARI: Cok az veri cekilebildi, mevcut data.json korunuyor.")
        return

    now_tr = now_utc + timedelta(hours=3)
    payload = {
        "updated_at": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "updated_tr": now_tr.strftime("%d.%m.%Y %H:%M"),
        "updated_hm": now_tr.strftime("%H:%M"),
        "source": "Kurumsal Masa • 12 Seviye Karar Motoru",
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
