#!/usr/bin/env python3
"""
GlobalPiyasa - Kurumsal Masa (TradingView Pine Script v6 Final 1:1 Birebir Motor - 402 Varlik)
- 352 Hisse/ETF (Yahoo Finance ham bolunme-duzeltilmis OHLCV + 3Y FX + Temettu + Bilanco)
- 50 Kripto (Binance 1G/1H/1A + 466G 4H LTF + Emir Defteri Duvarlari + Futures Fonlama)
- 180 Satir %70 VA Fark-Dizisi FRVP (1G Hisse & Tum 1H Yerel Mum · 1G Kripto 4H LTF · 1A 1G LTF)
- Tatil Haftasi / Ay Sonu Gercek Islem Gunu MTF Hizalamasi & Taze 1G Fiyat Korumali 60dk Yamasi
- 1A Yuzdesel TR ATR% · O'Neil 50G/26H/12A Akis · Capraz Kur RS & Lider★ · D4-6/200↓ Piyasa Kilidi
- Cep↑ · Tepki↑ · Dar VCP · 3+ Bolge Kilidi · +Ekle 2. Kademe & Sahte Kirilim Iptal Durum Makinesi
- 1.25xATR Risk Cetveli (%1.0 Hisse / %0.5 Kripto · Maks %20 / %12⚡) & Canli Girme⚠ Freni
"""

import json
import math
import os
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
import yfinance as yf

# Piyasa Pusulasi Gostergeleri (Makro Nabiz - Ust Bar)
COMPASS_SYMBOLS = [
    ("SPY", "S&P 500", "ABD Geniş Piyasa"),
    ("QQQ", "NASDAQ 100", "ABD Teknoloji"),
    ("^VIX", "VIX", "Korku Endeksi"),
    ("XU100.IS", "BIST 100", "Borsa İstanbul"),
    ("GC=F", "ONS ALTIN", "Güvenli Liman"),
    ("DX-Y.NYB", "DXY", "Dolar Endeksi"),
]

# Global Endeks & RS Haritasi (TradingView Kurumsal Masa ile 1:1)
BENCHMARK_MAP = {
    "US": ("SPY", "SPY"),
    "ETF": ("SPY", "SPY"),
    "BIST": ("XU100.IS", "XU100"),
    "EU": ("EXW1.DE", "EXW1"),
    "ASIA": ("AAXJ", "AAXJ"),
    "JPN": ("^N225", "NI225"),
    "DXY": ("DX-Y.NYB", "DXY"),
}

# Kurumsal Emtia ETF'leri (DXY Ters Korelasyon: dxy_corr = -1) & VIX Guvenli Liman Muafiyeti
CMD_ETF_SYMS = {
    "GLD", "SLV", "IAU", "USO", "UNG", "PPLT", "CPER", "DBC", "GSG", "SGOL", "SIVR"
}
SAFE_HAVEN_SYMS = CMD_ETF_SYMS | {"TLT", "IEF", "SHY"}

# Gercek Tarihsel Dolar/Euro Kur Donusumu Icin FX Haritasi: (Yahoo FX Sembol, direct_to_usd)
FX_MAP = {
    "€": ("EURUSD=X", True),
    "£": ("GBPUSD=X", True),
    "A$": ("AUDUSD=X", True),
    "₺": ("USDTRY=X", False),
    "CHF ": ("USDCHF=X", False),
    "kr": ("USDDKK=X", False),
    "SEK ": ("USDSEK=X", False),
    "NOK ": ("USDNOK=X", False),
    "NT$": ("USDTWD=X", False),
    "₩": ("USDKRW=X", False),
    "¥": ("USDJPY=X", False),
    "HK$": ("USDHKD=X", False),
    "₹": ("USDINR=X", False),
    "S$": ("USDSGD=X", False),
}

# Borsa Saat Dilimi + Yerel Acilis & Resmi Kapanis (ZoneInfo: DST Otomatik · Pine base_cls_min 1:1)
MARKET_SESSIONS = {
    "US":   ("America/New_York",  9, 30, 16,  0),
    "ETF":  ("America/New_York",  9, 30, 16,  0),
    "BIST": ("Europe/Istanbul",  10,  0, 18, 10),
    "EU":   ("Europe/Berlin",     9,  0, 17, 35),
    "UK":   ("Europe/London",     8,  0, 16, 35),
    "JPN":  ("Asia/Tokyo",        9,  0, 15, 30),
    "HK":   ("Asia/Hong_Kong",    9, 30, 16, 10),
    "KR":   ("Asia/Seoul",        9,  0, 15, 35),
    "TW":   ("Asia/Taipei",       9,  0, 13, 35),
    "IN":   ("Asia/Kolkata",      9, 15, 15, 35),
    "AU":   ("Australia/Sydney", 10,  0, 16, 15),
    "SG":   ("Asia/Singapore",    9,  0, 17, 10),
    "ASIA": ("Asia/Hong_Kong",    9, 30, 16, 10),
}

# TradingView Muhurlu Varsayilan Ayarlar (1:1)
ROW_SIZE = 180
VA_PERCENT = 70.0
MIN_LIQ_M = 5.0        # Hisse/ETF $5M sig tahta kalkani
CRP_LIQ_M = 5.0        # Kripto $5M sig tahta kalkani
RISK_R_PCT = 1.0       # Hisse islem basi portfoy riski %1.0
CRP_RISK_R = 0.5       # Kripto islem basi portfoy riski %0.5
DELAY_MIN_STOCK = 15   # Yahoo Finance 15 dk gecikmeli veri tamponu (+10 dk borsa = +25 dk)

BUY_DECISIONS = {
    "Güçlü Alım", "Alım Başladı", "Temkinli Al ⚠",
    "Dip Dönüş · Pilot", "Dip · Temkinli ⚠", "+Ekle · 2. Kademe",
}
SHIELD_BLOCKED = {
    "Sığ Tahta · İzle", "Zayıf Hacim · İzle", "Piyasa Kilitli",
    "Bilanço · İzle ⚠", "Bayat Veri ⚠", "Sahte Kırılım · İptal ⚠",
}

BINANCE_BASES = [
    "https://data-api.binance.vision",
    "https://api.binance.com",
]

# 50 Kurumsal Binance Kripto (1G/1H/1A + 4H LTF + Emir Defteri Duvarlari + Fonlama)
CRYPTO_LIST = [
    ("BTC", "Bitcoin", "Layer 1"), ("ETH", "Ethereum", "Layer 1"), ("SOL", "Solana", "Layer 1"),
    ("BNB", "BNB Chain", "Borsa / L1"), ("XRP", "Ripple", "Odeme"), ("DOGE", "Dogecoin", "Meme"),
    ("ADA", "Cardano", "Layer 1"), ("AVAX", "Avalanche", "Layer 1"), ("TRX", "TRON", "Layer 1"),
    ("LINK", "Chainlink", "Oracle"), ("SUI", "Sui Network", "Layer 1"), ("POL", "Polygon", "Layer 2"),
    ("DOT", "Polkadot", "Layer 0"), ("NEAR", "NEAR Protocol", "Yapay Zeka"), ("UNI", "Uniswap", "DeFi"),
    ("LTC", "Litecoin", "Odeme"), ("BCH", "Bitcoin Cash", "Odeme"), ("APT", "Aptos", "Layer 1"),
    ("ICP", "Internet Computer", "Bulut / YZ"), ("ETC", "Ethereum Classic", "Layer 1"),
    ("FIL", "Filecoin", "Depolama"), ("ATOM", "Cosmos Hub", "Layer 0"), ("ARB", "Arbitrum", "Layer 2"),
    ("OP", "Optimism", "Layer 2"), ("INJ", "Injective", "DeFi"), ("RENDER", "Render Network", "Yapay Zeka"),
    ("FET", "ASI Alliance", "Yapay Zeka"), ("TAO", "Bittensor", "Yapay Zeka"), ("AAVE", "Aave", "DeFi"),
    ("ENA", "Ethena", "DeFi"), ("PEPE", "Pepe", "Meme"), ("SHIB", "Shiba Inu", "Meme"),
    ("WIF", "dogwifhat", "Meme"), ("BONK", "Bonk", "Meme"), ("SEI", "Sei Network", "Layer 1"),
    ("TIA", "Celestia", "Moduler"), ("STX", "Stacks", "BTC L2"), ("IMX", "Immutable", "Oyun / L2"),
    ("ALGO", "Algorand", "Layer 1"), ("XLM", "Stellar", "Odeme"),
    ("HBAR", "Hedera", "Layer 1"), ("JUP", "Jupiter", "DeFi"),
    ("WLD", "Worldcoin", "Yapay Zeka"), ("GRT", "The Graph", "Yapay Zeka"),
    ("LDO", "Lido DAO", "DeFi"), ("PENDLE", "Pendle", "DeFi"),
    ("RUNE", "THORChain", "DeFi"), ("VET", "VeChain", "Layer 1"),
    ("FLOKI", "Floki", "Meme"), ("CRV", "Curve DAO", "DeFi"),
]

