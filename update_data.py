#!/usr/bin/env python3
"""
GlobalPiyasa - Gelismis Yahoo Finance Veri & Teknik Analiz Motoru
GitHub Actions uzerinden ucretsiz calisir ve data.json dosyasini gunceller.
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

# (Yahoo Sembol, Ekranda Gorunen Sembol, Ad, Sektor, Piyasa, Para Birimi, TradingView Sembol)
ASSETS = [
    # ==================== ABD (US - 95 DEV HISSE) ====================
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
        last_dt = series.index[-1]
        target_dt = last_dt - pd.Timedelta(days=days)
        past = series[series.index <= target_dt]
        prev_val = float(past.iloc[-1]) if len(past) > 0 else float(series.iloc[0])

    if math.isnan(prev_val) or prev_val == 0:
        return 0.0
    return round(((last_val - prev_val) / prev_val) * 100.0, 2)


def calc_rsi(close: pd.Series, period: int = 14) -> float:
    """Wilder usulu 14 gunluk RSI hesaplar."""
    if close is None or len(close) < period + 2:
        return 50.0
    delta = close.diff()
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)
    avg_gain = gain.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()
    last_loss = float(avg_loss.iloc[-1])
    if last_loss == 0 or math.isnan(last_loss):
        return 100.0
    rs = float(avg_gain.iloc[-1]) / last_loss
    rsi = 100.0 - (100.0 / (1.0 + rs))
    return round(rsi, 1) if not math.isnan(rsi) else 50.0


def calc_technicals(sub_df: pd.DataFrame, price_scale: float, decimals: int) -> dict:
    """EMA 20/50, RSI 14, Hacim orani, Hacim Profili Destek/Direnc ve Teknik Sinyal uretir."""
    close = sub_df["Close"].dropna() * price_scale
    last_p = float(close.iloc[-1])

    rsi = calc_rsi(close, 14)
    ema20_val = float(close.ewm(span=20, adjust=False).mean().iloc[-1])
    ema50_val = float(close.ewm(span=50, adjust=False).mean().iloc[-1])

    ema20_diff = round(((last_p - ema20_val) / ema20_val) * 100.0, 2) if ema20_val > 0 else 0.0
    ema50_diff = round(((last_p - ema50_val) / ema50_val) * 100.0, 2) if ema50_val > 0 else 0.0

    # Hacim orani (Son gun hacmi / 20 gunluk ortalama hacim)
    vol_ratio = 1.0
    has_volume = False
    if "Volume" in sub_df.columns:
        vol = sub_df["Volume"].dropna()
        vol = vol[vol > 0]
        if len(vol) >= 10:
            has_volume = True
            avg_vol = float(vol.iloc[-21:-1].mean()) if len(vol) >= 21 else float(vol.iloc[:-1].mean())
            if avg_vol > 0:
                vol_ratio = round(float(vol.iloc[-1]) / avg_vol, 2)

    # Hacim Profili (Volume-by-Price) tabanli en guclu Destek ve Direnc kademeleri
    sup_price = round(float(close.min()), decimals)
    res_price = round(float(close.max()), decimals)
    try:
        recent = sub_df.tail(65).copy()
        rc = recent["Close"].dropna() * price_scale
        if len(rc) >= 15:
            p_min, p_max = float(rc.min()), float(rc.max())
            if p_max > p_min:
                bins = np.linspace(p_min, p_max, 15)
                weights = (
                    recent["Volume"].reindex(rc.index).fillna(1.0).values
                    if has_volume
                    else np.ones(len(rc))
                )
                hist, edges = np.histogram(rc.values, bins=bins, weights=weights)
                centers = (edges[:-1] + edges[1:]) / 2.0

                below_mask = centers < last_p * 0.992
                if np.any(below_mask):
                    b_idx = np.argmax(hist[below_mask])
                    sup_price = round(float(centers[below_mask][b_idx]), decimals)

                above_mask = centers > last_p * 1.008
                if np.any(above_mask):
                    a_idx = np.argmax(hist[above_mask])
                    res_price = round(float(centers[above_mask][a_idx]), decimals)
    except Exception:
        pass

    # Gercek Teknik Sinyal Siniflandirmasi
    sig = ""
    sig_text = ""

    if last_p > ema50_val and 33.0 <= rsi <= 48.0:
        sig = "bull"
        sig_text = f"Trend + Soguma (RSI {rsi})"
    elif last_p > ema20_val and ema20_val > ema50_val and has_volume and vol_ratio >= 1.45 and rsi <= 68.0:
        sig = "bull"
        sig_text = f"Hacimli Kirilim ({vol_ratio}x)"
    elif rsi <= 31.0:
        sig = "bull"
        sig_text = f"Asiri Satim Dip (RSI {rsi})"
    elif rsi >= 74.0:
        sig = "bear"
        sig_text = f"Asiri Alim / Yorgun (RSI {rsi})"
    elif last_p < ema50_val and ema20_val < ema50_val and has_volume and vol_ratio >= 1.45 and rsi >= 34.0:
        sig = "bear"
        sig_text = f"Hacimli Zayiflama ({vol_ratio}x)"
    elif last_p < ema50_val and 54.0 <= rsi <= 68.0:
        sig = "bear"
        sig_text = f"Dusus Trendi Tepkisi (RSI {rsi})"

    return {
        "rsi": rsi,
        "e20": ema20_diff,
        "e50": ema50_diff,
        "vr": vol_ratio if has_volume else 0,
        "sup": sup_price,
        "res": res_price,
        "sig": sig,
        "st": sig_text,
    }


def extract_sub_df(df: pd.DataFrame, ticker: str, single: bool) -> pd.DataFrame | None:
    """Hem tekli hem coklu yfinance DataFrame yapilarindan sembolun alt tablosunu ceker."""
    if df is None or df.empty:
        return None
    try:
        if single:
            if isinstance(df.columns, pd.MultiIndex):
                if ticker in df.columns.get_level_values(0):
                    sub = df[ticker].copy()
                else:
                    sub = df.copy()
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
        sub = sub.dropna(subset=["Close"])
        return sub if len(sub) >= 2 else None
    except Exception:
        return None


def build_compass() -> dict:
    """Makro Piyasa Pusulası verilerini ceker ve genel piyasa havasini hesaplar."""
    tickers = [x[0] for x in COMPASS_SYMBOLS]
    items = []
    vix_val = 18.0
    spy_chg = 0.0

    try:
        df = yf.download(
            tickers=tickers,
            period="10d",
            interval="1d",
            group_by="ticker",
            auto_adjust=True,
            threads=True,
            progress=False,
        )
        single = len(tickers) == 1
        for ysym, label, desc in COMPASS_SYMBOLS:
            sub = extract_sub_df(df, ysym, single)
            if sub is None:
                continue
            close = sub["Close"].dropna()
            val = float(close.iloc[-1])
            chg = calc_pct(close, 1)
            if ysym == "^VIX":
                vix_val = val
            if ysym == "SPY":
                spy_chg = chg
            items.append(
                {
                    "s": label,
                    "d": desc,
                    "p": round(val, 2),
                    "c": chg,
                }
            )
    except Exception as e:
        print(f"Pusula verisi hatasi: {e}")

    if vix_val >= 24.0 or spy_chg <= -1.2:
        mood = "Satis Baskisi / Temkinli"
        mood_code = "bear"
    elif vix_val <= 18.5 and spy_chg >= 0.35:
        mood = "Risk Istahi Yuksek"
        mood_code = "bull"
    else:
        mood = "Dengeli / Secici Piyasa"
        mood_code = "neutral"

    return {
        "mood": mood,
        "code": mood_code,
        "items": items,
    }


def main():
    meta_map = {item[0]: item for item in ASSETS}
    all_tickers = [item[0] for item in ASSETS]
    chunk_size = 40
    results = []

    print("Piyasa Pusulasi cekiliyor...")
    compass_data = build_compass()

    print(f"Toplam {len(all_tickers)} varlik icin Yahoo Finance verisi cekiliyor...")

    for i in range(0, len(all_tickers), chunk_size):
        chunk = all_tickers[i : i + chunk_size]
        print(f"Grup {i // chunk_size + 1}: {len(chunk)} sembol indiriliyor...")
        try:
            df = yf.download(
                tickers=chunk,
                period="4mo",
                interval="1d",
                group_by="ticker",
                auto_adjust=True,
                threads=True,
                progress=False,
            )
        except Exception as e:
            print(f"Indirme hatasi (Grup {i // chunk_size + 1}): {e}")
            continue

        single = len(chunk) == 1
        for ysym in chunk:
            sub = extract_sub_df(df, ysym, single)
            if sub is None:
                continue

            _, disp_sym, name, sector, market, currency, tv_sym = meta_map[ysym]
            close_raw = sub["Close"].dropna()
            last_price = float(close_raw.iloc[-1])
            if math.isnan(last_price) or last_price <= 0:
                continue

            # Londra borsasi (.L) hisseleri genelde peni (GBp) olarak gelir -> sterline cevir
            price_scale = 0.01 if (ysym.endswith(".L") and last_price > 200) else 1.0
            last_price = last_price * price_scale
            series = close_raw * price_scale

            decimals = 4 if (market == "FX" and last_price < 10) else (3 if market == "FX" else 2)
            price_rounded = round(last_price, decimals)
            tech = calc_technicals(sub, price_scale, decimals)

            item = {
                "s": disp_sym,
                "n": name,
                "sec": sector,
                "m": market,
                "cur": currency,
                "tv": tv_sym,
                "p": price_rounded,
                "c24": calc_pct(series, 1),
                "c1w": calc_pct(series, 7),
                "c1m": calc_pct(series, 30),
                "c3m": calc_pct(series, 90),
            }
            item.update(tech)
            results.append(item)

        time.sleep(1.2)

    print(f"Basariyla cekilen varlik sayisi: {len(results)} / {len(all_tickers)}")

    if len(results) < 20:
        print("UYARI: Cok az veri cekilebildi, mevcut data.json korunuyor.")
        return

    now_utc = datetime.now(timezone.utc)
    now_tr = now_utc + timedelta(hours=3)

    payload = {
        "updated_at": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "updated_tr": now_tr.strftime("%d.%m.%Y %H:%M"),
        "updated_hm": now_tr.strftime("%H:%M"),
        "source": "Yahoo Finance",
        "count": len(results),
        "compass": compass_data,
        "assets": results,
    }

    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))

    print(f"data.json basariyla yazildi ({now_tr.strftime('%d.%m.%Y %H:%M')} TSİ).")


if __name__ == "__main__":
    main()
