#!/usr/bin/env python3
"""
GlobalPiyasa - Kurumsal Masa (Altin Referans %100 Birebir Muhurlu Motor - 402 Varlik)
TradingView Kurumsal Masa Pine Script v6 (Final) ile 1:1 Senkronize 1G / 1H / 1A Motoru:
- 352 Hisse/ETF (Yahoo) + 50 Kripto (Binance 4H LTF FRVP + Orderbook + Futures Funding)
- Yaz/Kis Saati (DST) Otomatik Borsa Acilis/Kapanis Kilidi + Resmi 1G Kurtarma + Sentetik 60dk Kalkani
- Kapali Mum Kilidi (ev_off) + Baz Mum Tarihi (edt) + Tam Sinirli 1G/1H/1A FRVP + Tarihsel Kirilim (p0/p1)
- Canli Seans Kalkanlari (Stop Alti · Boga Tuzagi · Gercek Gap/R:R · Direnc · Temettu Sabahi)
- Bilanco Akilli Onbellek (<=7 Gun + Yedek Kaynak) + Makro VIX Zirve Hafizasi (max) + Bayram Bayat Veri (11g)
- Stop-Avi Tamponu (+0.35xATR) + 1R/0.5R/0.35R Pozisyon Agirligi + data.json Bos Veri Kalkani
"""

import json
import math
import os
import time
import urllib.request
import urllib.error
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

# Global Endeks & RS Haritasi (TradingView Kurumsal Masa ile Birebir)
BENCHMARK_MAP = {
    "US": ("SPY", "SPY"),
    "ETF": ("SPY", "SPY"),
    "BIST": ("XU100.IS", "XU100"),
    "EU": ("EXW1.DE", "EXW1"),
    "ASIA": ("AAXJ", "AAXJ"),
    "JPN": ("^N225", "NI225"),
    "DXY": ("DX-Y.NYB", "DXY"),
}

# Kurumsal Emtia ETF'leri (DXY Ters Korelasyonlu: dxy_corr = -1) & VIX Guvenli Liman Muafiyeti
CMD_ETF_SYMS = {
    "GLD", "SLV", "IAU", "USO", "UNG", "PPLT", "CPER", "DBC", "GSG", "SGOL", "SIVR"
}
SAFE_HAVEN_SYMS = CMD_ETF_SYMS | {"TLT", "IEF", "SHY"}

# Gercek Dolar Likidite Donusumu Icin FX Haritasi: (Yahoo FX Sembol, direct_to_usd)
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

# Borsa Saat Dilimi + Yerel Acilis & Resmi Kapanis Dakikasi (ZoneInfo: Yaz/Kis Saati Otomatik)
# Format: (tz_name, open_h, open_m, close_h, close_m)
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

MIN_LIQ_M = 5.0    # $5M Sig Tahta Kalkani (TradingView varsayilan)
RISK_R_PCT = 1.0   # Islem Basi Portfoy Riski %1.0 (1R Pozisyon Agirligi)
SHIELD_BLOCKED = {
    "Sığ Tahta · İzle", "Zayıf Hacim · İzle", "Endeks Baskısı · İzle",
    "Bilanço · İzle ⚠", "Bayat Veri ⚠", "Stop Altı · İzle ⚠", "Gap Uzadı · Bekle"
}

BINANCE_BASES = [
    "https://data-api.binance.vision",
    "https://api.binance.com",
]
BINANCE_FAPI_BASE = "https://fapi.binance.com"

# 50 Kurumsal Binance Kripto (Sunucuda 4H LTF FRVP + Orderbook + Futures Funding ile Hesaplanir)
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
# YARDIMCI MATEMATIK, SAAT KILIDI & TRADINGVIEW BIREBIR HESAPLAMA MOTORLARI
# ============================================================================
def r_half(val, ndigits=0):
    """Pine Script math.round ile birebir half-away-from-zero yuvarlama."""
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
        return f"${r_half(v / 1e9, 1):.1f}B"
    if v >= 1e7:
        return f"${int(r_half(v / 1e6, 0))}M"
    if v >= 1e6:
        return f"${r_half(v / 1e6, 1):.1f}M"
    return f"${int(r_half(v / 1e3, 0))}K"


def mtf_icon(st):
    if st >= 2:
        return "▲"
    if st == 1:
        return "↗"
    if st == 0:
        return "•"
    if st == -1:
        return "↘"
    return "▼"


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
    if mkt in MARKET_SESSIONS:
        return mkt
    return "US"


def get_market_clock(yahoo_sym, mkt, now_utc):
    """ZoneInfo ile Yaz/Kis saati otomatik borsa yerel acilis-kapanis durumu."""
    tz_name, op_h, op_m, cls_h, cls_m = MARKET_SESSIONS[get_session_key(yahoo_sym, mkt)]
    tz = ZoneInfo(tz_name)
    now_loc = now_utc.astimezone(tz)
    today_loc = now_loc.date()
    is_wknd = now_loc.weekday() >= 5
    now_min = now_loc.hour * 60 + now_loc.minute
    open_min = op_h * 60 + op_m
    cls_min = cls_h * 60 + cls_m
    before_open = now_min < open_min
    after_close = now_min >= cls_min
    mkt_open_now = (not is_wknd) and (open_min <= now_min < cls_min)
    return {
        "tz_name": tz_name, "tz": tz, "now_loc": now_loc, "today_loc": today_loc,
        "is_wknd": is_wknd, "before_open": before_open, "after_close": after_close,
        "mkt_open_now": mkt_open_now, "cls_h": cls_h, "cls_m": cls_m,
    }


def is_synth_pending(last_ts, yahoo_sym, mkt, now_utc, synth_last=False, grace_min=45):
    """Kapanistan sonraki ilk 45 dk resmi 1d bekler; 45 dk gectiyse veya onceki gun/hafta sonuysa 60dk tam seansi kapali kabul eder."""
    if not synth_last or mkt == "CRYPTO":
        return False
    clk = get_market_clock(yahoo_sym, mkt, now_utc)
    bar_date = last_ts.date() if isinstance(last_ts, pd.Timestamp) else pd.Timestamp(last_ts).date()
    if clk["is_wknd"] or bar_date < clk["today_loc"]:
        return False
    if bar_date >= clk["today_loc"] and clk["after_close"]:
        now_min = clk["now_loc"].hour * 60 + clk["now_loc"].minute
        cls_min = clk["cls_h"] * 60 + clk["cls_m"]
        return (now_min - cls_min) < grace_min
    return False


def is_bar_open_now(last_ts, tf_tag, yahoo_sym, mkt, now_utc, synth_last=False):
    """TradingView is_last_bar_open + ay sonu is gunu kilidi + 45dk sentetik 60dk korumasi."""
    if mkt == "CRYPTO":
        return True
    if is_synth_pending(last_ts, yahoo_sym, mkt, now_utc, synth_last):
        return True
    clk = get_market_clock(yahoo_sym, mkt, now_utc)
    now_loc = clk["now_loc"]
    today_loc = clk["today_loc"]
    is_wknd = clk["is_wknd"]
    after_close = clk["after_close"]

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

    same_month = (bar_date.year == today_loc.year and bar_date.month == today_loc.month)
    if not same_month:
        return False
    next_m = datetime(
        today_loc.year + (1 if today_loc.month == 12 else 0),
        1 if today_loc.month == 12 else today_loc.month + 1,
        1,
    ).date()
    last_biz_day = next_m - timedelta(days=1)
    while last_biz_day.weekday() >= 5:
        last_biz_day = last_biz_day - timedelta(days=1)
    if today_loc > last_biz_day:
        return False
    if today_loc == last_biz_day and after_close:
        return False
    return True


def calc_atr_series(h, l, c, length=14):
    """Wilder RMA tabanli ATR (TradingView ta.atr ile birebir)."""
    n = len(c)
    if n == 0:
        return np.array([])
    tr = np.zeros(n, dtype=float)
    tr[0] = h[0] - l[0]
    for i in range(1, n):
        tr[i] = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
    atr = np.full(n, np.nan, dtype=float)
    if n < length:
        atr[-1] = np.mean(tr)
        return atr
    atr[length - 1] = np.mean(tr[:length])
    alpha = 1.0 / length
    for i in range(length, n):
        atr[i] = alpha * tr[i] + (1.0 - alpha) * atr[i - 1]
    return atr


def calc_sma_series(arr, length):
    n = len(arr)
    out = np.full(n, np.nan, dtype=float)
    if n < length:
        return out
    csum = np.cumsum(np.insert(arr, 0, 0.0))
    out[length - 1:] = (csum[length:] - csum[:-length]) / float(length)
    return out


def calc_rolling_vwap(h, l, c, v, win_len, ev_idx=None):
    """Sifir sapmali 52H Rolling VWAP + Std + Slope + p1 (Pine Script Bolum 6)."""
    n = len(c)
    idx = (n - 1) if ev_idx is None else max(0, min(n - 1, ev_idx))
    hlc3 = (h + l + c) / 3.0
    pos_v = v[v > 0]
    has_vol = len(pos_v) > 0
    v_scale = float(pos_v[0]) if has_vol else 1.0
    vw_w = (v / v_scale) if (has_vol and v_scale > 0) else np.ones(n, dtype=float)
    vw_w = np.where(np.isfinite(vw_w) & (vw_w >= 0), vw_w, 0.0)
    if not has_vol:
        vw_w = np.ones(n, dtype=float)
    vw_ref = float(hlc3[0])
    vw_d = hlc3 - vw_ref

    def _window_sum(arr, i_end, w):
        s0 = max(0, i_end - w + 1)
        return float(np.sum(arr[s0:i_end + 1]))

    def _vw_at(i_end):
        ws = max(_window_sum(vw_w, i_end, win_len), 1e-9)
        md = _window_sum(vw_d * vw_w, i_end, win_len) / ws
        m2 = _window_sum(vw_d * vw_d * vw_w, i_end, win_len) / ws
        val = vw_ref + md
        std = math.sqrt(max(0.0, m2 - md * md))
        return val, std

    vw_val, vw_std = _vw_at(idx)
    vw_p1, vw_std_p1 = _vw_at(max(0, idx - 1))
    vw_prev, _ = _vw_at(max(0, idx - 4))
    vw_slp = ((vw_val - vw_prev) / vw_prev) * 100.0 if vw_prev > 0 else 0.0
    return vw_val, vw_std, vw_slp, vw_p1, vw_std_p1


def calc_frvp(h, l, c, o, v, win_len, row_size=200, va_pct=70.0, ltf_df=None, ev_idx=None):
    """200 Satir CLV FRVP (Pine Script Bolum 7 ile birebir kapali mum kilidi + 2-satir VA)."""
    n = len(c)
    end_i = (n - 1) if ev_idx is None else max(0, min(n - 1, ev_idx))
    s0 = max(0, end_i - win_len + 1)
    hs, ls, cs, os_, vs = h[s0:end_i + 1], l[s0:end_i + 1], c[s0:end_i + 1], o[s0:end_i + 1], v[s0:end_i + 1]
    hi_52 = float(np.max(hs))
    lo_52 = float(np.min(ls))
    span = max(hi_52 - lo_52, max(float(cs[-1]) * 1e-4, 1e-9))
    rh = span / float(row_size)
    has_vol = float(np.sum(vs)) > 0

    u_v = np.zeros(row_size, dtype=float)
    d_v = np.zeros(row_size, dtype=float)

    def _add_arrays(ah, al, ac, ao, av):
        tot = 0.0
        for bh, bl, bc, bo, bv in zip(ah, al, ac, ao, av):
            eff_v = float(bv) if has_vol else 1.0
            if eff_v <= 0 or not math.isfinite(bh) or not math.isfinite(bl):
                continue
            brng = bh - bl
            if brng > 0:
                up_f = max(0.0, min(1.0, (bc - bl) / brng))
            else:
                up_f = 1.0 if bc > bo else (0.0 if bc < bo else 0.5)
            dn_f = 1.0 - up_f
            r0 = max(0, min(row_size - 1, int(math.floor((bl - lo_52) / rh))))
            r1 = max(r0, min(row_size - 1, int(math.floor((bh - lo_52) / rh))))
            if brng <= 0:
                u_v[r0] += eff_v * up_f
                d_v[r0] += eff_v * dn_f
                tot += eff_v
            else:
                for r in range(r0, r1 + 1):
                    rb = lo_52 + r * rh
                    ovl = max(0.0, min(bh, rb + rh) - max(bl, rb))
                    if ovl > 0:
                        vp = eff_v * (ovl / brng)
                        u_v[r] += vp * up_f
                        d_v[r] += vp * dn_f
                        tot += vp
        return tot

    tot_v = 0.0
    if ltf_df is not None and len(ltf_df) >= 20:
        lh = ltf_df["High"].to_numpy(dtype=float)
        ll = ltf_df["Low"].to_numpy(dtype=float)
        lc = ltf_df["Close"].to_numpy(dtype=float)
        lo = ltf_df["Open"].to_numpy(dtype=float)
        lv = ltf_df["Volume"].to_numpy(dtype=float)
        tot_v = _add_arrays(lh, ll, lc, lo, lv)
    if tot_v <= 0:
        tot_v = _add_arrays(hs, ls, cs, os_, vs)

    if tot_v <= 0:
        mid = (hi_52 + lo_52) / 2.0
        return hi_52, lo_52, mid, hi_52, lo_52

    row_tot = u_v + d_v
    poc_i = int(np.argmax(row_tot))
    targ = tot_v * (va_pct / 100.0)
    acc = float(row_tot[poc_i])
    ui = poc_i
    li = poc_i

    while acc < targ and (ui < row_size - 1 or li > 0):
        u1 = float(row_tot[ui + 1]) if ui + 1 < row_size else 0.0
        u2 = float(row_tot[ui + 2]) if ui + 2 < row_size else 0.0
        d1 = float(row_tot[li - 1]) if li - 1 >= 0 else 0.0
        d2 = float(row_tot[li - 2]) if li - 2 >= 0 else 0.0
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

    poc_lvl = lo_52 + (poc_i + 0.5) * rh
    vah_lvl = lo_52 + (ui + 1) * rh
    val_lvl = lo_52 + li * rh
    return hi_52, lo_52, poc_lvl, vah_lvl, val_lvl