# (Yahoo Sembol, Gorunen Sembol, Ad, Sektor, Piyasa, Para Birimi, TradingView Sembol)
ASSETS = [
    # ==================== ABD (US - 111 DEV HISSE) ====================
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
    ("WMT", "WMT", "Walmart Inc.", "Perakende", "US", "$", "NASDAQ:WMT"),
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
    ("RKLB", "RKLB", "Rocket Lab USA", "Uzay / Havacilik", "US", "$", "NASDAQ:RKLB"),
    ("IONQ", "IONQ", "IonQ Inc.", "Kuantum Tek.", "US", "$", "NYSE:IONQ"),
    ("NGS", "NGS", "Natural Gas Services", "Enerji", "US", "$", "NYSE:NGS"),
    ("APP", "APP", "AppLovin Corp.", "Yazilim / YZ", "US", "$", "NASDAQ:APP"),
    ("MRK", "MRK", "Merck & Co. Inc.", "Saglik", "US", "$", "NYSE:MRK"),
    ("TMO", "TMO", "Thermo Fisher Sci.", "Medikal", "US", "$", "NYSE:TMO"),
    ("ABT", "ABT", "Abbott Laboratories", "Saglik", "US", "$", "NYSE:ABT"),
    ("INTU", "INTU", "Intuit Inc.", "Yazilim", "US", "$", "NASDAQ:INTU"),
    ("ACN", "ACN", "Accenture plc", "Danismanlik / IT", "US", "$", "NYSE:ACN"),
    ("ANET", "ANET", "Arista Networks", "Ag Teknolojisi", "US", "$", "NYSE:ANET"),
    ("CEG", "CEG", "Constellation Energy", "Enerji / Nukleer", "US", "$", "NASDAQ:CEG"),
    ("VST", "VST", "Vistra Corp.", "Enerji", "US", "$", "NYSE:VST"),
    ("HOOD", "HOOD", "Robinhood Markets", "Fintek", "US", "$", "NASDAQ:HOOD"),
    ("SPCX", "SPCX", "SpaceX", "Uzay / Havacilik", "US", "$", "NASDAQ:SPCX"),

    # ==================== ETF / EMTIA (36 KURUMSAL FON) ====================
    ("SPY", "SPY", "SPDR S&P 500 ETF", "ABD Endeks", "ETF", "$", "AMEX:SPY"),
    ("QQQ", "QQQ", "Invesco QQQ Trust", "ABD Teknoloji", "ETF", "$", "NASDAQ:QQQ"),
    ("DIA", "DIA", "SPDR Dow Jones ETF", "ABD Sanayi", "ETF", "$", "AMEX:DIA"),
    ("IWM", "IWM", "iShares Russell 2000", "ABD Kucuk Olcek", "ETF", "$", "AMEX:IWM"),
    ("VTI", "VTI", "Vanguard Total Stock", "ABD Tum Piyasa", "ETF", "$", "AMEX:VTI"),
    ("SMH", "SMH", "VanEck Semiconductor", "Yari Iletken", "ETF", "$", "NASDAQ:SMH"),
    ("XLK", "XLK", "Tech Select SPDR", "ABD Teknoloji", "ETF", "$", "AMEX:XLK"),
    ("XLF", "XLF", "Financial Select SPDR", "ABD Finans", "ETF", "$", "AMEX:XLF"),
    ("XLE", "XLE", "Energy Select SPDR", "ABD Enerji", "ETF", "$", "AMEX:XLE"),
    ("XLV", "XLV", "Health Care SPDR", "ABD Saglik", "ETF", "$", "AMEX:XLV"),
    ("XLI", "XLI", "Industrial Select SPDR", "ABD Sanayi", "ETF", "$", "AMEX:XLI"),
    ("XLY", "XLY", "Consumer Disc. SPDR", "ABD Tuketim", "ETF", "$", "AMEX:XLY"),
    ("XLP", "XLP", "Consumer Staples SPDR", "ABD Temel Tuk.", "ETF", "$", "AMEX:XLP"),
    ("XLU", "XLU", "Utilities Select SPDR", "ABD Altyapi", "ETF", "$", "AMEX:XLU"),
    ("XLRE", "XLRE", "Real Estate SPDR", "ABD GYO", "ETF", "$", "AMEX:XLRE"),
    ("XLB", "XLB", "Materials Select SPDR", "ABD Hammadde", "ETF", "$", "AMEX:XLB"),
    ("XLC", "XLC", "Comm. Services SPDR", "ABD Iletisim", "ETF", "$", "AMEX:XLC"),
    ("XBI", "XBI", "SPDR S&P Biotech ETF", "Biyoteknoloji", "ETF", "$", "AMEX:XBI"),
    ("ARKK", "ARKK", "ARK Innovation ETF", "Inovasyon", "ETF", "$", "AMEX:ARKK"),
    ("IBIT", "IBIT", "iShares Bitcoin Trust", "Spot Bitcoin", "ETF", "$", "NASDAQ:IBIT"),
    ("ETHA", "ETHA", "iShares Ethereum Trust", "Spot Ethereum", "ETF", "$", "NASDAQ:ETHA"),
    ("GLD", "GLD", "SPDR Gold Shares", "Altin ETF", "ETF", "$", "AMEX:GLD"),
    ("SLV", "SLV", "iShares Silver Trust", "Gumus ETF", "ETF", "$", "AMEX:SLV"),
    ("GDX", "GDX", "VanEck Gold Miners", "Altin Madencilik", "ETF", "$", "AMEX:GDX"),
    ("USO", "USO", "United States Oil Fund", "Ham Petrol", "ETF", "$", "AMEX:USO"),
    ("UNG", "UNG", "US Natural Gas Fund", "Dogalgaz", "ETF", "$", "AMEX:UNG"),
    ("CPER", "CPER", "US Copper Index Fund", "Bakir Emtia", "ETF", "$", "AMEX:CPER"),
    ("PPLT", "PPLT", "abrdn Physical Platinum", "Platin ETF", "ETF", "$", "AMEX:PPLT"),
    ("DBC", "DBC", "Invesco Commodity Track", "Genis Emtia", "ETF", "$", "AMEX:DBC"),
    ("TLT", "TLT", "iShares 20+ Year Bond", "ABD Tahvil", "ETF", "$", "NASDAQ:TLT"),
    ("HYG", "HYG", "iShares High Yield Bond", "Yuksek Getiri", "ETF", "$", "AMEX:HYG"),
    ("EEM", "EEM", "iShares Emerging Mkts", "Gelisen Ulkeler", "ETF", "$", "AMEX:EEM"),
    ("FXI", "FXI", "iShares China Large-Cap", "Cin Endeks", "ETF", "$", "AMEX:FXI"),
    ("EWJ", "EWJ", "iShares MSCI Japan", "Japonya ETF", "ETF", "$", "AMEX:EWJ"),
    ("EZU", "EZU", "iShares MSCI Eurozone", "Avrupa ETF", "ETF", "$", "AMEX:EZU"),
    ("TUR", "TUR", "iShares MSCI Turkey", "Turkiye ETF", "ETF", "$", "NASDAQ:TUR"),

    # ==================== BIST 100 (100 LIKIT HISSE) ====================
    ("THYAO.IS", "THYAO", "Turk Hava Yollari", "Havacilik", "BIST", "₺", "BIST:THYAO"),
    ("ASELS.IS", "ASELS", "Aselsan Elektronik", "Savunma", "BIST", "₺", "BIST:ASELS"),
    ("KCHOL.IS", "KCHOL", "Koc Holding", "Holding", "BIST", "₺", "BIST:KCHOL"),
    ("TUPRS.IS", "TUPRS", "Tupras Rafineri", "Enerji", "BIST", "₺", "BIST:TUPRS"),
    ("BIMAS.IS", "BIMAS", "BIM Birlesik Magazalar", "Perakende", "BIST", "₺", "BIST:BIMAS"),
    ("AKBNK.IS", "AKBNK", "Akbank T.A.S.", "Bankacilik", "BIST", "₺", "BIST:AKBNK"),
    ("GARAN.IS", "GARAN", "Garanti BBVA", "Bankacilik", "BIST", "₺", "BIST:GARAN"),
    ("ISCTR.IS", "ISCTR", "Turkiye Is Bankasi", "Bankacilik", "BIST", "₺", "BIST:ISCTR"),
    ("YKBNK.IS", "YKBNK", "Yapi Kredi Bankasi", "Bankacilik", "BIST", "₺", "BIST:YKBNK"),
    ("SAHOL.IS", "SAHOL", "Sabanci Holding", "Holding", "BIST", "₺", "BIST:SAHOL"),
    ("FROTO.IS", "FROTO", "Ford Otosan", "Otomotiv", "BIST", "₺", "BIST:FROTO"),
    ("TOASO.IS", "TOASO", "Tofas Oto Fabrika", "Otomotiv", "BIST", "₺", "BIST:TOASO"),
    ("TCELL.IS", "TCELL", "Turkcell Iletisim", "Telekom", "BIST", "₺", "BIST:TCELL"),
    ("TTKOM.IS", "TTKOM", "Turk Telekom", "Telekom", "BIST", "₺", "BIST:TTKOM"),
    ("EREGL.IS", "EREGL", "Eregli Demir Celik", "Demir Celik", "BIST", "₺", "BIST:EREGL"),
    ("KRDMD.IS", "KRDMD", "Kardemir D", "Demir Celik", "BIST", "₺", "BIST:KRDMD"),
    ("SISE.IS", "SISE", "Sisecam", "Cam / Sanayi", "BIST", "₺", "BIST:SISE"),
    ("ENKAI.IS", "ENKAI", "Enka Insaat", "Insaat", "BIST", "₺", "BIST:ENKAI"),
    ("PGSUS.IS", "PGSUS", "Pegasus Hava", "Havacilik", "BIST", "₺", "BIST:PGSUS"),
    ("TAVHL.IS", "TAVHL", "TAV Havalimanlari", "Havacilik", "BIST", "₺", "BIST:TAVHL"),
    ("MGROS.IS", "MGROS", "Migros Ticaret", "Perakende", "BIST", "₺", "BIST:MGROS"),
    ("AEFES.IS", "AEFES", "Anadolu Efes", "Icecek", "BIST", "₺", "BIST:AEFES"),
    ("CCOLA.IS", "CCOLA", "Coca-Cola Icecek", "Icecek", "BIST", "₺", "BIST:CCOLA"),
    ("ULKER.IS", "ULKER", "Ulker Biskuvi", "Gida", "BIST", "₺", "BIST:ULKER"),
    ("ARCLK.IS", "ARCLK", "Arcelik A.S.", "Beyaz Esya", "BIST", "₺", "BIST:ARCLK"),
    ("VESTL.IS", "VESTL", "Vestel Elektronik", "Beyaz Esya", "BIST", "₺", "BIST:VESTL"),
    ("PETKM.IS", "PETKM", "Petkim Petrokimya", "Kimya", "BIST", "₺", "BIST:PETKM"),
    ("SASA.IS", "SASA", "Sasa Polyester", "Kimya", "BIST", "₺", "BIST:SASA"),
    ("HEKTS.IS", "HEKTS", "Hektas Ticaret", "Tarim / Kimya", "BIST", "₺", "BIST:HEKTS"),
    ("GUBRF.IS", "GUBRF", "Gubre Fabrikalari", "Tarim / Kimya", "BIST", "₺", "BIST:GUBRF"),
    ("ASTOR.IS", "ASTOR", "Astor Enerji", "Enerji", "BIST", "₺", "BIST:ASTOR"),
    ("KONTR.IS", "KONTR", "Kontrolmatik", "Teknoloji", "BIST", "₺", "BIST:KONTR"),
    ("GESAN.IS", "GESAN", "Girisim Elektrik", "Enerji", "BIST", "₺", "BIST:GESAN"),
    ("SMRTG.IS", "SMRTG", "Smart Gunes Enerjisi", "Enerji", "BIST", "₺", "BIST:SMRTG"),
    ("EUPWR.IS", "EUPWR", "Europower Enerji", "Enerji", "BIST", "₺", "BIST:EUPWR"),
    ("ALFAS.IS", "ALFAS", "Alfa Solar Enerji", "Enerji", "BIST", "₺", "BIST:ALFAS"),
    ("CWENE.IS", "CWENE", "CW Enerji", "Enerji", "BIST", "₺", "BIST:CWENE"),
    ("ENERY.IS", "ENERY", "Enerya Enerji", "Enerji", "BIST", "₺", "BIST:ENERY"),
    ("ENJSA.IS", "ENJSA", "Enerjisa Enerji", "Enerji", "BIST", "₺", "BIST:ENJSA"),
    ("AKSEN.IS", "AKSEN", "Aksa Enerji", "Enerji", "BIST", "₺", "BIST:AKSEN"),
    ("ODAS.IS", "ODAS", "Odas Elektrik", "Enerji", "BIST", "₺", "BIST:ODAS"),
    ("ZOREN.IS", "ZOREN", "Zorlu Enerji", "Enerji", "BIST", "₺", "BIST:ZOREN"),
    ("GWIND.IS", "GWIND", "Galata Wind Enerji", "Enerji", "BIST", "₺", "BIST:GWIND"),
    ("CANTE.IS", "CANTE", "CAN2 Termik", "Enerji", "BIST", "₺", "BIST:CANTE"),
    ("EKGYO.IS", "EKGYO", "Emlak Konut GYO", "GYO", "BIST", "₺", "BIST:EKGYO"),
    ("ISGYO.IS", "ISGYO", "Is GYO", "GYO", "BIST", "₺", "BIST:ISGYO"),
    ("ALARK.IS", "ALARK", "Alarko Holding", "Holding", "BIST", "₺", "BIST:ALARK"),
    ("DOHOL.IS", "DOHOL", "Dogan Holding", "Holding", "BIST", "₺", "BIST:DOHOL"),
    ("AGHOL.IS", "AGHOL", "AG Anadolu Grubu", "Holding", "BIST", "₺", "BIST:AGHOL"),
    ("TKFEN.IS", "TKFEN", "Tekfen Holding", "Holding", "BIST", "₺", "BIST:TKFEN"),
    ("BERA.IS", "BERA", "Bera Holding", "Holding", "BIST", "₺", "BIST:BERA"),
    ("VAKBN.IS", "VAKBN", "VakifBank", "Bankacilik", "BIST", "₺", "BIST:VAKBN"),
    ("HALKB.IS", "HALKB", "Halkbank", "Bankacilik", "BIST", "₺", "BIST:HALKB"),
    ("TSKB.IS", "TSKB", "T.S.K.B.", "Bankacilik", "BIST", "₺", "BIST:TSKB"),
    ("SKBNK.IS", "SKBNK", "Sekerbank", "Bankacilik", "BIST", "₺", "BIST:SKBNK"),
    ("ALBRK.IS", "ALBRK", "Albaraka Turk", "Bankacilik", "BIST", "₺", "BIST:ALBRK"),
    ("ISMEN.IS", "ISMEN", "Is Yatirim Menkul", "Finans", "BIST", "₺", "BIST:ISMEN"),
    ("TURSG.IS", "TURSG", "Turkiye Sigorta", "Sigorta", "BIST", "₺", "BIST:TURSG"),
    ("ANSGR.IS", "ANSGR", "Anadolu Sigorta", "Sigorta", "BIST", "₺", "BIST:ANSGR"),
    ("OYAKC.IS", "OYAKC", "Oyak Cimento", "Cimento", "BIST", "₺", "BIST:OYAKC"),
    ("CIMSA.IS", "CIMSA", "Cimsa Cimento", "Cimento", "BIST", "₺", "BIST:CIMSA"),
    ("AKCNS.IS", "AKCNS", "Akcansa Cimento", "Cimento", "BIST", "₺", "BIST:AKCNS"),
    ("BTCIM.IS", "BTCIM", "Baticim Cimento", "Cimento", "BIST", "₺", "BIST:BTCIM"),
    ("BRSAN.IS", "BRSAN", "Borusan Boru", "Sanayi", "BIST", "₺", "BIST:BRSAN"),
    ("BRYAT.IS", "BRYAT", "Borusan Yatirim", "Holding", "BIST", "₺", "BIST:BRYAT"),
    ("DOAS.IS", "DOAS", "Dogus Otomotiv", "Otomotiv", "BIST", "₺", "BIST:DOAS"),
    ("OTKAR.IS", "OTKAR", "Otokar Otomotiv", "Savunma / Oto", "BIST", "₺", "BIST:OTKAR"),
    ("TTRAK.IS", "TTRAK", "Turk Traktor", "Otomotiv", "BIST", "₺", "BIST:TTRAK"),
    ("TMSN.IS", "TMSN", "Tumosan Motor", "Sanayi", "BIST", "₺", "BIST:TMSN"),
    ("TRALT.IS", "TRALT", "Turk Altin Isletmeleri", "Madencilik", "BIST", "₺", "BIST:TRALT"),
    ("TRMET.IS", "TRMET", "TR Anadolu Metal", "Madencilik", "BIST", "₺", "BIST:TRMET"),
    ("TRENJ.IS", "TRENJ", "TR Dogal Enerji", "Enerji / Maden", "BIST", "₺", "BIST:TRENJ"),
    ("SOKM.IS", "SOKM", "Sok Marketler", "Perakende", "BIST", "₺", "BIST:SOKM"),
    ("MAVI.IS", "MAVI", "Mavi Giyim", "Perakende", "BIST", "₺", "BIST:MAVI"),
    ("TKNSA.IS", "TKNSA", "Teknosa Ic ve Dis", "Perakende", "BIST", "₺", "BIST:TKNSA"),
    ("MPARK.IS", "MPARK", "MLP Saglik", "Saglik", "BIST", "₺", "BIST:MPARK"),
    ("ECILC.IS", "ECILC", "Eczacibasi Ilac", "Saglik", "BIST", "₺", "BIST:ECILC"),
    ("SELEC.IS", "SELEC", "Selcuk Ecza Deposu", "Saglik", "BIST", "₺", "BIST:SELEC"),
    ("MIATK.IS", "MIATK", "MIA Teknoloji", "Yazilim", "BIST", "₺", "BIST:MIATK"),
    ("REEDR.IS", "REEDR", "Reeder Teknoloji", "Teknoloji", "BIST", "₺", "BIST:REEDR"),
    ("SDTTR.IS", "SDTTR", "SDT Uzay ve Savunma", "Savunma", "BIST", "₺", "BIST:SDTTR"),
    ("YEOTK.IS", "YEOTK", "YEO Teknoloji", "Enerji / Tek.", "BIST", "₺", "BIST:YEOTK"),
    ("AKSA.IS", "AKSA", "Aksa Akrilik", "Kimya", "BIST", "₺", "BIST:AKSA"),
    ("ALKIM.IS", "ALKIM", "Alkim Kimya", "Kimya", "BIST", "₺", "BIST:ALKIM"),
    ("KCAER.IS", "KCAER", "Kocaer Celik", "Demir Celik", "BIST", "₺", "BIST:KCAER"),
    ("EGEEN.IS", "EGEEN", "Ege Endustri", "Otomotiv", "BIST", "₺", "BIST:EGEEN"),
    ("BFREN.IS", "BFREN", "Bosch Fren Sistem.", "Otomotiv", "BIST", "₺", "BIST:BFREN"),
    ("KONYA.IS", "KONYA", "Konya Cimento", "Cimento", "BIST", "₺", "BIST:KONYA"),
    ("CLEBI.IS", "CLEBI", "Celebi Hava Servisi", "Havacilik", "BIST", "₺", "BIST:CLEBI"),
    ("RGYAS.IS", "RGYAS", "Ronesans Gayrimenkul", "GYO", "BIST", "₺", "BIST:RGYAS"),
    ("TABGD.IS", "TABGD", "TAB Gida", "Gida", "BIST", "₺", "BIST:TABGD"),
    ("KAYSE.IS", "KAYSE", "Kayseri Seker", "Gida", "BIST", "₺", "BIST:KAYSE"),
    ("KLSER.IS", "KLSER", "Kaleseramik", "Insaat", "BIST", "₺", "BIST:KLSER"),
    ("QUAGR.IS", "QUAGR", "QUA Granite", "Insaat", "BIST", "₺", "BIST:QUAGR"),
    ("OBAMS.IS", "OBAMS", "Oba Makarnacilik", "Gida", "BIST", "₺", "BIST:OBAMS"),
    ("MAGEN.IS", "MAGEN", "Margun Enerji", "Enerji", "BIST", "₺", "BIST:MAGEN"),
    ("AKFYE.IS", "AKFYE", "Akfen Yenilenebilir", "Enerji", "BIST", "₺", "BIST:AKFYE"),
    ("GOLTS.IS", "GOLTS", "Goltas Cimento", "Cimento", "BIST", "₺", "BIST:GOLTS"),
    ("AKGRT.IS", "AKGRT", "Aksigorta A.S.", "Sigorta", "BIST", "₺", "BIST:AKGRT"),
    ("LOGO.IS", "LOGO", "Logo Yazilim", "Yazilim", "BIST", "₺", "BIST:LOGO"),
    # ==================== AVRUPA (EU - 55 DEV HISSE) ====================
    ("ASML.AS", "ASML", "ASML Holding", "Yari Iletken", "EU", "€", "EURONEXT:ASML"),
    ("MC.PA", "MC", "LVMH Moet Hennessy", "Luks Tuketim", "EU", "€", "EURONEXT:MC"),
    ("SAP.DE", "SAP", "SAP SE", "Yazilim", "EU", "€", "XETR:SAP"),
    ("SIE.DE", "SIE", "Siemens AG", "Sanayi", "EU", "€", "XETR:SIE"),
    ("OR.PA", "OR", "L'Oreal S.A.", "Kozmetik", "EU", "€", "EURONEXT:OR"),
    ("RMS.PA", "RMS", "Hermes International", "Luks Tuketim", "EU", "€", "EURONEXT:RMS"),
    ("TTE.PA", "TTE", "TotalEnergies SE", "Enerji", "EU", "€", "EURONEXT:TTE"),
    ("SAN.PA", "SAN", "Sanofi S.A.", "Saglik", "EU", "€", "EURONEXT:SAN"),
    ("AIR.PA", "AIR", "Airbus SE", "Havacilik", "EU", "€", "EURONEXT:AIR"),
    ("SU.PA", "SU", "Schneider Electric", "Sanayi / Enerji", "EU", "€", "EURONEXT:SU"),
    ("AI.PA", "AI", "Air Liquide S.A.", "Kimya", "EU", "€", "EURONEXT:AI"),
    ("ALV.DE", "ALV", "Allianz SE", "Sigorta", "EU", "€", "XETR:ALV"),
    ("DTE.DE", "DTE", "Deutsche Telekom", "Telekom", "EU", "€", "XETR:DTE"),
    ("MUV2.DE", "MUV2", "Munich Re", "Sigorta", "EU", "€", "XETR:MUV2"),
    ("RHM.DE", "RHM", "Rheinmetall AG", "Savunma", "EU", "€", "XETR:RHM"),
    ("MBG.DE", "MBG", "Mercedes-Benz Group", "Otomotiv", "EU", "€", "XETR:MBG"),
    ("BMW.DE", "BMW", "BMW AG", "Otomotiv", "EU", "€", "XETR:BMW"),
    ("VOW3.DE", "VOW3", "Volkswagen AG", "Otomotiv", "EU", "€", "XETR:VOW3"),
    ("IFX.DE", "IFX", "Infineon Tech.", "Yari Iletken", "EU", "€", "XETR:IFX"),
    ("ADS.DE", "ADS", "Adidas AG", "Giyim", "EU", "€", "XETR:ADS"),
    ("BAS.DE", "BAS", "BASF SE", "Kimya", "EU", "€", "XETR:BAS"),
    ("DBK.DE", "DBK", "Deutsche Bank AG", "Bankacilik", "EU", "€", "XETR:DBK"),
    ("BNP.PA", "BNP", "BNP Paribas", "Bankacilik", "EU", "€", "EURONEXT:BNP"),
    ("CS.PA", "CS", "AXA S.A.", "Sigorta", "EU", "€", "EURONEXT:CS"),
    ("SAF.PA", "SAF", "Safran S.A.", "Havacilik", "EU", "€", "EURONEXT:SAF"),
    ("EL.PA", "EL", "EssilorLuxottica", "Medikal / Luks", "EU", "€", "EURONEXT:EL"),
    ("INGA.AS", "INGA", "ING Groep N.V.", "Bankacilik", "EU", "€", "EURONEXT:INGA"),
    ("ADYEN.AS", "ADYEN", "Adyen N.V.", "Fintek", "EU", "€", "EURONEXT:ADYEN"),
    ("PRX.AS", "PRX", "Prosus N.V.", "Teknoloji", "EU", "€", "EURONEXT:PRX"),
    ("RACE.MI", "RACE", "Ferrari N.V.", "Otomotiv", "EU", "€", "MIL:RACE"),
    ("UCG.MI", "UCG", "UniCredit S.p.A.", "Bankacilik", "EU", "€", "MIL:UCG"),
    ("ISP.MI", "ISP", "Intesa Sanpaolo", "Bankacilik", "EU", "€", "MIL:ISP"),
    ("ENEL.MI", "ENEL", "Enel S.p.A.", "Enerji", "EU", "€", "MIL:ENEL"),
    ("ITX.MC", "ITX", "Inditex (Zara)", "Perakende", "EU", "€", "BME:ITX"),
    ("IBE.MC", "IBE", "Iberdrola S.A.", "Enerji", "EU", "€", "BME:IBE"),
    ("SAN.MC", "BSAN", "Banco Santander", "Bankacilik", "EU", "€", "BME:SAN"),
    ("BBVA.MC", "BBVA", "BBVA S.A.", "Bankacilik", "EU", "€", "BME:BBVA"),
    ("NOVO-B.CO", "NOVO", "Novo Nordisk A/S", "Saglik", "EU", "kr", "OMXCOP:NOVO_B"),
    ("NESN.SW", "NESN", "Nestle S.A.", "Gida", "EU", "CHF ", "SIX:NESN"),
    ("RO.SW", "RO", "Roche Holding AG", "Saglik", "EU", "CHF ", "SIX:RO"),
    ("NOVN.SW", "NOVN", "Novartis AG", "Saglik", "EU", "CHF ", "SIX:NOVN"),
    ("UBSG.SW", "UBSG", "UBS Group AG", "Bankacilik", "EU", "CHF ", "SIX:UBSG"),
    ("ABBN.SW", "ABBN", "ABB Ltd.", "Sanayi", "EU", "CHF ", "SIX:ABBN"),
    ("CFR.SW", "CFR", "Richemont", "Luks Tuketim", "EU", "CHF ", "SIX:CFR"),
    ("AZN.L", "AZN", "AstraZeneca plc", "Saglik", "EU", "£", "LSE:AZN"),
    ("SHEL.L", "SHEL", "Shell plc", "Enerji", "EU", "£", "LSE:SHEL"),
    ("HSBA.L", "HSBA", "HSBC Holdings", "Bankacilik", "EU", "£", "LSE:HSBA"),
    ("ULVR.L", "ULVR", "Unilever plc", "Tuketim", "EU", "£", "LSE:ULVR"),
    ("RR.L", "RR", "Rolls-Royce Holdings", "Havacilik", "EU", "£", "LSE:RR"),
    ("RIO.L", "RIO", "Rio Tinto plc", "Madencilik", "EU", "£", "LSE:RIO"),
    ("ENR.DE", "ENR", "Siemens Energy AG", "Enerji / Sanayi", "EU", "€", "XETR:ENR"),
    ("DG.PA", "DG", "Vinci S.A.", "Insaat / Altyapi", "EU", "€", "EURONEXT:DG"),
    ("ENI.MI", "ENI", "Eni S.p.A.", "Enerji", "EU", "€", "MIL:ENI"),
    ("GSK.L", "GSK", "GSK plc", "Saglik", "EU", "£", "LSE:GSK"),
    ("BARC.L", "BARC", "Barclays plc", "Bankacilik", "EU", "£", "LSE:BARC"),

    # ==================== ASYA & PASIFIK (50 DEV HISSE) ====================
    ("2330.TW", "TSMC", "Taiwan Semiconductor", "Yari Iletken", "ASIA", "NT$", "TWSE:2330"),
    ("2317.TW", "HONHAI", "Foxconn (Hon Hai)", "Teknoloji", "ASIA", "NT$", "TWSE:2317"),
    ("2454.TW", "MTK", "MediaTek Inc.", "Yari Iletken", "ASIA", "NT$", "TWSE:2454"),
    ("005930.KS", "SAMSUNG", "Samsung Electronics", "Teknoloji", "ASIA", "₩", "KRX:005930"),
    ("000660.KS", "SKHYNIX", "SK Hynix Inc.", "Yari Iletken", "ASIA", "₩", "KRX:000660"),
    ("005380.KS", "HYUNDAI", "Hyundai Motor", "Otomotiv", "ASIA", "₩", "KRX:005380"),
    ("000270.KS", "KIA", "Kia Corporation", "Otomotiv", "ASIA", "₩", "KRX:000270"),
    ("035420.KS", "NAVER", "NAVER Corp.", "Teknoloji", "ASIA", "₩", "KRX:035420"),
    ("7203.T", "TOYOTA", "Toyota Motor Corp.", "Otomotiv", "ASIA", "¥", "TSE:7203"),
    ("6758.T", "SONY", "Sony Group Corp.", "Teknoloji", "ASIA", "¥", "TSE:6758"),
    ("8306.T", "MUFG", "Mitsubishi UFJ Fin.", "Bankacilik", "ASIA", "¥", "TSE:8306"),
    ("6861.T", "KEYENCE", "Keyence Corp.", "Otomasyon", "ASIA", "¥", "TSE:6861"),
    ("8035.T", "TOKYOE", "Tokyo Electron", "Yari Iletken", "ASIA", "¥", "TSE:8035"),
    ("9984.T", "SOFTBANK", "SoftBank Group", "Holding / YZ", "ASIA", "¥", "TSE:9984"),
    ("9983.T", "FASTRET", "Fast Retailing (Uniqlo)", "Perakende", "ASIA", "¥", "TSE:9983"),
    ("6501.T", "HITACHI", "Hitachi Ltd.", "Sanayi / Tek.", "ASIA", "¥", "TSE:6501"),
    ("6857.T", "ADVANT", "Advantest Corp.", "Yari Iletken", "ASIA", "¥", "TSE:6857"),
    ("7974.T", "NINTENDO", "Nintendo Co.", "Oyun / Medya", "ASIA", "¥", "TSE:7974"),
    ("7011.T", "MHI", "Mitsubishi Heavy Ind.", "Savunma / San.", "ASIA", "¥", "TSE:7011"),
    ("8058.T", "MITSUB", "Mitsubishi Corp.", "Holding", "ASIA", "¥", "TSE:8058"),
    ("7267.T", "HONDA", "Honda Motor Co.", "Otomotiv", "ASIA", "¥", "TSE:7267"),
    ("8316.T", "SMFG", "Sumitomo Mitsui Fin.", "Bankacilik", "ASIA", "¥", "TSE:8316"),
    ("4063.T", "SHINETSU", "Shin-Etsu Chemical", "Kimya", "ASIA", "¥", "TSE:4063"),
    ("0700.HK", "TENCENT", "Tencent Holdings", "Teknoloji", "ASIA", "HK$", "HKEX:700"),
    ("9988.HK", "BABA", "Alibaba Group", "E-Ticaret", "ASIA", "HK$", "HKEX:9988"),
    ("3690.HK", "MEITUAN", "Meituan", "E-Ticaret", "ASIA", "HK$", "HKEX:3690"),
    ("1211.HK", "BYD", "BYD Company Ltd.", "Otomotiv / EV", "ASIA", "HK$", "HKEX:1211"),
    ("1810.HK", "XIAOMI", "Xiaomi Corp.", "Teknoloji", "ASIA", "HK$", "HKEX:1810"),
    ("9618.HK", "JD", "JD.com Inc.", "E-Ticaret", "ASIA", "HK$", "HKEX:9618"),
    ("9999.HK", "NETEASE", "NetEase Inc.", "Oyun / Tek.", "ASIA", "HK$", "HKEX:9999"),
    ("9888.HK", "BAIDU", "Baidu Inc.", "Yapay Zeka", "ASIA", "HK$", "HKEX:9888"),
    ("2318.HK", "PINGAN", "Ping An Insurance", "Sigorta", "ASIA", "HK$", "HKEX:2318"),
    ("0941.HK", "CHINAMOB", "China Mobile Ltd.", "Telekom", "ASIA", "HK$", "HKEX:941"),
    ("0981.HK", "SMIC", "SMIC Semiconductor", "Yari Iletken", "ASIA", "HK$", "HKEX:981"),
    ("RELIANCE.NS", "RELIANCE", "Reliance Industries", "Enerji / Holding", "ASIA", "₹", "NSE:RELIANCE"),
    ("TCS.NS", "TCS", "Tata Consultancy", "Yazilim", "ASIA", "₹", "NSE:TCS"),
    ("HDFCBANK.NS", "HDFC", "HDFC Bank Ltd.", "Bankacilik", "ASIA", "₹", "NSE:HDFCBANK"),
    ("ICICIBANK.NS", "ICICI", "ICICI Bank Ltd.", "Bankacilik", "ASIA", "₹", "NSE:ICICIBANK"),
    ("INFY.NS", "INFOSYS", "Infosys Ltd.", "Yazilim", "ASIA", "₹", "NSE:INFY"),
    ("BHARTIARTL.NS", "AIRTEL", "Bharti Airtel", "Telekom", "ASIA", "₹", "NSE:BHARTIARTL"),
    ("BHP.AX", "BHP", "BHP Group Ltd.", "Madencilik", "ASIA", "A$", "ASX:BHP"),
    ("CBA.AX", "CBA", "Commonwealth Bank", "Bankacilik", "ASIA", "A$", "ASX:CBA"),
    ("CSL.AX", "CSL", "CSL Limited", "Saglik", "ASIA", "A$", "ASX:CSL"),
    ("D05.SI", "DBS", "DBS Group Holdings", "Bankacilik", "ASIA", "S$", "SGX:D05"),
    ("O39.SI", "OCBC", "OCBC Bank", "Bankacilik", "ASIA", "S$", "SGX:O39"),
    ("6098.T", "RECRUIT", "Recruit Holdings", "Teknoloji / IK", "ASIA", "¥", "TSE:6098"),
    ("9432.T", "NTT", "Nippon Tel. & Tel.", "Telekom", "ASIA", "¥", "TSE:9432"),
    ("373220.KS", "LGES", "LG Energy Solution", "Batarya / EV", "ASIA", "₩", "KRX:373220"),
    ("SBIN.NS", "SBI", "State Bank of India", "Bankacilik", "ASIA", "₹", "NSE:SBIN"),
    ("U11.SI", "UOB", "United Overseas Bank", "Bankacilik", "ASIA", "S$", "SGX:U11"),
]

# ============================================================================
# YARDIMCI MATEMATIK, BORSA SAAT KILIDI & PINE SCRIPT v6 1:1 MOTORLARI
# ============================================================================
def r_half(val, ndigits=0):
    if val is None or not math.isfinite(val):
        return 0.0
    factor = 10.0 ** ndigits
    shifted = val * factor
    res = math.floor(shifted + 0.5) if shifted >= 0 else math.ceil(shifted - 0.5)
    out = res / factor if ndigits > 0 else float(int(res))
    return 0.0 if out == 0 else out


def round_px(v):
    if v is None or not math.isfinite(v):
        return None
    av = abs(v)
    if av < 0.0001:
        return round(v, 9)
    if av < 0.01:
        return round(v, 7)
    if av < 0.1:
        return round(v, 5)
    if av < 5.0:
        return round(v, 4)
    return round(v, 2)


def fmt_pct(v):
    if v is None or not math.isfinite(v):
        return "-"
    rv = r_half(v, 1)
    if rv == 0:
        rv = 0.0
    s = f"{rv:.1f}".rstrip("0").rstrip(".")
    return f"{'+' if rv > 0 else ''}{s}%"


def fmt_usd(v):
    if v is None or not math.isfinite(v) or v <= 0:
        return "-"
    if v >= 1e9:
        s = f"{r_half(v / 1e9, 1):.1f}".rstrip("0").rstrip(".")
        return f"${s}B"
    if v >= 1e7:
        return f"${int(r_half(v / 1e6, 0))}M"
    if v >= 1e6:
        s = f"{r_half(v / 1e6, 1):.1f}".rstrip("0").rstrip(".")
        return f"${s}M"
    return f"${int(r_half(v / 1e3, 0))}K"


def mtf_icon(st):
    return "▲" if st >= 2 else ("↗" if st == 1 else ("•" if st == 0 else ("↘" if st == -1 else "▼")))


def exact_sum_arr(arr, length):
    """Pine Script f_exact_sum ile birebir kayan pencere toplami."""
    n = len(arr)
    if n == 0:
        return np.array([], dtype=float)
    a = np.nan_to_num(np.asarray(arr, dtype=float), nan=0.0)
    cs = np.cumsum(a)
    out = cs.copy()
    if n > length:
        out[length:] = cs[length:] - cs[:-length]
    return out


def get_session_key(yahoo_sym, mkt):
    if yahoo_sym.endswith(".L"):
        return "UK"
    if yahoo_sym.endswith(".T"):
        return "JPN"
    if yahoo_sym.endswith(".HK"):
        return "HK"
    if yahoo_sym.endswith(".KS"):
        return "KR"
    if yahoo_sym.endswith(".TW"):
        return "TW"
    if yahoo_sym.endswith(".NS"):
        return "IN"
    if yahoo_sym.endswith(".AX"):
        return "AU"
    if yahoo_sym.endswith(".SI"):
        return "SG"
    return mkt if mkt in MARKET_SESSIONS else "US"


def get_market_clock(yahoo_sym, mkt, now_utc, delay_min=DELAY_MIN_STOCK):
    """ZoneInfo DST otomatik borsa saati + Pine Script (+10 dk + gecikmeli veri tamponu)."""
    tz_name, op_h, op_m, cls_h, cls_m = MARKET_SESSIONS[get_session_key(yahoo_sym, mkt)]
    tz = ZoneInfo(tz_name)
    now_loc = now_utc.astimezone(tz)
    today_loc = now_loc.date()
    is_wknd = now_loc.weekday() >= 5
    now_min = now_loc.hour * 60 + now_loc.minute
    open_min = op_h * 60 + op_m
    raw_cls_min = cls_h * 60 + cls_m
    lock_cls_min = raw_cls_min + 10 + delay_min
    return {
        "tz_name": tz_name, "tz": tz, "now_loc": now_loc, "today_loc": today_loc,
        "is_wknd": is_wknd, "now_min": now_min, "open_min": open_min,
        "raw_cls_min": raw_cls_min, "lock_cls_min": lock_cls_min,
        "after_raw_close": now_min >= raw_cls_min,
        "after_close": now_min >= lock_cls_min,
        "mkt_open_now": (not is_wknd) and (open_min <= now_min < raw_cls_min),
        "cls_h": cls_h, "cls_m": cls_m,
    }


def is_synth_pending(last_ts, yahoo_sym, mkt, now_utc, synth_last=False, grace_min=45):
    if not synth_last or mkt == "CRYPTO":
        return False
    clk = get_market_clock(yahoo_sym, mkt, now_utc)
    bar_date = last_ts.date() if isinstance(last_ts, pd.Timestamp) else pd.Timestamp(last_ts).date()
    if clk["is_wknd"] or bar_date < clk["today_loc"]:
        return False
    if bar_date >= clk["today_loc"] and clk["after_raw_close"]:
        return (clk["now_min"] - clk["raw_cls_min"]) < grace_min
    return False


