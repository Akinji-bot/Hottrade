import os
import time
import requests
import pandas as pd
from pybit.unified_trading import HTTP

# =========================
# BYBIT API KEYS (REAL ACCOUNT)
# =========================
API_KEY = "7r8xzovf1mNzexIeCR" # Replace with your real API key
API_SECRET = "P97EUyn2y60PxVZ28FNdd8lqMsPQhnThvVsC"  # Replace with your real API secret

# Initialize Bybit session in live mode (not testnet)
session = HTTP(
    testnet=False,  # Set to False for live trading
    api_key=API_KEY,
    api_secret=API_SECRET
)

symbol = "BTCUSDT"  # Trading pair
running = True  # Bot state

def get_balance():
    try:
        balance = session.get_wallet_balance(accountType="UNIFIED")
        usdt = balance["result"]["list"][0]["totalEquity"]
        return float(usdt)
    except Exception as e:
        print("BAL ERROR:", e)
        return None

def get_data():
    # Fetch historical candlestick data for your analysis
    # Example: 5-minute candles
    klines = session.query_kline(
        symbol=symbol,
        interval="5",  # 5-minute timeframe
        limit=50  # Get last 50 candles
    )
    df = pd.DataFrame(klines['result'])
    df['close'] = df['close'].astype(float)
    df['high'] = df['high'].astype(float)
    df['low'] = df['low'].astype(float)
    df['open'] = df['open'].astype(float)
    df['timestamp'] = pd.to_datetime(df['openTime'], unit='ms')
    # Add any indicators (e.g., Bollinger Bands, Stochastic) here
    return df

def indicators(df):
    # Example: Calculate Stochastic (simple version)
    df['low_min'] = df['low'].rolling(window=14).min()
    df['high_max'] = df['high'].rolling(window=14).max()
    df['stoch'] = 100 * (df['close'] - df['low_min']) / (df['high_max'] - df['low_min'])
    # Add Bollinger Bands or other indicators if needed
    return df

def signal(df):
    try:
        last = df.iloc[-1]
        prev = df.iloc[-2]
        # Example logic: Stochastic-based signal
        if last["stoch"] < 20 and last["stoch"] > prev["stoch"]:
            return "buy"
        elif last["stoch"] > 80 and last["stoch"] < prev["stoch"]:
            return "sell"
        else:
            return "hold"
    except Exception as e:
        print("SIGNAL ERROR:", e)
        return "hold"

def place_order(side, price):
    try:
        balance = get_balance()
        if balance is None:
            print("Cannot get balance, order aborted.")
            return

        # Calculate 1% of balance for order size
        qty = balance * 0.01 / price  # 1% of balance divided by price
        qty = round(qty, 3)  # Adjust precision if needed

        # Risk-reward calculation
        stop_loss = price * 0.99 if side == "Buy" else price * 1.01  # Example stop-loss 1% away
        take_profit = price * 1.03 if side == "Buy" else price * 0.97   # Example TP at 3% gain

        order = session.place_order(
            category="linear",
            symbol=symbol,
            side=side,
            orderType="Market",
            qty=qty,
            takeProfit=take_profit,
            stopLoss=stop_loss
        )
        print(f"ORDER RESULT: {order}")
    except Exception as e:
        print("ORDER ERROR:", e)

def send_msg(text):
    try:
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
        requests.post(url, data={"chat_id": CHAT_ID, "text": text})
    except Exception as e:
        print("Telegram error:", e)

def check_commands():
    global running, last_update_id
    try:
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/getUpdates"
        res = requests.get(url).json()
        for update in res.get("result", []):
            update_id = update.get("update_id")
            if update_id <= last_update_id:
                continue
            last_update_id = update_id
            message = update.get("message", {})
            msg = message.get("text", "")
            if not msg:
                continue
            msg = msg.strip().lower().replace("/", "")
            print("COMMAND RECEIVED:", msg)
            if msg == "start":
                running = True
                send_msg("✅ Bot STARTED")
            elif msg == "stop":
                running = False
                send_msg("⛔ Bot STOPPED")
            elif msg == "balance":
                bal = get_balance()
                if bal is not None:
                    send_msg(f"💰 Balance: {bal} USDT")
                else:
                    send_msg("❌ Could not fetch balance")
    except Exception as e:
        print("CMD ERROR:", e)

# Main Loop
last_update_id = 0
while True:
    try:
        check_commands()

        if not running:
            time.sleep(5)
            continue

        df = get_data()
        df = indicators(df)
        ticker = session.get_tickers(category="linear", symbol=symbol)
        live_price = ticker["result"]["list"][0]["lastPrice"]
        print("LIVE BTC PRICE:", live_price)

        sig = signal(df)
        last = df.iloc[-1]

        print(f"Trend: {sig} | Close: {last['close']}, Stoch: {last['stoch']:.2f}")

        price = last["close"]

        if sig == "buy":
            place_order("Buy", price)
            send_msg(f"🟢 BUY Signal executed at {price}")

        elif sig == "sell":
            place_order("Sell", price)
            send_msg(f"🔴 SELL Signal executed at {price}")

        time.sleep(300)  # Wait for 5 minutes before next check

    except Exception as e:
        print("MAIN ERROR:", e)
        time.sleep(10)
