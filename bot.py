# =========================
# IMPORTS
# =========================

import os
import time
import requests
import pandas as pd
from pybit.unified_trading import HTTP


# =========================
# BYBIT API (REAL ACCOUNT)
# =========================

API_KEY = "7r8xzovf1mNzexIeCR"
API_SECRET = "P97EUyn2y60PxVZ28FNdd8lqMsPQhnThvVsC"

session = HTTP(
    testnet=False,
    api_key=API_KEY,
    api_secret=API_SECRET,
    recv_window=10000
)

symbol = "BTCUSDT"
running = True
last_update_id = 0


# =========================
# TELEGRAM CONFIG
# =========================

BOT_TOKEN = "8676737582:AAGzbAPLFF782ian-RK-TdOKUOy0-eViCu8"
CHAT_ID = "6730612406"


# =========================
# TELEGRAM SEND MESSAGE
# =========================

def send_msg(text):
    try:
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
        requests.post(url, data={"chat_id": CHAT_ID, "text": text}, timeout=10)
    except Exception as e:
        print("Telegram error:", e)


# =========================
# GET BALANCE
# =========================

def get_balance():
    try:
        balance = session.get_wallet_balance(accountType="UNIFIED")
        return float(balance["result"]["list"][0]["totalEquity"])
    except Exception as e:
        print("BAL ERROR:", e)
        return None


# =========================
# GET MARKET DATA
# =========================

def get_data():
    try:
        klines = session.get_kline(
            category="linear",
            symbol=symbol,
            interval="5",
            limit=50
        )

        df = pd.DataFrame(klines["result"]["list"])
        df = df.iloc[::-1]

        df["close"] = df["close"].astype(float)
        df["high"] = df["high"].astype(float)
        df["low"] = df["low"].astype(float)
        df["open"] = df["open"].astype(float)

        return df

    except Exception as e:
        print("DATA ERROR:", e)
        return pd.DataFrame()


 # =========================
 # INDICATORS
 # =========================

def indicators(df):
    df["low_min"] = df["low"].rolling(14).min()
    df["high_max"] = df["high"].rolling(14).max()

    df["stoch"] = 100 * (
        (df["close"] - df["low_min"]) /
        (df["high_max"] - df["low_min"])
    )

    return df


# =========================
# SIGNAL LOGIC
# =========================

def signal(df):
    try:
        last = df.iloc[-1]
        prev = df.iloc[-2]

        if last["stoch"] < 20 and last["stoch"] > prev["stoch"]:
            return "buy"

        elif last["stoch"] > 80 and last["stoch"] < prev["stoch"]:
            return "sell"

        else:
            return "hold"

    except Exception as e:
        print("SIGNAL ERROR:", e)
        return "hold"


 # =========================
 # PLACE ORDER
 # =========================

def place_order(side, price):
    try:
        balance = get_balance()
        if balance is None:
            return

        qty = (balance * 0.01) / price
        qty = round(qty, 3)

        if side == "Buy":
            sl = price * 0.99
            tp = price * 1.03
        else:
            sl = price * 1.01
            tp = price * 0.97

        session.place_order(
            category="linear",
            symbol=symbol,
            side=side,
            orderType="Market",
            qty=qty,
            stopLoss=sl,
            takeProfit=tp
        )

        send_msg(f"📊 {side} EXECUTED\nPrice: {price}")

    except Exception as e:
        print("ORDER ERROR:", e)


 # =========================
# TELEGRAM COMMANDS
# =========================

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
                send_msg(f"💰 Balance: {bal}")

            elif msg == "status":
                send_msg(f"🤖 Running: {running}")


# =========================
# START MESSAGE
# =========================

send_msg("🚀 Auto Trading Bot ONLINE")


# =========================
# MAIN LOOP
# =========================

while True:
    try:
        check_commands()

        if not running:
            time.sleep(5)
            continue

        df = get_data()
        df = indicators(df)

        ticker = session.get_tickers(
            category="linear",
            symbol=symbol
        )

        live_price = float(ticker["result"]["list"][0]["lastPrice"])

        print("LIVE BTC PRICE:", live_price)

        sig = signal(df)

        last = df.iloc[-1]
        print(f"Signal: {sig} | Close: {last['close']}")

        price = last["close"]

        if sig == "buy":
            place_order("Buy", price)

        elif sig == "sell":
            place_order("Sell", price)

        time.sleep(300)

    except Exception as e:
        print("MAIN ERROR:", e)
        time.sleep(10)