def calc_mtf_core(df, lf, ls, w_len, is_open):
    """TradingView f_mtf_core + f_mtf_score ile birebir MTF durumu (-2..+2)."""
    if df is None or len(df) < lf:
        return 0
    h = df["High"].to_numpy(dtype=float)
    l = df["Low"].to_numpy(dtype=float)
    c = df["Close"].to_numpy(dtype=float)
    v = df["Volume"].to_numpy(dtype=float)
    n = len(c)
    sf = calc_sma_series(c, lf)
    ss = calc_sma_series(c, ls)

    end = (n - 2) if (is_open and n >= 2) else (n - 1)
    if end < lf - 1 or not math.isfinite(sf[end]):
        return 0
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
    abv_vw = c1 > vw1
    blw_vw = c1 < vw1
    abv_pc = c1 > poc1
    blw_pc = c1 < poc1
    if sma_b2 and abv_vw and abv_pc:
        return 2
    if sma_s2 and blw_vw and blw_pc:
        return -2
    bc = (2 if sma_b2 else (1 if sma_b1 else 0)) + (1 if abv_vw else 0) + (1 if abv_pc else 0)
    sc = (2 if sma_s2 else (1 if not sma_b1 else 0)) + (1 if blw_vw else 0) + (1 if blw_pc else 0)
    return 1 if bc > sc else (-1 if sc > bc else 0)


def calc_idx_metrics(df, tf_tag, is_crp=False, ev_off=0):
    """TradingView f_idx_metrics + ev_off ile birebir endeks degisimi, RS ve rejim."""
    if df is None or len(df) < 5:
        return None
    lf = 12 if tf_tag == "1A" else (10 if tf_tag == "1H" else 50)
    ls = 36 if tf_tag == "1A" else (40 if tf_tag == "1H" else 200)
    w_len = 12 if tf_tag == "1A" else (52 if tf_tag == "1H" else (365 if is_crp else 252))
    rs_len = 12 if tf_tag == "1A" else 20
    rs_mid = 24 if tf_tag == "1A" else (52 if tf_tag == "1H" else (90 if is_crp else 63))

    h = df["High"].to_numpy(dtype=float)
    l = df["Low"].to_numpy(dtype=float)
    c = df["Close"].to_numpy(dtype=float)
    o = df["Open"].to_numpy(dtype=float)
    v = df["Volume"].to_numpy(dtype=float)
    n = len(c)
    ei = max(0, n - 1 - ev_off) if n >= 2 else (n - 1)

    vw_val, _, _, _, _ = calc_rolling_vwap(h, l, c, v, w_len, ev_idx=ei)
    sf = calc_sma_series(c, lf)
    ss = calc_sma_series(c, ls)
    last_c = float(c[ei])
    c_12 = float(c[ei - w_len]) if ei >= w_len else float(o[0])
    b_ch = ((last_c - float(c[ei - 1])) / float(c[ei - 1])) * 100.0 if ei >= 1 and c[ei - 1] != 0 else None
    m_ch = ((last_c - c_12) / c_12) * 100.0 if c_12 != 0 else None
    rs_ch = ((last_c - float(c[ei - rs_len])) / float(c[ei - rs_len])) * 100.0 if ei >= rs_len and c[ei - rs_len] != 0 else None
    rs_m_ch = ((last_c - float(c[ei - rs_mid])) / float(c[ei - rs_mid])) * 100.0 if ei >= rs_mid and c[ei - rs_mid] != 0 else None

    reg = 0
    if math.isfinite(sf[ei]):
        sf_up = ei >= 1 and math.isfinite(sf[ei - 1]) and sf[ei] >= sf[ei - 1]
        ss_v = float(ss[ei]) if math.isfinite(ss[ei]) else None
        abv_vw = last_c > vw_val
        blw_vw = last_c < vw_val
        sma_b2 = (last_c > sf[ei]) if ss_v is None else (last_c > sf[ei] and last_c > ss_v)
        sma_s2 = (last_c < sf[ei]) if ss_v is None else (last_c < sf[ei] and last_c < ss_v)
        sma_b1 = (last_c > sf[ei]) if ss_v is None else (last_c > ss_v or (last_c > sf[ei] and sf_up))
        i_bc = (2 if sma_b2 else (1 if sma_b1 else 0)) + (1 if abv_vw else 0)
        i_sc = (2 if sma_s2 else (1 if not sma_b1 else 0)) + (1 if blw_vw else 0)
        if sma_b2 and abv_vw:
            reg = 2
        elif sma_s2 and blw_vw:
            reg = -2
        else:
            reg = 1 if i_bc > i_sc else (-1 if i_sc > i_bc else 0)

    return {"b_ch": b_ch, "m_ch": m_ch, "rs_ch": rs_ch, "rs_m_ch": rs_m_ch, "reg": reg, "last_c": last_c}
# ============================================================================
# TEK ZAMAN DILIMI (1G / 1H / 1A) KURUMSAL KARAR MOTORU (TV FINAL 1:1)
# ============================================================================
def classify_decision(k_lbl):
    """Saf Alim Kovasi: Guclu Alim & Alim Basladi -> buy; Gap/Direnc -> wait; Stop/Kalkan -> pot."""
    if k_lbl in ("Güçlü Alım", "Alım Başladı"):
        return "buy"
    if k_lbl in ("Trend Güçlü · Tut", "Aşırı Primli · Tut"):
        return "hold"
    if k_lbl in ("Kâr Al ⚠", "Satış Başladı", "Güçlü Satış"):
        return "sell"
    if k_lbl == "Nakitte Kal":
        return "cash"
    if k_lbl in ("Onay Bekle", "Direnç · Bekle", "Uzamış · Bekle", "Denge · Bekle", "Gap Uzadı · Bekle"):
        return "wait"
    return "pot"


