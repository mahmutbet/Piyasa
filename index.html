#!/usr/bin/env python3
"""
GlobalPiyasa - Otomatik Yahoo Finance Veri Motoru
GitHub Actions uzerinden ucretsiz calisir ve data.json dosyasini gunceller.
"""

import json
import math
import os
import time
from datetime import datetime, timezone, timedelta
import pandas as pd
import yfinance as yf

# (Yahoo Sembol, Ekranda Gorunen Sembol, Ad, Sektor, Piyasa, Para Birimi, TradingView Sembol)
ASSETS = [
    # ==================== ABD (US) ====================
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

    # ==================== BIST 100 (TURKIYE) ====================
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

    # ==================== PARITE (FOREX) ====================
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

    # ==================== EMTIA (COMMODITIES) ====================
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

    # ==================== AVRUPA (EUROPE) ====================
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

    # ==================== ASYA (ASIA) ====================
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


def extract_close_series(df: pd.DataFrame, ticker: str, single: bool) -> pd.Series | None:
    """Hem tekli hem coklu yfinance DataFrame yapilarindan Close serisini guvenle ceker."""
    if df is None or df.empty:
        return None
    try:
        if single:
            if isinstance(df.columns, pd.MultiIndex):
                if "Close" in df.columns.get_level_values(0):
                    s = df["Close"]
                    if isinstance(s, pd.DataFrame):
                        s = s.iloc[:, 0]
                elif ticker in df.columns.get_level_values(0):
                    s = df[ticker]["Close"]
                else:
                    return None
            else:
                s = df["Close"]
        else:
            if isinstance(df.columns, pd.MultiIndex):
                if ticker in df.columns.get_level_values(0):
                    sub = df[ticker]
                    s = sub["Close"] if "Close" in sub.columns else None
                elif "Close" in df.columns.get_level_values(0) and ticker in df["Close"].columns:
                    s = df["Close"][ticker]
                else:
                    return None
            else:
                return None

        if s is None:
            return None
        s = s.dropna()
        return s if len(s) >= 2 else None
    except Exception:
        return None


def main():
    meta_map = {item[0]: item for item in ASSETS}
    all_tickers = [item[0] for item in ASSETS]
    chunk_size = 35
    results = []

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
            series = extract_close_series(df, ysym, single)
            if series is None:
                continue

            _, disp_sym, name, sector, market, currency, tv_sym = meta_map[ysym]
            last_price = float(series.iloc[-1])
            if math.isnan(last_price) or last_price <= 0:
                continue

            # Londra borsasi (.L) hisseleri genelde peni (GBp) olarak gelir -> sterline cevir
            if ysym.endswith(".L") and last_price > 200:
                last_price = last_price / 100.0

            decimals = 4 if (market == "FX" and last_price < 10) else (3 if market == "FX" else 2)
            price_rounded = round(last_price, decimals)

            results.append(
                {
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
            )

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
        "assets": results,
    }

    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))

    print(f"data.json basariyla yazildi ({now_tr.strftime('%d.%m.%Y %H:%M')} TSİ).")


if __name__ == "__main__":
    main()
