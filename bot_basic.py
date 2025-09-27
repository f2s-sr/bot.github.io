# bot_basic.py
import os
import time
import math
import numpy as np
import pandas as pd
from binance.client import Client
from binance.exceptions import BinanceAPIException, BinanceOrderException

# 🔴 OPCIÓN 1 (recomendada): usar Secrets de GitHub
# API_KEY = os.getenv("BINANCE_API_KEY")
# API_SECRET = os.getenv("BINANCE_API_SECRET")

# 🔴 OPCIÓN 2 (rápida, solo pruebas locales): pega tu API directamente aquí
API_KEY = "xUtNjvr3pVjQ3mntcOXMXWLr3PzTdVyjqZbJoMXv1WH8Nu8liLlsKKIQHenasCGO"       # <-- aquí pegas tu API KEY
API_SECRET = "xUtNjvr3pVjQ3mntcOXMXWLr3PzTdVyjqZbJoMXv1WH8Nu8liLlsKKIQHenasCGO" # <-- aquí pegas tu API SECRET

TESTNET = False

client = Client(API_KEY, API_SECRET, testnet=TESTNET) if TESTNET else Client(API_KEY, API_SECRET)

SYMBOL = "BTCUSDT"
INTERVAL = Client.KLINE_INTERVAL_15MINUTE
KLIMIT = 200
FAST = 8
SLOW = 21
GRID_SPREAD = 0.005
GRID_STEPS = 4
RISK_PER_TRADE = 0.01

def fetch_klines(symbol=SYMBOL, interval=INTERVAL, limit=KLIMIT):
    raw = client.get_klines(symbol=symbol, interval=interval, limit=limit)
    df = pd.DataFrame(raw, columns=[
        "open_time","open","high","low","close","volume","close_time",
        "qav","num_trades","taker_base","taker_quote","ignore"
    ])
    df['close'] = df['close'].astype(float)
    return df

def ema(series, n):
    return series.ewm(span=n, adjust=False).mean()

def get_signal(df):
    df['ema_fast'] = ema(df['close'], FAST)
    df['ema_slow'] = ema(df['close'], SLOW)
    last = df.iloc[-1]
    prev = df.iloc[-2]
    if (prev['ema_fast'] <= prev['ema_slow']) and (last['ema_fast'] > last['ema_slow']):
        return 'BUY'
    if (prev['ema_fast'] >= prev['ema_slow']) and (last['ema_fast'] < last['ema_slow']):
        return 'SELL'
    return 'NONE'

def get_balance_usdt():
    info = client.get_asset_balance(asset='USDT')
    if info is None: return 0.0
    return float(info['free'])

def calc_qty(symbol_price, usdt_balance, risk_percent=RISK_PER_TRADE):
    risk_amount = usdt_balance * risk_percent
    qty = (risk_amount / symbol_price)
    return round(qty, 6)

def place_market_order(side, quantity):
    try:
        order = client.create_order(symbol=SYMBOL, side=side, type='MARKET', quantity=quantity)
        return order
    except (BinanceAPIException, BinanceOrderException) as e:
        print("Order error:", e)
        return None

def run_once():
    df = fetch_klines()
    signal = get_signal(df)
    price = df['close'].iloc[-1]
    usdt = get_balance_usdt()
    if usdt <= 10:
        print("USDT insuficiente:", usdt)
        return
    qty = calc_qty(price, usdt)
    print(f"Signal: {signal} Price: {price} Qty: {qty}")
    if signal == 'BUY':
        place_market_order('BUY', qty)
        for i in range(1, GRID_STEPS+1):
            target_price = price * (1 + GRID_SPREAD * i)
            try:
                client.create_order(
                    symbol=SYMBOL,
                    side='SELL',
                    type='LIMIT',
                    timeInForce='GTC',
                    quantity=round(qty/GRID_STEPS,6),
                    price=str(round(target_price,2))
                )
            except Exception as e:
                print("Grid order fail:", e)
    elif signal == 'SELL':
        place_market_order('SELL', qty)
    else:
        print("Sin señal fuerte.")

if __name__ == "__main__":
    while True:
        try:
            run_once()
        except Exception as e:
            print("Error general:", e)
        time.sleep(60*5)