def analyze_tf(df, tf_tag, yahoo_sym, sym, mkt, usd_rate, mtf_w, mtf_m,
               idx_pair, idx_name, dxy_corr, now_utc, ltf_df=None, is_crp=False,
               earn_days=None, vix_c=None, vix_prev=None, synth_last=False):
    if df is None or len(df) < 15:
        return None

    is_tf_m = (tf_tag == "1A")
    is_tf_w = (tf_tag == "1H")
    is_tf_d = (tf_tag == "1G")
    is_self_btc = is_crp and (sym == "BTC")

    win_52 = 12 if is_tf_m else (52 if is_tf_w else (365 if is_crp else 252))
    rvol_len = 12 if is_tf_m else 20
    sma_f_len = 12 if is_tf_m else (10 if is_tf_w else 50)
    sma_s_len = 36 if is_tf_m else (40 if is_tf_w else 200)
    sma_nm_f = "SMA 12A" if is_tf_m else ("SMA 10H" if is_tf_w else "SMA 50")
    sma_nm_s = "SMA 36A" if is_tf_m else ("SMA 40H" if is_tf_w else "SMA 200")
    sma_sn_f = "SMA12A" if is_tf_m else ("SMA10H" if is_tf_w else "SMA50")
    sma_sn_s = "SMA36A" if is_tf_m else ("SMA40H" if is_tf_w else "SMA200")
    rs_len = 12 if is_tf_m else 20
    rs_mid_len = 24 if is_tf_m else (52 if is_tf_w else (90 if is_crp else 63))
    use_2c_conf = is_tf_d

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
    eval_c, eval_h, eval_l = float(c[ev_idx]), float(h[ev_idx]), float(l[ev_idx])
    if eval_c <= 0 or not math.isfinite(eval_c):
        return None
    eval_dt = df.index[ev_idx].strftime("%m.%Y" if is_tf_m else "%d.%m")

    # Bayat Veri (Stale Data) Kilidi — 1G Hisse 11.5g (Bayram/Golden Week Korumali)
    stale_days = (35.5 if is_crp else 45.5) if is_tf_m else ((9.5 if is_crp else 14.5) if is_tf_w else (2.5 if is_crp else 11.5))
    age_days = (now_utc.replace(tzinfo=None) - pd.Timestamp(df.index[-1]).to_pydatetime()).total_seconds() / 86400.0
    is_stale = age_days > stale_days

    # Bilanco (<=7 Gun) & Makro VIX (>=25 / >=32, Guvenli Liman Muaf, Acik Mum Zirve Hafizali)
    earn_risk = (mkt not in ("CRYPTO", "ETF")) and (earn_days is not None) and (0 <= earn_days <= 7)
    vix_apply = sym not in SAFE_HAVEN_SYMS
    vix_eff = None
    if vix_apply:
        v_raw_ok = (vix_c is not None) and math.isfinite(vix_c)
        v_prv = vix_prev if (ev_off == 1 and vix_prev is not None and math.isfinite(vix_prev)) else (vix_c if v_raw_ok else None)
        if v_raw_ok and v_prv is not None:
            vix_eff = max(float(vix_c), float(v_prv))
        elif v_raw_ok:
            vix_eff = float(vix_c)
        elif v_prv is not None:
            vix_eff = float(v_prv)
    vix_high = vix_apply and (vix_eff is not None) and (vix_eff >= 25.0)
    vix_panic = vix_apply and (vix_eff is not None) and (vix_eff >= 32.0)

    # Capraz saat dilimi korumali endeks secimi (acik endeks mumu asla kapali hisseye sizmaz)
    if isinstance(idx_pair, dict) and "ev" in idx_pair:
        b_ev = idx_pair["ev"]
        if b_ev == 0 and ev_off == 1:
            dt0 = idx_pair.get("dt0")
            cur_d = df.index[-1].date()
            if dt0 is not None:
                same_per = (
                    (dt0.year == cur_d.year and dt0.month == cur_d.month) if is_tf_m
                    else (dt0.isocalendar()[:2] == cur_d.isocalendar()[:2] if is_tf_w else dt0 == cur_d)
                )
                if same_per:
                    b_ev = 1
        idx_info = idx_pair.get(b_ev)
    else:
        idx_info = idx_pair.get(ev_off) if isinstance(idx_pair, dict) else idx_pair

    atr14_s = calc_atr_series(h, l, c, 14)
    atr5_s = calc_atr_series(h, l, c, 5)
    atr20_s = calc_atr_series(h, l, c, 20)
    atr14 = float(atr14_s[ev_idx]) if math.isfinite(atr14_s[ev_idx]) else eval_c * 0.02
    atr_pct = (atr14 / max(eval_c, 1e-9)) * 100.0
    touch_tol = min(max(atr14 * 0.25, eval_c * 0.003), eval_c * 0.015)

    v_sma_s = calc_sma_series(v, rvol_len)
    vs5_s = calc_sma_series(v, 5)
    vs20_s = calc_sma_series(v, 20)
    cum_v = np.cumsum(v)

    def _vol_sma_at(i):
        if i > 0 and math.isfinite(v_sma_s[i - 1]) and v_sma_s[i - 1] > 0:
            return float(v_sma_s[i - 1])
        if math.isfinite(v_sma_s[i]) and v_sma_s[i] > 0:
            return float(v_sma_s[i])
        if i > 0:
            return float((cum_v[i] - v[i]) / float(i))
        return float(v[i])

    vol_sma_ev = _vol_sma_at(ev_idx)
    has_vol = (vol_sma_ev > 0) and (float(np.sum(v[max(0, ev_idx - win_52 + 1):ev_idx + 1])) > 0)

    def _clv_at(i):
        if h[i] > l[i]:
            return max(0.0, min(1.0, (c[i] - l[i]) / (h[i] - l[i])))
        return 1.0 if c[i] > o[i] else (0.0 if c[i] < o[i] else 0.5)

    clv_now = _clv_at(n - 1)

    atr5_prev = float(atr5_s[ev_idx - 1]) if ev_idx >= 1 and math.isfinite(atr5_s[ev_idx - 1]) else None
    atr20_prev = float(atr20_s[ev_idx - 1]) if ev_idx >= 1 and math.isfinite(atr20_s[ev_idx - 1]) else None
    vs5_prev = float(vs5_s[ev_idx - 1]) if ev_idx >= 1 and math.isfinite(vs5_s[ev_idx - 1]) else None
    vs20_prev = float(vs20_s[ev_idx - 1]) if ev_idx >= 1 and math.isfinite(vs20_s[ev_idx - 1]) else None
    vcp_ready = (
        atr5_prev is not None and atr20_prev is not None and atr20_prev > 0
        and (atr5_prev / atr20_prev < 0.80)
        and (not has_vol or (vs5_prev is not None and vs20_prev is not None and vs5_prev < vs20_prev * 0.90))
    )

    turn_s = calc_sma_series(c * v, 20)
    avg_turn = float(turn_s[ev_idx]) if math.isfinite(turn_s[ev_idx]) else float(np.mean((c * v)[:ev_idx + 1]))
    liq_tf_mult = (30.0 if is_crp else 21.0) if is_tf_m else ((7.0 if is_crp else 5.0) if is_tf_w else 1.0)
    day_turn_usd = (avg_turn * usd_rate / liq_tf_mult) if (has_vol and usd_rate is not None and avg_turn > 0) else None
    is_illiquid = (MIN_LIQ_M > 0.0 and has_vol and day_turn_usd is not None and day_turn_usd < MIN_LIQ_M * 1e6)
    tf_ext_cap = 14.0 if is_tf_m else (10.0 if is_tf_w else 6.5)
    max_entry_dist = min(1.8 * atr_pct, tf_ext_cap)

    s_sim = max(0, ev_idx - 40)
    confirm_c = confirm_o = confirm_h = confirm_l = None
    confirm_clv, confirm_rvol = 0.5, 1.0
    confirm_lo_wick = confirm_hi_wick = 0.0
    confirm_lo5 = confirm_hi5 = None
    conf_div_shld = False
    h52_wait_lvl = l52_wait_lvl = h52_brk_lvl = l52_brk_lvl = None
    h52_prev_abv = l52_prev_blw = False
    h52_sig_fast = h52_sig_2c = l52_sig_fast = l52_sig_2c = False
    cf_c, cf_pc, cf_o, cf_clv, cf_rv, cf_atr = [], [], [], [], [], []

    for i in range(s_sim, ev_idx + 1):
        prev_cc = confirm_c
        prev_h52_w, prev_l52_w = h52_wait_lvl, l52_wait_lvl
        ci, oi, hi_i, lo_i = float(c[i]), float(o[i]), float(h[i]), float(l[i])
        clv_i = _clv_at(i)
        vs_i = _vol_sma_at(i)
        rv_i = (float(v[i]) / vs_i) if (has_vol and vs_i > 0) else 1.0
        atr_i = float(atr14_s[i]) if math.isfinite(atr14_s[i]) else ci * 0.02
        brng_i = max(hi_i - lo_i, max(ci * 1e-6, 1e-9))
        lw_i = (min(oi, ci) - lo_i) / brng_i
        hw_i = (hi_i - max(oi, ci)) / brng_i
        div_i = float(div[i])
        div_sh_i = (div_i > 0) and (i > 0) and (c[i - 1] > 0) and ((ci + div_i) >= float(c[i - 1]) * 0.995)

        confirm_c, confirm_o, confirm_h, confirm_l = ci, oi, hi_i, lo_i
        confirm_clv, confirm_rvol = clv_i, rv_i
        confirm_lo_wick, confirm_hi_wick = lw_i, hw_i
        confirm_lo5 = float(np.min(l[i - 5:i])) if i >= 5 else None
        confirm_hi5 = float(np.max(h[i - 5:i])) if i >= 5 else None
        conf_div_shld = div_sh_i

        w0_p = max(0, i - win_52)
        conf_h52_p = float(np.max(h[w0_p:i])) if i > 0 else hi_i
        conf_l52_p = float(np.min(l[w0_p:i])) if i > 0 else lo_i

        c_acc_now = has_vol and rv_i >= 1.5 and clv_i >= 0.65 and ci >= oi
        c_dst_now = (not div_sh_i) and has_vol and rv_i >= 1.5 and clv_i <= 0.35 and ci <= oi
        c_grn_now = ci > oi and clv_i >= 0.55
        c_red_now = (not div_sh_i) and ci < oi and clv_i <= 0.45

        h52_buf = min(prev_h52_w * 0.005, atr_i * 0.25) if prev_h52_w is not None else 0.0
        h52_2c_ok = use_2c_conf and (prev_h52_w is not None) and oi > prev_h52_w and ci >= prev_h52_w + h52_buf and clv_i >= 0.45 and not c_dst_now
        h52_1st_ok = ci > conf_h52_p and c_grn_now and not h52_prev_abv
        h52_sig_2c = h52_2c_ok
        h52_sig_fast = (not h52_2c_ok) and h52_1st_ok and (c_acc_now or not use_2c_conf)
        h52_brk_lvl = prev_h52_w if h52_2c_ok else (conf_h52_p if h52_sig_fast else None)
        h52_wait_lvl = conf_h52_p if ((not h52_2c_ok) and h52_1st_ok and use_2c_conf and not c_acc_now) else None
        h52_prev_abv = ci > conf_h52_p

        l52_2c_ok = use_2c_conf and (prev_l52_w is not None) and ci < prev_l52_w and clv_i <= 0.55 and not c_acc_now and not div_sh_i
        l52_1st_ok = ci < conf_l52_p and c_red_now and not l52_prev_blw
        l52_sig_2c = l52_2c_ok
        l52_sig_fast = (not l52_2c_ok) and l52_1st_ok and (c_dst_now or not use_2c_conf)
        l52_brk_lvl = prev_l52_w if l52_2c_ok else (conf_l52_p if l52_sig_fast else None)
        l52_wait_lvl = conf_l52_p if ((not l52_2c_ok) and l52_1st_ok and use_2c_conf and not c_dst_now) else None
        l52_prev_blw = ci < conf_l52_p

        cf_c.insert(0, ci); cf_pc.insert(0, prev_cc); cf_o.insert(0, oi)
        cf_clv.insert(0, clv_i); cf_rv.insert(0, rv_i); cf_atr.insert(0, atr_i)
        if len(cf_c) > 4:
            cf_c.pop(); cf_pc.pop(); cf_o.pop(); cf_clv.pop(); cf_rv.pop(); cf_atr.pop()

    conf_high_vol = has_vol and confirm_rvol >= 1.5
    conf_is_green = (confirm_c is not None and confirm_o is not None and confirm_c > confirm_o and confirm_clv >= 0.55)
    conf_is_red = (not conf_div_shld) and (confirm_c is not None and confirm_o is not None and confirm_c < confirm_o and confirm_clv <= 0.45)
    conf_accum = conf_high_vol and confirm_clv >= 0.65 and confirm_c >= confirm_o
    conf_dist = (not conf_div_shld) and conf_high_vol and confirm_clv <= 0.35 and confirm_c <= confirm_o
    conf_absrb_bull = conf_high_vol and confirm_clv >= 0.50 and confirm_lo_wick >= 0.30 and not conf_dist
    conf_absrb = conf_high_vol and not conf_accum and not conf_dist
    base_bull_swp = has_vol and confirm_lo_wick >= 0.35 and confirm_clv >= 0.60 and confirm_rvol >= 1.4
    base_bear_swp = (not conf_div_shld) and has_vol and confirm_hi_wick >= 0.35 and confirm_clv <= 0.40 and confirm_rvol >= 1.4

    # Canli Temettu Duzeltmesi & Acil Frenler (Pine v6 Final 1:1)
    div_live = float(div[-1])
    is_ex_div_live = div_live > 0.0
    div_shld_live = is_ex_div_live and (n >= 2) and (c[-2] > 0) and ((live_c + div_live) >= float(c[-2]) * 0.995)
    live_px_eff = (live_c + div_live) if is_ex_div_live else live_c
    live_chg_pct = ((live_px_eff - confirm_c) / confirm_c) * 100.0 if (confirm_c and confirm_c > 0) else 0.0
    live_brake_thr = 3.0 if is_tf_m else (2.5 if is_tf_w else 1.5)
    live_red_brake = is_last_bar_open and (
        (live_chg_pct <= -live_brake_thr)
        or ((not div_shld_live) and live_c < live_o and clv_now <= 0.30 and confirm_c is not None and live_px_eff < confirm_c)
    )
    live_grn_brake = is_last_bar_open and (
        (live_chg_pct >= live_brake_thr)
        or (live_c > live_o and clv_now >= 0.70 and confirm_c is not None and live_px_eff > confirm_c)
    )

    def _fast_at(lvl, is_up, k):
        if not has_vol or k < 0 or k >= len(cf_c) or lvl is None:
            return False
        ck, pck, ok, clvk, rvk, atrk = cf_c[k], cf_pc[k], cf_o[k], cf_clv[k], cf_rv[k], cf_atr[k]
        if not (ck > lvl if is_up else ck < lvl):
            return False
        buf = min(lvl * 0.005, atrk * 0.25)
        vok = (rvk >= 1.5 and clvk >= 0.65 and ck >= lvl + buf and ck >= ok) if is_up else (
               rvk >= 1.5 and clvk <= 0.35 and ck <= lvl - buf and ck <= ok)
        frm = ((pck is not None and pck <= lvl) or ok <= lvl) if is_up else (
               (pck is not None and pck >= lvl) or ok >= lvl)
        return frm and vok

    def _fresh_fast(p0, is_up):
        if p0 is None or len(cf_c) == 0:
            return False
        last_dir_ok = (cf_clv[0] >= 0.45 and not conf_dist) if is_up else (cf_clv[0] <= 0.55 and not conf_accum and not conf_div_shld)
        if last_dir_ok and (eval_c > p0 if is_up else eval_c < p0):
            return _fast_at(p0, is_up, 0)
        return False

    def _fresh_brk(p0, p1, is_up):
        cnt = len(cf_c)
        lp1 = p0 if p1 is None else p1
        if p0 is None or cnt == 0 or not (eval_c > p0 if is_up else (eval_c < p0 and not conf_div_shld)):
            return False
        if _fresh_fast(p0, is_up):
            return True
        if use_2c_conf and cnt >= 2:
            c0, o0, c1, o1, pc1, clv0, atr0 = cf_c[0], cf_o[0], cf_c[1], cf_o[1], cf_pc[1], cf_clv[0], cf_atr[0]
            buf0 = min(p0 * 0.005, atr0 * 0.25)
            dir_ok = (o0 > p0 and c0 >= p0 + buf0 and c1 > lp1 and clv0 >= 0.45 and not conf_dist) if is_up else (
                      c0 < p0 and c1 < lp1 and clv0 <= 0.55 and not conf_accum)
            fr1 = ((pc1 is not None and pc1 <= lp1) or o1 <= lp1) if is_up else (
                   (pc1 is not None and pc1 >= lp1) or o1 >= lp1)
            return dir_ok and fr1 and not _fast_at(lp1, is_up, 1)
        if not use_2c_conf:
            c0, o0, pc0, clv0, atr0 = cf_c[0], cf_o[0], cf_pc[0], cf_clv[0], cf_atr[0]
            buf0 = min(p0 * 0.005, atr0 * 0.25)
            fr0 = ((pc0 is not None and pc0 <= p0) or o0 <= p0) if is_up else (
                   (pc0 is not None and pc0 >= p0) or o0 >= p0)
            return (c0 >= p0 + buf0 and c0 >= o0 and clv0 >= 0.50 and fr0) if is_up else (
                    c0 <= p0 - buf0 and c0 <= o0 and clv0 <= 0.50 and fr0)
        return False

    def _wait_brk(p0, p1):
        if p0 is None or len(cf_c) == 0:
            return 0
        c0, o0, pc0 = cf_c[0], cf_o[0], cf_pc[0]
        w_up_1g = use_2c_conf and eval_c > p0 and c0 > p0 and c0 >= o0 and ((pc0 is not None and pc0 <= p0) or o0 <= p0) and not _fresh_brk(p0, p1, True)
        w_dn_1g = use_2c_conf and (not conf_div_shld) and eval_c < p0 and c0 < p0 and c0 <= o0 and ((pc0 is not None and pc0 >= p0) or o0 >= p0) and not _fresh_brk(p0, p1, False)
        w_up_lv = is_last_bar_open and confirm_c is not None and confirm_c <= p0 and live_px_eff > p0 and not _fresh_brk(p0, p1, True)
        w_dn_lv = is_last_bar_open and confirm_c is not None and confirm_c >= p0 and live_px_eff < p0 and not _fresh_brk(p0, p1, False)
        if w_up_1g or w_up_lv:
            return 1
        if w_dn_1g or w_dn_lv:
            return -1
        return 0

    sma_f_s = calc_sma_series(c, sma_f_len)
    sma_s_s = calc_sma_series(c, sma_s_len)
    sma_fast = float(sma_f_s[ev_idx]) if math.isfinite(sma_f_s[ev_idx]) else None
    sma_fast_p1 = float(sma_f_s[ev_idx - 1]) if (ev_idx > 0 and math.isfinite(sma_f_s[ev_idx - 1])) else sma_fast
    sma_slow = float(sma_s_s[ev_idx]) if math.isfinite(sma_s_s[ev_idx]) else None
    sma_slow_p1 = float(sma_s_s[ev_idx - 1]) if (ev_idx > 0 and math.isfinite(sma_s_s[ev_idx - 1])) else sma_slow
    sma_slow_eff = sma_slow if sma_slow is not None else sma_fast

    s52 = max(0, ev_idx - win_52 + 1)
    up_52, dn_52 = 0.0, 0.0
    for i in range(s52, ev_idx + 1):
        ref_c = float(c[i - 1]) if i > 0 else float(o[i])
        tr_hi = max(float(h[i]), ref_c)
        tr_lo = min(float(l[i]), ref_c)
        cg = max(0.0, min(1.0, (float(c[i]) - tr_lo) / (tr_hi - tr_lo))) if tr_hi > tr_lo else _clv_at(i)
        up_52 += float(v[i]) * cg
        dn_52 += float(v[i]) * (1.0 - cg)
    tot_52 = up_52 + dn_52
    buy_pct_52w = (up_52 / tot_52) * 100.0 if (has_vol and tot_52 > 0) else None
    bp_i = int(r_half(max(0.0, min(100.0, buy_pct_52w)), 0)) if buy_pct_52w is not None else 50

    vwap_val, vwap_std, vwap_slp, vwap_p1, vwap_std_p1 = calc_rolling_vwap(h, l, c, v, win_52, ev_idx=ev_idx)
    vwap_u1, vwap_d1 = vwap_val + vwap_std, vwap_val - vwap_std
    vwap_u2, vwap_d2 = vwap_val + 2.0 * vwap_std, vwap_val - 2.0 * vwap_std
    vwap_u1_p1, vwap_d1_p1 = vwap_p1 + vwap_std_p1, vwap_p1 - vwap_std_p1
    vwap_u2_p1, vwap_d2_p1 = vwap_p1 + 2.0 * vwap_std_p1, vwap_p1 - 2.0 * vwap_std_p1
    vwap_z = ((eval_c - vwap_val) / vwap_std) if vwap_std > 0 else 0.0
    vwap_zr = r_half(vwap_z, 1)
    if vwap_zr == 0:
        vwap_zr = 0.0

    # Tam Sinirli Kapali Mum FRVP Dilimi + %85 LTF Doluluk Korumasi (Eksik 4H Profilini Reddeder)
    ltf_eff = None
    if ltf_df is not None and len(ltf_df) >= 20:
        exp_bars = ev_idx - s52 + 1
        if is_crp:
            st_ts = df.index[s52]
            if is_last_bar_open and (ev_idx + 1) < len(df):
                cand = ltf_df[(ltf_df.index >= st_ts) & (ltf_df.index < df.index[ev_idx + 1])]
            else:
                cand = ltf_df[ltf_df.index >= st_ts]
            min_req = max(20, int(exp_bars * (6 * 0.85 if is_tf_d else (42 * 0.85 if is_tf_w else 28 * 0.80))))
        else:
            en_ts = df.index[ev_idx]
            if s52 > 0:
                cand = ltf_df[(ltf_df.index > df.index[s52 - 1]) & (ltf_df.index <= en_ts)]
            else:
                st_ts = df.index[s52].replace(day=1) if is_tf_m else (df.index[s52] - pd.Timedelta(days=6))
                cand = ltf_df[(ltf_df.index >= st_ts) & (ltf_df.index <= en_ts)]
            min_req = max(20, exp_bars)
        if len(cand) >= min_req:
            ltf_eff = cand

    hi_52, lo_52, poc_lvl, vah_lvl, val_lvl = calc_frvp(h, l, c, o, v, win_52, 200, 70.0, ltf_df=ltf_eff, ev_idx=ev_idx)
    pos_52 = max(0.0, min(100.0, ((eval_c - lo_52) / (hi_52 - lo_52)) * 100.0)) if hi_52 > lo_52 else 50.0

    levels = [
        (vwap_u2, vwap_u2_p1, "VW +2σ", "+2σ", 1.2),
        (vah_lvl, vah_lvl, "VAH", "VAH", 2.0),
        (vwap_u1, vwap_u1_p1, "VW +1σ", "+1σ", 1.5),
        (poc_lvl, poc_lvl, "POC", "POC", 3.0),
        (vwap_val, vwap_p1, "VWAP", "VWAP", 3.0),
        (sma_fast, sma_fast_p1, sma_nm_f, sma_sn_f, 2.0),
        (sma_slow, sma_slow_p1, sma_nm_s, sma_sn_s, 3.0),
        (val_lvl, val_lvl, "VAL", "VAL", 2.0),
        (vwap_d1, vwap_d1_p1, "VW -1σ", "-1σ", 1.5),
        (vwap_d2, vwap_d2_p1, "VW -2σ", "-2σ", 1.2),
        (hi_52, hi_52, "52H Üst", "52H↑", 2.5),
        (lo_52, lo_52, "52H Alt", "52H↓", 2.5),
    ]

    n_abv, n_blw, w_abv, w_blw = 0, 0, 0.0, 0.0
    nr_res_d, nr_res_nm, nr_res_sn, nr_res_p = 1e10, "Yok", "", None
    nr_sup_d, nr_sup_nm, nr_sup_sn, nr_sup_p = 1e10, "Yok", "", None
    cls_d, cls_sn, cls_p = 1e10, "", None
    cls_str_d, cls_str_p = 1e10, None
    fb_hit, fb_fast, fb_sn, fb_d, fb_w = False, False, "", 1e10, -1.0
    fs_hit, fs_fast, fs_sn, fs_d, fs_w = False, False, "", 1e10, -1.0
    bnd_b_hit, bnd_b_sn, bnd_bd, bnd_bw = False, "", 1e10, -1.0
    bnd_s_hit, bnd_s_sn, bnd_sd, bnd_sw = False, "", 1e10, -1.0
    w2_dir, w2_sn, w2_d, w2_w = 0, "", 1e10, -1.0
    swp_b_hit, swp_b_sn, swp_b_d, swp_bw = False, "", 1e10, -1.0
    swp_s_hit, swp_s_sn, swp_s_d, swp_sw = False, "", 1e10, -1.0

    for i, (p, p1, nm, sn, w) in enumerate(levels):
        is_str = i in (1, 3, 4, 5, 6, 7)
        is_str_sr = is_str or i in (10, 11)
        if p is None or not math.isfinite(p):
            continue
        df_pct = (abs(eval_c - p) / max(eval_c, 1e-9)) * 100.0
        if df_pct < cls_d:
            cls_d, cls_sn, cls_p = df_pct, sn, p
        if is_str_sr and df_pct < cls_str_d:
            cls_str_d, cls_str_p = df_pct, p
        if base_bull_swp and confirm_l < p and confirm_c > p and eval_c > p and (w > swp_bw or (w == swp_bw and df_pct < swp_b_d)):
            swp_b_hit, swp_b_sn, swp_b_d, swp_bw = True, sn, df_pct, w
        if base_bear_swp and confirm_h > p and confirm_c < p and eval_c < p and (w > swp_sw or (w == swp_sw and df_pct < swp_s_d)):
            swp_s_hit, swp_s_sn, swp_s_d, swp_sw = True, sn, df_pct, w
        if eval_c >= p:
            n_abv += 1
            w_abv += w
            if p < eval_c and is_str_sr and df_pct < nr_sup_d:
                nr_sup_d, nr_sup_nm, nr_sup_sn, nr_sup_p = df_pct, nm, sn, p
        else:
            n_blw += 1
            w_blw += w
            if is_str_sr and df_pct < nr_res_d:
                nr_res_d, nr_res_nm, nr_res_sn, nr_res_p = df_pct, nm, sn, p
        if i <= 9:
            ff_b = _fresh_fast(p, True)
            fb = ff_b or _fresh_brk(p, p1, True)
            ff_s = _fresh_fast(p, False)
            fs = ff_s or _fresh_brk(p, p1, False)
            if is_str:
                if fb and (w > fb_w or (w == fb_w and df_pct < fb_d)):
                    fb_hit, fb_fast, fb_sn, fb_d, fb_w = True, ff_b, sn, df_pct, w
                if fs and (w > fs_w or (w == fs_w and df_pct < fs_d)):
                    fs_hit, fs_fast, fs_sn, fs_d, fs_w = True, ff_s, sn, df_pct, w
                wd = _wait_brk(p, p1)
                if wd != 0 and (w > w2_w or (w == w2_w and df_pct < w2_d)):
                    w2_dir, w2_sn, w2_d, w2_w = wd, sn, df_pct, w
            else:
                if fb and (w > bnd_bw or (w == bnd_bw and df_pct < bnd_bd)):
                    bnd_b_hit, bnd_b_sn, bnd_bd, bnd_bw = True, sn, df_pct, w
                if fs and (w > bnd_sw or (w == bnd_sw and df_pct < bnd_sd)):
                    bnd_s_hit, bnd_s_sn, bnd_sd, bnd_sw = True, sn, df_pct, w

    h52_fresh = eval_c >= hi_52 * 0.98 and not live_red_brake and not (is_last_bar_open and live_c < live_o and vwap_zr >= 2.0)
    l52_fresh = eval_c <= lo_52 * 1.02 and not live_grn_brake and not (is_last_bar_open and live_c > live_o and vwap_zr <= -2.0)
    if h52_fresh and (h52_sig_fast or h52_sig_2c) and h52_brk_lvl is not None and eval_c >= h52_brk_lvl:
        fb_hit, fb_fast, fb_sn, fb_d, fb_w = True, (h52_sig_fast and conf_accum), "52H↑", 0.0, 3.2
    elif h52_fresh and h52_wait_lvl is not None and eval_c >= h52_wait_lvl and (w2_dir == 0 or 3.2 > w2_w):
        w2_dir, w2_sn, w2_d, w2_w = 1, "52H↑", 0.0, 3.2
    if l52_fresh and (l52_sig_fast or l52_sig_2c) and l52_brk_lvl is not None and eval_c <= l52_brk_lvl:
        fs_hit, fs_fast, fs_sn, fs_d, fs_w = True, (l52_sig_fast and conf_dist), "52H↓", 0.0, 3.2
    elif l52_fresh and l52_wait_lvl is not None and eval_c <= l52_wait_lvl and (w2_dir == 0 or 3.2 > w2_w):
        w2_dir, w2_sn, w2_d, w2_w = -1, "52H↓", 0.0, 3.2

    valid_bull_swp = base_bull_swp and (swp_b_hit or vwap_zr <= -1.0 or (confirm_lo5 is not None and confirm_l < confirm_lo5 and confirm_c > confirm_lo5))
    valid_bear_swp = base_bear_swp and (swp_s_hit or vwap_zr >= 1.0 or (confirm_hi5 is not None and confirm_h > confirm_hi5 and confirm_c < confirm_hi5))

    eff_idx_dxy = (idx_name == "DXY")
    sym_bar_chg = ((eval_c - float(c[ev_idx - 1])) / float(c[ev_idx - 1])) * 100.0 if ev_idx >= 1 and c[ev_idx - 1] != 0 else None
    sym_12m_chg = ((eval_c - float(c[ev_idx - win_52])) / float(c[ev_idx - win_52])) * 100.0 if ev_idx >= win_52 and c[ev_idx - win_52] != 0 else (((eval_c - float(o[0])) / float(o[0])) * 100.0 if o[0] != 0 else None)
    sym_rs_chg = ((eval_c - float(c[ev_idx - rs_len])) / float(c[ev_idx - rs_len])) * 100.0 if ev_idx >= rs_len and c[ev_idx - rs_len] != 0 else sym_bar_chg
    sym_rs_mid = ((eval_c - float(c[ev_idx - rs_mid_len])) / float(c[ev_idx - rs_mid_len])) * 100.0 if ev_idx >= rs_mid_len and c[ev_idx - rs_mid_len] != 0 else None

    idx_bar_chg = None if is_self_btc else (idx_info["b_ch"] if idx_info else None)
    idx_12m_chg = None if is_self_btc else (idx_info["m_ch"] if idx_info else None)
    idx_rs_chg = None if is_self_btc else (idx_info["rs_ch"] if idx_info else None)
    idx_rs_mid = None if is_self_btc else (idx_info["rs_m_ch"] if idx_info else None)
    idx_reg = 0 if is_self_btc else (idx_info["reg"] if idx_info else 0)

    eff_rs_diff = (sym_rs_chg - idx_rs_chg) if (sym_rs_chg is not None and idx_rs_chg is not None) else (
        (sym_bar_chg - idx_bar_chg) if (sym_bar_chg is not None and idx_bar_chg is not None) else None
    )
    mid_rs_diff = (sym_rs_mid - idx_rs_mid) if (sym_rs_mid is not None and idx_rs_mid is not None) else None
    rs_comp = (eff_rs_diff * 0.50 + mid_rs_diff * 0.50) if (eff_rs_diff is not None and mid_rs_diff is not None) else eff_rs_diff

    rs_thr = 1.5 if idx_rs_chg is not None else 0.2
    idx_ok = (not is_self_btc) and ((idx_bar_chg is not None) or (idx_12m_chg is not None))
    eff_idx_reg = dxy_corr * idx_reg
    idx_reg_pos = dxy_corr != 0 and eff_idx_reg >= 1
    idx_reg_neg = dxy_corr != 0 and eff_idx_reg <= -1
    idx_reg_br = dxy_corr != 0 and eff_idx_reg <= -2
    idx_12_neg = dxy_corr != 0 and idx_12m_chg is not None and (idx_12m_chg > 0 if dxy_corr == -1 else idx_12m_chg < 0)
    is_rs_lead = False if is_self_btc else (
        (sym_rs_chg is not None and sym_rs_chg >= 2.0 and (sym_rs_mid is None or sym_rs_mid >= 0.0))
        if eff_idx_dxy else
        (rs_comp is not None and rs_comp >= rs_thr and (eff_rs_diff is None or eff_rs_diff > 0.0))
    )
    is_rs_cool = (not is_self_btc) and (not eff_idx_dxy) and (not is_rs_lead) and (rs_comp is not None) and (rs_comp >= rs_thr) and (eff_rs_diff is not None) and (eff_rs_diff <= 0.0)
    is_rs_weak = False if is_self_btc else (
        (sym_rs_chg is not None and sym_rs_chg <= -2.0 and (sym_rs_mid is None or sym_rs_mid <= 0.0))
        if eff_idx_dxy else
        (rs_comp is not None and rs_comp <= -rs_thr and (eff_rs_diff is None or eff_rs_diff < 0.0))
    )
    idx_headw = idx_ok and dxy_corr != 0 and (idx_reg_br or (not is_rs_lead and (idx_reg_neg or idx_12_neg or is_rs_weak)))
    idx_crash_b = idx_ok and dxy_corr != 0 and idx_reg_br and not (is_rs_lead and (conf_accum or valid_bull_swp))

    kon_t = f"{nr_sup_sn} / {nr_res_sn}" if (nr_sup_sn and nr_res_sn) else ("52H↑ Üstü" if nr_sup_sn else ("52H↓ Altı" if nr_res_sn else "Açık Alan"))
    near_cls = cls_p is not None and ((eval_l <= cls_p <= eval_h) or cls_d <= 1.5 or abs(eval_c - cls_p) <= touch_tol)
    near_str_cl = cls_str_p is not None and ((eval_l <= cls_str_p <= eval_h) or cls_str_d <= 1.5 or abs(eval_c - cls_str_p) <= touch_tol)
    bull_win = fb_hit and (not fs_hit or fb_w > fs_w or (fb_w == fs_w and fb_d <= fs_d))
    bear_win = fs_hit and (not fb_hit or fs_w > fb_w or (fs_w == fb_w and fs_d < fb_d))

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

    bar_up_v = confirm_c is not None and confirm_o is not None and ((confirm_c > confirm_o) or (confirm_c == confirm_o and confirm_clv >= 0.55))
    bar_dn_v = (not conf_div_shld) and confirm_c is not None and confirm_o is not None and ((confirm_c < confirm_o) or (confirm_c == confirm_o and confirm_clv <= 0.45))
    rvol_r = r_half(confirm_rvol, 1)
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
    vol_t = f"{rvol_r:.1f}x {r_tag}" + ("⚠" if is_illiquid else "") if has_vol else "Hacimsiz"
    if not has_vol:
        vol_c = "n"

    has_bull_onay = (bull_win or valid_bull_swp) and not bear_win and not valid_bear_swp
    has_bear_onay = (bear_win or valid_bear_swp) and not bull_win and not valid_bull_swp
    wait_only = (w2_dir != 0) and not has_bull_onay and not has_bear_onay and not conf_dist
    abv_vw = eval_c >= vwap_val
    abv_f = sma_fast is not None and eval_c > sma_fast
    abv_s = sma_slow_eff is not None and eval_c > sma_slow_eff
    is_overext = nr_sup_d < 1e9 and nr_sup_d > max_entry_dist and not near_str_cl and (abv_vw or abv_f)
    z_ext, z_prem = vwap_zr >= 2.0, (1.0 <= vwap_zr < 2.0)
    z_dip, z_disc = vwap_zr <= -2.0, (-2.0 < vwap_zr < -0.3)
    mtf_ok, mtf_bear = (mtf_w >= 1 and mtf_m >= 1), (mtf_w <= -1 and mtf_m <= -1)
    vcp_valid = vcp_ready and not is_overext and not z_dip and not z_ext and not mtf_bear and (abv_vw or abv_f or abv_s)

    p_mak = (
        (10 if mtf_m >= 2 else 6 if mtf_m == 1 else 3 if mtf_m == 0 else 1 if mtf_m == -1 else 0)
        + (10 if mtf_w >= 2 else 6 if mtf_w == 1 else 3 if mtf_w == 0 else 1 if mtf_w == -1 else 0)
        + (9 if abv_s else 0) + (6 if abv_f else 0)
    )
    p_yap = (
        (10.0 if vwap_slp >= 0 else 7.0) if abv_vw else 2.0
    ) + (8.0 if eval_c >= poc_lvl else 1.0) + (
        (w_abv / (w_abv + w_blw)) * 7.0 if (w_abv + w_blw) > 0 else 3.5
    ) + (pos_52 / 100.0) * 5.0
    p_aki = min(25.0, (
        (11.0 if bp_i >= 55 else 7.0 if bp_i >= 50 else 4.0 if bp_i >= 45 else 1.0)
        + (10.0 if (valid_bull_swp or conf_accum) else (0.0 if (valid_bear_swp or conf_dist) else (7.0 if conf_is_green else 3.0)))
        + ((4.0 if fb_fast else 3.0) if bull_win else (0.0 if bear_win else 2.0))
        + (4.0 if (has_bull_onay and vcp_valid) else 0.0)
    ))
    p_rs = 5.0 if not idx_ok else (
        (10.0 if idx_reg_pos else 7.0) if is_rs_lead else (
            (0.0 if idx_reg_br else 2.0) if idx_headw else (7.0 if idx_reg_pos else 5.0)
        )
    )
    skor = int(r_half(max(0.0, min(100.0, p_mak + p_yap + p_aki + p_rs)), 0))

    wall_thr = max(2.5 if is_tf_m else (1.5 if is_tf_w else 0.8), min(8.0 if is_tf_m else (5.0 if is_tf_w else 3.5), atr_pct * 0.85))
    clr_thr = max(6.0 if is_tf_m else (4.0 if is_tf_w else 2.5), min(18.0 if is_tf_m else (12.0 if is_tf_w else 9.0), atr_pct * 2.20))
    stop_cap = max(atr_pct * 1.5, 0.8)
    sup_buf_pct = min(atr_pct * 0.35, 1.5)
    sup_near_cap = (nr_sup_d < 1e9) and (nr_sup_d <= stop_cap * 1.15)
    stop_pct = (nr_sup_d + sup_buf_pct) if sup_near_cap else stop_cap
    stop_is_atr = not sup_near_cap
    risk_pct = max(stop_pct, atr_pct * 0.75)
    rr_val = (nr_res_d / max(risk_pct, 0.25)) if nr_res_d < 1e9 else 99.0
    rr_ok_st, rr_bad = (rr_val >= 1.8), (nr_res_d < 1e9 and rr_val < 1.5)
    vol_ok, vol_dead = ((not has_vol) or confirm_rvol >= 0.90), (has_vol and confirm_rvol < 0.85)
    g_ok, r_ok = (conf_is_green or valid_bull_swp or conf_accum), (conf_is_red or valid_bear_swp or conf_dist)
    res_w, sup_w = (nr_res_d <= wall_thr), (nr_sup_d <= wall_thr)
    clr_u5, clr_d5 = (nr_res_d >= clr_thr), (nr_sup_d >= clr_thr)
    major_bear_brk = bear_win and (fs_sn in ("VWAP", "POC", sma_sn_f, sma_sn_s, "52H↓"))
    hard_sell_trig = conf_dist or valid_bear_swp or major_bear_brk
    is_52h_lead = (
        bull_win and fb_sn == "52H↑" and not has_bear_onay and g_ok and not live_red_brake
        and not conf_dist and abv_vw and abv_f and abv_s and mtf_ok and skor >= 72 and bp_i >= 52
        and not is_overext and not rr_bad and vwap_zr < 3.0
    )
    mid_rally_ok = (
        not abv_s and abv_f and (abv_vw or (poc_lvl is not None and eval_c >= poc_lvl))
        and (conf_accum or valid_bull_swp) and mtf_w >= 0 and mtf_m >= -1 and skor >= 55
        and rr_val >= 1.5 and not res_w and not is_overext
    )

    def _buy_gate(tgt, is_dip):
        if is_stale:
            return "Bayat Veri ⚠"
        if is_illiquid:
            return "Sığ Tahta · İzle"
        if earn_risk:
            return "Bilanço · İzle ⚠"
        if vol_dead:
            return "Zayıf Hacim · İzle"
        if (not is_dip) and idx_crash_b:
            return "Endeks Baskısı · İzle"
        if is_dip:
            return "Dip · Temkinli ⚠" if (idx_reg_br or vix_panic) else "Dip Dönüş · Pilot"
        return "Temkinli Al ⚠" if (idx_headw or vix_panic) else tgt

    def _sell_gate(sc_thr, in_prem):
        if is_stale:
            return "Bayat Veri ⚠"
        if in_prem:
            return "Satış Başladı" if (bear_win and (hard_sell_trig or not sup_w)) else "Kâr Al ⚠"
        if hard_sell_trig or not sup_w:
            return "Güçlü Satış" if (clr_d5 and vol_ok and skor <= sc_thr and bp_i <= 48) else "Satış Başladı"
        return "Nakitte Kal" if skor <= 32 else "Destek İzle"

    k_lbl = "Denge · Bekle"
    if is_stale:
        k_lbl = "Bayat Veri ⚠"
    elif z_ext:
        if conf_dist or valid_bear_swp or conf_is_red or live_red_brake or has_bear_onay or bnd_s_hit:
            k_lbl = "Kâr Al ⚠"
        elif is_52h_lead:
            k_lbl = _buy_gate("Güçlü Alım" if (fb_fast and is_rs_lead and vol_ok) else "Alım Başladı", False)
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
        if (has_bear_onay or (conf_dist and not has_bull_onay)) and not conf_absrb_bull and (hard_sell_trig or not live_grn_brake):
            k_lbl = _sell_gate(44, True)
        elif bnd_s_hit and not has_bull_onay and not conf_absrb_bull and not live_grn_brake:
            k_lbl = "Kâr Al ⚠" if bnd_s_sn == "+2σ" else "Düzeltme · İzle"
        elif live_red_brake or conf_is_red:
            k_lbl = "Düzeltme · İzle"
        elif is_52h_lead:
            k_lbl = "Direnç · Bekle" if res_w else _buy_gate("Güçlü Alım" if (fb_fast and is_rs_lead and vol_ok) else "Alım Başladı", False)
        elif vwap_zr < 1.5 and has_bull_onay and g_ok and not live_red_brake and skor >= 68 and abv_vw and abv_f and abv_s and mtf_ok and bp_i >= 52:
            k_lbl = "Direnç · Bekle" if (res_w or rr_bad) else ("Uzamış · Bekle" if is_overext else _buy_gate("Alım Başladı", False))
        elif skor >= 68 and abv_s and mtf_ok:
            k_lbl = "Trend Güçlü · Tut"
    elif z_dip:
        if (valid_bull_swp or ((has_bull_onay or bnd_b_hit) and conf_accum)) and g_ok and not live_red_brake:
            k_lbl = "Direnç · Bekle" if (res_w or rr_bad) else ("Uzamış · Bekle" if is_overext else _buy_gate("Dip Dönüş · Pilot", True))
        elif (has_bear_onay or (conf_dist and not has_bull_onay)) and r_ok and (hard_sell_trig or not live_grn_brake) and not conf_absrb_bull:
            k_lbl = _sell_gate(38, False)
        elif conf_absrb_bull or (sup_w and g_ok and not live_red_brake and (confirm_rvol >= 1.2 or skor > 35)):
            k_lbl = "Destek İzle"
        else:
            k_lbl = "Nakitte Kal" if skor <= 35 else "Destek İzle"
    elif z_disc:
        if (has_bear_onay or (conf_dist and not has_bull_onay)) and r_ok and (hard_sell_trig or not live_grn_brake) and not conf_absrb_bull:
            k_lbl = _sell_gate(40, False)
        elif has_bull_onay and g_ok and not live_red_brake:
            if res_w or rr_bad:
                k_lbl = "Direnç · Bekle"
            elif is_overext:
                k_lbl = "Uzamış · Bekle"
            elif mtf_bear:
                k_lbl = "Tepki · İzle"
            elif (abv_f or abv_s) and (conf_accum or valid_bull_swp) and mtf_w >= 0 and mtf_m >= -1 and skor >= 55 and bp_i >= 50 and rr_val >= 1.5:
                k_lbl = _buy_gate("Temkinli Al ⚠", False)
            else:
                k_lbl = "Tepki · İzle"
        elif skor <= 35 and not abv_s:
            k_lbl = "Nakitte Kal"
        elif sup_w or conf_absrb_bull:
            k_lbl = "Destek İzle"
    else:
        if (has_bear_onay or (conf_dist and not has_bull_onay)) and r_ok and (hard_sell_trig or not live_grn_brake) and not conf_absrb_bull:
            k_lbl = _sell_gate(44, False)
        elif has_bull_onay and g_ok and not live_red_brake:
            if res_w or rr_bad:
                k_lbl = "Direnç · Bekle"
            elif is_overext:
                k_lbl = "Trend Güçlü · Tut" if (skor >= 70 and abv_f and abv_s) else "Uzamış · Bekle"
            elif mtf_bear:
                k_lbl = "Tepki · İzle"
            elif skor >= 72 and abv_vw and abv_f and abv_s and mtf_ok and bp_i >= 52 and clr_u5 and rr_ok_st:
                k_lbl = _buy_gate("Güçlü Alım", False)
            elif skor >= 58 and abv_vw and abv_f and abv_s and mtf_w >= 0 and mtf_m >= -1 and bp_i >= 50:
                k_lbl = _buy_gate("Alım Başladı", False)
            elif mid_rally_ok:
                k_lbl = _buy_gate("Temkinli Al ⚠", False)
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

    # Canli Seans Kurumsal Kalkanlari (Pine Script v6 Final ile 1:1 Birebir)
    gap_up_thr = max(3.5, min(7.5, atr_pct)) if is_tf_m else (max(2.5, min(5.5, atr_pct)) if is_tf_w else max(1.5, min(3.5, atr_pct)))
    stop_px_lvl = eval_c * (1.0 - stop_pct / 100.0)
    res_px_lvl = (eval_c * (1.0 + nr_res_d / 100.0)) if nr_res_d < 1e9 else None
    live_stop_d = ((live_px_eff - stop_px_lvl) / live_px_eff) * 100.0 if live_px_eff > 0 else stop_pct
    live_res_d = ((res_px_lvl - live_px_eff) / live_px_eff) * 100.0 if (res_px_lvl is not None and live_px_eff > 0) else 1e10
    live_risk_p = max(max(live_stop_d, 0.25), atr_pct * 0.75)
    live_rr = (live_res_d / live_risk_p) if res_px_lvl is not None else 99.0
    open_fade_pct = ((live_o - live_c) / live_o) * 100.0 if live_o > 0 else 0.0
    trap_fade_thr = max(1.0, atr_pct * 0.45)
    live_bull_trp = is_last_bar_open and (not div_shld_live) and (confirm_c is not None) and live_o > confirm_c and live_c < live_o and clv_now <= 0.35 and open_fade_pct >= trap_fade_thr
    live_gap_up = is_last_bar_open and (live_chg_pct >= gap_up_thr or (live_chg_pct >= 0.8 and res_px_lvl is not None and live_rr < 1.5))
    live_res_wall = is_last_bar_open and (not live_gap_up) and live_chg_pct > 0.0 and (res_px_lvl is not None) and live_res_d <= wall_thr
    live_stop_hit = is_last_bar_open and live_px_eff < stop_px_lvl
    is_buy_lbl = k_lbl in ("Güçlü Alım", "Alım Başladı", "Temkinli Al ⚠", "Dip Dönüş · Pilot", "Dip · Temkinli ⚠")
    is_sell_cash = k_lbl in ("Kâr Al ⚠", "Satış Başladı", "Güçlü Satış", "Nakitte Kal", "Bayat Veri ⚠")
    if live_stop_hit and not is_sell_cash:
        k_lbl = "Stop Altı · İzle ⚠"
    elif live_bull_trp and is_buy_lbl:
        k_lbl = "Düzeltme · İzle"
    elif live_gap_up and is_buy_lbl:
        k_lbl = "Gap Uzadı · Bekle"
    elif live_res_wall and is_buy_lbl:
        k_lbl = "Direnç · Bekle"

    # 1R / 0.5R / 0.35R Kademeli Pozisyon Agirligi (Pine v6 Final ile 1:1 Birebir)
    is_caut_buy = k_lbl in ("Temkinli Al ⚠", "Dip Dönüş · Pilot", "Dip · Temkinli ⚠")
    risk_mult = 0.35 if (vix_high and is_caut_buy) else (0.50 if (vix_high or is_caut_buy) else 1.0)
    eff_risk_r = RISK_R_PCT * risk_mult
    pos_w_pct = min(25.0, r_half((eff_risk_r / max(stop_pct, 0.5)) * 100.0, 1))
    pw_num = str(int(r_half(pos_w_pct, 0))) if pos_w_pct >= 10 else f"{pos_w_pct:.1f}".rstrip("0").rstrip(".")
    pw_s = f"Maks %{pw_num}" + ("⚡" if (vix_high or is_caut_buy) else "")

    d_sma50 = ((eval_c - sma_fast) / sma_fast) * 100.0 if (sma_fast and sma_fast > 0) else None
    d_sma200 = ((eval_c - sma_slow) / sma_slow) * 100.0 if (sma_slow and sma_slow > 0) else None
    liq_t = (fmt_usd(day_turn_usd) + ("⚠" if is_illiquid else "")) if day_turn_usd else "-"
    yapi_b = "VCP Hazır" if vcp_valid else ("Uzamış ⚠" if is_overext else ("Aşırı Prim" if z_ext else ("Aşırı İsk." if z_dip else "Normal")))
    if is_stale:
        yapi_t = "Bayat Veri ⚠"
    elif earn_risk:
        yapi_t = f"📅 Blnç {earn_days}g ⚠"
    elif vix_panic:
        yapi_t = f"VIX {int(r_half(vix_eff, 0))} ⚠"
    elif vix_high:
        yapi_t = f"{yapi_b} · VIX⚠"
    else:
        yapi_t = yapi_b

    pos_t = "Zirve" if pos_52 >= 97 else ("Dip" if pos_52 <= 3 else f"%{int(r_half(pos_52, 0))}")
    vw_dir = "↗" if vwap_slp > 0.12 else ("↘" if vwap_slp < -0.12 else "→")
    vw_zg = "Zrv" if z_ext else ("Prm" if z_prem else ("Dip" if z_dip else ("İsk" if z_disc else "Mrk")))
    vw_t = f"{'+' if vwap_zr > 0 else ''}{vwap_zr:.1f}σ {vw_zg} {vw_dir}"
    mtf_t = f"1H{mtf_icon(mtf_w)} 1A{mtf_icon(mtf_m)}"
    rr_s = "Açık" if nr_res_d >= 1e9 else ("9.9+R" if rr_val >= 9.9 else f"{r_half(rr_val, 1):.1f}R")
    sup_d_r = r_half(nr_sup_d, 1) if nr_sup_d < 1e9 else None
    res_d_r = r_half(nr_res_d, 1) if nr_res_d < 1e9 else None
    stp_d_r = r_half(stop_pct, 1)
    sd_str = ("0.0%" if sup_d_r == 0 else f"-{sup_d_r:.1f}%") if sup_d_r is not None else "-"
    rd_str = ("0.0%" if res_d_r == 0 else f"+{res_d_r:.1f}%") if res_d_r is not None else "-"
    st_str = f"-{stp_d_r:.1f}%"
    stp_px = round_px(stop_px_lvl)

    rs_t = (
        "BTC Ana Endeks" if is_self_btc else (
            f"{'12A' if is_tf_m else '20B'}: {fmt_pct(sym_rs_chg)}" if eff_idx_dxy else (
                "RS: -" if rs_comp is None else (
                    f"Lider {fmt_pct(rs_comp)}" if is_rs_lead else (
                        f"Soğuyor {fmt_pct(rs_comp)}" if is_rs_cool else (
                            f"Zayıf {fmt_pct(rs_comp)}" if is_rs_weak else f"Paralel {fmt_pct(rs_comp)}"
                        )
                    )
                )
            )
        )
    )
    i1_ic = f" {mtf_icon(eff_idx_reg)}" if idx_12m_chg is not None else ""
    i0_t = f"BTC {tf_tag}: {fmt_pct(sym_bar_chg)}" if is_self_btc else f"{idx_name} {tf_tag}: {fmt_pct(idx_bar_chg)}"
    i0_p = (sym_bar_chg is not None and sym_bar_chg >= 0) if is_self_btc else (idx_bar_chg is not None and ((idx_bar_chg < 0) if dxy_corr == -1 else (idx_bar_chg > 0)))
    i1_t = f"BTC 12A: {fmt_pct(sym_12m_chg)}" if is_self_btc else f"{idx_name} 12A: {fmt_pct(idx_12m_chg)}{i1_ic}"
    i1_r = (1 if (sym_12m_chg is not None and sym_12m_chg >= 0) else -1) if is_self_btc else eff_idx_reg

    swp_dir = "up" if valid_bull_swp else ("dn" if valid_bear_swp else "")
    cat = classify_decision(k_lbl)
    is_tf_bull = (k_lbl not in SHIELD_BLOCKED) and ((cat in ("buy", "hold")) or (skor >= 62 and cat not in ("sell", "cash") and abv_s and abv_vw))
    is_tf_bear = (cat in ("sell", "cash")) or (skor <= 35 and not abv_s)
    svp_dir = 1 if w_abv > w_blw else (-1 if w_blw > w_abv else 0)

    return {
        "k": k_lbl, "cat": cat, "sc": skor,
        "op": bool(is_last_bar_open), "syn": bool(is_pending_close), "edt": eval_dt, "stl": bool(is_stale),
        "on": ony_t, "oc": ony_c, "vl": vol_t, "vc": vol_c,
        "bp": bp_i, "sp": 100 - bp_i,
        "sfk": sma_nm_f, "ssk": sma_nm_s,
        "s50": fmt_pct(d_sma50), "s50p": (d_sma50 is not None and d_sma50 >= 0),
        "s200": fmt_pct(d_sma200), "s200p": (d_sma200 is not None and d_sma200 >= 0),
        "lq": liq_t, "ilq": is_illiquid, "yp": yapi_t, "vcp": vcp_valid, "vcpg": bool(vcp_valid and abv_vw and abv_s),
        "ern": bool(earn_risk), "vxh": bool(vix_high), "vxp": bool(vix_panic),
        "sv": f"{n_abv}Ü/{n_blw}A · {pos_t}", "svp": svp_dir,
        "kn": kon_t, "vw": vw_t, "vz": vwap_zr, "mtf": mtf_t, "mw": mtf_w, "mm": mtf_m,
        "rr": f"{rr_s} · %{r_half(atr_pct, 1):.1f}", "rrv": 99.0 if nr_res_d >= 1e9 else round(rr_val, 2),
        "pw": pw_s, "sn": nr_sup_nm, "spv": round_px(nr_sup_p), "sd": sd_str,
        "sa": bool(stop_is_atr), "st": st_str, "stp": stp_px,
        "rn": nr_res_nm, "rpv": round_px(nr_res_p), "rd": rd_str,
        "i0": i0_t, "i0p": i0_p, "i1": i1_t, "i1r": i1_r,
        "rs": rs_t,
        "rsp": False if is_self_btc else (sym_rs_chg >= 0 if (eff_idx_dxy and sym_rs_chg is not None) else is_rs_lead),
        "rsc": bool(is_rs_cool),
        "rsw": False if is_self_btc else (sym_rs_chg < 0 if (eff_idx_dxy and sym_rs_chg is not None) else is_rs_weak),
        "swp": bool(valid_bull_swp or valid_bear_swp), "swd": swp_dir,
        "tb": is_tf_bull, "tbr": is_tf_bear,
    }