def is_bar_open_now(last_ts, tf_tag, yahoo_sym, mkt, now_utc, synth_last=False):
    """TradingView is_last_bar_open + 10dk/15dk kapanis kilidi + 45dk sentetik 60dk korumasi."""
    if mkt == "CRYPTO":
        return True
    if is_synth_pending(last_ts, yahoo_sym, mkt, now_utc, synth_last):
        return True
    clk = get_market_clock(yahoo_sym, mkt, now_utc)
    now_loc, today_loc, is_wknd, after_close = clk["now_loc"], clk["today_loc"], clk["is_wknd"], clk["after_close"]
    bar_date = last_ts.date() if isinstance(last_ts, pd.Timestamp) else pd.Timestamp(last_ts).date()

    if tf_tag == "1G":
        if is_wknd or bar_date < today_loc:
            return False
        return (bar_date >= today_loc) and (not after_close)
    if tf_tag == "1H":
        if is_wknd:
            return False
        if bar_date.isocalendar()[:2] != today_loc.isocalendar()[:2]:
            return False
        if now_loc.weekday() == 4 and after_close:
            return False
        return True

    if bar_date.year != today_loc.year or bar_date.month != today_loc.month:
        return False
    next_m = datetime(today_loc.year + (1 if today_loc.month == 12 else 0), 1 if today_loc.month == 12 else today_loc.month + 1, 1).date()
    last_biz = next_m - timedelta(days=1)
    while last_biz.weekday() >= 5:
        last_biz -= timedelta(days=1)
    if today_loc > last_biz:
        return False
    if today_loc == last_biz and after_close:
        return False
    return True


def calc_tr_series(h, l, c):
    n = len(c)
    if n == 0:
        return np.array([], dtype=float)
    tr = np.zeros(n, dtype=float)
    tr[0] = h[0] - l[0]
    if n > 1:
        tr[1:] = np.maximum(h[1:] - l[1:], np.maximum(np.abs(h[1:] - c[:-1]), np.abs(l[1:] - c[:-1])))
    return tr


def calc_atr_series(h, l, c, length=14, is_tf_m=False):
    """1G/1H: Wilder RMA ATR(14) · 1A: Son 12 Ay %TR Ortalamasi (tavan %80)."""
    n = len(c)
    if n == 0:
        return np.array([], dtype=float)
    tr = calc_tr_series(h, l, c)
    if is_tf_m:
        hlc3 = np.maximum((h + l + c) / 3.0, 1e-9)
        tr_pct_m = np.minimum(80.0, (tr / hlc3) * 100.0)
        denom = np.minimum(12.0, np.arange(1, n + 1, dtype=float))
        atr_m_pct = exact_sum_arr(tr_pct_m, 12) / np.maximum(1.0, denom)
        return c * (atr_m_pct / 100.0)
    atr = np.full(n, np.nan, dtype=float)
    if n < length:
        atr[-1] = float(np.mean(tr))
        return atr
    atr[length - 1] = float(np.mean(tr[:length]))
    alpha = 1.0 / length
    for i in range(length, n):
        atr[i] = alpha * tr[i] + (1.0 - alpha) * atr[i - 1]
    return atr


def calc_sma_series(arr, length):
    n = len(arr)
    out = np.full(n, np.nan, dtype=float)
    if n < length:
        return out
    cs = np.cumsum(np.insert(np.asarray(arr, dtype=float), 0, 0.0))
    out[length - 1:] = (cs[length:] - cs[:-length]) / float(length)
    return out


def calc_rolling_vwap_series(h, l, c, v, win_len):
    """Pine Script Bolum 6 sifir sapmali 52H Rolling VWAP + Std dizileri."""
    n = len(c)
    hlc3 = (h + l + c) / 3.0
    pos_idx = np.flatnonzero(v > 0)
    has_v = len(pos_idx) > 0
    vol_scale = float(v[pos_idx[0]]) if has_v else 1.0
    vw_w = np.where(v > 0, v / vol_scale, 0.0) if (has_v and vol_scale > 0) else np.ones(n, dtype=float)
    vw_ref = float(hlc3[0])
    vw_d = hlc3 - vw_ref
    w_sum = np.maximum(exact_sum_arr(vw_w, win_len), 1e-9)
    mean_d = exact_sum_arr(vw_d * vw_w, win_len) / w_sum
    m2_d = exact_sum_arr(vw_d * vw_d * vw_w, win_len) / w_sum
    vwap = vw_ref + mean_d
    vw_std = np.sqrt(np.maximum(0.0, m2_d - mean_d * mean_d))
    return vwap, vw_std


def calc_idx_series(df, tf_tag, is_crp=False):
    """Pine Script f_idx_metrics tum barlar icin vektorel seri (RS, Rejim, SMA200%, D1-D6)."""
    if df is None or len(df) < 3:
        return None
    lf = 12 if tf_tag == "1A" else (10 if tf_tag == "1H" else 50)
    ls = 36 if tf_tag == "1A" else (40 if tf_tag == "1H" else 200)
    w_len = 12 if tf_tag == "1A" else (52 if tf_tag == "1H" else (365 if is_crp else 252))
    calc_dd = (tf_tag == "1G")

    h = df["High"].to_numpy(dtype=float)
    l = df["Low"].to_numpy(dtype=float)
    c = df["Close"].to_numpy(dtype=float)
    o = df["Open"].to_numpy(dtype=float)
    v = np.nan_to_num(df["Volume"].to_numpy(dtype=float), nan=0.0)
    v = np.where(v > 0, v, 0.0)
    n = len(c)

    vw, _ = calc_rolling_vwap_series(h, l, c, v, w_len)
    sf = calc_sma_series(c, lf)
    ss = calc_sma_series(c, ls)
    iv20 = calc_sma_series(v, 20)

    b_ch = np.full(n, np.nan, dtype=float)
    m_ch = np.full(n, np.nan, dtype=float)
    reg = np.zeros(n, dtype=int)
    bss = np.zeros(n, dtype=float)
    idd = np.zeros(n, dtype=float)
    first_o = float(o[0])

    for i in range(n):
        ci = float(c[i])
        if i > 0 and c[i - 1] != 0:
            b_ch[i] = ((ci - float(c[i - 1])) / float(c[i - 1])) * 100.0
        c12 = float(c[i - w_len]) if i >= w_len else first_o
        if c12 != 0:
            m_ch[i] = ((ci - c12) / c12) * 100.0
        if math.isfinite(ss[i]) and ss[i] > 0:
            bss[i] = ((ci - float(ss[i])) / float(ss[i])) * 100.0
        if math.isfinite(sf[i]):
            sfi = float(sf[i])
            ssi = float(ss[i]) if math.isfinite(ss[i]) else None
            sf_up = (i > 0) and math.isfinite(sf[i - 1]) and (sfi >= float(sf[i - 1]))
            abv_vw, blw_vw = ci > vw[i], ci < vw[i]
            sma_b2 = (ci > sfi) if ssi is None else (ci > sfi and ci > ssi)
            sma_s2 = (ci < sfi) if ssi is None else (ci < sfi and ci < ssi)
            sma_b1 = (ci > sfi) if ssi is None else (ci > ssi or (ci > sfi and sf_up))
            i_bc = (2 if sma_b2 else (1 if sma_b1 else 0)) + (1 if abv_vw else 0)
            i_sc = (2 if sma_s2 else (1 if not sma_b1 else 0)) + (1 if blw_vw else 0)
            if sma_b2 and abv_vw:
                reg[i] = 2
            elif sma_s2 and blw_vw:
                reg[i] = -2
            else:
                reg[i] = 1 if i_bc > i_sc else (-1 if i_sc > i_bc else 0)
        if calc_dd and i > 0:
            ihv = math.isfinite(iv20[i]) and iv20[i] > 0
            thr = 0.996 if ihv else 0.990
            if ci < float(c[i - 1]) * thr and ((not ihv) or (v[i] > v[i - 1] and v[i] >= iv20[i] * 0.95)):
                idd[i] = 1.0

    dcnt = exact_sum_arr(idd, 20).astype(int) if calc_dd else np.zeros(n, dtype=int)
    return pd.DataFrame(
        {"c": c, "b_ch": b_ch, "m_ch": m_ch, "reg": reg, "bss": bss, "dcnt": dcnt},
        index=df.index,
    )


def f_cluster(c_ref, tol_val, p_poc, p_vw, p_vah, p_val, p_sf, p_ss, p_h52, p_l52, n_sf, n_ss):
    """Pine Script Bolum 7: 3+ ana seviye sikisma (dugum) taramasi."""
    items = []
    for p, nm in (
        (p_poc, "POC"), (p_vw, "VWAP"), (p_vah, "VAH"), (p_val, "VAL"),
        (p_sf, n_sf), (p_ss, n_ss), (p_h52, "52H↑"), (p_l52, "52H↓"),
    ):
        if p is not None and math.isfinite(p):
            items.append((float(p), nm))
    items.sort(key=lambda x: x[0])
    sz = len(items)
    has_cl, cl_lo, cl_hi, cl_lo_nm, cl_hi_nm, best_cnt = False, None, None, "", "", 0
    if sz >= 3:
        for ii in range(sz - 2):
            vi = items[ii][0]
            jj = ii
            while jj + 1 < sz and (items[jj + 1][0] - vi) <= tol_val:
                jj += 1
            cnt = jj - ii + 1
            if cnt >= 3:
                cur_in = vi <= c_ref <= items[jj][0]
                prv_in = has_cl and (cl_lo is not None) and (cl_hi is not None) and (cl_lo <= c_ref <= cl_hi)
                if (cur_in and not prv_in) or (cur_in == prv_in and cnt > best_cnt):
                    has_cl, best_cnt = True, cnt
                    cl_lo, cl_hi = vi, items[jj][0]
                    cl_lo_nm, cl_hi_nm = items[ii][1], items[jj][1]
    return has_cl, cl_lo, cl_hi, cl_lo_nm, cl_hi_nm


def _lvl_add_diff(dv, p_low, row_h, n_rows, b_h, b_l, b_v):
    """Pine Script f_lvl_add: O(1) fark-dizisi ile profil satiri ekleme/cikarma."""
    r0 = max(0, min(n_rows - 1, int(math.floor((b_l - p_low) / row_h))))
    r1 = max(r0, min(n_rows - 1, int(math.floor((b_h - p_low) / row_h))))
    s0 = p_low + r0 * row_h
    s1 = p_low + r1 * row_h
    if b_h > b_l:
        qv = b_v / (b_h - b_l)
        e0 = qv * max(0.0, min(b_h, s0 + row_h) - max(b_l, s0))
    else:
        qv = 0.0
        e0 = b_v
    dv[r0] += e0
    if r1 == r0:
        dv[r0 + 1] -= e0
    else:
        md = qv * row_h
        e1 = qv * max(0.0, min(b_h, s1 + row_h) - s1)
        dv[r0 + 1] += md - e0
        dv[r1] += e1 - md
        dv[r1 + 1] -= e1
    return b_v


def build_frvp_history(df_index, h, l, c, v, win_len, start_i, end_i, has_vol_arr,
                       row_size=ROW_SIZE, va_pct=VA_PERCENT, ltf_df=None, is_crp=False, is_tf_m=False):
    """Pine Script Bolum 6 fark-dizisi FRVP motoru (180 satir, %70 VA, bar bazli %2 LTF koruma)."""
    n = len(c)
    poc_arr = np.full(n, np.nan, dtype=float)
    vah_arr = np.full(n, np.nan, dtype=float)
    val_arr = np.full(n, np.nan, dtype=float)

    ltf_slices = {}
    if ltf_df is not None and len(ltf_df) > 0:
        lt_idx = ltf_df.index.to_numpy()
        lt_h = ltf_df["High"].to_numpy(dtype=float)
        lt_l = ltf_df["Low"].to_numpy(dtype=float)
        lt_v = np.nan_to_num(ltf_df["Volume"].to_numpy(dtype=float), nan=0.0)
        lt_v = np.where(lt_v > 0, lt_v, 0.0)
        m_ts = df_index.to_numpy()
        bar_lo = max(0, start_i - win_len)
        if is_tf_m:
            ym_lt = ltf_df.index.year * 12 + ltf_df.index.month
            ym_m = df_index.year * 12 + df_index.month
            for i in range(bar_lo, end_i + 1):
                i0 = int(np.searchsorted(ym_lt, ym_m[i], side="left"))
                i1 = int(np.searchsorted(ym_lt, ym_m[i], side="right"))
                if i1 > i0:
                    sh, sl, sv = lt_h[i0:i1], lt_l[i0:i1], lt_v[i0:i1]
                    if np.all(np.isfinite(sh)) and np.all(np.isfinite(sl)):
                        if float(np.max(sh)) <= h[i] * 1.02 and float(np.min(sl)) >= l[i] * 0.98:
                            ltf_slices[i] = (sh, sl, sv, float(np.sum(sv)))
        elif is_crp:
            day_ns = np.timedelta64(1, "D")
            for i in range(bar_lo, end_i + 1):
                t0 = m_ts[i]
                t1 = m_ts[i + 1] if (i + 1) < n else (t0 + day_ns)
                i0 = int(np.searchsorted(lt_idx, t0, side="left"))
                i1 = int(np.searchsorted(lt_idx, t1, side="left"))
                if i1 > i0:
                    sh, sl, sv = lt_h[i0:i1], lt_l[i0:i1], lt_v[i0:i1]
                    if np.all(np.isfinite(sh)) and np.all(np.isfinite(sl)):
                        if float(np.max(sh)) <= h[i] * 1.02 and float(np.min(sl)) >= l[i] * 0.98:
                            ltf_slices[i] = (sh, sl, sv, float(np.sum(sv)))

    def _add_bar(dv, idx, p_lo, rh, sgn, hv):
        bvl = float(v[idx])
        slc = ltf_slices.get(idx)
        if slc is not None:
            sh, sl, sv, lvs = slc
            if (not hv) or (lvs > 0 and lvs >= bvl * 0.5):
                tot = 0.0
                for k in range(len(sh)):
                    tot += _lvl_add_diff(dv, p_lo, rh, row_size, float(sh[k]), float(sl[k]), sgn * (float(sv[k]) if hv else 1.0))
                return tot
        return _lvl_add_diff(dv, p_lo, rh, row_size, float(h[idx]), float(l[idx]), sgn * (bvl if hv else 1.0))

    hi_52_s = pd.Series(h).rolling(win_len, min_periods=1).max().to_numpy(dtype=float)
    lo_52_s = pd.Series(l).rolling(win_len, min_periods=1).min().to_numpy(dtype=float)

    lvl_d = np.zeros(row_size + 1, dtype=float)
    prof_lo = prof_hi = prof_rh = None
    prof_tv, prof_ok, prof_hv, prof_bar = 0.0, False, False, -10

    for i in range(max(0, start_i), end_i + 1):
        hv = bool(has_vol_arr[i])
        hi_i, lo_i = float(hi_52_s[i]), float(lo_52_s[i])
        full = (not prof_ok) or (prof_bar != i - 1) or (i < win_len) or (hi_i != prof_hi) or (lo_i != prof_lo) or (hv != prof_hv)
        if full:
            prof_lo, prof_hi, prof_hv, prof_tv = lo_i, hi_i, hv, 0.0
            mintick = max(float(c[i]) * 1e-6, 1e-9)
            prof_rh = max(hi_i - lo_i, mintick * row_size) / float(row_size)
            lvl_d.fill(0.0)
            s0 = max(0, i - win_len + 1)
            for k in range(s0, i + 1):
                prof_tv += _add_bar(lvl_d, k, prof_lo, prof_rh, 1.0, hv)
        else:
            prof_tv += _add_bar(lvl_d, i, prof_lo, prof_rh, 1.0, hv)
            prof_tv += _add_bar(lvl_d, i - win_len, prof_lo, prof_rh, -1.0, hv)
        prof_bar = i
        prof_ok = prof_tv > 0.0
        if prof_ok:
            rv = np.cumsum(lvl_d[:row_size])
            rv = np.where(rv > prof_tv * 1e-9, rv, 0.0)
            tot_v = float(np.sum(rv))
            if tot_v > 0:
                poc_i = int(np.argmax(rv))
                targ = tot_v * (va_pct / 100.0)
                acc = float(rv[poc_i])
                ui, li = poc_i, poc_i
                while acc < targ and (ui < row_size - 1 or li > 0):
                    u1 = float(rv[ui + 1]) if ui + 1 < row_size else 0.0
                    u2 = float(rv[ui + 2]) if ui + 2 < row_size else 0.0
                    d1 = float(rv[li - 1]) if li - 1 >= 0 else 0.0
                    d2 = float(rv[li - 2]) if li - 2 >= 0 else 0.0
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
                poc_arr[i] = prof_lo + (poc_i + 0.5) * prof_rh
                vah_arr[i] = prof_lo + (ui + 1) * prof_rh
                val_arr[i] = prof_lo + li * prof_rh
    return poc_arr, vah_arr, val_arr, hi_52_s, lo_52_s
# ============================================================================
# TARIHSEL MTF SERISI & PINE SCRIPT v6 1:1 KARAR + DURUM MAKINESI MOTORU
# ============================================================================
def calc_mtf_series(df, lf, ls, w_len, max_tail=70, is_crp=False, is_mo=False,
                    daily_index=None, is_open_last=False):
    """Son max_tail kapanmis 1H/1A bar icin f_mtf_core serisi (gercek kapanis tarihli)."""
    if df is None or len(df) < lf:
        return None
    h = df["High"].to_numpy(dtype=float)
    l = df["Low"].to_numpy(dtype=float)
    c = df["Close"].to_numpy(dtype=float)
    v = np.nan_to_num(df["Volume"].to_numpy(dtype=float), nan=0.0)
    v = np.where(v > 0, v, 0.0)
    n = len(c)
    sf = calc_sma_series(c, lf)
    ss = calc_sma_series(c, ls)
    vals = np.zeros(n, dtype=int)
    s_start = max(lf - 1, n - max_tail)

    for end in range(s_start, n):
        if not math.isfinite(sf[end]):
            continue
        c1 = float(c[end])
        sf1 = float(sf[end])
        sf2 = float(sf[end - 1]) if (end >= 1 and math.isfinite(sf[end - 1])) else sf1
        ss1 = float(ss[end]) if math.isfinite(ss[end]) else None
        s0 = max(0, end - w_len + 1)
        wh, wl, wc, wv = h[s0:end + 1], l[s0:end + 1], c[s0:end + 1], v[s0:end + 1]
        w_eff = np.where(wv > 0, wv, 1.0)
        sum_w = float(np.sum(w_eff))
        vw1 = c1 + float(np.sum((((wh + wl + wc) / 3.0) - c1) * w_eff)) / sum_w if sum_w > 0 else c1
        p_hi, p_lo = float(np.max(wh)), float(np.min(wl))
        span = p_hi - p_lo
        poc1 = vw1
        if span > 0 and sum_w > 0:
            bins = 48
            rh = span / bins
            bv = np.zeros(bins, dtype=float)
            for hk, lk, wk in zip(wh, wl, w_eff):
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

        sma_b2 = (c1 > sf1) if ss1 is None else (c1 > sf1 and c1 > ss1)
        sma_s2 = (c1 < sf1) if ss1 is None else (c1 < sf1 and c1 < ss1)
        sma_b1 = (c1 > sf1) if ss1 is None else (c1 > ss1 or (c1 > sf1 and sf1 > sf2))
        abv_vw, blw_vw = c1 > vw1, c1 < vw1
        abv_pc, blw_pc = c1 > poc1, c1 < poc1
        if sma_b2 and abv_vw and abv_pc:
            vals[end] = 2
        elif sma_s2 and blw_vw and blw_pc:
            vals[end] = -2
        else:
            bc = (2 if sma_b2 else (1 if sma_b1 else 0)) + (1 if abv_vw else 0) + (1 if abv_pc else 0)
            sc = (2 if sma_s2 else (1 if not sma_b1 else 0)) + (1 if blw_vw else 0) + (1 if blw_pc else 0)
            vals[end] = 1 if bc > sc else (-1 if sc > bc else 0)

    if is_crp:
        idx = (df.index + pd.offsets.MonthEnd(0)) if is_mo else (df.index + pd.Timedelta(days=6))
    elif daily_index is not None and len(daily_index) > 0:
        d_sorted = daily_index.sort_values()
        eff_idx = []
        for k, ts in enumerate(df.index):
            if k == n - 1 and is_open_last:
                eff_idx.append(ts)
            elif is_mo:
                m_start = pd.Timestamp(ts.year, ts.month, 1)
                sub = d_sorted[(d_sorted >= m_start) & (d_sorted <= ts)]
                eff_idx.append(sub[-1] if len(sub) > 0 else ts)
            else:
                w_start = ts - pd.Timedelta(days=6)
                sub = d_sorted[(d_sorted >= w_start) & (d_sorted <= ts)]
                eff_idx.append(sub[-1] if len(sub) > 0 else ts)
        idx = pd.DatetimeIndex(eff_idx)
    else:
        idx = df.index
    return pd.Series(vals, index=idx)


def align_mtf_to_bars(bar_index, mtf_series):
    n = len(bar_index)
    if mtf_series is None or len(mtf_series) == 0:
        return np.zeros(n, dtype=int)
    s = mtf_series[~mtf_series.index.duplicated(keep="last")].sort_index()
    return s.reindex(bar_index, method="ffill").fillna(0).to_numpy(dtype=int)


def align_series_ffill(src_series, target_index, default_val=np.nan):
    if src_series is None or len(src_series) == 0:
        return np.full(len(target_index), default_val, dtype=float)
    s = src_series[~src_series.index.duplicated(keep="last")].sort_index()
    out = s.reindex(target_index, method="ffill").to_numpy(dtype=float)
    if not math.isnan(default_val):
        out = np.where(np.isfinite(out), out, default_val)
    return out


def classify_decision(k_lbl):
    if k_lbl in ("Güçlü Alım", "Alım Başladı", "+Ekle · 2. Kademe"):
        return "buy"
    if k_lbl in ("Trend Güçlü · Tut", "Aşırı Primli · Tut"):
        return "hold"
    if k_lbl in ("Kâr Al ⚠", "Satış Başladı", "Güçlü Satış", "Sahte Kırılım · İptal ⚠"):
        return "sell"
    if k_lbl in ("Nakitte Kal", "Piyasa Kilitli", "Bayat Veri ⚠", "Sığ Tahta · İzle", "Bilanço · İzle ⚠"):
        return "cash"
    if k_lbl in ("Onay Bekle", "Direnç · Bekle", "Uzamış · Bekle", "Denge · Bekle"):
        return "wait"
    return "pot"


def karar_bg_code(k_lbl):
    if k_lbl in ("Güçlü Alım", "+Ekle · 2. Kademe"):
        return "ghi"
    if k_lbl == "Alım Başladı":
        return "g"
    if k_lbl == "Dip Dönüş · Pilot":
        return "dip"
    if k_lbl == "Trend Güçlü · Tut":
        return "tel"
    if k_lbl in ("Aşırı Primli · Tut", "Direnç · Bekle", "Temkinli Al ⚠", "Dip · Temkinli ⚠", "Düzeltme · İzle", "Uzamış · Bekle"):
        return "amb"
    if k_lbl in ("Kâr Al ⚠", "Bilanço · İzle ⚠", "Sahte Kırılım · İptal ⚠"):
        return "org"
    if k_lbl == "Destek İzle":
        return "sky"
    if k_lbl == "Satış Başladı":
        return "r"
    if k_lbl in ("Güçlü Satış", "Nakitte Kal", "Piyasa Kilitli", "Sığ Tahta · İzle", "Bayat Veri ⚠"):
        return "rhi"
    return "neu"


