import requests
import pandas as pd
import asyncio
import csv
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes

BOT_TOKEN = "8079785508:AAHNPbpzo9KuzIAZTWG0jdi1h0G4u7Nbsak"
CHAT_ID = "6339346924"

PAIRS = ["BTCUSDT", "ETHUSDT", "LTCUSDT", "XRPUSDT", "BCHUSDT"]
last_signal = None

def get_data(symbol, tf):
    url = f"https://api.binance.com/api/v3/klines?symbol={symbol}&interval={tf}&limit=100"
    data = requests.get(url).json()

    df = pd.DataFrame(data, columns=[
        "time","o","h","l","c","v","ct","qv","n","tbb","tbq","ig"
    ])
    df["c"] = df["c"].astype(float)
    df["v"] = df["v"].astype(float)
    return df

def get_score(df):
    df["ema9"] = df["c"].ewm(span=9).mean()
    df["ema21"] = df["c"].ewm(span=21).mean()

    delta = df["c"].diff()
    gain = (delta.where(delta > 0, 0)).rolling(14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
    rs = gain / loss
    df["rsi"] = 100 - (100 / (1 + rs))

    df["vol_avg"] = df["v"].rolling(20).mean()
    last = df.iloc[-1]

    score = 0

    if last["ema9"] > last["ema21"]:
        score += 30
    elif last["ema9"] < last["ema21"]:
        score -= 30

    if last["rsi"] > 60:
        score += 25
    elif last["rsi"] < 40:
        score -= 25

    if last["v"] > last["vol_avg"]:
        score += 20

    return score

def get_signal(pair):
    df1 = get_data(pair, "1m")
    df5 = get_data(pair, "5m")

    s1 = get_score(df1)
    s5 = get_score(df5)

    avg = (s1 + s5) / 2

    if avg > 60:
        return "BUY", avg
    elif avg < -60:
        return "SELL", avg
    return "NONE", avg

def check_market():
    global last_signal

    buy = 0
    sell = 0
    total = 0

    for p in PAIRS:
        sig, score = get_signal(p)
        total += score

        if sig == "BUY":
            buy += 1
        elif sig == "SELL":
            sell += 1

    avg_score = total / len(PAIRS)

    if buy >= 4 and avg_score > 65:
        current = "BUY"
    elif sell >= 4 and avg_score < -65:
        current = "SELL"
    else:
        current = "NEUTRAL"

    if current == last_signal:
        return None

    last_signal = current
    return current, avg_score

def get_winrate():
    try:
        with open("trades.csv") as f:
            rows = list(csv.reader(f))
            wins = sum(1 for r in rows if r[1]=="win")
            return round((wins/len(rows))*100,2)
    except:
        return 0

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Bot Started ✅ Running...")

    while True:
        signal = check_market()

        if signal:
            direction, conf = signal
            winrate = get_winrate()

            msg = f"""
🔥 {direction}
📊 Confidence: {round(conf,1)}%
📈 Winrate: {winrate}%
"""
            await update.message.reply_text(msg)

        await asyncio.sleep(60)

app = ApplicationBuilder().token(BOT_TOKEN).build()
app.add_handler(CommandHandler("start", start))

print("Bot Running...")
app.run_polling()