# ============================================================================
# YAHOO VERI CEKME, RESMI KAPANIS KURTARMA & BINANCE 4H LTF + FUNDING MOTORU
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


def batch_download_with_retry(tickers, period, interval, min_rows=10, chunk_size=60, actions=False):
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
            print(f"[WARN] Chunk download error ({interval}): {e}")
        time.sleep(0.3)

    missing = [s for s in unique_syms if s not in result]
    if missing:
        print(f"[RETRY] {interval} icin {len(missing)} eksik sembol kurtariliyor...")
        for s in missing:
            for attempt in range(3):
                try:
                    if attempt == 0:
                        raw_s = yf.download(s, period=period, interval=interval, auto_adjust=False, actions=actions, progress=False)
                    else:
                        raw_s = yf.Ticker(s).history(period=period, interval=interval, auto_adjust=False, actions=actions)
                    df = clean_ohlcv(raw_s)
                    if df is not None and len(df) >= min_rows:
                        result[s] = df
                        break
                except Exception:
                    pass
                time.sleep(0.7)
    return result


def rescue_closed_market_1d(daily_map, hourly_map, sym_mkt_map, now_utc):
    """Kapanmis is gunlerinde (gece yarisi ve hafta sonu dahil) 60dk akisi olup 1d'de resmi mumu eksik kalan sembolleri tekil 1d ile kurtarir."""
    to_rescue = []
    for sym, h_df in hourly_map.items():
        d_df = daily_map.get(sym)
        if d_df is None or len(d_df) == 0 or h_df is None or len(h_df) == 0:
            continue
        mkt = sym_mkt_map.get(sym, "US")
        clk = get_market_clock(sym, mkt, now_utc)
        today_loc = clk["today_loc"]
        is_wknd = clk["is_wknd"]
        after_close = clk["after_close"]
        existing_dates = set(d_df.index.date)
        is_fut = sym in ("GC=F", "DX-Y.NYB") or sym.endswith("=F")
        try:
            h_idx = h_df.index
            if getattr(h_idx, "tz", None) is None:
                h_loc_dates = h_idx.tz_localize("UTC").tz_convert(clk["tz_name"]).date
            else:
                h_loc_dates = h_idx.tz_convert(clk["tz_name"]).date
            closed_dates = [
                d for d in set(h_loc_dates)
                if (is_fut or d.weekday() < 5) and ((d < today_loc) or (d == today_loc and (not is_wknd) and after_close))
            ]
            missing_closed = [d for d in closed_dates if d not in existing_dates]
            if not missing_closed:
                continue
            target_d = max(missing_closed)
            to_rescue.append((sym, target_d))
        except Exception:
            continue

    if not to_rescue:
        return 0

    rescued = 0
    target_map = dict(to_rescue)
    syms = list(target_map.keys())

    def _rescue_one(sym):
        try:
            raw_s = yf.Ticker(sym).history(period="1mo", interval="1d", auto_adjust=False, actions=True)
            df_s = clean_ohlcv(raw_s)
            if df_s is not None and len(df_s) > 0 and (target_map[sym] in set(df_s.index.date)):
                return sym, df_s
        except Exception:
            pass
        return sym, None

    with ThreadPoolExecutor(max_workers=10) as ex:
        futs = [ex.submit(_rescue_one, s) for s in syms]
        for f in as_completed(futs):
            try:
                sym, df_s = f.result()
                if df_s is not None and sym in daily_map:
                    merged = pd.concat([daily_map[sym], df_s])
                    daily_map[sym] = merged[~merged.index.duplicated(keep="last")].sort_index()
                    rescued += 1
            except Exception:
                pass

    print(f"[RESCUE] Kapali borsa resmi 1G kurtarma: {rescued}/{len(to_rescue)} (kalanlar onbellek/60dk ile doldurulur).")
    return rescued