def analyze_tf(df, tf_tag, yahoo_sym, sym, mkt, usd_rate, rs_fx_series,
               mtf_w_s, mtf_m_s, idx_obj, idx_name, dxy_corr, now_utc,
               ltf_df=None, is_crp=False, earn_days=None, vix_series=None, synth_last=False):
    min_bars = 3 if tf_tag == "1A" else 15
    if df is None or len(df) < min_bars:
        return None

    is_tf_m = (tf_tag == "1A")
    is_tf_w = (tf_tag == "1H")
    is_tf_d = (tf_tag == "1G")
    is_self_btc = is_crp and (sym == "BTC")
    eff_idx_dxy = (idx_name == "DXY")

    win_52 = 12 if is_tf_m else (52 if is_tf_w else (365 if is_crp else 252))
    rvol_len = 12 if is_tf_m else 20
    sma_f_len = 12 if is_tf_m else (10 if is_tf_w else 50)
    sma_s_len = 36 if is_tf_m else (40 if is_tf_w else 200)
    rs_len = 12 if is_tf_m else 20
    rs_mid_len = 24 if is_tf_m else (52 if is_tf_w else (90 if is_crp else 63))
    flow_len = 12 if is_tf_m else (26 if is_tf_w else 50)
    his_n = 24 if is_tf_m else (52 if is_tf_w else 90)
    pyr_max_b = 12 if is_tf_m else (26 if is_tf_w else 45)
    use_2c_conf = is_tf_d

    flow_tag = "12A" if is_tf_m else ("26H" if is_tf_w else "50G")
    sma_nm_f = "SMA 12A" if is_tf_m else ("SMA 10H" if is_tf_w else "SMA 50")
    sma_nm_s = "SMA 36A" if is_tf_m else ("SMA 40H" if is_tf_w else "SMA 200")
    sma_sn_f = "SMA12A" if is_tf_m else ("SMA10H" if is_tf_w else "SMA50")
    sma_sn_s = "SMA36A" if is_tf_m else ("SMA40H" if is_tf_w else "SMA200")
    idx_ss_tag = "36A↓" if is_tf_m else ("40H↓" if is_tf_w else "200↓")

    h = df["High"].to_numpy(dtype=float)
    l = df["Low"].to_numpy(dtype=float)
    c = df["Close"].to_numpy(dtype=float)
    o = df["Open"].to_numpy(dtype=float)
    v = np.nan_to_num(df["Volume"].to_numpy(dtype=float), nan=0.0)
    v = np.where(v > 0, v, 0.0)
    div = np.nan_to_num(df["Dividends"].to_numpy(dtype=float), nan=0.0) if "Dividends" in df.columns else np.zeros(len(c), dtype=float)
    n = len(c)

    live_c, live_o = float(c[-1]), float(o[-1])
    if live_c <= 0 or not math.isfinite(live_c):
        return None

    natural_open = True if is_crp else is_bar_open_now(df.index[-1], tf_tag, yahoo_sym, mkt, now_utc, synth_last=False)
    synth_pend = False if is_crp else is_synth_pending(df.index[-1], yahoo_sym, mkt, now_utc, synth_last=synth_last)
    is_pending_close = (not is_crp) and synth_pend and (not natural_open)
    is_last_bar_open = True if is_crp else (natural_open or synth_pend)
    ev_off = 1 if (is_last_bar_open and n >= 2) else 0
    ev_idx = n - 1 - ev_off
    if c[ev_idx] <= 0 or not math.isfinite(c[ev_idx]):
        return None
    eval_dt = df.index[ev_idx].strftime("%m.%Y" if is_tf_m else "%d.%m")

    stale_days = (35.5 if is_crp else 45.5) if is_tf_m else ((9.5 if is_crp else 14.5) if is_tf_w else (2.5 if is_crp else 11.5))
    age_days = (now_utc.replace(tzinfo=None) - pd.Timestamp(df.index[-1]).to_pydatetime()).total_seconds() / 86400.0
    is_stale = age_days > stale_days
    earn_risk = (mkt not in ("CRYPTO", "ETF")) and (earn_days is not None) and (0 <= earn_days <= 7)
    er_lock_lim = 6 if is_last_bar_open else 7

    sma_f_s = calc_sma_series(c, sma_f_len)
    sma_s_s = calc_sma_series(c, sma_s_len)
    atr14_s = calc_atr_series(h, l, c, 14, is_tf_m=is_tf_m)
    vwap_s, vw_std_s = calc_rolling_vwap_series(h, l, c, v, win_52)

    v_sma_s = calc_sma_series(v, rvol_len)
    vs5_s = calc_sma_series(v, 5)
    vs20_s = calc_sma_series(v, 20)
    cum_v = np.cumsum(v)
    vol_sma_arr = np.zeros(n, dtype=float)
    for i in range(n):
        if i > 0 and math.isfinite(v_sma_s[i - 1]) and v_sma_s[i - 1] > 0:
            vol_sma_arr[i] = float(v_sma_s[i - 1])
        elif math.isfinite(v_sma_s[i]) and v_sma_s[i] > 0:
            vol_sma_arr[i] = float(v_sma_s[i])
        elif i > 0:
            vol_sma_arr[i] = float((cum_v[i] - v[i]) / float(i))
        else:
            vol_sma_arr[i] = float(v[i])
    has_vol_arr = vol_sma_arr > 0.0

    div_shld_arr = np.zeros(n, dtype=bool)
    for i in range(1, n):
        if div[i] > 0.0 and c[i - 1] > 0.0 and (c[i] + div[i]) >= c[i - 1] * 0.995:
            div_shld_arr[i] = True
    ref_c_f = np.empty(n, dtype=float)
    ref_c_f[0] = o[0]
    if n > 1:
        ref_c_f[1:] = c[:-1]
    is_up_d = (c > ref_c_f) | ((c == ref_c_f) & (c > o))
    is_dn_d = (~div_shld_arr) & ((c < ref_c_f) | ((c == ref_c_f) & (c < o)))
    up_fl = exact_sum_arr(np.where(is_up_d, v, np.where(is_dn_d, 0.0, v * 0.5)), flow_len)
    dn_fl = exact_sum_arr(np.where(is_dn_d, v, np.where(is_up_d, 0.0, v * 0.5)), flow_len)
    tot_fl = up_fl + dn_fl
    buy_pct_s = np.where(has_vol_arr & (tot_fl > 0), (up_fl / np.maximum(tot_fl, 1e-9)) * 100.0, np.nan)

    clv_s = np.where(h > l, np.clip((c - l) / np.maximum(h - l, 1e-12), 0.0, 1.0), np.where(c > o, 1.0, np.where(c < o, 0.0, 0.5)))
    raw_rvol_s = np.where(vol_sma_arr > 0, v / np.maximum(vol_sma_arr, 1e-12), 1.0)
    red_v = np.where(c < o, v, 0.0)
    max_red10_s = pd.Series(red_v).rolling(10, min_periods=10).max().shift(1).to_numpy(dtype=float)
    is_pp_s = has_vol_arr & np.isfinite(max_red10_s) & (max_red10_s > 0) & (c > o) & (clv_s >= 0.60) & (v > max_red10_s) & (raw_rvol_s >= 1.15)

    hi5_s = pd.Series(h).rolling(5, min_periods=5).max().to_numpy(dtype=float)
    lo5_s = pd.Series(l).rolling(5, min_periods=5).min().to_numpy(dtype=float)
    hi20_s = pd.Series(h).rolling(20, min_periods=20).max().to_numpy(dtype=float)
    lo20_s = pd.Series(l).rolling(20, min_periods=20).min().to_numpy(dtype=float)
    vcp_raw_s = np.zeros(n, dtype=bool)
    for i in range(1, n):
        r5 = hi5_s[i - 1] - lo5_s[i - 1]
        r20 = hi20_s[i - 1] - lo20_s[i - 1]
        a_p = atr14_s[i - 1] if math.isfinite(atr14_s[i - 1]) else c[i] * 0.02
        if math.isfinite(r5) and math.isfinite(r20) and r20 > 0 and math.isfinite(lo20_s[i - 1]):
            t_ok = r5 <= a_p * 3.5
            u_ok = c[i - 1] >= lo20_s[i - 1] + r20 * 0.55
            v_ok = (not has_vol_arr[i]) or (math.isfinite(vs5_s[i - 1]) and math.isfinite(vs20_s[i - 1]) and vs5_s[i - 1] < vs20_s[i - 1] * 0.90)
            vcp_raw_s[i] = t_ok and u_ok and (r5 < r20 * 0.60) and v_ok

    if is_crp and is_tf_w:
        eff_bar_idx = df.index + pd.Timedelta(days=6)
    elif is_crp and is_tf_m:
        eff_bar_idx = df.index + pd.offsets.MonthEnd(0)
    else:
        eff_bar_idx = df.index

    mtf_w_arr = align_mtf_to_bars(eff_bar_idx, mtf_w_s)
    mtf_m_arr = align_mtf_to_bars(eff_bar_idx, mtf_m_s)
    vix_apply = sym not in SAFE_HAVEN_SYMS
    vix_arr = align_series_ffill(vix_series, eff_bar_idx) if (vix_apply and vix_series is not None) else np.full(n, np.nan)
    vix_live_val = float(vix_series.iloc[-1]) if (vix_apply and vix_series is not None and len(vix_series) > 0 and math.isfinite(float(vix_series.iloc[-1]))) else None
    rs_fx_arr = align_series_ffill(rs_fx_series, df.index, default_val=1.0) if rs_fx_series is not None else np.ones(n, dtype=float)
    rs_fx_arr = np.where(rs_fx_arr > 0, rs_fx_arr, 1.0)

    if is_self_btc:
        self_v20 = vs20_s
        self_dd = np.zeros(n, dtype=float)
        if is_tf_d:
            for i in range(1, n):
                shv = math.isfinite(self_v20[i]) and self_v20[i] > 0
                if c[i] < c[i - 1] * (0.996 if shv else 0.990) and ((not shv) or (v[i] > v[i - 1] and v[i] >= self_v20[i] * 0.95)):
                    self_dd[i] = 1.0
        idx_dcnt_arr = exact_sum_arr(self_dd, 20).astype(int) if is_tf_d else np.zeros(n, dtype=int)
        idx_bss_arr = np.where(np.isfinite(sma_s_s) & (sma_s_s > 0), ((c - sma_s_s) / np.maximum(sma_s_s, 1e-9)) * 100.0, 0.0)
        idx_reg_arr = np.zeros(n, dtype=int)
        for i in range(n):
            if math.isfinite(sma_f_s[i]):
                ss_i = sma_s_s[i] if math.isfinite(sma_s_s[i]) else None
                if c[i] > sma_f_s[i] and (ss_i is None or c[i] > ss_i):
                    idx_reg_arr[i] = 2
                elif c[i] < sma_f_s[i] and (ss_i is None or c[i] < ss_i):
                    idx_reg_arr[i] = -2
                else:
                    idx_reg_arr[i] = 1 if (ss_i is not None and c[i] > ss_i) else -1
        idx_c_arr = np.full(n, np.nan)
        idx_bch_arr = np.full(n, np.nan)
        idx_mch_arr = np.full(n, np.nan)
        idx_disp_bch = idx_disp_mch = None
    else:
        idf_full = idx_obj.get("df") if isinstance(idx_obj, dict) else None
        b_ev_open = bool(idx_obj.get("open", False)) if isinstance(idx_obj, dict) else False
        idf_closed = idf_full.iloc[:-1] if (idf_full is not None and b_ev_open and len(idf_full) >= 2 and not is_last_bar_open) else idf_full
        if idf_closed is not None and len(idf_closed) > 0:
            idx_c_arr = align_series_ffill(idf_closed["c"], df.index)
            idx_bch_arr = align_series_ffill(idf_closed["b_ch"], df.index)
            idx_mch_arr = align_series_ffill(idf_closed["m_ch"], df.index)
            idx_reg_arr = np.nan_to_num(align_series_ffill(idf_closed["reg"], df.index, 0.0), nan=0.0).astype(int)
            idx_bss_arr = align_series_ffill(idf_closed["bss"], df.index, 0.0)
            idx_dcnt_arr = np.nan_to_num(align_series_ffill(idf_closed["dcnt"], df.index, 0.0), nan=0.0).astype(int)
        else:
            idx_c_arr = np.full(n, np.nan); idx_bch_arr = np.full(n, np.nan); idx_mch_arr = np.full(n, np.nan)
            idx_reg_arr = np.zeros(n, dtype=int); idx_bss_arr = np.zeros(n, dtype=float); idx_dcnt_arr = np.zeros(n, dtype=int)
        if idf_full is not None and len(idf_full) > 0:
            b_v, m_v = float(idf_full["b_ch"].iloc[-1]), float(idf_full["m_ch"].iloc[-1])
            idx_disp_bch = b_v if math.isfinite(b_v) else None
            idx_disp_mch = m_v if math.isfinite(m_v) else None
        else:
            idx_disp_bch = idx_disp_mch = None

    if (not is_self_btc) and (not eff_idx_dxy):
        rs_ratio_arr = np.where(np.isfinite(idx_c_arr) & (idx_c_arr > 0), (c * rs_fx_arr) / np.maximum(idx_c_arr, 1e-9), np.nan)
        rs_hi_arr = pd.Series(rs_ratio_arr).rolling(win_52, min_periods=1).max().to_numpy(dtype=float)
    else:
        rs_ratio_arr = np.full(n, np.nan); rs_hi_arr = np.full(n, np.nan)

    turn_s = calc_sma_series(c * v, 20)
    liq_tf_mult = (30.0 if is_crp else 21.0) if is_tf_m else ((7.0 if is_crp else 5.0) if is_tf_w else 1.0)
    min_liq_ef = CRP_LIQ_M if is_crp else MIN_LIQ_M
    tf_ext_cap = 14.0 if is_tf_m else (10.0 if is_tf_w else 6.5)
    base_risk_cap = 10.0 if is_crp else 7.0

    lv_start = max(0, ev_idx - his_n)
    sim_start = max(0, lv_start - 8)
    poc_arr, vah_arr, val_arr, hi_52_s, lo_52_s = build_frvp_history(
        df.index, h, l, c, v, win_52, lv_start, ev_idx, has_vol_arr,
        row_size=ROW_SIZE, va_pct=VA_PERCENT, ltf_df=ltf_df, is_crp=is_crp, is_tf_m=is_tf_m,
    )

    confirm_c = confirm_o = confirm_h = confirm_l = None
    confirm_clv, confirm_rvol, confirm_atr = 0.5, 1.0, None
    confirm_lo_wick = confirm_hi_wick = 0.0
    conf_h52_p = conf_l52_p = None
    conf_div_shld = conf_pp = False
    h52_wait_lvl = l52_wait_lvl = h52_brk_lvl = l52_brk_lvl = None
    h52_prev_abv = l52_prev_blw = False
    h52_sig_fast = h52_sig_2c = l52_sig_fast = l52_sig_2c = False
    cf_c, cf_pc, cf_o, cf_clv, cf_rv, cf_atr, cf_pp = [], [], [], [], [], [], []
    k_cls, brk_lvl_saved = "-", None
    pyr_on = pyr_done = False
    pyr_bar = pyr_last_bar = -100
    pyr_px = pyr_lvl = pyr_brk = None
    last_st = None

    lv_n = ("VW +2σ", "VAH", "VW +1σ", "POC", "VWAP", sma_nm_f, sma_nm_s, "VAL", "VW -1σ", "VW -2σ", "52H Üst", "52H Alt")
    lv_sn = ("+2σ", "VAH", "+1σ", "POC", "VWAP", sma_sn_f, sma_sn_s, "VAL", "-1σ", "-2σ", "52H↑", "52H↓")
    lv_w = (1.2, 2.5, 1.5, 3.0, 3.0, 2.2, 3.0, 2.5, 1.5, 1.2, 2.8, 2.8)
    for i in range(sim_start, ev_idx + 1):
        ci, oi, hi_i, lo_i = float(c[i]), float(o[i]), float(h[i]), float(l[i])
        clv_i, rv_i, hv_i = float(clv_s[i]), float(raw_rvol_s[i]), bool(has_vol_arr[i])
        atr_i = float(atr14_s[i]) if math.isfinite(atr14_s[i]) else ci * 0.02
        brng_i = max(hi_i - lo_i, max(ci * 1e-6, 1e-9))
        lw_i, hw_i = (min(oi, ci) - lo_i) / brng_i, (hi_i - max(oi, ci)) / brng_i
        div_sh_i, pp_i = bool(div_shld_arr[i]), bool(is_pp_s[i])
        h52_p1_i = float(hi_52_s[i - 1]) if i > 0 else float(hi_52_s[i])
        l52_p1_i = float(lo_52_s[i - 1]) if i > 0 else float(lo_52_s[i])

        prev_cc, prev_h52_w, prev_l52_w = confirm_c, h52_wait_lvl, l52_wait_lvl
        confirm_c, confirm_o, confirm_h, confirm_l = ci, oi, hi_i, lo_i
        confirm_clv, confirm_rvol, confirm_atr = clv_i, rv_i, atr_i
        confirm_lo_wick, confirm_hi_wick = lw_i, hw_i
        conf_h52_p, conf_l52_p, conf_div_shld, conf_pp = h52_p1_i, l52_p1_i, div_sh_i, pp_i

        c_acc_now = hv_i and (rv_i >= 1.5 or pp_i) and clv_i >= 0.60 and ci >= oi
        c_dst_now = (not div_sh_i) and hv_i and rv_i >= 1.5 and clv_i <= 0.40 and ci <= oi
        c_grn_now = ci > oi and clv_i >= 0.55
        c_red_now = (not div_sh_i) and ci < oi and clv_i <= 0.45

        h52_buf = min(prev_h52_w * 0.0025, atr_i * 0.15) if prev_h52_w is not None else 0.0
        h52_v2_ok = (not hv_i) or rv_i >= 0.85 or pp_i or (len(cf_rv) > 0 and cf_rv[0] >= 1.15)
        h52_2c_ok = use_2c_conf and (prev_h52_w is not None) and h52_v2_ok and ci >= prev_h52_w + h52_buf and clv_i >= 0.45 and (not c_dst_now)
        h52_1st_ok = ci > conf_h52_p and c_grn_now and (not h52_prev_abv)
        h52_sig_2c, h52_sig_fast = h52_2c_ok, ((not h52_2c_ok) and h52_1st_ok and (c_acc_now or not use_2c_conf))
        h52_brk_lvl = prev_h52_w if h52_2c_ok else (conf_h52_p if h52_sig_fast else None)
        h52_wait_lvl = conf_h52_p if ((not h52_2c_ok) and h52_1st_ok and use_2c_conf and not c_acc_now) else None
        h52_prev_abv = ci > conf_h52_p

        l52_2c_ok = use_2c_conf and (prev_l52_w is not None) and h52_v2_ok and ci < prev_l52_w and clv_i <= 0.55 and (not c_acc_now) and (not div_sh_i)
        l52_1st_ok = ci < conf_l52_p and c_red_now and (not l52_prev_blw)
        l52_sig_2c, l52_sig_fast = l52_2c_ok, ((not l52_2c_ok) and l52_1st_ok and (c_dst_now or not use_2c_conf))
        l52_brk_lvl = prev_l52_w if l52_2c_ok else (conf_l52_p if l52_sig_fast else None)
        l52_wait_lvl = conf_l52_p if ((not l52_2c_ok) and l52_1st_ok and use_2c_conf and not c_dst_now) else None
        l52_prev_blw = ci < conf_l52_p

        cf_c.insert(0, ci); cf_pc.insert(0, prev_cc); cf_o.insert(0, oi)
        cf_clv.insert(0, clv_i); cf_rv.insert(0, rv_i); cf_atr.insert(0, atr_i); cf_pp.insert(0, pp_i)
        if len(cf_c) > 4:
            cf_c.pop(); cf_pc.pop(); cf_o.pop(); cf_clv.pop(); cf_rv.pop(); cf_atr.pop(); cf_pp.pop()

        if i < lv_start:
            continue

        conf_high_vol = hv_i and confirm_rvol >= 1.5
        conf_is_green = ci > oi and clv_i >= 0.55
        conf_is_red = (not div_sh_i) and ci < oi and clv_i <= 0.45
        conf_accum = (conf_high_vol or conf_pp) and clv_i >= 0.60 and ci >= oi
        conf_dist = (not div_sh_i) and conf_high_vol and clv_i <= 0.40 and ci <= oi
        conf_absrb_bull = conf_high_vol and clv_i >= 0.50 and lw_i >= 0.30 and (not conf_dist)
        conf_absrb = conf_high_vol and (not conf_accum) and (not conf_dist)
        base_bull_swp = hv_i and lw_i >= 0.35 and clv_i >= 0.60 and rv_i >= 1.4
        base_bear_swp = (not div_sh_i) and hv_i and hw_i >= 0.35 and clv_i <= 0.40 and rv_i >= 1.4

        def _fast_at(lvl, is_up, k):
            if not hv_i or k < 0 or k >= len(cf_c) or lvl is None:
                return False
            ck, pck, ok, clvk, rvk, atrk, ppk = cf_c[k], cf_pc[k], cf_o[k], cf_clv[k], cf_rv[k], cf_atr[k], cf_pp[k]
            if not (ck > lvl if is_up else ck < lvl):
                return False
            buf = min(lvl * 0.0015, atrk * 0.10)
            vok = ((rvk >= 1.5 or ppk) and clvk >= 0.60 and ck >= lvl + buf and ck >= ok) if is_up else (
                   rvk >= 1.5 and clvk <= 0.40 and ck <= lvl - buf and ck <= ok)
            frm = ((pck is not None and pck <= lvl) or ok <= lvl) if is_up else ((pck is not None and pck >= lvl) or ok >= lvl)
            return frm and vok

        def _fresh_fast(p0, is_up):
            if p0 is None or not cf_c:
                return False
            ld = (cf_clv[0] >= 0.45 and not conf_dist) if is_up else (cf_clv[0] <= 0.55 and not conf_accum and not div_sh_i)
            return ld and (ci > p0 if is_up else ci < p0) and _fast_at(p0, is_up, 0)

        def _fresh_brk(p0, p1, is_up):
            cnt, lp1 = len(cf_c), (p0 if p1 is None else p1)
            if p0 is None or cnt == 0 or not (ci > p0 if is_up else (ci < p0 and not div_sh_i)):
                return False
            if _fresh_fast(p0, is_up):
                return True
            if use_2c_conf and cnt >= 2:
                c0, c1, o1, pc1, clv0, atr0 = cf_c[0], cf_c[1], cf_o[1], cf_pc[1], cf_clv[0], cf_atr[0]
                rv0, rv1, pp0, pp1 = cf_rv[0], cf_rv[1], cf_pp[0], cf_pp[1]
                buf0 = min(p0 * 0.0025, atr0 * 0.15)
                v2_ok = (not hv_i) or rv0 >= 0.85 or rv1 >= 1.15 or pp0 or pp1
                dir_ok = (c0 >= p0 + buf0 and c1 > lp1 and clv0 >= 0.45 and not conf_dist) if is_up else (
                          c0 <= p0 - buf0 and c1 < lp1 and clv0 <= 0.55 and not conf_accum)
                fr1 = ((pc1 is not None and pc1 <= lp1) or o1 <= lp1) if is_up else ((pc1 is not None and pc1 >= lp1) or o1 >= lp1)
                return v2_ok and dir_ok and fr1 and (not _fast_at(lp1, is_up, 1))
            if not use_2c_conf:
                c0, o0, pc0, clv0, atr0 = cf_c[0], cf_o[0], cf_pc[0], cf_clv[0], cf_atr[0]
                buf0 = min(p0 * 0.0025, atr0 * 0.15)
                fr0 = ((pc0 is not None and pc0 <= p0) or o0 <= p0) if is_up else ((pc0 is not None and pc0 >= p0) or o0 >= p0)
                return (c0 >= p0 + buf0 and c0 >= o0 and clv0 >= 0.50 and fr0) if is_up else (
                        c0 <= p0 - buf0 and c0 <= o0 and clv0 <= 0.50 and fr0)
            return False

        def _wait_brk(p0, p1):
            if p0 is None or not cf_c:
                return 0
            c0, o0, pc0 = cf_c[0], cf_o[0], cf_pc[0]
            wu = use_2c_conf and ci > p0 and c0 > p0 and c0 >= o0 and ((pc0 is not None and pc0 <= p0) or o0 <= p0) and (not _fresh_brk(p0, p1, True))
            wd = use_2c_conf and (not div_sh_i) and ci < p0 and c0 < p0 and c0 <= o0 and ((pc0 is not None and pc0 >= p0) or o0 >= p0) and (not _fresh_brk(p0, p1, False))
            return 1 if wu else (-1 if wd else 0)

        atr_pct_i = (atr_i / max(ci, 1e-9)) * 100.0
        touch_tol_i = min(max(atr_i * 0.35, ci * 0.004), ci * 0.016)
        max_entry_d_i = min(1.8 * atr_pct_i, tf_ext_cap)
        sma_f_i = float(sma_f_s[i]) if math.isfinite(sma_f_s[i]) else None
        sma_fp1_i = float(sma_f_s[i - 1]) if (i > 0 and math.isfinite(sma_f_s[i - 1])) else sma_f_i
        sma_s_i = float(sma_s_s[i]) if math.isfinite(sma_s_s[i]) else None
        sma_sp1_i = float(sma_s_s[i - 1]) if (i > 0 and math.isfinite(sma_s_s[i - 1])) else sma_s_i
        sma_se_i = sma_s_i if sma_s_i is not None else sma_f_i

        vw_i, vw_p1_i, vw_sd_i = float(vwap_s[i]), (float(vwap_s[i - 1]) if i > 0 else float(vwap_s[i])), float(vw_std_s[i])
        vw_u1_i, vw_d1_i, vw_u2_i, vw_d2_i = vw_i + vw_sd_i, vw_i - vw_sd_i, vw_i + 2.0 * vw_sd_i, vw_i - 2.0 * vw_sd_i
        vw_zr_i = r_half(((ci - vw_i) / vw_sd_i) if vw_sd_i > 0 else 0.0, 1)
        if vw_zr_i == 0:
            vw_zr_i = 0.0
        vw_prv_i = float(vwap_s[i - 4]) if i >= 4 else vw_i
        vw_slp_i = ((vw_i - vw_prv_i) / vw_prv_i) * 100.0 if vw_prv_i > 0 else 0.0

        poc_i = float(poc_arr[i]) if math.isfinite(poc_arr[i]) else None
        vah_i = float(vah_arr[i]) if math.isfinite(vah_arr[i]) else None
        val_i = float(val_arr[i]) if math.isfinite(val_arr[i]) else None
        hi_52_i, lo_52_i = float(hi_52_s[i]), float(lo_52_s[i])
        hi_52_sr_i = conf_h52_p if (conf_h52_p is not None and ci > conf_h52_p) else hi_52_i
        lo_52_sr_i = conf_l52_p if (conf_l52_p is not None and ci < conf_l52_p) else lo_52_i
        pos_52_i = max(0.0, min(100.0, ((ci - lo_52_i) / (hi_52_i - lo_52_i)) * 100.0)) if hi_52_i > lo_52_i else 50.0

        abv_vw, abv_f, abv_s, abv_pc = ci >= vw_i, (sma_f_i is not None and ci > sma_f_i), (sma_se_i is not None and ci > sma_se_i), (poc_i is not None and ci >= poc_i)
        lv_p = (vw_u2_i, vah_i, vw_u1_i, poc_i, vw_i, sma_f_i, sma_s_i, val_i, vw_d1_i, vw_d2_i, hi_52_sr_i, lo_52_sr_i)
        lv_p1 = (vw_u2_i, vah_i, vw_u1_i, poc_i, vw_p1_i, sma_fp1_i, sma_sp1_i, val_i, vw_d1_i, vw_d2_i, hi_52_sr_i, lo_52_sr_i)

        n_abv = n_blw = 0; w_abv = w_blw = 0.0
        nr_res_d, nr_res_nm, nr_res_sn = 1e10, "Yok", ""
        nr_sup_d, nr_sup_nm, nr_sup_sn = 1e10, "Yok", ""
        cls_str_d, cls_str_p = 1e10, None
        fb_hit = fb_fast = False; fb_sn = ""; fb_p = None; fb_w = -1.0
        fs_hit = fs_fast = False; fs_sn = ""; fs_p = None; fs_w = -1.0
        w2_dir = 0; w2_sn = ""; w2_p = None; w2_w = -1.0
        swp_b_hit = False; swp_b_sn = ""; swp_b_p = None; swp_b_d = 1e10; swp_bw = -1.0
        swp_s_hit = False; swp_s_sn = ""; swp_s_p = None; swp_s_d = 1e10; swp_sw = -1.0
        pb_hit = False; pb_sn = ""; pb_p = None; pb_w = -1.0

        for idx_l in range(12):
            p = lv_p[idx_l]
            if p is None or not math.isfinite(p):
                continue
            p1, nm, sn, w = lv_p1[idx_l], lv_n[idx_l], lv_sn[idx_l], lv_w[idx_l]
            is_str, is_str_sr = idx_l in (1, 3, 4, 5, 6, 7), (idx_l in (1, 3, 4, 5, 6, 7, 10, 11))
            df_pct = (abs(ci - p) / max(ci, 1e-9)) * 100.0
            if is_str_sr and df_pct < cls_str_d:
                cls_str_d, cls_str_p = df_pct, p
            if is_str_sr and base_bull_swp and lo_i < p and ci > p and (w > swp_bw or (w == swp_bw and df_pct < swp_b_d)):
                swp_b_hit, swp_b_sn, swp_b_p, swp_b_d, swp_bw = True, sn, p, df_pct, w
            if is_str_sr and base_bear_swp and hi_i > p and ci < p and (w > swp_sw or (w == swp_sw and df_pct < swp_s_d)):
                swp_s_hit, swp_s_sn, swp_s_p, swp_s_d, swp_sw = True, sn, p, df_pct, w
            if idx_l in (1, 4, 5) and abv_f and abv_s and ci > p and lo_i <= p + touch_tol_i * 1.15 and conf_is_green and clv_i >= 0.65 and ((not hv_i) or rv_i >= 1.3 or conf_pp) and (pb_p is None or w > pb_w):
                pb_hit, pb_sn, pb_p, pb_w = True, sn, p, w
            if ci >= p:
                n_abv += 1; w_abv += w
                if p < ci and is_str_sr and df_pct < nr_sup_d:
                    nr_sup_d, nr_sup_nm, nr_sup_sn = df_pct, nm, sn
            else:
                n_blw += 1; w_blw += w
                if is_str_sr and df_pct < nr_res_d:
                    nr_res_d, nr_res_nm, nr_res_sn = df_pct, nm, sn
            if is_str:
                ff_b, fb_r = _fresh_fast(p, True), _fresh_brk(p, p1, True)
                fb = ff_b or (fb_r and (idx_l != 3 or (not hv_i) or rv_i >= 1.2 or conf_pp))
                ff_s = _fresh_fast(p, False); fs = ff_s or _fresh_brk(p, p1, False)
                if fb and (fb_p is None or p > fb_p + touch_tol_i * 0.2 or (abs(p - fb_p) <= touch_tol_i * 0.2 and w > fb_w)):
                    fb_hit, fb_fast, fb_sn, fb_p, fb_w = True, ff_b, sn, p, w
                if fs and (fs_p is None or p < fs_p - touch_tol_i * 0.2 or (abs(p - fs_p) <= touch_tol_i * 0.2 and w > fs_w)):
                    fs_hit, fs_fast, fs_sn, fs_p, fs_w = True, ff_s, sn, p, w
                wd = _wait_brk(p, p1)
                if wd == 1 and (w2_dir != 1 or w2_p is None or p > w2_p + touch_tol_i * 0.2 or (abs(p - w2_p) <= touch_tol_i * 0.2 and w > w2_w)):
                    w2_dir, w2_sn, w2_p, w2_w = 1, sn, p, w
                elif wd == -1 and w2_dir != 1 and (w2_p is None or p < w2_p - touch_tol_i * 0.2 or (abs(p - w2_p) <= touch_tol_i * 0.2 and w > w2_w)):
                    w2_dir, w2_sn, w2_p, w2_w = -1, sn, p, w

        h52_fr, l52_fr = ci >= hi_52_i * 0.98, ci <= lo_52_i * 1.02
        if h52_fr and (h52_sig_fast or h52_sig_2c) and h52_brk_lvl is not None and ci >= h52_brk_lvl:
            fb_hit, fb_fast, fb_sn, fb_p, fb_w = True, (h52_sig_fast and conf_accum), "52H↑", h52_brk_lvl, 3.2
        elif h52_fr and h52_wait_lvl is not None and ci >= h52_wait_lvl:
            w2_dir, w2_sn, w2_p, w2_w = 1, "52H↑", h52_wait_lvl, 3.2
        if l52_fr and (l52_sig_fast or l52_sig_2c) and l52_brk_lvl is not None and ci <= l52_brk_lvl:
            fs_hit, fs_fast, fs_sn, fs_p, fs_w = True, (l52_sig_fast and conf_dist), "52H↓", l52_brk_lvl, 3.2
        elif l52_fr and l52_wait_lvl is not None and ci <= l52_wait_lvl and w2_dir != 1:
            w2_dir, w2_sn, w2_p, w2_w = -1, "52H↓", l52_wait_lvl, 3.2

        cl_tol_i = min(max(atr_i * 0.90, ci * 0.008), ci * 0.025)
        cl_has, cl_lo, cl_hi, cl_lo_nm, cl_hi_nm = f_cluster(ci, cl_tol_i, poc_i, vw_i, vah_i, val_i, sma_f_i, sma_s_i, hi_52_sr_i, lo_52_sr_i, sma_sn_f, sma_sn_s)
        cl_inside = cl_has and (cl_lo is not None) and (cl_hi is not None) and (cl_lo <= ci <= cl_hi)
        valid_bull_swp, valid_bear_swp = base_bull_swp and (swp_b_hit or vw_zr_i <= -1.5), base_bear_swp and (swp_s_hit or vw_zr_i >= 1.5)

        idx_reg_i = int(idx_reg_arr[i]); eff_idx_reg_i = dxy_corr * idx_reg_i
        mkt_on, mkt_b200_i, dist_days_i = (not eff_idx_dxy), float(idx_bss_arr[i]), int(idx_dcnt_arr[i])
        mkt_deep_i = mkt_on and ((mkt_b200_i <= -8.0 and eff_idx_reg_i <= -1) or mkt_b200_i <= -15.0)
        mkt_shallow_i = mkt_on and (mkt_b200_i < 0.0) and (not mkt_deep_i)
        dist_warn_i, dist_lock_i = (mkt_on and is_tf_d and (4 <= dist_days_i < 6)), (mkt_on and is_tf_d and (dist_days_i >= 6))
        mkt_hard_lock_i, mkt_soft_lock_i = (mkt_deep_i or dist_lock_i), (mkt_shallow_i and (not (mkt_deep_i or dist_lock_i)))

        vix_i = float(vix_arr[i]) if math.isfinite(vix_arr[i]) else None
        if i == ev_idx and is_last_bar_open and vix_live_val is not None:
            vix_i = max(vix_i, vix_live_val) if vix_i is not None else vix_live_val
        vix_high_i, vix_panic_i = (vix_apply and (vix_i is not None) and (vix_i >= 25.0)), (vix_apply and (vix_i is not None) and (vix_i >= 32.0))

        sym_b_ch = ((ci - float(c[i - 1])) / float(c[i - 1])) * 100.0 if i > 0 and c[i - 1] != 0 else None
        sym_rs_ch = ((ci - float(c[i - rs_len])) / float(c[i - rs_len])) * 100.0 if i >= rs_len and c[i - rs_len] != 0 else sym_b_ch
        sym_rs_m = ((ci - float(c[i - rs_mid_len])) / float(c[i - rs_mid_len])) * 100.0 if i >= rs_mid_len and c[i - rs_mid_len] != 0 else None
        idx_b_ch = float(idx_bch_arr[i]) if math.isfinite(idx_bch_arr[i]) else None
        idx_m_ch = float(idx_mch_arr[i]) if math.isfinite(idx_mch_arr[i]) else None
        idx_c_i = float(idx_c_arr[i]) if math.isfinite(idx_c_arr[i]) else None
        fx_i = float(rs_fx_arr[i])
        fx_s = (float(rs_fx_arr[i - rs_len]) / fx_i) if (i >= rs_len and fx_i > 0) else 1.0
        fx_m = (float(rs_fx_arr[i - rs_mid_len]) / fx_i) if (i >= rs_mid_len and fx_i > 0) else 1.0
        idx_rs_ch = (((idx_c_i * fx_s - float(idx_c_arr[i - rs_len])) / float(idx_c_arr[i - rs_len])) * 100.0) if ((not is_self_btc) and i >= rs_len and idx_c_i is not None and math.isfinite(idx_c_arr[i - rs_len]) and idx_c_arr[i - rs_len] != 0) else None
        idx_rs_m = (((idx_c_i * fx_m - float(idx_c_arr[i - rs_mid_len])) / float(idx_c_arr[i - rs_mid_len])) * 100.0) if ((not is_self_btc) and i >= rs_mid_len and idx_c_i is not None and math.isfinite(idx_c_arr[i - rs_mid_len]) and idx_c_arr[i - rs_mid_len] != 0) else None
        eff_rs_d = (sym_rs_ch - idx_rs_ch) if (sym_rs_ch is not None and idx_rs_ch is not None) else ((sym_b_ch - idx_b_ch) if (sym_b_ch is not None and idx_b_ch is not None) else None)
        mid_rs_d = (sym_rs_m - idx_rs_m) if (sym_rs_m is not None and idx_rs_m is not None) else None
        rs_comp_i = (eff_rs_d * 0.50 + mid_rs_d * 0.50) if (eff_rs_d is not None and mid_rs_d is not None) else eff_rs_d
        rs_new_hi_i = math.isfinite(rs_ratio_arr[i]) and math.isfinite(rs_hi_arr[i]) and rs_hi_arr[i] > 0 and rs_ratio_arr[i] >= rs_hi_arr[i] * 0.98

        rs_thr = 1.5 if idx_rs_ch is not None else 0.2
        idx_ok = (not is_self_btc) and ((idx_b_ch is not None) or (idx_m_ch is not None))
        idx_reg_pos, idx_reg_neg, idx_reg_br = (dxy_corr != 0 and eff_idx_reg_i >= 1), (dxy_corr != 0 and eff_idx_reg_i <= -1), (dxy_corr != 0 and eff_idx_reg_i <= -2)
        idx_12_neg = dxy_corr != 0 and (idx_m_ch is not None) and (idx_m_ch > 0 if dxy_corr == -1 else idx_m_ch < 0)
        is_rs_lead = False if is_self_btc else ((sym_rs_ch is not None and sym_rs_ch >= 2.0 and (sym_rs_m is None or sym_rs_m >= 0.0)) if eff_idx_dxy else (rs_comp_i is not None and rs_comp_i >= rs_thr and (eff_rs_d is None or eff_rs_d > 0.0)))
        is_rs_cool = (not is_self_btc) and (not eff_idx_dxy) and (not is_rs_lead) and (rs_comp_i is not None) and (rs_comp_i >= rs_thr) and (eff_rs_d is not None) and (eff_rs_d <= 0.0)
        is_rs_weak = False if is_self_btc else ((sym_rs_ch is not None and sym_rs_ch <= -2.0 and (sym_rs_m is None or sym_rs_m <= 0.0)) if eff_idx_dxy else (rs_comp_i is not None and rs_comp_i <= -rs_thr and (eff_rs_d is None or eff_rs_d < 0.0)))
        idx_headw = idx_ok and dxy_corr != 0 and (idx_reg_br or ((not is_rs_lead) and (idx_reg_neg or idx_12_neg or is_rs_weak)))
        idx_crash_b = idx_ok and dxy_corr != 0 and idx_reg_br and (not (is_rs_lead and (conf_accum or valid_bull_swp)))

        near_str_cl_i = (cls_str_p is not None) and ((lo_i <= cls_str_p <= hi_i) or cls_str_d <= 1.5 or abs(ci - cls_str_p) <= touch_tol_i)
        bull_win, bear_win = ((not cl_inside) and fb_hit and ((not fs_hit) or fb_w >= fs_w)), ((not cl_inside) and fs_hit and ((not fb_hit) or fs_w > fb_w))
        bp_i = int(r_half(max(0.0, min(100.0, float(buy_pct_s[i]))), 0)) if (hv_i and math.isfinite(buy_pct_s[i])) else 50
        is_overext = nr_sup_d < 1e9 and nr_sup_d > max_entry_d_i and (not near_str_cl_i) and abv_vw and abv_f
        z_ext, z_prem, z_dip, z_disc = vw_zr_i >= 2.0, (1.0 <= vw_zr_i < 2.0), vw_zr_i <= -2.0, (-2.0 < vw_zr_i < -0.3)
        mw_i, mm_i = int(mtf_w_arr[i]), int(mtf_m_arr[i])
        mtf_ok, mtf_bear, vol_dead = (mw_i >= 1 and mm_i >= 1), (mw_i <= -1 and mm_i <= -1), (hv_i and rv_i < 0.85 and (not conf_pp))
        vcp_valid = bool(vcp_raw_s[i]) and abv_f and abv_s and (not is_overext) and (not z_dip) and (not z_ext) and (not mtf_bear) and (not bear_win) and (not conf_dist) and (sma_f_i is not None and (ci - sma_f_i) <= atr_i * 2.5)

        p_mak = (10 if mm_i >= 2 else 6 if mm_i == 1 else 3 if mm_i == 0 else 1 if mm_i == -1 else 0) + (10 if mw_i >= 2 else 6 if mw_i == 1 else 3 if mw_i == 0 else 1 if mw_i == -1 else 0) + (9 if abv_s else 0) + (6 if abv_f else 0)
        p_yap = ((10.0 if vw_slp_i >= 0 else 7.0) if abv_vw else 2.0) + (8.0 if abv_pc else 1.0) + ((w_abv / (w_abv + w_blw)) * 7.0 if (w_abv + w_blw) > 0 else 3.5) + (pos_52_i / 100.0) * 5.0
        p_aki = min(25.0, (10.0 if bp_i >= 58 else 7.5 if bp_i >= 52 else 4.5 if bp_i >= 46 else 1.0) + (10.0 if (valid_bull_swp or conf_accum) else (0.0 if (valid_bear_swp or conf_dist) else ((3.5 if vol_dead else 7.0) if conf_is_green else 3.0))) + ((4.0 if fb_fast else 3.0) if bull_win else (0.0 if bear_win else 2.0)) + (4.0 if ((bull_win or pb_hit) and vcp_valid) else 0.0))
        p_rs = 5.0 if not idx_ok else ((10.0 if (idx_reg_pos or rs_new_hi_i) else 7.0) if is_rs_lead else ((0.0 if idx_reg_br else 2.0) if idx_headw else (7.0 if idx_reg_pos else 5.0)))
        skor = int(r_half(max(0.0, min(100.0, p_mak + p_yap + p_aki + p_rs)), 0))

        valid_pb = (not cl_inside) and pb_hit and (not bull_win) and (not bear_win) and (not valid_bear_swp) and (not conf_dist) and abv_f and abv_s and mw_i >= 0 and mm_i >= 0 and skor >= 65
        has_bull_onay = (not cl_inside) and (bull_win or valid_bull_swp or valid_pb) and (not bear_win) and (not valid_bear_swp)
        has_bear_onay = (not cl_inside) and (bear_win or valid_bear_swp) and (not bull_win) and (not valid_bull_swp)
        wait_only = (cl_inside or w2_dir != 0) and (not has_bull_onay) and (not has_bear_onay) and (not conf_dist)
        bear_regime, leader_ovr = (mtf_bear or skor < 45), (skor >= 80 and is_rs_lead and mtf_ok and abv_f and abv_s)

        avg_t_i = float(turn_s[i]) if math.isfinite(turn_s[i]) else float(np.mean((c * v)[:i + 1]))
        day_turn_i = (avg_t_i * usd_rate / liq_tf_mult) if (hv_i and usd_rate is not None and avg_t_i > 0) else None
        is_illiq_i = min_liq_ef > 0.0 and hv_i and (day_turn_i is not None) and (day_turn_i < min_liq_ef * 1e6)
        er_lock_i = (mkt not in ("CRYPTO", "ETF")) and (earn_days is not None) and (0 <= earn_days <= er_lock_lim) and (i == ev_idx)
        stale_i = is_stale and (i == ev_idx)

        wall_thr_i = max(2.5 if is_tf_m else (1.5 if is_tf_w else 0.8), min(8.0 if is_tf_m else (5.0 if is_tf_w else 3.5), atr_pct_i * 0.85))
        clr_thr_i = max(6.0 if is_tf_m else (4.0 if is_tf_w else 2.5), min(18.0 if is_tf_m else (12.0 if is_tf_w else 9.0), atr_pct_i * 2.20))
        atr_risk_def_i = max(0.8, min(atr_pct_i * 1.8, base_risk_cap))
        sup_buf_i = min(atr_pct_i * 0.35, 1.5)
        risk_pct_i = max(nr_sup_d + sup_buf_i, atr_pct_i * 1.25) if (nr_sup_d < 1e9 and nr_sup_d <= atr_pct_i * 1.7) else atr_risk_def_i
        rr_val_i = (nr_res_d / max(risk_pct_i, 0.5)) if nr_res_d < 1e9 else 99.0
        rr_ok_st, rr_bad = (rr_val_i >= 1.8), (nr_res_d < 1e9 and rr_val_i < 1.5)
        vol_ok, bear_vol_ok = ((not hv_i) or rv_i >= 0.90 or conf_pp), ((not hv_i) or rv_i >= 1.00)
        g_ok, r_ok = (conf_is_green or valid_bull_swp or conf_accum), (conf_is_red or valid_bear_swp or conf_dist)
        res_w, sup_w, clr_u5, clr_d5 = (nr_res_d <= wall_thr_i), (nr_sup_d <= wall_thr_i), (nr_res_d >= clr_thr_i), (nr_sup_d >= clr_thr_i)
        core_bear_brk = bear_win and (fs_sn in ("VWAP", "POC", sma_sn_s, "52H↓", "VAL"))
        sma50_only_brk = bear_win and (fs_sn == sma_sn_f) and (not conf_dist) and (not valid_bear_swp)
        soft_sma_dip, soft_sup_hold = (sma50_only_brk and (not bear_vol_ok) and mtf_ok and skor >= 55), (sma50_only_brk and sup_w)
        hard_sell_trig = conf_dist or valid_bear_swp or (core_bear_brk and (bear_vol_ok or skor < 55)) or (sma50_only_brk and bear_vol_ok and not sup_w)
        is_52h_lead = bull_win and fb_sn == "52H↑" and (not has_bear_onay) and g_ok and (not conf_dist) and abv_vw and abv_f and abv_s and mtf_ok and skor >= 72 and (not is_overext) and (not rr_bad) and vw_zr_i < 3.0
        mid_rally_ok = (not abv_s) and abv_f and (abv_vw or abv_pc) and (conf_accum or valid_bull_swp) and mw_i >= 0 and mm_i >= -1 and skor >= 55 and rr_val_i >= 1.5 and (not res_w) and (not is_overext)
        rvol_r_i = r_half(rv_i, 1)
          def _buy_gate(tgt, is_dip):
            if stale_i: return "Bayat Veri ⚠"
            if is_illiq_i: return "Sığ Tahta · İzle"
            if er_lock_i: return "Bilanço · İzle ⚠"
            if vol_dead: return "Zayıf Hacim · İzle"
            if mkt_hard_lock_i or (mkt_soft_lock_i and not leader_ovr) or ((not is_dip) and idx_crash_b): return "Piyasa Kilitli"
            if is_dip: return "Dip · Temkinli ⚠" if (idx_reg_br or vix_panic_i or mkt_soft_lock_i) else "Dip Dönüş · Pilot"
            return "Temkinli Al ⚠" if (idx_headw or vix_panic_i or dist_warn_i or mkt_soft_lock_i) else tgt

        def _sell_gate(sc_thr, in_prem):
            if stale_i: return "Bayat Veri ⚠"
            if soft_sma_dip: return "Düzeltme · İzle"
            if soft_sup_hold: return "Destek İzle"
            if in_prem: return "Satış Başladı" if (bear_win and (hard_sell_trig or not sup_w)) else "Kâr Al ⚠"
            if hard_sell_trig or ((not sup_w) and (bear_vol_ok or skor < 55)):
                return "Güçlü Satış" if (clr_d5 and vol_ok and skor <= sc_thr and bp_i <= 46) else "Satış Başladı"
            if skor <= 32: return "Piyasa Kilitli" if mkt_hard_lock_i else "Nakitte Kal"
            return "Düzeltme · İzle" if (mtf_ok and skor >= 55) else "Destek İzle"

        k_now = "Denge · Bekle"
        if stale_i:
            k_now = "Bayat Veri ⚠"
        elif z_ext:
            if conf_dist or valid_bear_swp or has_bear_onay or (conf_is_red and ((not hv_i) or rvol_r_i >= 1.5)): k_now = "Kâr Al ⚠"
            elif is_52h_lead: k_now = _buy_gate("Güçlü Alım" if (fb_fast and is_rs_lead and vol_ok) else "Alım Başladı", False)
            else: k_now = "Aşırı Primli · Tut"
        elif wait_only:
            if cl_inside: k_now = ("Piyasa Kilitli" if (mkt_hard_lock_i or mkt_soft_lock_i) else "Nakitte Kal") if (skor <= 35 and not abv_s) else "Onay Bekle"
            elif w2_dir == 1 and bear_regime: k_now = ("Piyasa Kilitli" if (mkt_hard_lock_i or mkt_soft_lock_i) else "Nakitte Kal") if skor <= 35 else "Tepki · İzle"
            elif w2_dir == -1 and skor <= 35: k_now = "Piyasa Kilitli" if (mkt_hard_lock_i or mkt_soft_lock_i) else "Nakitte Kal"
            elif w2_dir == 1 and res_w and skor >= 60: k_now = "Direnç · Bekle"
            elif w2_dir == 1 and skor >= 70 and abv_s and mtf_ok and (not res_w): k_now = "Trend Güçlü · Tut"
            else: k_now = "Onay Bekle"
        elif z_prem:
            if (has_bear_onay or (conf_dist and not has_bull_onay)) and not conf_absrb_bull: k_now = _sell_gate(44, True)
            elif conf_is_red: k_now = "Düzeltme · İzle"
            elif is_52h_lead: k_now = "Direnç · Bekle" if res_w else _buy_gate("Güçlü Alım" if (fb_fast and is_rs_lead and vol_ok) else "Alım Başladı", False)
            elif (vw_zr_i <= 1.6 or valid_pb) and has_bull_onay and g_ok and skor >= 68 and abv_vw and abv_f and abv_s and mtf_ok:
                k_now = "Direnç · Bekle" if (res_w or rr_bad) else ("Uzamış · Bekle" if is_overext else _buy_gate("Güçlü Alım" if (fb_fast and is_rs_lead and clr_u5 and rr_ok_st) else "Alım Başladı", False))
            elif res_w and skor >= 65: k_now = "Direnç · Bekle"
            elif skor >= 68 and abv_s and mtf_ok: k_now = "Trend Güçlü · Tut"
        elif z_dip:
            if (valid_bull_swp or (has_bull_onay and conf_accum) or (conf_accum and val_i is not None and ci <= val_i)) and g_ok:
                k_now = "Direnç · Bekle" if (res_w or rr_bad) else ("Uzamış · Bekle" if is_overext else _buy_gate("Dip Dönüş · Pilot", True))
            elif (has_bear_onay or (conf_dist and not has_bull_onay)) and r_ok and not conf_absrb_bull: k_now = _sell_gate(38, False)
            elif conf_absrb_bull or (sup_w and g_ok and (rv_i >= 1.2 or skor > 35)): k_now = "Destek İzle"
            else: k_now = ("Piyasa Kilitli" if (mkt_hard_lock_i or mkt_soft_lock_i) else "Nakitte Kal") if skor <= 35 else "Destek İzle"
        elif z_disc:
            if (has_bear_onay or (conf_dist and not has_bull_onay)) and r_ok and not conf_absrb_bull: k_now = _sell_gate(40, False)
            elif has_bull_onay and g_ok:
                if res_w or rr_bad: k_now = "Direnç · Bekle"
                elif is_overext: k_now = "Uzamış · Bekle"
                elif mtf_bear: k_now = "Tepki · İzle"
                elif (abv_f or abv_s) and (conf_accum or valid_bull_swp) and mw_i >= 0 and mm_i >= -1 and skor >= 55 and rr_val_i >= 1.5: k_now = _buy_gate("Temkinli Al ⚠", False)
                else: k_now = "Tepki · İzle"
            elif mkt_hard_lock_i and skor < 50 and (not abv_s): k_now = "Piyasa Kilitli"
            elif skor <= 35 and (not abv_s): k_now = "Piyasa Kilitli" if (mkt_hard_lock_i or mkt_soft_lock_i) else "Nakitte Kal"
            elif sup_w or conf_absrb_bull: k_now = "Destek İzle"
        else:
            if (has_bear_onay or (conf_dist and not has_bull_onay)) and r_ok and not conf_absrb_bull: k_now = _sell_gate(44, False)
            elif has_bull_onay and g_ok:
                if res_w or rr_bad: k_now = "Direnç · Bekle"
                elif is_overext: k_now = "Trend Güçlü · Tut" if (skor >= 70 and abv_f and abv_s) else "Uzamış · Bekle"
                elif mtf_bear: k_now = "Tepki · İzle"
                elif skor >= 72 and abv_vw and abv_f and abv_s and mtf_ok and clr_u5 and rr_ok_st: k_now = _buy_gate("Güçlü Alım", False)
                elif skor >= 58 and abv_vw and abv_f and abv_s and mw_i >= 0 and mm_i >= -1: k_now = _buy_gate("Alım Başladı", False)
                elif mid_rally_ok: k_now = _buy_gate("Temkinli Al ⚠", False)
                elif skor >= 68 and abv_s: k_now = "Trend Güçlü · Tut"
                else: k_now = "Tepki · İzle"
            elif skor >= 70 and abv_s and mtf_ok: k_now = "Düzeltme · İzle" if conf_is_red else ("Direnç · Bekle" if res_w else "Trend Güçlü · Tut")
            elif mkt_hard_lock_i and skor < 50 and (not abv_s): k_now = "Piyasa Kilitli"
            elif skor <= 35 and (not abv_s): k_now = "Piyasa Kilitli" if (mkt_hard_lock_i or mkt_soft_lock_i) else "Nakitte Kal"
            elif sup_w or conf_absrb_bull: k_now = "Destek İzle"

        k_eff = k_now
        if pyr_on and (i == pyr_last_bar + 1) and (pyr_brk is not None) and (ci < pyr_brk) and conf_is_red:
            k_eff = "Sahte Kırılım · İptal ⚠"
            pyr_on = pyr_done = False; pyr_brk = brk_lvl_saved = None
        elif k_now in BUY_DECISIONS:
            is_std_buy = k_now in ("Güçlü Alım", "Alım Başladı")
            can_pyr = pyr_on and (not pyr_done) and is_std_buy and (2 <= i - pyr_bar <= pyr_max_b) and (fb_p is not None) and (pyr_lvl is not None) and (fb_p > pyr_lvl * 1.015) and (ci > pyr_px * 1.02) and (fb_sn in ("VAH", "52H↑", sma_sn_s, "VWAP", "POC")) and (not dist_warn_i) and (not vix_high_i) and (not mkt_soft_lock_i)
            if can_pyr:
                k_eff = "+Ekle · 2. Kademe"; pyr_done = True; pyr_last_bar = i; pyr_brk = fb_p; brk_lvl_saved = fb_p
            else:
                pyr_on = True; pyr_done = False; pyr_bar = i; pyr_last_bar = i; pyr_px = ci
                ref_b = fb_p if fb_p is not None else (pb_p if valid_pb else swp_b_p)
                pyr_lvl = ref_b if ref_b is not None else ci; pyr_brk = ref_b; brk_lvl_saved = ref_b
        else:
            brk_lvl_saved = None
            if pyr_on and (k_now in ("Satış Başladı", "Güçlü Satış", "Nakitte Kal", "Piyasa Kilitli", "Kâr Al ⚠") or (not abv_s) or (i - pyr_bar > pyr_max_b)):
                pyr_on = pyr_done = False; pyr_brk = None
        k_cls = k_eff

        if i == ev_idx:
            last_st = {
                "ci": ci, "oi": oi, "hv": hv_i, "rv": rv_i, "rvol_r": rvol_r_i, "clv": clv_i,
                "div_sh": div_sh_i, "pp": conf_pp, "atr_pct": atr_pct_i, "touch_tol": touch_tol_i,
                "cl_tol": cl_tol_i, "max_entry_d": max_entry_d_i, "wall_thr": wall_thr_i,
                "atr_risk_def": atr_risk_def_i, "sup_buf": sup_buf_i, "risk_pct": risk_pct_i,
                "poc": poc_i, "vah": vah_i, "val": val_i, "vw_slp": vw_slp_i,
                "cl_has": cl_has, "cl_lo": cl_lo, "cl_hi": cl_hi, "cl_lo_nm": cl_lo_nm, "cl_hi_nm": cl_hi_nm,
                "cl_inside": cl_inside, "bull_win": bull_win, "bear_win": bear_win,
                "fb_fast": fb_fast, "fb_sn": fb_sn, "fb_p": fb_p, "fs_fast": fs_fast, "fs_sn": fs_sn, "fs_p": fs_p,
                "valid_bull_swp": valid_bull_swp, "valid_bear_swp": valid_bear_swp, "swp_b_sn": swp_b_sn, "swp_s_sn": swp_s_sn,
                "valid_pb": valid_pb, "pb_sn": pb_sn, "conf_dist": conf_dist, "has_bull_onay": has_bull_onay,
                "conf_accum": conf_accum, "conf_absrb": conf_absrb,
                "w2_dir": w2_dir, "w2_sn": w2_sn, "w2_p": w2_p, "bear_regime": bear_regime,
                "nr_res_d": nr_res_d, "near_str_cl": near_str_cl_i, "abv_vw": abv_vw, "abv_s": abv_s,
                "bp_i": bp_i, "has_flow": hv_i and math.isfinite(buy_pct_s[i]),
                "mw": mw_i, "mm": mm_i, "skor": skor, "vcp_valid": vcp_valid,
                "day_turn": day_turn_i, "is_illiq": is_illiq_i,
                "mkt_on": mkt_on, "mkt_deep": mkt_deep_i, "mkt_shallow": mkt_shallow_i,
                "mkt_hard_lock": mkt_hard_lock_i, "mkt_soft_lock": mkt_soft_lock_i,
                "dist_warn": dist_warn_i, "dist_days": dist_days_i, "eff_idx_reg": eff_idx_reg_i,
                "vix_c": vix_i, "vix_high": vix_high_i, "vix_panic": vix_panic_i,
                "sym_rs_ch": sym_rs_ch, "rs_comp": rs_comp_i, "is_rs_lead": is_rs_lead, "rs_new_hi": rs_new_hi_i,
                "is_rs_cool": is_rs_cool, "is_rs_weak": is_rs_weak, "idx_b_ch": idx_b_ch, "idx_m_ch": idx_m_ch,
            }
    if last_st is None:
        return None

    st = last_st
    disp_c, div_live = live_c, float(div[-1])
    is_ex_div_live, div_shld_live = div_live > 0.0, bool(div_shld_arr[-1])
    live_px_eff = (live_c + div_live) if is_ex_div_live else live_c
    live_chg_pct = ((live_px_eff - confirm_c) / confirm_c) * 100.0 if (confirm_c and confirm_c > 0) else 0.0
    live_brake_thr = 3.0 if is_tf_m else (2.5 if is_tf_w else 1.5)
    clv_now = float(clv_s[-1])
    live_red_brake = is_last_bar_open and ((live_chg_pct <= -live_brake_thr) or ((not div_shld_live) and live_c < live_o and clv_now <= 0.30 and confirm_c is not None and live_px_eff < confirm_c))

    k_lbl = "Bayat Veri ⚠" if is_stale else (k_cls if k_cls != "-" else "Denge · Bekle")
    gap_up_thr = max(3.5, min(7.5, st["atr_pct"])) if is_tf_m else (max(2.5, min(5.5, st["atr_pct"])) if is_tf_w else max(1.8, min(3.5, st["atr_pct"])))
    res_px_lvl = st["ci"] * (1.0 + st["nr_res_d"] / 100.0) if st["nr_res_d"] < 1e9 else None
    live_res_d = ((res_px_lvl - live_px_eff) / live_px_eff) * 100.0 if (res_px_lvl is not None and live_px_eff > 0) else 1e10
    live_rr = (live_res_d / max(st["risk_pct"], 0.5)) if res_px_lvl is not None else 99.0
    open_fade_pct = ((live_o - live_c) / live_o) * 100.0 if live_o > 0 else 0.0
    trap_fade_thr = max(1.0, st["atr_pct"] * 0.45)
    is_buy_lbl = k_lbl in BUY_DECISIONS
    live_brk_fail = is_last_bar_open and is_buy_lbl and (brk_lvl_saved is not None) and (live_px_eff < brk_lvl_saved)
    live_bull_trp = is_last_bar_open and (not div_shld_live) and (confirm_c is not None) and live_o > confirm_c and live_c < live_o and clv_now <= 0.35 and open_fade_pct >= trap_fade_thr
    live_gap_up = is_last_bar_open and (live_chg_pct >= gap_up_thr or (live_chg_pct >= 0.8 and res_px_lvl is not None and live_rr < 1.5))
    live_res_wall = is_last_bar_open and (not live_gap_up) and live_chg_pct > 0.0 and (res_px_lvl is not None) and live_res_d <= st["wall_thr"]
    live_blk_buy = is_buy_lbl and (live_brk_fail or live_bull_trp or live_red_brake or live_gap_up or live_res_wall or earn_risk)

    k_note = ""
    if is_buy_lbl:
        if live_brk_fail: k_note = "Seviye Altı ⚠"
        elif earn_risk: k_note = "Bilanço ⚠"
        elif live_bull_trp or live_red_brake: k_note = "Tuzak · Bekle ⚠"
        elif live_gap_up: k_note = "Gap Uzadı ⚠"
        elif live_res_wall: k_note = "Direnç ⚠"
        elif is_crp and (not is_tf_d): k_note = "1G'ye Bak ⚠"

    sma_f_l = float(sma_f_s[-1]) if math.isfinite(sma_f_s[-1]) else None
    sma_s_l = float(sma_s_s[-1]) if math.isfinite(sma_s_s[-1]) else None
    vw_l, vs_l = float(vwap_s[-1]), float(vw_std_s[-1])
    vw_u1_l, vw_d1_l, vw_u2_l, vw_d2_l = vw_l + vs_l, vw_l - vs_l, vw_l + 2.0 * vs_l, vw_l - 2.0 * vs_l
    hi52_l, lo52_l = float(hi_52_s[-1]), float(lo_52_s[-1])
    hi52_p1_l, lo52_p1_l = (float(hi_52_s[-2]) if n >= 2 else hi52_l), (float(lo_52_s[-2]) if n >= 2 else lo52_l)
    disp_h52_sr, disp_l52_sr = (hi52_p1_l if disp_c > hi52_p1_l else hi52_l), (lo52_p1_l if disp_c < lo52_p1_l else lo52_l)

    d_sma50 = ((disp_c - sma_f_l) / sma_f_l) * 100.0 if (sma_f_l and sma_f_l > 0) else None
    d_sma200 = ((disp_c - sma_s_l) / sma_s_l) * 100.0 if (sma_s_l and sma_s_l > 0) else None
    sym_bar_disp = ((disp_c - float(c[-2])) / float(c[-2])) * 100.0 if n >= 2 and c[-2] != 0 else None
    sym_12m_disp = ((disp_c - float(c[-1 - win_52])) / float(c[-1 - win_52])) * 100.0 if n > win_52 and c[-1 - win_52] != 0 else None
    disp_pos_52 = max(0.0, min(100.0, ((disp_c - lo52_l) / (hi52_l - lo52_l)) * 100.0)) if hi52_l > lo52_l else 50.0
    disp_vw_zr = r_half(((disp_c - vw_l) / vs_l) if vs_l > 0 else 0.0, 1)
    if disp_vw_zr == 0:
        disp_vw_zr = 0.0

    disp_lv = (vw_u2_l, st["vah"], vw_u1_l, st["poc"], vw_l, sma_f_l, sma_s_l, st["val"], vw_d1_l, vw_d2_l, disp_h52_sr, disp_l52_sr)
    d_nabv = d_nblw = 0; d_wabv = d_wblw = 0.0
    d_res_d, d_res_nm, d_res_sn, d_res_p = 1e10, "Yok", "", None
    d_sup_d, d_sup_nm, d_sup_sn, d_sup_p = 1e10, "Yok", "", None
    d_cls_d, d_cls_p, d_cls_sn = 1e10, None, ""
    for idx_l in range(12):
        dp = disp_lv[idx_l]
        if dp is None or not math.isfinite(dp):
            continue
        dw, is_sr = lv_w[idx_l], idx_l in (1, 3, 4, 5, 6, 7, 10, 11)
        ddf = (abs(disp_c - dp) / max(disp_c, 1e-9)) * 100.0
        if is_sr and ddf < d_cls_d:
            d_cls_d, d_cls_p, d_cls_sn = ddf, dp, lv_sn[idx_l]
        if disp_c >= dp:
            d_nabv += 1; d_wabv += dw
            if dp < disp_c and is_sr and ddf < d_sup_d:
                d_sup_d, d_sup_nm, d_sup_sn, d_sup_p = ddf, lv_n[idx_l], lv_sn[idx_l], dp
        else:
            d_nblw += 1; d_wblw += dw
            if is_sr and ddf < d_res_d:
                d_res_d, d_res_nm, d_res_sn, d_res_p = ddf, lv_n[idx_l], lv_sn[idx_l], dp

    cl_l_has, cl_l_lo, cl_l_hi, _, _ = f_cluster(disp_c, st["cl_tol"], st["poc"], vw_l, st["vah"], st["val"], sma_f_l, sma_s_l, disp_h52_sr, disp_l52_sr, sma_sn_f, sma_sn_s)
    cl_live_in = cl_l_has and (cl_l_lo is not None) and (cl_l_hi is not None) and (cl_l_lo <= disp_c <= cl_l_hi)
    near_any_sr = (d_cls_p is not None) and (d_cls_d <= max(1.5, st["wall_thr"]) or abs(disp_c - d_cls_p) <= st["touch_tol"])

    ony_t, ony_c = "Onay Bekle", "n"
    if st["cl_inside"]:
        ony_t, ony_c = "Bölge · Onay Bekle", "t"
    elif st["bull_win"]:
        b_nm = st["cl_hi_nm"] if (st["cl_has"] and st["cl_hi"] is not None and st["ci"] > st["cl_hi"] and st["fb_p"] is not None and st["fb_p"] <= st["cl_hi"] + st["touch_tol"] * 0.25) else st["fb_sn"]
        ony_t, ony_c = b_nm + " Üst" + (" ⚡" if st["fb_fast"] else ""), ("bf" if st["fb_fast"] else "b")
    elif st["bear_win"]:
        s_nm = st["cl_lo_nm"] if (st["cl_has"] and st["cl_lo"] is not None and st["ci"] < st["cl_lo"] and st["fs_p"] is not None and st["fs_p"] >= st["cl_lo"] - st["touch_tol"] * 0.25) else st["fs_sn"]
        ony_t, ony_c = s_nm + " Alt" + (" ⚡" if st["fs_fast"] else ""), ("sf" if st["fs_fast"] else "s")
    elif st["valid_bull_swp"]:
        ony_t, ony_c = (st["swp_b_sn"] or "Dip") + " Süpür↑", "b"
    elif st["valid_bear_swp"]:
        ony_t, ony_c = (st["swp_s_sn"] or "Zirve") + " Süpür↓", "s"
    elif st["valid_pb"]:
        ony_t, ony_c = st["pb_sn"] + " Tepki↑ ⚡", "b"
    elif st["conf_dist"] and (not st["has_bull_onay"]):
        ony_t, ony_c = "Dağıtım · Satış ↓", "s"
    elif st["w2_dir"] == 1 and (not st["bear_regime"]) and (not (is_last_bar_open and st["w2_p"] is not None and live_px_eff < st["w2_p"])):
        w_nm = st["cl_hi_nm"] if (st["cl_has"] and st["cl_hi"] is not None and st["ci"] > st["cl_hi"] and st["w2_p"] is not None and st["w2_p"] <= st["cl_hi"] + st["touch_tol"] * 0.25) else st["w2_sn"]
        ony_t, ony_c = w_nm + " Üst · 2.Gün Bekle", "w"
    elif st["w2_dir"] == -1 and (not (is_last_bar_open and st["w2_p"] is not None and live_px_eff > st["w2_p"])):
        w_nm = st["cl_lo_nm"] if (st["cl_has"] and st["cl_lo"] is not None and st["ci"] < st["cl_lo"] and st["w2_p"] is not None and st["w2_p"] >= st["cl_lo"] - st["touch_tol"] * 0.25) else st["w2_sn"]
        ony_t, ony_c = w_nm + " Alt · 2.Gün Bekle", "w"
    elif cl_live_in:
        ony_t, ony_c = "Bölge · Onay Bekle", "t"
    elif near_any_sr:
        ony_t, ony_c = d_cls_sn + (" Üst · Onay Bekle" if disp_c >= d_cls_p else " Alt · Onay Bekle"), "t"

    bar_up_v = (st["ci"] > st["oi"]) or (st["ci"] == st["oi"] and st["clv"] >= 0.55)
    bar_dn_v = (not st["div_sh"]) and ((st["ci"] < st["oi"]) or (st["ci"] == st["oi"] and st["clv"] <= 0.45))
    if st["valid_bull_swp"]: r_tag, vol_c = "Süpür↑", "g"
    elif st["valid_bear_swp"]: r_tag, vol_c = "Süpür↓", "r"
    elif st["pp"]: r_tag, vol_c = "Cep↑", "g"
    elif st["conf_accum"]: r_tag, vol_c = "Birikim", "g"
    elif st["conf_dist"]: r_tag, vol_c = "Dağıtım", "r"
    elif st["conf_absrb"]: r_tag, vol_c = "Emilim", "a"
    elif st["rvol_r"] >= 0.9:
        r_tag = "Alış" if bar_up_v else ("Satış" if bar_dn_v else "Denge")
        vol_c = "gs" if bar_up_v else ("rs" if bar_dn_v else "n")
    else:
        r_tag, vol_c = ("Zayıf↑" if bar_up_v else "Zayıf↓"), "n"
    vol_t = f"{st['rvol_r']:.1f}x {r_tag}" + ("⚠" if st["is_illiq"] else "") if st["hv"] else "Hacimsiz"
    if not st["hv"]:
        vol_c = "n"

    disp_risk_pct = max(d_sup_d + st["sup_buf"], st["atr_pct"] * 1.25) if (d_sup_d < 1e9 and d_sup_d <= st["atr_pct"] * 1.7) else st["atr_risk_def"]
    rr_tbl = (d_res_d / max(disp_risk_pct, 0.5)) if d_res_d < 1e9 else 99.0
    is_half_pos = k_lbl in ("Temkinli Al ⚠", "Dip Dönüş · Pilot", "Dip · Temkinli ⚠", "+Ekle · 2. Kademe")
    has_macro_cut = st["vix_high"] or st["dist_warn"] or st["mkt_soft_lock"]
    risk_mult = 0.35 if (has_macro_cut and is_half_pos) else (0.50 if (has_macro_cut or is_half_pos) else 1.0)
    eff_risk_r = (CRP_RISK_R if is_crp else RISK_R_PCT) * risk_mult
    pos_cap = 12.0 if risk_mult < 1.0 else 20.0
    pos_w_pct = min(pos_cap, r_half((eff_risk_r / max(disp_risk_pct, 0.8)) * 100.0, 1))
    pw_num = str(int(r_half(pos_w_pct, 0))) if pos_w_pct >= 10 else f"{pos_w_pct:.1f}".rstrip("0").rstrip(".")
    pos_w_s = "Poz -" if (not is_buy_lbl) else ("Girme ⚠" if live_blk_buy else f"Poz %{pw_num}{'⚡' if risk_mult < 1.0 else ''}")

    no_tr_rr = k_lbl in ("Nakitte Kal", "Piyasa Kilitli", "Satış Başladı", "Güçlü Satış", "Kâr Al ⚠", "Sığ Tahta · İzle", "Bilanço · İzle ⚠", "Sahte Kırılım · İptal ⚠", "Bayat Veri ⚠", "Aşırı Primli · Tut")
    rr_c = "neu" if (no_tr_rr or live_blk_buy) else ("g" if (d_res_d >= 1e9 or rr_tbl >= 2.0) else ("amb" if rr_tbl >= 1.5 else "r"))
    rr_s = "Açık" if d_res_d >= 1e9 else ("9.9+R" if rr_tbl >= 9.9 else f"{r_half(rr_tbl, 1):.1f}R")

    idx_bar_d = idx_disp_bch if idx_disp_bch is not None else st["idx_b_ch"]
    idx_12m_d = idx_disp_mch if idx_disp_mch is not None else st["idx_m_ch"]
    idx_200d = st["mkt_on"] and (st["mkt_deep"] or st["mkt_shallow"])
    lock_ic = "⛔" if st["mkt_hard_lock"] else ""
    d_tag = f" D{st['dist_days']}·{idx_ss_tag}{lock_ic}" if (idx_200d and is_tf_d and st["dist_days"] >= 4) else (f" {idx_ss_tag}{lock_ic}" if idx_200d else (f" D{st['dist_days']}{lock_ic}" if (st["mkt_on"] and is_tf_d and st["dist_days"] >= 4) else ""))

    i0_h, i0_v = (f"BTC {tf_tag}" if is_self_btc else f"{idx_name} {tf_tag}"), fmt_pct(sym_bar_disp if is_self_btc else idx_bar_d)
    if is_self_btc: i0_c = "g" if (sym_bar_disp is not None and sym_bar_disp >= 0) else "r"
    elif idx_bar_d is None or dxy_corr == 0: i0_c = "neu"
    else: i0_c = "g" if ((idx_bar_d < 0) if dxy_corr == -1 else (idx_bar_d > 0)) else "r"

    i1_h = f"{'BTC' if is_self_btc else idx_name} 12A{d_tag}"
    i1_v = fmt_pct(sym_12m_disp) if is_self_btc else (f"{fmt_pct(idx_12m_d)} {mtf_icon(st['eff_idx_reg'])}" if idx_12m_d is not None else "-")
    if st["mkt_hard_lock"]: i1_c = "rhi"
    elif st["mkt_soft_lock"]: i1_c = "r"
    elif st["dist_warn"]: i1_c = "amb"
    elif is_self_btc: i1_c = "g" if (sym_12m_disp is not None and sym_12m_disp >= 0) else "r"
    elif idx_12m_d is None or dxy_corr == 0: i1_c = "neu"
    else: i1_c = "g" if st["eff_idx_reg"] >= 1 else ("amb" if st["eff_idx_reg"] == 0 else ("r" if st["eff_idx_reg"] == -1 else "rhi"))

    if is_self_btc: rs_t, rs_c = "BTC Ana Endeks", "neu"
    elif eff_idx_dxy: rs_t, rs_c = f"{'12A' if is_tf_m else '20B'}: {fmt_pct(st['sym_rs_ch'])}", ("neu" if st["sym_rs_ch"] is None else ("g" if st["sym_rs_ch"] >= 0 else "r"))
    elif st["rs_comp"] is None: rs_t, rs_c = "RS: -", "neu"
    elif st["is_rs_lead"]: rs_t, rs_c = f"{'Lider ★ ' if st['rs_new_hi'] else 'Lider '}{fmt_pct(st['rs_comp'])}", ("ghi" if st["rs_new_hi"] else "g")
    elif st["is_rs_cool"]: rs_t, rs_c = f"Soğuyor {fmt_pct(st['rs_comp'])}", "amb"
    elif st["is_rs_weak"]: rs_t, rs_c = f"Zayıf {fmt_pct(st['rs_comp'])}", "r"
    else: rs_t, rs_c = f"Paralel {fmt_pct(st['rs_comp'])}", "neu"

    disp_overext = d_sup_d < 1e9 and d_sup_d > st["max_entry_d"] and (not st["near_str_cl"]) and (disp_c >= vw_l) and (sma_f_l is not None and disp_c > sma_f_l)
    disp_z_ext, disp_z_dip = disp_vw_zr >= 2.0, disp_vw_zr <= -2.0
    kon_t = f"{d_sup_sn}/{d_res_sn}" if (d_sup_sn and d_res_sn) else ("52H↑ Üstü" if d_sup_sn else ("52H↓ Altı" if d_res_sn else "Açık Alan"))
    liq_t = (fmt_usd(st["day_turn"]) + ("⚠" if st["is_illiq"] else "")) if (st["hv"] and st["day_turn"]) else "-"
    yapi_b = "VCP Hazır" if st["vcp_valid"] else ("Aşırı Prim" if disp_z_ext else ("Aşırı İsk." if disp_z_dip else ("Uzamış ⚠" if disp_overext else "Normal")))
    yapi_t = "Bayat Veri ⚠" if is_stale else (f"📅 Blnç {earn_days}g⚠" if earn_risk else (f"VIX {int(r_half(st['vix_c'], 0))} ⚠" if st["vix_panic"] else (f"{yapi_b} · VIX ⚠" if st["vix_high"] else yapi_b)))
    yp_c = "rhi" if (is_stale or st["vix_panic"]) else ("org" if earn_risk else ("g" if (st["vcp_valid"] or disp_z_dip) else ("r" if disp_z_ext else ("org" if disp_overext else ("amb" if st["vix_high"] else "neu")))))
    pos_t = "Zirve" if disp_pos_52 >= 97 else ("Dip" if disp_pos_52 <= 3 else f"%{int(r_half(disp_pos_52, 0))}")
    vw_dir = "↗" if st["vw_slp"] > 0.12 else ("↘" if st["vw_slp"] < -0.12 else "→")
    vw_zg = "Zrv" if disp_z_ext else ("Prm" if disp_vw_zr >= 1.0 else ("Dip" if disp_z_dip else ("İsk" if disp_vw_zr < -0.3 else "Mrk")))
    vw_t = f"{'+' if disp_vw_zr > 0 else ''}{disp_vw_zr:.1f}σ {vw_zg} {vw_dir}"
    vw_c = "r" if disp_vw_zr >= 2.0 else ("org" if disp_vw_zr >= 1.0 else ("g" if disp_vw_zr <= -2.0 else ("tel" if disp_vw_zr <= -1.0 else "neu")))
    mtf_c = "g" if (st["mw"] >= 1 and st["mm"] >= 1) else ("r" if (st["mw"] <= -1 and st["mm"] <= -1) else "amb")
    sv_c = "g" if d_wabv > d_wblw else ("r" if d_wblw > d_wabv else "neu")
    kn_c = "gs" if sv_c == "g" else ("rs" if sv_c == "r" else "neu")

    res_dr, sup_dr = (r_half(d_res_d, 1) if d_res_d < 1e9 else None), (r_half(d_sup_d, 1) if d_sup_d < 1e9 else None)
    rd_str = f"+{(0.0 if res_dr == 0 else res_dr):.1f}%" if res_dr is not None else ""
    sd_str = f"-{(0.0 if sup_dr == 0 else sup_dr):.1f}%" if sup_dr is not None else "-"
    k_bg = ("org" if k_note in ("Seviye Altı ⚠", "Bilanço ⚠") else "amb") if k_note else karar_bg_code(k_lbl)

    cat = classify_decision(k_lbl)
    is_tf_bull = (k_lbl not in SHIELD_BLOCKED) and (not live_blk_buy) and ((cat in ("buy", "hold")) or (st["skor"] >= 62 and cat not in ("sell", "cash") and st["abv_s"] and st["abv_vw"]))
    is_tf_bear = (cat in ("sell", "cash")) or (st["skor"] <= 35 and (not st["abv_s"]))

    res = {
        "k": k_lbl, "knote": k_note, "kbg": k_bg, "cat": cat, "sc": st["skor"], "lb": bool(live_blk_buy),
        "op": bool(is_last_bar_open), "syn": bool(is_pending_close), "edt": eval_dt, "stl": bool(is_stale),
        "i0h": i0_h, "i0v": i0_v, "i0c": i0_c, "i1h": i1_h, "i1v": i1_v, "i1c": i1_c, "rs": rs_t, "rsc": rs_c,
        "sfk": sma_nm_f, "s50": fmt_pct(d_sma50), "s50c": "neu" if d_sma50 is None else ("g" if d_sma50 >= 0 else "r"),
        "ssk": sma_nm_s, "s200": fmt_pct(d_sma200), "s200c": "neu" if d_sma200 is None else ("g" if d_sma200 >= 0 else "r"),
        "lq": liq_t, "lqc": "neu" if liq_t == "-" else ("r" if st["is_illiq"] else "g"),
        "yp": yapi_t, "ypc": yp_c, "vcp": bool(st["vcp_valid"]), "ern": bool(earn_risk),
        "sv": f"{d_nabv}Ü/{d_nblw}A · {pos_t}", "svc": sv_c, "kn": kon_t, "knc": kn_c,
        "vw": vw_t, "vwc": vw_c, "mtf": f"1H{mtf_icon(st['mw'])} 1A{mtf_icon(st['mm'])}", "mtfc": mtf_c,
        "on": ony_t, "onc": ony_c, "vl": vol_t, "vlc": vol_c, "flk": flow_tag,
        "bp": st["bp_i"] if st["has_flow"] else None, "sp": (100 - st["bp_i"]) if st["has_flow"] else None,
        "rn": d_res_nm if res_dr is not None else "Açık Alan", "rd": rd_str, "rpv": round_px(d_res_p),
        "sn": d_sup_sn if sup_dr is not None else "-", "sd": sd_str, "spv": round_px(d_sup_p),
        "rr": f"{rr_s} · %{r_half(st['atr_pct'], 1):.1f}", "rrv": 99.0 if d_res_d >= 1e9 else round(rr_tbl, 2),
        "pw": pos_w_s, "rrc": rr_c, "swp": bool(st["valid_bull_swp"] or st["valid_bear_swp"]),
        "tb": is_tf_bull, "tbr": is_tf_bear,
    }
    if is_crp:
        res["lv"] = {
            "sf": round_px(sma_f_l), "ss": round_px(sma_s_l), "vw": round_px(vw_l), "vs": round_px(vs_l),
            "poc": round_px(st["poc"]), "vah": round_px(st["vah"]), "val": round_px(st["val"]),
            "h52": round_px(hi52_l), "l52": round_px(lo52_l), "h52p": round_px(hi52_p1_l), "l52p": round_px(lo52_p1_l),
            "ec": round_px(confirm_c), "brk": round_px(brk_lvl_saved), "rpx": round_px(res_px_lvl),
            "ap": round(st["atr_pct"], 2), "wt": round(st["wall_thr"], 2), "sb": round(st["sup_buf"], 2),
            "ard": round(st["atr_risk_def"], 2), "rk": round(st["risk_pct"], 2), "gt": round(gap_up_thr, 2),
            "er": round(eff_risk_r, 3), "pc": pos_cap, "rm": 1 if risk_mult < 1.0 else 0, "slp": round(st["vw_slp"], 3),
        }
    return res
