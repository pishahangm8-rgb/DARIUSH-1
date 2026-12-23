import json
import math
import urllib.request
import urllib.error
from datetime import datetime, timezone

API_URL = "https://apiv2.nobitex.ir/market/stats"
MAX_MARKETS = 15
TIMEOUT = 20


def get_number(value):
    try:
        number = float(value)
        if math.isfinite(number):
            return number
        return None
    except (TypeError, ValueError):
        return None


def scan_markets():
    print("=" * 45)
    print("DARIUSH-I MARKET SCANNER")
    print("=" * 45)
    print("Time:", datetime.now(timezone.utc).isoformat())

    request = urllib.request.Request(
        API_URL,
        headers={"User-Agent": "DARIUSH-I/1.0"}
    )

    try:
        with urllib.request.urlopen(
            request, timeout=TIMEOUT
        ) as response:
            data = json.loads(
                response.read().decode("utf-8")
            )

            print("Connection: SUCCESS")
            print("HTTP Status:", response.status)

        if data.get("status") != "ok":
            print("API ERROR:", data.get("message", "Unknown"))
            return

        stats = data.get("stats", {})

        if not isinstance(stats, dict):
            print("INVALID MARKET DATA")
            return

        results = []

        for symbol, item in stats.items():

            if not isinstance(item, dict):
                continue

            parts = symbol.lower().split("-")

            if len(parts) != 2:
                continue

            base, quote = parts

            if quote not in ("rls", "usdt"):
                continue

            if item.get("isClosed") is True:
                continue

            last = get_number(item.get("latest"))
            buy = get_number(item.get("bestBuy"))
            sell = get_number(item.get("bestSell"))
            volume = get_number(item.get("volumeDst"))

            if not all(
                value is not None and value > 0
                for value in (last, buy, sell, volume)
            ):
                continue

            if sell < buy:
                continue

            spread = ((sell - buy) / last) * 100

            change = get_number(item.get("dayChange"))
            if change is None:
                change = 0.0

            display_symbol = (
                base.upper()
                + ("IRT" if quote == "rls" else "USDT")
            )

            results.append({
                "symbol": display_symbol,
                "last": last,
                "buy": buy,
                "sell": sell,
                "volume": volume,
                "change": change,
                "spread": spread
            })

        results.sort(
            key=lambda x: x["volume"],
            reverse=True
        )

        print("Valid markets:", len(results))
        print("Selected:", min(len(results), MAX_MARKETS))
        print("-" * 45)

        if not results:
            print("NO VALID MARKETS FOUND")
            return

        for index, market in enumerate(
            results[:MAX_MARKETS], 1
        ):
            print(f"{index}. {market['symbol']}")
            print("   Price:", market["last"])
            print("   Buy:", market["buy"])
            print("   Sell:", market["sell"])
            print("   Volume:", market["volume"])
            print("   Day Change:", market["change"])
            print("   Spread %:", round(market["spread"], 4))

        print("-" * 45)
        print("SCAN COMPLETED")
        print("NO REAL TRADES WERE EXECUTED.")

    except urllib.error.HTTPError as error:
        print("HTTP ERROR:", error.code)
        print(error.read().decode("utf-8")[:500])

    except Exception as error:
        print("SYSTEM ERROR:", str(error))


if __name__ == "__main__":
    scan_markets()
def test_candles():
    print("\n" + "=" * 45)
    print("DARIUSH-I CANDLE DATA TEST")
    print("=" * 45)

    symbol = "BTCIRT"
    intervals = {
        "1": 60,
        "5": 300,
        "15": 900,
        "60": 3600
    }

    now = int(datetime.now(timezone.utc).timestamp())

    for resolution, seconds in intervals.items():
        try:
            url = (
                "https://apiv2.nobitex.ir/market/udf/history"
                f"?symbol={symbol}"
                f"&resolution={resolution}"
                f"&to={now}"
                "&countback=30"
            )

            request = urllib.request.Request(
                url,
                headers={"User-Agent": "DARIUSH-I/1.0"}
            )

            with urllib.request.urlopen(
                request, timeout=TIMEOUT
            ) as response:
                data = json.loads(
                    response.read().decode("utf-8")
                )

            if data.get("s") != "ok":
                print(f"{resolution} MIN: NO DATA")
                continue

            times = data.get("t", [])
            opens = data.get("o", [])
            highs = data.get("h", [])
            lows = data.get("l", [])
            closes = data.get("c", [])
            volumes = data.get("v", [])

            lengths = [
                len(times), len(opens), len(highs),
                len(lows), len(closes), len(volumes)
            ]

            if not lengths[0] or len(set(lengths)) != 1:
                print(f"{resolution} MIN: INVALID DATA")
                continue

            closed = [
                i for i, t in enumerate(times)
                if t + seconds <= now
            ]

            if not closed:
                print(f"{resolution} MIN: NO CLOSED CANDLE")
                continue

            i = closed[-1]

            print(f"\nTIMEFRAME: {resolution} MIN")
            print("Symbol:", symbol)
            print("Candles received:", len(times))
            print("Last closed candle:")
            print("Time:", datetime.fromtimestamp(
                times[i], timezone.utc
            ).isoformat())
            print("Open:", opens[i])
            print("High:", highs[i])
            print("Low:", lows[i])
            print("Close:", closes[i])
            print("Volume:", volumes[i])
            print("STATUS: SUCCESS")

        except Exception as error:
            print(f"{resolution} MIN ERROR:", str(error))

    print("\nCANDLE TEST COMPLETED")
    print("NO REAL TRADES WERE EXECUTED.")


if __name__ == "__main__":
    test_candles()