def fetch_earnings_smart(assets_list, now_utc, prev_data, cache_hours=12.0, max_seconds=180):
    """Bilanco takvimini 12 saatte bir tam tarar (calendar + get_earnings_dates yedek); borsa yerel saatine gore ceil gun hesabi yapar."""
    today_d = now_utc.date()
    sym_mkt_map = {a[0]: a[4] for a in assets_list}
    prev_dates = prev_data.get("earnings_dates") if isinstance(prev_data.get("earnings_dates"), dict) else {}
    prev_ts_str = prev_data.get("earnings_updated_utc")

    use_cache = False
    if prev_ts_str and len(prev_dates) > 0:
        try:
            prev_dt = datetime.strptime(prev_ts_str, "%Y-%m-%d %H:%M UTC").replace(tzinfo=timezone.utc)
            if (now_utc - prev_dt).total_seconds() < cache_hours * 3600.0:
                use_cache = True
        except Exception:
            use_cache = False

    def _dates_to_days(d_map):
        out_days = {}
        for y_sym, dt_s in d_map.items():
            try:
                mkt_s = sym_mkt_map.get(y_sym, "US")
                clk = get_market_clock(y_sym, mkt_s, now_utc)
                tz = clk["tz"]
                today_loc = clk["today_loc"]
                if "T" in dt_s:
                    target_utc = datetime.strptime(dt_s[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)
                    target_loc_d = target_utc.astimezone(tz).date()
                else:
                    target_loc_d = datetime.strptime(dt_s[:10], "%Y-%m-%d").date()
                    target_utc = datetime(
                        target_loc_d.year, target_loc_d.month, target_loc_d.day, clk["cls_h"], clk["cls_m"], tzinfo=tz
                    ).astimezone(timezone.utc)
                if target_utc >= now_utc:
                    diff = int(math.ceil((target_utc - now_utc).total_seconds() / 86400.0))
                elif target_loc_d == today_loc:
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
        print(f"[4/6] Bilanco takvimi onbellekten kullanildi ({len(days_map)} yaklasan bilanco · son tarama: {prev_ts_str})")
        return days_map, prev_dates, prev_ts_str

    stock_syms = [a[0] for a in assets_list if a[4] not in ("ETF", "CRYPTO")]
    t_start = time.time()
    fresh_dates = {}
    timed_out = 0

    def _one(y_sym):
        if time.time() - t_start > max_seconds:
            return y_sym, None, True
        mkt_s = sym_mkt_map.get(y_sym, "US")
        today_loc = get_market_clock(y_sym, mkt_s, now_utc)["today_loc"]
        tkr = yf.Ticker(y_sym)
        try:
            cal = tkr.calendar
            if isinstance(cal, dict):
                ed = cal.get("Earnings Date")
                cands = []
                if isinstance(ed, (list, tuple)):
                    for x in ed:
                        try:
                            d = pd.Timestamp(x).date()
                            if d >= today_loc:
                                cands.append(d)
                        except Exception:
                            pass
                elif ed is not None:
                    d = pd.Timestamp(ed).date()
                    if d >= today_loc:
                        cands.append(d)
                if cands:
                    return y_sym, min(cands).strftime("%Y-%m-%d"), False
        except Exception:
            pass
        if time.time() - t_start <= max_seconds:
            try:
                ed_df = tkr.get_earnings_dates(limit=4)
                if ed_df is not None and len(ed_df) > 0:
                    fut_ts = []
                    for ts in ed_df.index:
                        try:
                            t_pd = pd.Timestamp(ts)
                            t_utc = t_pd.tz_convert("UTC").to_pydatetime() if t_pd.tzinfo is not None else t_pd.tz_localize("UTC").to_pydatetime()
                            if t_utc >= now_utc - timedelta(hours=12):
                                fut_ts.append(t_utc)
                        except Exception:
                            pass
                    if fut_ts:
                        return y_sym, min(fut_ts).strftime("%Y-%m-%dT%H:%M:%SZ"), False
            except Exception:
                pass
        return y_sym, None, False

    with ThreadPoolExecutor(max_workers=14) as ex:
        futs = [ex.submit(_one, s) for s in stock_syms]
        for f in as_completed(futs):
            try:
                s, dt_s, is_to = f.result()
                if is_to:
                    timed_out += 1
                if dt_s is not None:
                    fresh_dates[s] = dt_s
                elif s in prev_dates:
                    try:
                        pd_old = datetime.strptime(prev_dates[s][:10], "%Y-%m-%d").date()
                        if pd_old >= today_d - timedelta(days=1):
                            fresh_dates[s] = prev_dates[s]
                    except Exception:
                        pass
            except Exception:
                pass

    new_ts = now_utc.strftime("%Y-%m-%d %H:%M UTC")
    days_map = _dates_to_days(fresh_dates)
    print(f"[4/6] Bilanco tam tarama tamamlandi: {len(days_map)} yaklasan · {len(fresh_dates)} kayit · zaman asimi: {timed_out}")
    return days_map, fresh_dates, new_ts


def patch_daily_with_60m(daily_df, hourly_df, yahoo_sym, mkt, now_utc):
    """Canli seansta 60dk yama yapar; kapali borsada resmi 1d uzerine asla yazmaz, eksik 1d'yi synth_last=True ile isaretler."""
    if daily_df is None or hourly_df is None or len(hourly_df) == 0:
        return daily_df, False
    clk = get_market_clock(yahoo_sym, mkt, now_utc)
    tz_name = clk["tz_name"]
    today_loc = clk["today_loc"]
    mkt_open_now = clk["mkt_open_now"]
    synth_last = False

    try:
        h_df = hourly_df.copy()
        if getattr(h_df.index, "tz", None) is None:
            h_df.index = h_df.index.tz_localize("UTC").tz_convert(tz_name)
        else:
            h_df.index = h_df.index.tz_convert(tz_name)
        h_df["d_key"] = h_df.index.date
        agg = h_df.groupby("d_key").agg({
            "Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum",
        }).dropna(subset=["Close"])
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
                new_vals = [float(row["Open"]), float(row["High"]), float(row["Low"]), r_c, float(row["Volume"])]
                if has_div:
                    new_vals.append(0.0)
                patched.loc[ts] = new_vals
                date_to_ts[d_date] = ts
                if d_date > last_d_date:
                    last_d_date = d_date
                    synth_last = True
            elif d_date == last_d_date:
                tgt_ts = date_to_ts[d_date]
                old_v = float(patched.loc[tgt_ts, "Volume"])
                new_v = float(row["Volume"])
                if d_date == today_loc and mkt_open_now:
                    patched.loc[tgt_ts, "High"] = max(float(patched.loc[tgt_ts, "High"]), float(row["High"]))
                    patched.loc[tgt_ts, "Low"] = min(float(patched.loc[tgt_ts, "Low"]), float(row["Low"]))
                    patched.loc[tgt_ts, "Close"] = r_c
                    if new_v > old_v:
                        patched.loc[tgt_ts, "Volume"] = new_v
                else:
                    if old_v <= 0 and new_v > 0:
                        patched.loc[tgt_ts, "Volume"] = new_v
        return patched[~patched.index.duplicated(keep="last")].sort_index(), synth_last
    except Exception:
        return daily_df, False


def resample_ohlcv(df, rule):
    if df is None or len(df) == 0:
        return None
    agg_map = {"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}
    if "Dividends" in df.columns:
        agg_map["Dividends"] = "sum"
    res = df.resample(rule).agg(agg_map).dropna(subset=["Open", "High", "Low", "Close"])
    return res[res["Close"] > 0]


def merge_monthly_seamless(mo_10y_df, daily_df):
    d_mo = resample_ohlcv(daily_df, "ME")
    if mo_10y_df is None or len(mo_10y_df) < 12:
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
    n = len(c)
    last_c = float(c[-1])

    def _chg(bars_back):
        if n > bars_back and c[-1 - bars_back] > 0:
            return round(((last_c - float(c[-1 - bars_back])) / float(c[-1 - bars_back])) * 100.0, 2)
        if n >= 2 and c[0] > 0:
            return round(((last_c - float(c[0])) / float(c[0])) * 100.0, 2)
        return 0.0

    if is_crp:
        return {"c1g": _chg(1), "c1h": _chg(7), "c1a": _chg(30), "c3a": _chg(90), "c6a": _chg(180), "c12a": _chg(365)}
    return {"c1g": _chg(1), "c1h": _chg(5), "c1a": _chg(21), "c3a": _chg(63), "c6a": _chg(126), "c12a": _chg(252)}


def fetch_fx_rates():
    defaults = {
        "$": 1.0, "€": 1.08, "£": 1.27, "A$": 0.65, "₺": 0.025,
        "CHF ": 1.13, "kr": 0.145, "SEK ": 0.095, "NOK ": 0.092,
        "NT$": 0.031, "₩": 0.00072, "¥": 0.0066, "HK$": 0.128, "₹": 0.0118, "S$": 0.75,
    }
    fx_syms = [v[0] for v in FX_MAP.values()]
    raw_fx = batch_download_with_retry(fx_syms, period="5d", interval="1d", min_rows=1, chunk_size=20)
    rates = dict(defaults)
    for cur, (f_sym, direct) in FX_MAP.items():
        df = raw_fx.get(f_sym)
        if df is not None and len(df) > 0:
            px = float(df["Close"].iloc[-1])
            if px > 0 and math.isfinite(px):
                rates[cur] = px if direct else (1.0 / px)
    return rates


def build_compass(daily_map):
    out = []
    for y_sym, title, sub in COMPASS_SYMBOLS:
        df = daily_map.get(y_sym)
        if df is None or len(df) < 2:
            continue
        last_c = float(df["Close"].iloc[-1])
        prev_c = float(df["Close"].iloc[-2])
        chg = ((last_c - prev_c) / prev_c) * 100.0 if prev_c > 0 else 0.0
        out.append({"s": title, "sub": sub, "p": round(last_c, 2), "c": round(chg, 2)})
    return out


# ---------------- BINANCE SUNUCU MOTORU (50 COIN + 365G 4H LTF + FUNDING) ----------------
def bn_get_json(path, timeout=10, base_override=None, retries=3):
    bases = [base_override] if base_override else BINANCE_BASES
    for attempt in range(retries):
        for base in bases:
            url = base + path
            req = urllib.request.Request(url, headers={"User-Agent": "GlobalPiyasa/3.1"})
            try:
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    if resp.status == 200:
                        return json.loads(resp.read().decode("utf-8"))
            except Exception:
                continue
        if attempt + 1 < retries:
            time.sleep(0.35 * (attempt + 1))
    return None


def fetch_bn_funding_map():
    """Binance Futures tum paritelerin fonlama oranini tek istekte (%) ceker."""
    raw = bn_get_json("/fapi/v1/premiumIndex", timeout=10, base_override=BINANCE_FAPI_BASE)
    out = {}
    if isinstance(raw, list):
        for item in raw:
            try:
                sym = item.get("symbol", "")
                fr = float(item.get("lastFundingRate", 0.0)) * 100.0
                if sym.endswith("USDT") and math.isfinite(fr):
                    out[sym] = round(fr, 4)
            except Exception:
                continue
    return out


def klines_to_df(raw):
    if not isinstance(raw, list) or len(raw) < 10:
        return None
    rows = []
    for k in raw:
        try:
            cl = float(k[4])
            if cl <= 0 or not math.isfinite(cl):
                continue
            rows.append((int(k[0]), float(k[1]), float(k[2]), float(k[3]), cl, float(k[5]), 0.0))
        except Exception:
            continue
    if len(rows) < 10:
        return None
    df = pd.DataFrame(rows, columns=["ts", "Open", "High", "Low", "Close", "Volume", "Dividends"])
    df.index = pd.to_datetime(df["ts"], unit="ms")
    df = df.drop(columns=["ts"])
    return df[~df.index.duplicated(keep="last")].sort_index()


def fetch_bn_4h_365d(pair):
    """365 gunluk tam 4H LTF (~2250 mum) ceker; eksik parca olursa sessizce yari profil olusturmaz."""
    r1 = bn_get_json(f"/api/v3/klines?symbol={pair}&interval=4h&limit=1000")
    if not isinstance(r1, list) or len(r1) == 0:
        return None
    all_raw = list(r1)
    if len(r1) == 1000:
        t_end = int(r1[0][0]) - 1
        r2 = bn_get_json(f"/api/v3/klines?symbol={pair}&interval=4h&limit=1000&endTime={t_end}")
        if not isinstance(r2, list):
            return None
        if len(r2) > 0:
            all_raw = r2 + all_raw
            if len(r2) == 1000:
                t_end2 = int(r2[0][0]) - 1
                r3 = bn_get_json(f"/api/v3/klines?symbol={pair}&interval=4h&limit=350&endTime={t_end2}")
                if not isinstance(r3, list):
                    return None
                if len(r3) > 0:
                    all_raw = r3 + all_raw
    return klines_to_df(all_raw)


def find_biggest_wall(levels, ref_price):
    if not isinstance(levels, list) or len(levels) == 0 or not ref_price or ref_price <= 0:
        return None, None
    step = max(ref_price * 0.0025, 1e-12)
    buckets = {}
    for p_str, q_str in levels:
        try:
            p, q = float(p_str), float(q_str)
            usd = p * q
            if usd <= 0 or not math.isfinite(usd):
                continue
            key = int(math.floor(p / step))
            prev = buckets.get(key)
            if prev is None:
                buckets[key] = [usd, p * usd]
            else:
                prev[0] += usd
                prev[1] += p * usd
        except Exception:
            continue
    if not buckets:
        return None, None
    best = max(buckets.values(), key=lambda x: x[0])
    return round(best[0], 0), round_px(best[1] / best[0])


def process_one_crypto(item, btc_ctx, funding_map, vix_c, vix_prev, now_utc):
    sym, name, sec = item
    pair = sym + "USDT"
    kd = klines_to_df(bn_get_json(f"/api/v3/klines?symbol={pair}&interval=1d&limit=500"))
    if kd is None or len(kd) < 20:
        return None
    kw = klines_to_df(bn_get_json(f"/api/v3/klines?symbol={pair}&interval=1w&limit=100"))
    km = klines_to_df(bn_get_json(f"/api/v3/klines?symbol={pair}&interval=1M&limit=60"))
    k4 = fetch_bn_4h_365d(pair)
    ob = bn_get_json(f"/api/v3/depth?symbol={pair}&limit=100")

    mtf_w = calc_mtf_core(kw, 10, 40, 52, True)
    mtf_m = calc_mtf_core(km, 12, 36, 12, True)

    ltf_1g = k4 if (k4 is not None and len(k4) >= 40) else None
    ltf_1h = k4 if (k4 is not None and len(k4) >= 40) else kd
    ltf_1a = kd

    res_1g = analyze_tf(kd, "1G", pair, sym, "CRYPTO", 1.0, mtf_w, mtf_m, btc_ctx.get("1G"), "BTC", 1, now_utc, ltf_df=ltf_1g, is_crp=True, vix_c=vix_c, vix_prev=vix_prev)
    res_1h = analyze_tf(kw, "1H", pair, sym, "CRYPTO", 1.0, mtf_w, mtf_m, btc_ctx.get("1H"), "BTC", 1, now_utc, ltf_df=ltf_1h, is_crp=True, vix_c=vix_c, vix_prev=vix_prev)
    res_1a = analyze_tf(km, "1A", pair, sym, "CRYPTO", 1.0, mtf_w, mtf_m, btc_ctx.get("1A"), "BTC", 1, now_utc, ltf_df=ltf_1a, is_crp=True, vix_c=vix_c, vix_prev=vix_prev)
    if res_1g is None:
        return None

    tfs = [x for x in (res_1g, res_1h, res_1a) if x is not None]
    u3 = sum(1 for x in tfs if x["tb"])
    d3 = sum(1 for x in tfs if x["tbr"])
    for x in tfs:
        x.pop("tb", None)
        x.pop("tbr", None)

    px = float(kd["Close"].iloc[-1])
    bid_w, bid_p = (None, None)
    ask_w, ask_p = (None, None)
    if isinstance(ob, dict):
        bid_w, bid_p = find_biggest_wall(ob.get("bids"), px)
        ask_w, ask_p = find_biggest_wall(ob.get("asks"), px)

    fr_val = funding_map.get(pair)
    if fr_val is None:
        fr_val = funding_map.get("1000" + pair)

    chgs = calc_period_changes(kd, is_crp=True)
    last_dt = kd.index[-2].strftime("%d.%m") if len(kd) >= 2 else kd.index[-1].strftime("%d.%m")
    return {
        "s": sym, "n": name, "sec": sec, "m": "CRYPTO", "cur": "$", "tv": f"BINANCE:{pair}",
        "p": round_px(px), "dt": last_dt, "u3": u3, "d3": d3,
        "bidW": bid_w, "bidP": bid_p, "askW": ask_w, "askP": ask_p,
        "fr": fr_val, **chgs,
        "t": {"1G": res_1g, "1H": res_1h, "1A": res_1a},
        "_4h": bool(k4 is not None and len(k4) >= 1800),
    }


def fetch_all_crypto(vix_c, vix_prev, now_utc):
    print(f"[6/6] {len(CRYPTO_LIST)} Binance kripto icin 1G/1H/1A + 365G 4H LTF + Orderbook + Funding cekiliyor...")
    bd = klines_to_df(bn_get_json("/api/v3/klines?symbol=BTCUSDT&interval=1d&limit=500"))
    bw = klines_to_df(bn_get_json("/api/v3/klines?symbol=BTCUSDT&interval=1w&limit=100"))
    bm = klines_to_df(bn_get_json("/api/v3/klines?symbol=BTCUSDT&interval=1M&limit=60"))
    funding_map = fetch_bn_funding_map()
    btc_ctx = {
        "1G": {0: calc_idx_metrics(bd, "1G", True, 0), 1: calc_idx_metrics(bd, "1G", True, 1), "ev": 1, "dt0": bd.index[-1].date() if bd is not None and len(bd) > 0 else None},
        "1H": {0: calc_idx_metrics(bw, "1H", True, 0), 1: calc_idx_metrics(bw, "1H", True, 1), "ev": 1, "dt0": bw.index[-1].date() if bw is not None and len(bw) > 0 else None},
        "1A": {0: calc_idx_metrics(bm, "1A", True, 0), 1: calc_idx_metrics(bm, "1A", True, 1), "ev": 1, "dt0": bm.index[-1].date() if bm is not None and len(bm) > 0 else None},
    }

    order_map = {item[0]: idx for idx, item in enumerate(CRYPTO_LIST)}
    out = []
    with ThreadPoolExecutor(max_workers=4) as ex:
        futs = {ex.submit(process_one_crypto, item, btc_ctx, funding_map, vix_c, vix_prev, now_utc): item[0] for item in CRYPTO_LIST}
        for f in as_completed(futs):
            try:
                res = f.result()
                if res is not None:
                    out.append(res)
            except Exception as e:
                print(f"[WARN] Crypto {futs[f]} hatasi: {e}")
    ltf_ok = sum(1 for x in out if x.pop("_4h", False))
    print(f"[6/6] Binance kripto tamamlandi: {len(out)}/{len(CRYPTO_LIST)} coin · 4H LTF tam: {ltf_ok}/{len(out)}")
    out.sort(key=lambda x: order_map.get(x["s"], 999))
    return out


def main():
    t0 = time.time()
    now_utc = datetime.now(timezone.utc)
    prev_data = load_prev_data("data.json")
    prev_asset_map = {a["s"]: a for a in prev_data.get("assets", []) if isinstance(a, dict) and "s" in a}
    prev_crypto_map = {c["s"]: c for c in prev_data.get("crypto", []) if isinstance(c, dict) and "s" in c}
    print(f"[START] GlobalPiyasa Altin Referans Muhurlu Motor basliyor ({now_utc.strftime('%Y-%m-%d %H:%M UTC')})")

    asset_syms = [a[0] for a in ASSETS]
    bench_syms = [v[0] for v in BENCHMARK_MAP.values()]
    comp_syms = [c[0] for c in COMPASS_SYMBOLS]
    all_syms = list(dict.fromkeys(asset_syms + bench_syms + comp_syms))

    sym_mkt_map = {a[0]: a[4] for a in ASSETS}
    for b_key, (b_sym, _) in BENCHMARK_MAP.items():
        sym_mkt_map[b_sym] = "US" if b_sym == "AAXJ" else (b_key if b_key in MARKET_SESSIONS else "US")
    for c_sym, _, _ in COMPASS_SYMBOLS:
        sym_mkt_map.setdefault(c_sym, "BIST" if c_sym.endswith(".IS") else "US")

    print(f"[1/6] {len(all_syms)} sembol icin 3Y/1G veri + temettu akisi indiriliyor...")
    daily_map = batch_download_with_retry(all_syms, period="3y", interval="1d", min_rows=20, chunk_size=60, actions=True)

    print("[2/6] 5G/60dk saatlik veri indiriliyor (Kapali Borsa Resmi Kapanis Kilidi aktif)...")
    hourly_map = {}
    for i in range(0, len(all_syms), 60):
        chunk = all_syms[i:i + 60]
        try:
            raw_h = yf.download(
                chunk, period="5d", interval="60m",
                group_by="ticker", auto_adjust=False, progress=False, threads=True
            )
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
            print(f"[WARN] 60m chunk error: {e}")
        time.sleep(0.25)

    rescue_closed_market_1d(daily_map, hourly_map, sym_mkt_map, now_utc)

    # Resmi 1G Kapanis Koruma Hafizasi: Yahoo bir kez verdigi resmi kapanisi sonraki turda dusurse bile 60dk ile ezme
    prev_off1d = prev_data.get("official_1d") if isinstance(prev_data.get("official_1d"), dict) else {}
    restored_off1d = 0
    for sym, bars in prev_off1d.items():
        d_df = daily_map.get(sym)
        if d_df is None or len(d_df) == 0 or not isinstance(bars, list):
            continue
        existing_d = set(d_df.index.date)
        ref_c = float(d_df["Close"].iloc[-1])
        has_div = "Dividends" in d_df.columns
        changed = False
        for b in bars:
            try:
                dt_s, bo, bh, bl, bc, bv, bdiv = b
                b_date = datetime.strptime(dt_s, "%Y-%m-%d").date()
                if b_date not in existing_d and bc > 0 and (ref_c <= 0 or (0.5 <= (bc / ref_c) <= 2.0)):
                    vals = [float(bo), float(bh), float(bl), float(bc), float(bv)]
                    if has_div:
                        vals.append(float(bdiv))
                    d_df.loc[pd.Timestamp(b_date)] = vals
                    existing_d.add(b_date)
                    changed = True
            except Exception:
                continue
        if changed:
            daily_map[sym] = d_df[~d_df.index.duplicated(keep="last")].sort_index()
            restored_off1d += 1
    if restored_off1d > 0:
        print(f"[GUARD] Resmi 1G kapanis hafizasindan korunan sembol: {restored_off1d}")

    official_1d_cache = {}
    for sym, d_df in daily_map.items():
        if d_df is None or len(d_df) == 0:
            continue
        mkt_s = sym_mkt_map.get(sym, "US")
        saved = []
        for ts, row in d_df.tail(5).iterrows():
            if not is_bar_open_now(ts, "1G", sym, mkt_s, now_utc, synth_last=False):
                bv = float(row.get("Volume", 0.0))
                if bv > 0 or sym in ("^VIX", "DX-Y.NYB", "GC=F"):
                    saved.append([
                        ts.strftime("%Y-%m-%d"),
                        float(row["Open"]), float(row["High"]), float(row["Low"]), float(row["Close"]),
                        bv, float(row.get("Dividends", 0.0)),
                    ])
        if saved:
            official_1d_cache[sym] = saved[-3:]

    print("[3/6] 10Y/1A aylik omurga ve FX kurlari indiriliyor...")
    monthly_10y_map = batch_download_with_retry(all_syms, period="10y", interval="1mo", min_rows=12, chunk_size=60, actions=True)
    fx_rates = fetch_fx_rates()

    earn_map, earn_dates, earn_ts = fetch_earnings_smart(ASSETS, now_utc, prev_data, cache_hours=12.0, max_seconds=180)

    bench_ctx = {}
    for b_key, (b_sym, b_nm) in BENCHMARK_MAP.items():
        b_mkt = "US" if b_sym == "AAXJ" else (b_key if b_key in MARKET_SESSIONS else "US")
        d_df, b_syn = patch_daily_with_60m(daily_map.get(b_sym), hourly_map.get(b_sym), b_sym, b_mkt, now_utc)
        if d_df is None or len(d_df) == 0:
            continue
        w_df = resample_ohlcv(d_df, "W-FRI")
        m_df = merge_monthly_seamless(monthly_10y_map.get(b_sym), d_df)
        b_d_ev = 1 if is_bar_open_now(d_df.index[-1], "1G", b_sym, b_mkt, now_utc, synth_last=b_syn) else 0
        b_w_ev = 1 if (w_df is not None and len(w_df) > 0 and is_bar_open_now(w_df.index[-1], "1H", b_sym, b_mkt, now_utc, synth_last=b_syn)) else 0
        b_m_ev = 1 if (m_df is not None and len(m_df) > 0 and is_bar_open_now(m_df.index[-1], "1A", b_sym, b_mkt, now_utc, synth_last=b_syn)) else 0
        bench_ctx[b_key] = {
            "name": b_nm,
            "1G": {0: calc_idx_metrics(d_df, "1G", False, 0), 1: calc_idx_metrics(d_df, "1G", False, 1), "ev": b_d_ev, "dt0": d_df.index[-1].date()},
            "1H": {0: calc_idx_metrics(w_df, "1H", False, 0), 1: calc_idx_metrics(w_df, "1H", False, 1), "ev": b_w_ev, "dt0": w_df.index[-1].date() if w_df is not None and len(w_df) > 0 else None},
            "1A": {0: calc_idx_metrics(m_df, "1A", False, 0), 1: calc_idx_metrics(m_df, "1A", False, 1), "ev": b_m_ev, "dt0": m_df.index[-1].date() if m_df is not None and len(m_df) > 0 else None},
        }

    compass_daily = {}
    vix_synth = False
    for c_sym, _, _ in COMPASS_SYMBOLS:
        c_raw = daily_map.get(c_sym)
        if c_raw is None:
            continue
        if c_sym in hourly_map:
            c_mkt = "BIST" if c_sym.endswith(".IS") else "US"
            c_df, c_syn = patch_daily_with_60m(c_raw, hourly_map[c_sym], c_sym, c_mkt, now_utc)
            compass_daily[c_sym] = c_df
            if c_sym == "^VIX":
                vix_synth = c_syn
        else:
            compass_daily[c_sym] = c_raw
    compass = build_compass(compass_daily)
    if not compass and isinstance(prev_data.get("compass"), list):
        compass = prev_data["compass"]

    vix_df = compass_daily.get("^VIX")
    if vix_df is not None and len(vix_df) > 0:
        vix_c = float(vix_df["Close"].iloc[-1])
        vix_is_open = is_bar_open_now(vix_df.index[-1], "1G", "^VIX", "US", now_utc, synth_last=vix_synth)
        vix_prev = float(vix_df["Close"].iloc[-2]) if (vix_is_open and len(vix_df) >= 2) else vix_c
    else:
        vix_c = prev_data.get("vix")
        vix_prev = prev_data.get("vix_prev", vix_c)

    print(f"[5/6] {len(ASSETS)} hisse/ETF 1G / 1H / 1A + Muhurlu Kurumsal Karar motorundan geciriliyor...")
    assets_out = []
    fresh_stocks = 0
    kept_from_cache = []
    dropped = []

    for y_sym, sym, name, sec, mkt, cur, tv_sym in ASSETS:
        d_raw = daily_map.get(y_sym)
        if d_raw is None or len(d_raw) < 20:
            if sym in prev_asset_map:
                assets_out.append(prev_asset_map[sym])
                kept_from_cache.append(sym)
            else:
                dropped.append(sym)
            continue

        d_df, synth_last = patch_daily_with_60m(d_raw, hourly_map.get(y_sym), y_sym, mkt, now_utc)
        mo_raw = monthly_10y_map.get(y_sym)

        if y_sym.endswith(".L"):
            d_df = d_df.copy()
            d_df[["Open", "High", "Low", "Close"]] = d_df[["Open", "High", "Low", "Close"]] / 100.0
            if "Dividends" in d_df.columns:
                div_pos = d_df["Dividends"] > 0
                if div_pos.any():
                    d_df.loc[div_pos & (d_df["Dividends"] > d_df["Close"] * 0.12), "Dividends"] /= 100.0
            if mo_raw is not None:
                mo_raw = mo_raw.copy()
                mo_raw[["Open", "High", "Low", "Close"]] = mo_raw[["Open", "High", "Low", "Close"]] / 100.0
                if "Dividends" in mo_raw.columns:
                    m_div_pos = mo_raw["Dividends"] > 0
                    if m_div_pos.any():
                        mo_raw.loc[m_div_pos & (mo_raw["Dividends"] > mo_raw["Close"] * 0.12), "Dividends"] /= 100.0

        w_df = resample_ohlcv(d_df, "W-FRI")
        m_df = merge_monthly_seamless(mo_raw, d_df)
        usd_rate = fx_rates.get(cur, 1.0)

        if sym in CMD_ETF_SYMS:
            b_key, dxy_corr = "DXY", -1
        elif y_sym.endswith(".T"):
            b_key, dxy_corr = "JPN", 1
        elif mkt in bench_ctx:
            b_key, dxy_corr = mkt, 1
        else:
            b_key, dxy_corr = "US", 1

        b_obj = bench_ctx.get(b_key, bench_ctx.get("US", {}))
        idx_name = b_obj.get("name", "SPY")

        w_open = is_bar_open_now(w_df.index[-1], "1H", y_sym, mkt, now_utc, synth_last=synth_last) if w_df is not None and len(w_df) > 0 else False
        m_open = is_bar_open_now(m_df.index[-1], "1A", y_sym, mkt, now_utc, synth_last=synth_last) if m_df is not None and len(m_df) > 0 else False
        mtf_w = calc_mtf_core(w_df, 10, 40, 52, w_open)
        mtf_m = calc_mtf_core(m_df, 12, 36, 12, m_open)

        ed_val = earn_map.get(y_sym)
        res_1g = analyze_tf(d_df, "1G", y_sym, sym, mkt, usd_rate, mtf_w, mtf_m, b_obj.get("1G"), idx_name, dxy_corr, now_utc, ltf_df=None, earn_days=ed_val, vix_c=vix_c, vix_prev=vix_prev, synth_last=synth_last)
        res_1h = analyze_tf(w_df, "1H", y_sym, sym, mkt, usd_rate, mtf_w, mtf_m, b_obj.get("1H"), idx_name, dxy_corr, now_utc, ltf_df=d_df, earn_days=ed_val, vix_c=vix_c, vix_prev=vix_prev, synth_last=synth_last)
        res_1a = analyze_tf(m_df, "1A", y_sym, sym, mkt, usd_rate, mtf_w, mtf_m, b_obj.get("1A"), idx_name, dxy_corr, now_utc, ltf_df=d_df, earn_days=ed_val, vix_c=vix_c, vix_prev=vix_prev, synth_last=synth_last)

        if res_1g is None:
            if sym in prev_asset_map:
                assets_out.append(prev_asset_map[sym])
                kept_from_cache.append(sym)
            else:
                dropped.append(sym)
            continue

        tfs = [x for x in (res_1g, res_1h, res_1a) if x is not None]
        u3 = sum(1 for x in tfs if x["tb"])
        d3 = sum(1 for x in tfs if x["tbr"])
        for x in tfs:
            x.pop("tb", None)
            x.pop("tbr", None)

        chgs = calc_period_changes(d_df, is_crp=False)
        last_dt = d_df.index[-1].strftime("%d.%m")
        last_px = float(d_df["Close"].iloc[-1])

        fresh_stocks += 1
        assets_out.append({
            "s": sym, "n": name, "sec": sec, "m": mkt, "cur": cur, "tv": tv_sym,
            "p": round_px(last_px), "dt": last_dt, "u3": u3, "d3": d3, "ed": ed_val,
            **chgs,
            "t": {"1G": res_1g, "1H": res_1h, "1A": res_1a},
        })

    # data.json Bos/Bozuk Veri Kalkani: Yahoo toplu kesintisinde mevcut saglam dosyayi ezme
    if fresh_stocks < 250 and len(prev_asset_map) >= 250:
        print(f"[GUARD] Yahoo kesintisi tespit edildi ({fresh_stocks}/{len(ASSETS)} hisse). Mevcut saglam data.json korundu!")
        return

    crypto_out = fetch_all_crypto(vix_c, vix_prev, now_utc)
    if len(crypto_out) < len(CRYPTO_LIST) and prev_crypto_map:
        got_c = {c["s"] for c in crypto_out}
        order_map = {item[0]: idx for idx, item in enumerate(CRYPTO_LIST)}
        for sym_c, _, _ in CRYPTO_LIST:
            if sym_c not in got_c and sym_c in prev_crypto_map:
                crypto_out.append(prev_crypto_map[sym_c])
        crypto_out.sort(key=lambda x: order_map.get(x["s"], 999))

    tr_now = now_utc.astimezone(ZoneInfo("Europe/Istanbul"))
    payload = {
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

    elapsed = time.time() - t0
    print(f"[OK] {fresh_stocks} taze + {len(kept_from_cache)} onbellek = {len(assets_out)}/{len(ASSETS)} hisse + {len(crypto_out)}/{len(CRYPTO_LIST)} kripto ({elapsed:.1f} sn). Bilanco: {len(earn_map)}. Dusen: {dropped}")


if __name__ == "__main__":
    main()
