import json
import math
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone

BASE = "https://apiv2.nobitex.ir"
STATS_URL = BASE + "/market/stats"
OHLC_URL = BASE + "/market/udf/history"

WATCHLIST = [
    "ZECIRT", "BTCIRT", "USDTIRT", "ETHIRT", "HOMEIRT",
    "DOGEIRT", "TRXIRT", "BANKIRT", "XRPIRT", "STKIRT",
    "SOLIRT", "XAUTIRT", "ZILIRT", "GRAMIRT", "MEMEIRT"
]

TIMEFRAMES = {
    "1m": ("1", 60),
    "5m": ("5", 300),
    "15m": ("15", 900),
    "60m": ("60", 3600)
}

MAX_CANDLES = 120
TIMEOUT = 20
REQUEST_INTERVAL = 1.05
MIN_SIGNAL_SCORE = 80
last_request = 0.0


def log(message=""):
    print(message, flush=True)


def number(value):
    try:
        result = float(value)
        return result if math.isfinite(result) else None
    except (TypeError, ValueError):
        return None


def api_get(url, params=None):
    if params:
        url += "?" + urllib.parse.urlencode(params)

    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "DARIUSH-I/2.0",
            "Accept": "application/json"
        }
    )

    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        if response.status != 200:
            raise RuntimeError("HTTP " + str(response.status))
        return json.loads(response.read().decode("utf-8"))


def fetch_market_stats():
    data = api_get(STATS_URL)

    if data.get("status") != "ok":
        raise RuntimeError("Market stats API error")

    stats = data.get("stats", {})

    if not isinstance(stats, dict):
        raise RuntimeError("Invalid market stats")

    return stats


def fetch_candles(symbol, timeframe):
    global last_request

    resolution, seconds = TIMEFRAMES[timeframe]

    wait = REQUEST_INTERVAL - (time.monotonic() - last_request)

    if last_request and wait > 0:
        time.sleep(wait)

    last_request = time.monotonic()
    now = int(time.time())

    data = api_get(
        OHLC_URL,
        {
            "symbol": symbol,
            "resolution": resolution,
            "to": now,
            "countback": MAX_CANDLES
        }
    )

    if data.get("s") != "ok":
        raise RuntimeError(
            str(data.get("errmsg", data.get("s", "OHLC error")))
        )

    fields = [
        data.get(key, [])
        for key in ("t", "o", "h", "l", "c", "v")
    ]

    if any(not isinstance(values, list) for values in fields):
        raise RuntimeError("Invalid OHLC arrays")

    length = min(len(values) for values in fields)
    candles = []

    for i in range(length):
        values = [number(field[i]) for field in fields]

        if any(value is None for value in values):
            continue

        timestamp, opened, high, low, close, volume = values

        if timestamp + seconds > now:
            continue

        if min(opened, high, low, close) <= 0:
            continue

        if volume < 0 or high < low:
            continue

        candles.append({
            "time": int(timestamp),
            "open": opened,
            "high": high,
            "low": low,
            "close": close,
            "volume": volume
        })

    unique = {c["time"]: c for c in candles}

    candles = [
        unique[key] for key in sorted(unique)
    ]

    if len(candles) < 55:
        raise RuntimeError(
            "Not enough closed candles: " + str(len(candles))
        )

    return candles


def ema(values, period):
    if len(values) < period:
        return None

    alpha = 2.0 / (period + 1.0)

    result = sum(values[:period]) / period

    for value in values[period:]:
        result = alpha * value + (1 - alpha) * result

    return result


def rsi(values, period=14):
    if len(values) <= period:
        return None

    changes = [
        values[i] - values[i - 1]
        for i in range(1, len(values))
    ]

    gains = [max(x, 0) for x in changes]
    losses = [max(-x, 0) for x in changes]

    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period

    for i in range(period, len(gains)):
        avg_gain = (
            avg_gain * (period - 1) + gains[i]
        ) / period

        avg_loss = (
            avg_loss * (period - 1) + losses[i]
        ) / period

    if avg_loss == 0:
        return 100.0 if avg_gain > 0 else 50.0

    strength = avg_gain / avg_loss

    return 100 - (100 / (1 + strength))