# ============================================================================
# YAHOO VERI CEKME, RESMI KAPANIS KURTARMA & 3Y FX SERILERI
# ============================================================================
def load_prev_data(path="data.json"):
    if not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            j = json.load(f)
        return j if isinstance(j, dict) else {}
    except Exception:
        return {}


def clean_ohlcv(df):
    if df is None or len(df) == 0:
        return None
    if isinstance(df.columns, pd.MultiIndex):
        df = df.copy()
        df.columns = [c[0] for c in df.columns]
    cols = [c for c in ("Open", "High", "Low", "Close", "Volume", "Dividends") if c in df.columns]
    if len([c for c in ("Open", "High", "Low", "Close") if c in cols]) < 4:
        return None
    out = df[cols].copy()
    if "Volume" not in out.columns:
        out["Volume"] = 0.0
    if "Dividends" not in out.columns:
        out["Dividends"] = 0.0
    out["Volume"] = pd.to_numeric(out["Volume"], errors="coerce").fillna(0.0)
    out["Dividends"] = pd.to_numeric(out["Dividends"], errors="coerce").fillna(0.0)
    out = out.dropna(subset=["Open", "High", "Low", "Close"])
    out = out[out["Close"] > 0]
    if len(out) == 0:
        return None
    if getattr(out.index, "tz", None) is not None:
        out.index = out.index.tz_localize(None)
    return out[~out.index.duplicated(keep="last")].sort_index()


