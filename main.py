
import json
import urllib.request
import urllib.error
from datetime import datetime, timezone

API_URL = "https://apiv2.nobitex.ir/v3/orderbook/all"

def check_nobitex():
    print("=" * 45)
    print("DARIUSH I - SYSTEM CHECK")
    print("=" * 45)
    print("Time:", datetime.now(timezone.utc).isoformat())

    request = urllib.request.Request(
        API_URL,
        headers={"User-Agent": "DARIUSH-I/1.0"}
    )

    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            data = json.loads(response.read().decode("utf-8"))

            print("Connection: SUCCESS")
            print("HTTP Status:", response.status)
            print("Response type:", type(data).__name__)

            if isinstance(data, dict):
                print("Response keys:", list(data.keys())[:15])
            elif isinstance(data, list):
                print("Market count:", len(data))

            print("Data received successfully.")

    except urllib.error.HTTPError as error:
        print("HTTP ERROR:", error.code)
        print(error.read().decode("utf-8")[:500])

    except Exception as error:
        print("CONNECTION FAILED:", str(error))

    print("=" * 45)
    print("No real trades were executed.")

if __name__ == "__main__":
    check_nobitex()