def atr(candles, period=14):
    if len(candles) <= period:
        return None

    ranges = []

    for i in range(1, len(candles)):
        current = candles[i]
        previous_close = candles[i - 1]["close"]

        ranges.append(max(
            current["high"] - current["low"],
            abs(current["high"] - previous_close),
            abs(current["low"] - previous_close)
        ))

    return (
        sum(ranges[-period:]) / period
        if len(ranges) >= period else None
    )


def analyze_timeframe(candles):
    closes = [c["close"] for c in candles]
    volumes = [c["volume"] for c in candles]

    fast = ema(closes, 20)
    slow = ema(closes, 50)
    current_rsi = rsi(closes, 14)

    average_volume = sum(volumes[-21:-1]) / 20

    volume_ratio = (
        volumes[-1] / average_volume
        if average_volume > 0 else 0
    )

    direction = "NEUTRAL"

    if fast is not None and slow is not None:

        if closes[-1] > fast and fast > slow:
            direction = "LONG"

        elif closes[-1] < fast and fast < slow:
            direction = "SHORT"

    return {
        "direction": direction,
        "close": closes[-1],
        "rsi": current_rsi,
        "volume_ratio": volume_ratio
    }


def calculate_signal(analyses, candles_15m):
    weights = {
        "60m": 30,
        "15m": 30,
        "5m": 20,
        "1m": 10
    }

    long_score = 0
    short_score = 0

    for timeframe, weight in weights.items():

        direction = analyses[timeframe]["direction"]

        if direction == "LONG":
            long_score += weight

        elif direction == "SHORT":
            short_score += weight

    volume_ratio = analyses["5m"]["volume_ratio"]

    if volume_ratio >= 1.0:

        if long_score > short_score:
            long_score += 10

        elif short_score > long_score:
            short_score += 10

    direction = (
        "LONG" if long_score > short_score else "SHORT"
    )

    score = max(long_score, short_score)

    required = ("60m", "15m", "5m")

    if not all(
        analyses[tf]["direction"] == direction
        for tf in required
    ):
        return None, "Higher timeframe conflict"

    if score < MIN_SIGNAL_SCORE:
        return None, "Score below threshold"

    rsi_5m = analyses["5m"]["rsi"]
    rsi_1m = analyses["1m"]["rsi"]

    if rsi_5m is None or rsi_1m is None:
        return None, "RSI unavailable"

    if direction == "LONG":

        if not (50 <= rsi_5m <= 68 and 40 <= rsi_1m <= 75):
            return None, "RSI filter not met"

    else:

        if not (32 <= rsi_5m <= 50 and 25 <= rsi_1m <= 60):
            return None, "RSI filter not met"

    if volume_ratio < 1.0:
        return None, "Volume confirmation missing"

    risk_unit = atr(candles_15m, 14)
    entry = analyses["5m"]["close"]

    if risk_unit is None or risk_unit <= 0 or entry <= 0:
        return None, "ATR or entry unavailable"

    risk = 1.5 * risk_unit

    if direction == "LONG":

        stop = entry - risk
        target_1 = entry + 1.5 * risk
        target_2 = entry + 2.0 * risk

    else:

        stop = entry + risk
        target_1 = entry - 1.5 * risk
        target_2 = entry - 2.0 * risk

    if min(stop, target_1, target_2) <= 0:
        return None, "Invalid risk levels"

    return {
        "direction": direction,
        "score": score,
        "entry": entry,
        "stop": stop,
        "target_1": target_1,
        "target_2": target_2,
        "rsi_5m": rsi_5m,
        "rsi_1m": rsi_1m,
        "volume_ratio": volume_ratio
    }, "Signal rules passed"