def extract_ticker_df(raw, sym):
    if raw is None or len(raw) == 0:
        return None
    if isinstance(raw.columns, pd.MultiIndex):
        lvl0 = set(raw.columns.get_level_values(0))
        if sym in lvl0:
            return clean_ohlcv(raw[sym])
        for k in lvl0:
            if str(k).upper() == sym.upper():
                return clean_ohlcv(raw[k])
        return None
    return clean_ohlcv(raw)


def batch_download_with_retry(tickers, period, interval, min_rows=3, chunk_size=60, actions=False):
    result = {}
    unique_syms = list(dict.fromkeys(tickers))
    for i in range(0, len(unique_syms), chunk_size):
        chunk = unique_syms[i:i + chunk_size]
        try:
            raw = yf.download(
                chunk, period=period, interval=interval,
                group_by="ticker", auto_adjust=False, actions=actions, progress=False, threads=True
            )
            for s in chunk:
                df = extract_ticker_df(raw, s)
                if df is not None and len(df) >= min_rows:
                    result[s] = df
        except Exception as e:
            print(f"[WARN] Chunk error ({interval}): {e}")
        time.sleep(0.3)

    missing = [s for s in unique_syms if s not in result]
    if missing:
        print(f"[RETRY] {interval} icin {len(missing)} eksik sembol kurtariliyor...")
        for s in missing:
            for attempt in range(3):
                try:
                    raw_s = yf.download(s, period=period, interval=interval, auto_adjust=False, actions=actions, progress=False) if attempt == 0 else yf.Ticker(s).history(period=period, interval=interval, auto_adjust=False, actions=actions)
                    df = clean_ohlcv(raw_s)
                    if df is not None and len(df) >= min_rows:
                        result[s] = df
                        break
                except Exception:
                    pass
                time.sleep(0.6)
    return result


