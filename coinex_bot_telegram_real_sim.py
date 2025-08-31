import os
import time
import pandas as pd
import requests
from dotenv import load_dotenv

load_dotenv()

# Telegram
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

# پارامترها
USDT_PER_TRADE = float(os.getenv("USDT_PER_TRADE", 2))
TP_PERCENT = float(os.getenv("TP_PERCENT", 0.45))
SL_PERCENT = float(os.getenv("SL_PERCENT", 0.30))
INTERVAL_SEC = int(os.getenv("INTERVAL_SEC", 10))
COINS = os.getenv("PAIRS", "SHIBUSDT,FLOKIUSDT,PEPEUSDT,DOGEUSDT,BONKUSDT,MOONUSDT,SAFEUSDT,DOGECOIN,ELONUSDT,CATUSDT,DOGGYUSDT,PIGUSDT,RABBITUSDT,UNICORNUSDT,MINIUSDT,KITTYUSDT,TIGERUSDT,LIONUSDT,WHALEUSDT").split(",")

BALANCE = {"USDT": 100.0}
STATE = {"positions": {}}

# ارسال پیام به CMD و Telegram
def send(msg):
    print(msg)
    if TELEGRAM_TOKEN and CHAT_ID:
        try:
            url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
            payload = {"chat_id": CHAT_ID, "text": msg}
            requests.post(url, data=payload)
        except Exception as e:
            print(f"Telegram error: {e}")

# EMA و RSI
def calculate_ema(series, period=5):
    return series.ewm(span=period, adjust=False).mean().iloc[-1]

def calculate_rsi(series, period=14):
    delta = series.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.rolling(period).mean().iloc[-1]
    avg_loss = loss.rolling(period).mean().iloc[-1]
    if avg_loss == 0:
        return 100
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))

# دریافت قیمت واقعی از CoinEx
def get_last_price(symbol):
    try:
        url = f"https://api.coinex.com/v1/market/ticker?market={symbol}"
        r = requests.get(url).json()
        if "data" in r:
            return float(r["data"]["last"])
    except:
        pass
    return None

# باز و بسته کردن پوزیشن
def open_position(symbol, price):
    qty = USDT_PER_TRADE / price
    if BALANCE["USDT"] < USDT_PER_TRADE:
        send(f"❌ موجودی کافی نیست برای {symbol}")
        return
    BALANCE["USDT"] -= USDT_PER_TRADE
    STATE["positions"][symbol] = {"entry": price, "qty": qty}
    send(f"✅ پوزیشن باز شد: {symbol} @ {price:.8f}")

def close_position(symbol, price):
    if symbol not in STATE["positions"]:
        return
    pos = STATE["positions"].pop(symbol)
    usdt_back = pos["qty"] * price
    BALANCE["USDT"] += usdt_back
    pnl = usdt_back - USDT_PER_TRADE
    send(f"❌ پوزیشن بسته شد: {symbol} @ {price:.8f} | PnL = {pnl:.2f} USDT")

# اجرای ربات
def run_bot():
    send(f"🚀 ربات Paper Trading واقعی EMA+RSI شروع شد! بالانس: {BALANCE['USDT']} USDT")
    prices = {sym: pd.Series() for sym in COINS}

    while True:
        for sym in COINS:
            last_price = get_last_price(sym)
            if last_price is None:
                continue

            # افزودن به سری قیمت‌ها
            if prices[sym].empty:
                prices[sym] = pd.Series([last_price])
            else:
                prices[sym] = pd.concat([prices[sym], pd.Series([last_price])], ignore_index=True)

            series = prices[sym]
            if len(series) < 20:
                continue  # باید حداقل 20 کندل برای EMA بلند داشته باشیم

            ema_short = calculate_ema(series, period=5)
            ema_long = calculate_ema(series, period=20)
            rsi = calculate_rsi(series, period=14)

            # چاپ وضعیت برای بررسی
            print(f"{sym}: last={last_price:.8f}, EMA_short={ema_short:.8f}, EMA_long={ema_long:.8f}, RSI={rsi:.2f}")

            # استراتژی واقعی
            if sym not in STATE["positions"]:
                if ema_short > ema_long and rsi < 70:
                    open_position(sym, last_price)
            else:
                entry = STATE["positions"][sym]['entry']
                if last_price >= entry*(1 + TP_PERCENT/100) or last_price <= entry*(1 - SL_PERCENT/100):
                    close_position(sym, last_price)
                elif ema_short < ema_long or rsi > 70:
                    close_position(sym, last_price)

        time.sleep(INTERVAL_SEC)

if __name__ == "__main__":
    run_bot()