def format_price(value):
    if value >= 1000:
        return f"{value:,.0f}"

    return f"{value:.8f}".rstrip("0").rstrip(".")


def analyze_market(symbol, market_data):
    log("\n" + "=" * 44)
    log("MARKET: " + symbol)

    latest = number(market_data.get("latest"))
    buy = number(market_data.get("bestBuy"))
    sell = number(market_data.get("bestSell"))

    if latest is None or latest <= 0:
        log("NO SIGNAL: Invalid market price")
        return

    if buy is not None and sell is not None and sell >= buy:

        spread = ((sell - buy) / latest) * 100

        log("Spread: " + f"{spread:.4f}%")

        if spread > 1.0:
            log("NO SIGNAL: Spread above 1%")
            return

    analyses = {}
    candle_sets = {}

    for timeframe in TIMEFRAMES:

        try:
            candles = fetch_candles(symbol, timeframe)

            candle_sets[timeframe] = candles

            analyses[timeframe] = analyze_timeframe(candles)

            item = analyses[timeframe]

            log(
                timeframe + ": " + item["direction"]
                + " | RSI " + f"{item['rsi']:.1f}"
                + " | Candles " + str(len(candles))
            )

        except Exception as error:

            log(timeframe + " DATA ERROR: " + str(error))
            log("NO SIGNAL: Incomplete candle data")
            return

    signal, reason = calculate_signal(
        analyses,
        candle_sets["15m"]
    )

    if signal is None:

        log("RESULT: NO SIGNAL")
        log("Reason: " + reason)
        return

    log("*** DARIUSH-I EXPERIMENTAL SIGNAL ***")
    log("Direction: " + signal["direction"])
    log("Quality score: " + str(signal["score"]) + "/100")
    log("Reference entry: " + format_price(signal["entry"]))
    log("Suggested stop: " + format_price(signal["stop"]))
    log("Target 1: " + format_price(signal["target_1"]))
    log("Target 2: " + format_price(signal["target_2"]))
    log("5m volume ratio: " + f"{signal['volume_ratio']:.2f}x")
    log("TEST OUTPUT ONLY - NOT A GUARANTEED TRADE")


def main():
    log("=" * 44)
    log("DARIUSH-I MULTI-TIMEFRAME ANALYZER")
    log("UTC: " + datetime.now(timezone.utc).isoformat())
    log("Fixed watchlist: " + str(len(WATCHLIST)))
    log("REAL TRADES: DISABLED")
    log("=" * 44)

    try:

        stats = fetch_market_stats()

        log("Nobitex connection: SUCCESS")
        log("Markets returned: " + str(len(stats)))

    except Exception as error:

        log("FATAL MARKET STATS ERROR: " + str(error))
        return

    available = []

    for symbol in WATCHLIST:

        stats_symbol = symbol.lower()[:-3] + "-rls"
        item = stats.get(stats_symbol)
        if not isinstance(item, dict):
            log("WATCHLIST MARKET NOT AVAILABLE: " + symbol)
            continue

        if item.get("isClosed") is True:
            log("MARKET CLOSED: " + symbol)
            continue

        available.append((symbol, item))

    log("Available watchlist markets: " + str(len(available)))
    log("Maximum OHLC requests: " + str(
        len(available) * len(TIMEFRAMES)
    ))
    log("Rate control: one request every 1.05 seconds")

    if not available:
        log("NO WATCHLIST MARKETS AVAILABLE")
        return

    for symbol, market_data in available:

        try:
            analyze_market(symbol, market_data)

        except Exception as error:

            log("UNEXPECTED ERROR " + symbol + ": " + str(error))

    log("\n" + "=" * 44)
    log("DARIUSH-I ANALYSIS COMPLETED")
    log("NO REAL TRADES WERE EXECUTED.")
    log("Signals are experimental; backtesting is required.")
    log("=" * 44)


if __name__ == "__main__":
    main()