def rescue_closed_market_1d(daily_map, hourly_map, sym_mkt_map, now_utc):
    to_rescue = []
    for sym, h_df in hourly_map.items():
        d_df = daily_map.get(sym)
        if d_df is None or len(d_df) == 0 or h_df is None or len(h_df) == 0:
            continue
        clk = get_market_clock(sym, sym_mkt_map.get(sym, "US"), now_utc)
        existing_dates = set(d_df.index.date)
        is_fut = sym in ("GC=F", "DX-Y.NYB") or sym.endswith("=F")
        try:
            h_idx = h_df.index
            h_loc_dates = (h_idx.tz_localize("UTC") if getattr(h_idx, "tz", None) is None else h_idx).tz_convert(clk["tz_name"]).date
            closed_dates = [
                d for d in set(h_loc_dates)
                if (is_fut or d.weekday() < 5) and ((d < clk["today_loc"]) or (d == clk["today_loc"] and (not clk["is_wknd"]) and clk["after_raw_close"]))
            ]
            missing_closed = [d for d in closed_dates if d not in existing_dates]
            if missing_closed:
                to_rescue.append((sym, max(missing_closed)))
        except Exception:
            continue

    if not to_rescue:
        return 0
    target_map = dict(to_rescue)
    rescued = 0

    def _one(sym):
        try:
            df_s = clean_ohlcv(yf.Ticker(sym).history(period="1mo", interval="1d", auto_adjust=False, actions=True))
            if df_s is not None and len(df_s) > 0 and (target_map[sym] in set(df_s.index.date)):
                return sym, df_s
        except Exception:
            pass
        return sym, None

    with ThreadPoolExecutor(max_workers=10) as ex:
        for f in as_completed([ex.submit(_one, s) for s in target_map]):
            try:
                sym, df_s = f.result()
                if df_s is not None and sym in daily_map:
                    merged = pd.concat([daily_map[sym], df_s])
                    daily_map[sym] = merged[~merged.index.duplicated(keep="last")].sort_index()
                    rescued += 1
            except Exception:
                pass
    print(f"[RESCUE] Kapali borsa resmi 1G kurtarma: {rescued}/{len(to_rescue)}")
    return rescued


def fetch_earnings_smart(assets_list, now_utc, prev_data, cache_hours=12.0, max_seconds=180):
    today_d = now_utc.date()
    sym_mkt_map = {a[0]: a[4] for a in assets_list}
    prev_dates = prev_data.get("earnings_dates") if isinstance(prev_data.get("earnings_dates"), dict) else {}
    prev_ts_str = prev_data.get("earnings_updated_utc")

    use_cache = False
    if prev_ts_str and prev_dates:
        try:
            prev_dt = datetime.strptime(prev_ts_str, "%Y-%m-%d %H:%M UTC").replace(tzinfo=timezone.utc)
            if (now_utc - prev_dt).total_seconds() < cache_hours * 3600.0:
                use_cache = True
        except Exception:
            pass

    def _dates_to_days(d_map):
        out_days = {}
        for y_sym, dt_s in d_map.items():
            try:
                clk = get_market_clock(y_sym, sym_mkt_map.get(y_sym, "US"), now_utc)
                if "T" in dt_s:
                    target_utc = datetime.strptime(dt_s[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)
                    target_loc_d = target_utc.astimezone(clk["tz"]).date()
                else:
                    target_loc_d = datetime.strptime(dt_s[:10], "%Y-%m-%d").date()
                    target_utc = datetime(target_loc_d.year, target_loc_d.month, target_loc_d.day, clk["cls_h"], clk["cls_m"], tzinfo=clk["tz"]).astimezone(timezone.utc)
                if target_utc >= now_utc:
                    diff = int(math.ceil((target_utc - now_utc).total_seconds() / 86400.0))
                elif target_loc_d == clk["today_loc"]:
                    diff = 0
                else:
                    continue
                if 0 <= diff <= 45:
                    out_days[y_sym] = diff
            except Exception:
                pass
        return out_days

    if use_cache:
        days_map = _dates_to_days(prev_dates)
        print(f"[4/6] Bilanco onbellekten kullanildi ({len(days_map)} yaklasan · {prev_ts_str})")
        return days_map, prev_dates, prev_ts_str

    stock_syms = [a[0] for a in assets_list if a[4] not in ("ETF", "CRYPTO")]
    t_start = time.time()
    fresh_dates = {}

    def _one(y_sym):
        if time.time() - t_start > max_seconds:
            return y_sym, None
        today_loc = get_market_clock(y_sym, sym_mkt_map.get(y_sym, "US"), now_utc)["today_loc"]
        tkr = yf.Ticker(y_sym)
        try:
            cal = tkr.calendar
            if isinstance(cal, dict):
                ed = cal.get("Earnings Date")
                items = ed if isinstance(ed, (list, tuple)) else ([ed] if ed is not None else [])
                cands = [pd.Timestamp(x).date() for x in items if pd.Timestamp(x).date() >= today_loc]
                if cands:
                    return y_sym, min(cands).strftime("%Y-%m-%d")
        except Exception:
            pass
        if time.time() - t_start <= max_seconds:
            try:
                ed_df = tkr.get_earnings_dates(limit=4)
                if ed_df is not None and len(ed_df) > 0:
                    fut = []
                    for ts in ed_df.index:
                        t_pd = pd.Timestamp(ts)
                        t_utc = t_pd.tz_convert("UTC").to_pydatetime() if t_pd.tzinfo is not None else t_pd.tz_localize("UTC").to_pydatetime()
                        if t_utc >= now_utc - timedelta(hours=12):
                            fut.append(t_utc)
                    if fut:
                        return y_sym, min(fut).strftime("%Y-%m-%dT%H:%M:%SZ")
            except Exception:
                pass
        return y_sym, None

    with ThreadPoolExecutor(max_workers=14) as ex:
        for f in as_completed([ex.submit(_one, s) for s in stock_syms]):
            try:
                s, dt_s = f.result()
                if dt_s is not None:
                    fresh_dates[s] = dt_s
                elif s in prev_dates and datetime.strptime(prev_dates[s][:10], "%Y-%m-%d").date() >= today_d - timedelta(days=1):
                    fresh_dates[s] = prev_dates[s]
            except Exception:
                pass

    new_ts = now_utc.strftime("%Y-%m-%d %H:%M UTC")
    days_map = _dates_to_days(fresh_dates)
    print(f"[4/6] Bilanco tarandi: {len(days_map)} yaklasan · {len(fresh_dates)} kayit")
    return days_map, fresh_dates, new_ts


def patch_daily_with_60m(daily_df, hourly_df, yahoo_sym, mkt, now_utc):
    if daily_df is None or hourly_df is None or len(hourly_df) == 0:
        return daily_df, False
    clk = get_market_clock(yahoo_sym, mkt, now_utc)
    synth_last = False
    try:
        h_df = hourly_df.copy()
        h_df.index = (h_df.index.tz_localize("UTC") if getattr(h_df.index, "tz", None) is None else h_df.index).tz_convert(clk["tz_name"])
        h_df["d_key"] = h_df.index.date
        agg = h_df.groupby("d_key").agg({"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}).dropna(subset=["Close"])
        if len(agg) == 0:
            return daily_df, False

        patched = daily_df.copy()
        has_div = "Dividends" in patched.columns
        date_to_ts = {ts.date(): ts for ts in patched.index}
        last_d_date = max(date_to_ts.keys())
        ref_close = float(patched["Close"].iloc[-1])
        is_fut = yahoo_sym in ("GC=F", "DX-Y.NYB") or yahoo_sym.endswith("=F")
        for d_date, row in agg.iterrows():
            if (not is_fut) and d_date.weekday() >= 5:
                continue
            r_c = float(row["Close"])
            if not math.isfinite(r_c) or r_c <= 0:
                continue
            if d_date not in date_to_ts:
                if ref_close > 0 and not (0.5 <= (r_c / ref_close) <= 2.0):
                    continue
                ts = pd.Timestamp(d_date)
                vals = [float(row["Open"]), float(row["High"]), float(row["Low"]), r_c, float(row["Volume"])] + ([0.0] if has_div else [])
                patched.loc[ts] = vals
                date_to_ts[d_date] = ts
                if d_date > last_d_date:
                    last_d_date = d_date
                    synth_last = True
            elif d_date == last_d_date:
                tgt_ts = date_to_ts[d_date]
                old_v, new_v = float(patched.loc[tgt_ts, "Volume"]), float(row["Volume"])
                if d_date == clk["today_loc"] and clk["mkt_open_now"]:
                    patched.loc[tgt_ts, "High"] = max(float(patched.loc[tgt_ts, "High"]), float(row["High"]))
                    patched.loc[tgt_ts, "Low"] = min(float(patched.loc[tgt_ts, "Low"]), float(row["Low"]))
                    if new_v > old_v:
                        patched.loc[tgt_ts, "Volume"] = new_v
                elif old_v <= 0 and new_v > 0:
                    patched.loc[tgt_ts, "Volume"] = new_v
        return patched[~patched.index.duplicated(keep="last")].sort_index(), synth_last
    except Exception:
        return daily_df, False


def resample_ohlcv(df, rule):
    if df is None or len(df) == 0:
        return None
    agg = {"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}
    if "Dividends" in df.columns:
        agg["Dividends"] = "sum"
    res = df.resample(rule).agg(agg).dropna(subset=["Open", "High", "Low", "Close"])
    return res[res["Close"] > 0]


def merge_monthly_seamless(mo_10y_df, daily_df):
    d_mo = resample_ohlcv(daily_df, "ME")
    if mo_10y_df is None or len(mo_10y_df) < 3:
        return d_mo
    if d_mo is None or len(d_mo) == 0:
        return mo_10y_df
    recent_mo = d_mo.tail(2)
    recent_ym = {(ts.year, ts.month) for ts in recent_mo.index}
    base = mo_10y_df[[((ts.year, ts.month) not in recent_ym) for ts in mo_10y_df.index]].copy()
    if len(base) > 0:
        base.index = base.index + pd.offsets.MonthEnd(0)
    merged = pd.concat([base, recent_mo]).sort_index()
    return merged[~merged.index.duplicated(keep="last")]


def calc_period_changes(df, is_crp=False):
    c = df["Close"].to_numpy(dtype=float)
    n, last_c = len(c), float(c[-1])

    def _chg(bk):
        if n > bk and c[-1 - bk] > 0:
            return round(((last_c - float(c[-1 - bk])) / float(c[-1 - bk])) * 100.0, 2)
        if n >= 2 and c[0] > 0:
            return round(((last_c - float(c[0])) / float(c[0])) * 100.0, 2)
        return 0.0

    bks = (1, 7, 30, 90, 180, 365) if is_crp else (1, 5, 21, 63, 126, 252)
    return {k: _chg(b) for k, b in zip(("c1g", "c1h", "c1a", "c3a", "c6a", "c12a"), bks)}


def fetch_fx_history():
    defaults = {
        "$": 1.0, "€": 1.08, "£": 1.27, "A$": 0.65, "₺": 0.025, "CHF ": 1.13,
        "kr": 0.145, "SEK ": 0.095, "NOK ": 0.092, "NT$": 0.031, "₩": 0.00072,
        "¥": 0.0066, "HK$": 0.128, "₹": 0.0118, "S$": 0.75,
    }
    raw_fx = batch_download_with_retry([v[0] for v in FX_MAP.values()], period="3y", interval="1d", min_rows=5, chunk_size=20)
    rates, usd_series = dict(defaults), {}
    for cur, (f_sym, direct) in FX_MAP.items():
        df = raw_fx.get(f_sym)
        if df is not None and len(df) > 0:
            s = df["Close"].astype(float)
            s = s[s > 0]
            if len(s) > 0:
                s_usd = s if direct else (1.0 / s)
                usd_series[cur] = s_usd
                rates[cur] = float(s_usd.iloc[-1])
    eur_usd, eur_series = usd_series.get("€"), {}
    for cur, s_usd in usd_series.items():
        if cur != "€" and eur_usd is not None and len(eur_usd) > 0:
            eur_series[cur] = s_usd / eur_usd.reindex(s_usd.index, method="ffill").bfill()
    return rates, usd_series, eur_series


def build_compass(daily_map):
    out = []
    for y_sym, title, sub in COMPASS_SYMBOLS:
        df = daily_map.get(y_sym)
        if df is None or len(df) < 2:
            continue
        last_c, prev_c = float(df["Close"].iloc[-1]), float(df["Close"].iloc[-2])
        chg = ((last_c - prev_c) / prev_c) * 100.0 if prev_c > 0 else 0.0
        out.append({"s": title, "sub": sub, "p": round(last_c, 2), "c": round(chg, 2)})
    return out
# ---------------- BINANCE 1:1 MOTORU (50 COIN · 466G 4H LTF · DUVAR · FONLAMA) ----------------
def bn_get_json(path, timeout=10, retries=3, bases=None):
    base_list = bases if bases else BINANCE_BASES
    for attempt in range(retries):
        for base in base_list:
            req = urllib.request.Request(base + path, headers={"User-Agent": "GlobalPiyasa/4.2"})
            try:
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    if resp.status == 200:
                        return json.loads(resp.read().decode("utf-8"))
            except Exception:
                continue
        if attempt + 1 < retries:
            time.sleep(0.35 * (attempt + 1))
    return None


def klines_to_df(raw, min_rows=3):
    if not isinstance(raw, list) or len(raw) < min_rows:
        return None
    rows = []
    for k in raw:
        try:
            cl = float(k[4])
            if cl > 0 and math.isfinite(cl):
                rows.append((int(k[0]), float(k[1]), float(k[2]), float(k[3]), cl, float(k[5]), 0.0))
        except Exception:
            continue
    if len(rows) < min_rows:
        return None
    df = pd.DataFrame(rows, columns=["ts", "Open", "High", "Low", "Close", "Volume", "Dividends"])
    df.index = pd.to_datetime(df["ts"], unit="ms")
    return df.drop(columns=["ts"]).pipe(lambda d: d[~d.index.duplicated(keep="last")].sort_index())


def fetch_bn_4h_365d(pair):
    """365G + 90G hafiza = 466 gunluk saf 4H LTF (2800 mum)."""
    r1 = bn_get_json(f"/api/v3/klines?symbol={pair}&interval=4h&limit=1000")
    if not isinstance(r1, list) or not r1:
        return None
    all_raw = list(r1)
    if len(r1) == 1000:
        r2 = bn_get_json(f"/api/v3/klines?symbol={pair}&interval=4h&limit=1000&endTime={int(r1[0][0]) - 1}")
        if not isinstance(r2, list):
            return None
        if r2:
            all_raw = r2 + all_raw
            if len(r2) == 1000:
                r3 = bn_get_json(f"/api/v3/klines?symbol={pair}&interval=4h&limit=800&endTime={int(r2[0][0]) - 1}")
                if not isinstance(r3, list):
                    return None
                if r3:
                    all_raw = r3 + all_raw
    return klines_to_df(all_raw, min_rows=20)


def find_biggest_wall(levels, ref_price):
    if not isinstance(levels, list) or not levels or not ref_price or ref_price <= 0:
        return None, None
    step = max(ref_price * 0.0025, 1e-12)
    buckets = {}
    for row in levels:
        try:
            p, q = float(row[0]), float(row[1])
            usd = p * q
            if usd <= 0 or not math.isfinite(usd):
                continue
            key = int(math.floor(p / step))
            if key in buckets:
                buckets[key][0] += usd
                buckets[key][1] += p * usd
            else:
                buckets[key] = [usd, p * usd]
        except Exception:
            continue
    if not buckets:
        return None, None
    best_usd, best_wsum = max(buckets.values(), key=lambda x: x[0])
    return round(best_usd, 2), round_px(best_wsum / best_usd)


def fetch_bn_funding():
    raw = bn_get_json("/fapi/v1/premiumIndex", timeout=8, retries=2, bases=["https://fapi.binance.com"])
    fmap = {}
    if isinstance(raw, list):
        for item in raw:
            try:
                sym = item.get("symbol")
                rate = float(item.get("lastFundingRate")) * 100.0
                if sym and math.isfinite(rate):
                    fmap[sym] = round(rate, 4)
            except Exception:
                continue
    return fmap


def process_one_crypto(item, btc_ctx, vix_series, funding_map, now_utc):
    sym, name, sec = item
    pair = sym + "USDT"
    kd = klines_to_df(bn_get_json(f"/api/v3/klines?symbol={pair}&interval=1d&limit=520"), min_rows=20)
    if kd is None:
        return None
    kw = klines_to_df(bn_get_json(f"/api/v3/klines?symbol={pair}&interval=1w&limit=120"), min_rows=15)
    km = klines_to_df(bn_get_json(f"/api/v3/klines?symbol={pair}&interval=1M&limit=65"), min_rows=3)
    k4 = fetch_bn_4h_365d(pair)
    ob = bn_get_json(f"/api/v3/depth?symbol={pair}&limit=100", timeout=8, retries=2)

    mtf_w_s = calc_mtf_series(kw, 10, 40, 52, max_tail=70, is_crp=True, is_mo=False)
    mtf_m_s = calc_mtf_series(km, 12, 36, 12, max_tail=40, is_crp=True, is_mo=True)

    res_1g = analyze_tf(kd, "1G", pair, sym, "CRYPTO", 1.0, None, mtf_w_s, mtf_m_s, btc_ctx.get("1G"), "BTC", 1, now_utc, ltf_df=k4, is_crp=True, vix_series=vix_series)
    res_1h = analyze_tf(kw, "1H", pair, sym, "CRYPTO", 1.0, None, mtf_w_s, mtf_m_s, btc_ctx.get("1H"), "BTC", 1, now_utc, ltf_df=None, is_crp=True, vix_series=vix_series)
    res_1a = analyze_tf(km, "1A", pair, sym, "CRYPTO", 1.0, None, mtf_w_s, mtf_m_s, btc_ctx.get("1A"), "BTC", 1, now_utc, ltf_df=kd, is_crp=True, vix_series=vix_series)
    if res_1g is None:
        return None

    tfs = [x for x in (res_1g, res_1h, res_1a) if x is not None]
    u3, d3 = sum(1 for x in tfs if x["tb"]), sum(1 for x in tfs if x["tbr"])
    for x in tfs:
        x.pop("tb", None); x.pop("tbr", None)

    px = float(kd["Close"].iloc[-1])
    bid_w, bid_p = find_biggest_wall(ob.get("bids") if isinstance(ob, dict) else None, px)
    ask_w, ask_p = find_biggest_wall(ob.get("asks") if isinstance(ob, dict) else None, px)
    fr_val = funding_map.get(pair, funding_map.get("1000" + pair))

    chgs = calc_period_changes(kd, is_crp=True)
    last_dt = kd.index[-2].strftime("%d.%m") if len(kd) >= 2 else kd.index[-1].strftime("%d.%m")
    return {
        "s": sym, "n": name, "sec": sec, "m": "CRYPTO", "cur": "$", "tv": f"BINANCE:{pair}",
        "p": round_px(px), "dt": last_dt, "u3": u3, "d3": d3, "fr": fr_val,
        "bidW": bid_w, "bidP": bid_p, "askW": ask_w, "askP": ask_p,
        **chgs, "t": {"1G": res_1g, "1H": res_1h, "1A": res_1a},
    }


def fetch_all_crypto(vix_series, now_utc):
    print(f"[6/6] {len(CRYPTO_LIST)} Binance kripto icin 1:1 1G/1H/1A + 466G 4H LTF + duvar cekiliyor...")
    bd = klines_to_df(bn_get_json("/api/v3/klines?symbol=BTCUSDT&interval=1d&limit=520"), min_rows=20)
    bw = klines_to_df(bn_get_json("/api/v3/klines?symbol=BTCUSDT&interval=1w&limit=120"), min_rows=15)
    bm = klines_to_df(bn_get_json("/api/v3/klines?symbol=BTCUSDT&interval=1M&limit=65"), min_rows=3)
    funding_map = fetch_bn_funding()
    btc_ctx = {
        "1G": {"df": calc_idx_series(bd, "1G", True), "open": True},
        "1H": {"df": calc_idx_series(bw, "1H", True), "open": True},
        "1A": {"df": calc_idx_series(bm, "1A", True), "open": True},
    }
    order_map, out = {item[0]: idx for idx, item in enumerate(CRYPTO_LIST)}, []
    with ThreadPoolExecutor(max_workers=5) as ex:
        futs = {ex.submit(process_one_crypto, item, btc_ctx, vix_series, funding_map, now_utc): item[0] for item in CRYPTO_LIST}
        for f in as_completed(futs):
            try:
                res = f.result()
                if res is not None:
                    out.append(res)
            except Exception as e:
                print(f"[WARN] Crypto {futs[f]}: {e}")
    print(f"[6/6] Binance kripto tamamlandi: {len(out)}/{len(CRYPTO_LIST)} coin")
    out.sort(key=lambda x: order_map.get(x["s"], 999))
    return out
def main():
    t0 = time.time()
    now_utc = datetime.now(timezone.utc)
    prev_data = load_prev_data("data.json")
    prev_asset_map = {a["s"]: a for a in prev_data.get("assets", []) if isinstance(a, dict) and "s" in a}
    prev_crypto_map = {c["s"]: c for c in prev_data.get("crypto", []) if isinstance(c, dict) and "s" in c}
    print(f"[START] GlobalPiyasa Kurumsal Masa 1:1 Motoru ({now_utc.strftime('%Y-%m-%d %H:%M UTC')})")

    all_syms = list(dict.fromkeys([a[0] for a in ASSETS] + [v[0] for v in BENCHMARK_MAP.values()] + [c[0] for c in COMPASS_SYMBOLS]))
    sym_mkt_map = {a[0]: a[4] for a in ASSETS}
    for b_key, (b_sym, _) in BENCHMARK_MAP.items():
        sym_mkt_map[b_sym] = "US" if b_sym == "AAXJ" else (b_key if b_key in MARKET_SESSIONS else "US")
    for c_sym, _, _ in COMPASS_SYMBOLS:
        sym_mkt_map.setdefault(c_sym, "BIST" if c_sym.endswith(".IS") else "US")

    print(f"[1/6] {len(all_syms)} sembol icin 3Y/1G ham OHLCV + temettu indiriliyor...")
    daily_map = batch_download_with_retry(all_syms, period="3y", interval="1d", min_rows=15, chunk_size=60, actions=True)

    print("[2/6] 5G/60dk saatlik veri indiriliyor...")
    hourly_map = {}
    for i in range(0, len(all_syms), 60):
        chunk = all_syms[i:i + 60]
        try:
            raw_h = yf.download(chunk, period="5d", interval="60m", group_by="ticker", auto_adjust=False, progress=False, threads=True)
            for s in chunk:
                if isinstance(raw_h.columns, pd.MultiIndex):
                    lvl0 = set(raw_h.columns.get_level_values(0))
                    sub = raw_h[s] if s in lvl0 else next((raw_h[k] for k in lvl0 if str(k).upper() == s.upper()), None)
                else:
                    sub = raw_h
                if sub is not None and len(sub) > 0:
                    sub = sub.dropna(subset=["Close"])
                    if len(sub) > 0:
                        hourly_map[s] = sub
        except Exception as e:
            print(f"[WARN] 60m chunk: {e}")
        time.sleep(0.25)

    rescue_closed_market_1d(daily_map, hourly_map, sym_mkt_map, now_utc)

    prev_off1d = prev_data.get("official_1d") if isinstance(prev_data.get("official_1d"), dict) else {}
    for sym, bars in prev_off1d.items():
        d_df = daily_map.get(sym)
        if d_df is None or len(d_df) == 0 or not isinstance(bars, list):
            continue
        existing_d, ref_c, has_div, changed = set(d_df.index.date), float(d_df["Close"].iloc[-1]), ("Dividends" in d_df.columns), False
        for b in bars:
            try:
                dt_s, bo, bh, bl, bc, bv, bdiv = b
                b_date = datetime.strptime(dt_s, "%Y-%m-%d").date()
                if b_date not in existing_d and bc > 0 and (ref_c <= 0 or (0.5 <= (bc / ref_c) <= 2.0)):
                    d_df.loc[pd.Timestamp(b_date)] = [float(bo), float(bh), float(bl), float(bc), float(bv)] + ([float(bdiv)] if has_div else [])
                    existing_d.add(b_date); changed = True
            except Exception:
                continue
        if changed:
            daily_map[sym] = d_df[~d_df.index.duplicated(keep="last")].sort_index()

    official_1d_cache = {}
    for sym, d_df in daily_map.items():
        if d_df is None or len(d_df) == 0:
            continue
        mkt_s, saved = sym_mkt_map.get(sym, "US"), []
        for ts, row in d_df.tail(5).iterrows():
            if not is_bar_open_now(ts, "1G", sym, mkt_s, now_utc, synth_last=False):
                bv = float(row.get("Volume", 0.0))
                if bv > 0 or sym in ("^VIX", "DX-Y.NYB", "GC=F"):
                    saved.append([ts.strftime("%Y-%m-%d"), float(row["Open"]), float(row["High"]), float(row["Low"]), float(row["Close"]), bv, float(row.get("Dividends", 0.0))])
        if saved:
            official_1d_cache[sym] = saved[-3:]

    print("[3/6] 10Y/1A aylik omurga ve 3Y FX kur serileri indiriliyor...")
    monthly_10y_map = batch_download_with_retry(all_syms, period="10y", interval="1mo", min_rows=3, chunk_size=60, actions=True)
    fx_rates, fx_usd_map, fx_eur_map = fetch_fx_history()
    earn_map, earn_dates, earn_ts = fetch_earnings_smart(ASSETS, now_utc, prev_data, cache_hours=12.0, max_seconds=180)

    bench_ctx = {}
    for b_key, (b_sym, b_nm) in BENCHMARK_MAP.items():
        b_mkt = "US" if b_sym == "AAXJ" else (b_key if b_key in MARKET_SESSIONS else "US")
        d_df, b_syn = patch_daily_with_60m(daily_map.get(b_sym), hourly_map.get(b_sym), b_sym, b_mkt, now_utc)
        if d_df is None or len(d_df) == 0:
            continue
        w_df, m_df = resample_ohlcv(d_df, "W-FRI"), merge_monthly_seamless(monthly_10y_map.get(b_sym), d_df)
        bench_ctx[b_key] = {
            "name": b_nm,
            "1G": {"df": calc_idx_series(d_df, "1G", False), "open": is_bar_open_now(d_df.index[-1], "1G", b_sym, b_mkt, now_utc, b_syn)},
            "1H": {"df": calc_idx_series(w_df, "1H", False), "open": bool(w_df is not None and len(w_df) > 0 and is_bar_open_now(w_df.index[-1], "1H", b_sym, b_mkt, now_utc, b_syn))},
            "1A": {"df": calc_idx_series(m_df, "1A", False), "open": bool(m_df is not None and len(m_df) > 0 and is_bar_open_now(m_df.index[-1], "1A", b_sym, b_mkt, now_utc, b_syn))},
        }

    compass_daily, vix_synth = {}, False
    for c_sym, _, _ in COMPASS_SYMBOLS:
        c_raw = daily_map.get(c_sym)
        if c_raw is None:
            continue
        if c_sym in hourly_map:
            c_df, c_syn = patch_daily_with_60m(c_raw, hourly_map[c_sym], c_sym, "BIST" if c_sym.endswith(".IS") else "US", now_utc)
            compass_daily[c_sym] = c_df
            if c_sym == "^VIX":
                vix_synth = c_syn
        else:
            compass_daily[c_sym] = c_raw
    compass = build_compass(compass_daily) or (prev_data.get("compass") if isinstance(prev_data.get("compass"), list) else [])

    vix_df = compass_daily.get("^VIX")
    vix_series = vix_df["Close"].astype(float) if (vix_df is not None and len(vix_df) > 0) else None
    if vix_series is not None:
        vix_c = float(vix_series.iloc[-1])
        vix_open = is_bar_open_now(vix_df.index[-1], "1G", "^VIX", "US", now_utc, vix_synth)
        vix_prev = float(vix_series.iloc[-2]) if (vix_open and len(vix_series) >= 2) else vix_c
    else:
        vix_c, vix_prev = prev_data.get("vix"), prev_data.get("vix_prev")

    print(f"[5/6] {len(ASSETS)} hisse/ETF 1:1 Kurumsal Masa motorundan geciriliyor...")
    assets_out, fresh_stocks, kept_from_cache, dropped = [], 0, [], []

    for y_sym, sym, name, sec, mkt, cur, tv_sym in ASSETS:
        d_raw = daily_map.get(y_sym)
        if d_raw is None or len(d_raw) < 15:
            if sym in prev_asset_map:
                assets_out.append(prev_asset_map[sym]); kept_from_cache.append(sym)
            else:
                dropped.append(sym)
            continue

        d_df, synth_last = patch_daily_with_60m(d_raw, hourly_map.get(y_sym), y_sym, mkt, now_utc)
        mo_raw = monthly_10y_map.get(y_sym)
        if y_sym.endswith(".L"):
            d_df = d_df.copy()
            d_df[["Open", "High", "Low", "Close"]] = d_df[["Open", "High", "Low", "Close"]] / 100.0
            if "Dividends" in d_df.columns:
                dp = d_df["Dividends"] > 0
                if dp.any():
                    d_df.loc[dp & (d_df["Dividends"] > d_df["Close"] * 0.12), "Dividends"] /= 100.0
            if mo_raw is not None:
                mo_raw = mo_raw.copy()
                mo_raw[["Open", "High", "Low", "Close"]] = mo_raw[["Open", "High", "Low", "Close"]] / 100.0
                if "Dividends" in mo_raw.columns:
                    mdp = mo_raw["Dividends"] > 0
                    if mdp.any():
                        mo_raw.loc[mdp & (mo_raw["Dividends"] > mo_raw["Close"] * 0.12), "Dividends"] /= 100.0

        w_df, m_df = resample_ohlcv(d_df, "W-FRI"), merge_monthly_seamless(mo_raw, d_df)
        usd_rate = fx_rates.get(cur, 1.0)
        b_key, dxy_corr = ("DXY", -1) if sym in CMD_ETF_SYMS else (("JPN", 1) if y_sym.endswith(".T") else ((mkt, 1) if mkt in bench_ctx else ("US", 1)))
        b_obj = bench_ctx.get(b_key, bench_ctx.get("US", {}))
        idx_name = b_obj.get("name", "SPY")
        rs_fx_s = fx_eur_map.get(cur) if (b_key == "EU" and cur != "€") else (fx_usd_map.get(cur) if (b_key in ("US", "ETF", "ASIA") and cur != "$") else None)

        w_open = bool(w_df is not None and len(w_df) > 0 and is_bar_open_now(w_df.index[-1], "1H", y_sym, mkt, now_utc, synth_last))
        m_open = bool(m_df is not None and len(m_df) > 0 and is_bar_open_now(m_df.index[-1], "1A", y_sym, mkt, now_utc, synth_last))
        mtf_w_s = calc_mtf_series(w_df, 10, 40, 52, max_tail=70, is_crp=False, is_mo=False, daily_index=d_df.index, is_open_last=w_open)
        mtf_m_s = calc_mtf_series(m_df, 12, 36, 12, max_tail=40, is_crp=False, is_mo=True, daily_index=d_df.index, is_open_last=m_open)
        ed_val = earn_map.get(y_sym)

        res_1g = analyze_tf(d_df, "1G", y_sym, sym, mkt, usd_rate, rs_fx_s, mtf_w_s, mtf_m_s, b_obj.get("1G"), idx_name, dxy_corr, now_utc, ltf_df=None, earn_days=ed_val, vix_series=vix_series, synth_last=synth_last)
        res_1h = analyze_tf(w_df, "1H", y_sym, sym, mkt, usd_rate, rs_fx_s, mtf_w_s, mtf_m_s, b_obj.get("1H"), idx_name, dxy_corr, now_utc, ltf_df=None, earn_days=ed_val, vix_series=vix_series, synth_last=synth_last)
        res_1a = analyze_tf(m_df, "1A", y_sym, sym, mkt, usd_rate, rs_fx_s, mtf_w_s, mtf_m_s, b_obj.get("1A"), idx_name, dxy_corr, now_utc, ltf_df=d_df, earn_days=ed_val, vix_series=vix_series, synth_last=synth_last)

        if res_1g is None:
            if sym in prev_asset_map:
                assets_out.append(prev_asset_map[sym]); kept_from_cache.append(sym)
            else:
                dropped.append(sym)
            continue

        tfs = [x for x in (res_1g, res_1h, res_1a) if x is not None]
        u3, d3 = sum(1 for x in tfs if x["tb"]), sum(1 for x in tfs if x["tbr"])
        for x in tfs:
            x.pop("tb", None); x.pop("tbr", None)

        chgs = calc_period_changes(d_df, is_crp=False)
        fresh_stocks += 1
        assets_out.append({
            "s": sym, "n": name, "sec": sec, "m": mkt, "cur": cur, "tv": tv_sym,
            "p": round_px(float(d_df["Close"].iloc[-1])), "dt": d_df.index[-1].strftime("%d.%m"),
            "u3": u3, "d3": d3, "ed": ed_val, **chgs,
            "t": {"1G": res_1g, "1H": res_1h, "1A": res_1a},
        })

    if fresh_stocks < 250 and len(prev_asset_map) >= 250:
        print(f"[GUARD] Yahoo kesintisi ({fresh_stocks}/{len(ASSETS)}). Mevcut data.json korundu.")
        return

    crypto_out = fetch_all_crypto(vix_series, now_utc)
    if len(crypto_out) < len(CRYPTO_LIST) and prev_crypto_map:
        got_c = {c["s"] for c in crypto_out}
        order_map = {item[0]: idx for idx, item in enumerate(CRYPTO_LIST)}
        for sym_c, _, _ in CRYPTO_LIST:
            if sym_c not in got_c and sym_c in prev_crypto_map:
                crypto_out.append(prev_crypto_map[sym_c])
        crypto_out.sort(key=lambda x: order_map.get(x["s"], 999))

    tr_now = now_utc.astimezone(ZoneInfo("Europe/Istanbul"))
    payload = {
        "v": 4,
        "updated_ts": int(now_utc.timestamp() * 1000),
        "updated_utc": now_utc.strftime("%Y-%m-%d %H:%M UTC"),
        "updated_tr": tr_now.strftime("%d.%m.%Y %H:%M TSİ"),
        "earnings_updated_utc": earn_ts,
        "earnings_dates": earn_dates,
        "official_1d": official_1d_cache,
        "vix": round(vix_c, 2) if (vix_c is not None and math.isfinite(vix_c)) else None,
        "vix_prev": round(vix_prev, 2) if (vix_prev is not None and math.isfinite(vix_prev)) else None,
        "count": len(assets_out) + len(crypto_out),
        "stock_count": len(assets_out),
        "crypto_count": len(crypto_out),
        "dropped": dropped,
        "compass": compass,
        "assets": assets_out,
        "crypto": crypto_out,
    }
    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))

    print(f"[OK] {fresh_stocks} taze + {len(kept_from_cache)} onbellek = {len(assets_out)}/{len(ASSETS)} hisse + {len(crypto_out)}/{len(CRYPTO_LIST)} kripto ({time.time() - t0:.1f} sn). Dusen: {dropped}")


if __name__ == "__main__":
    main()
