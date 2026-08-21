import json
import time
from pathlib import Path
import requests


def fetch_api_with_retry(
    url: str, max_retries: int = 3, delay_seconds: int = 2
) -> list | dict:
    """Calls a public API endpoint with retry handling on network drops or server errors."""
    for attempt in range(1, max_retries + 1):
        try:
            print(f"[INFO] Attempt {attempt}/{max_retries}: Fetching {url}...")

            # 1. Send HTTP GET request with a 10-second timeout
            response = requests.get(url, timeout=10)

            # 2. Check HTTP status code (raises HTTPError for 4xx or 5xx)
            response.raise_for_status()

            # 3. Parse JSON response into a Python dict/list
            data = response.json()
            print("[SUCCESS] Data fetched successfully.")
            return data

        except (
            requests.exceptions.ConnectionError,
            requests.exceptions.Timeout,
            requests.exceptions.HTTPError,
        ) as err:
            print(f"[WARNING] Attempt {attempt} failed: {err}")

            if attempt == max_retries:
                print("[ERROR] All retry attempts failed.")
                raise

            sleep_time = delay_seconds * attempt
            print(f"[INFO] Retrying in {sleep_time} seconds...")
            time.sleep(sleep_time)


def write_to_json(data: list | dict, file_path: str) -> None:
    """Saves a Python dictionary/list to a formatted JSON file."""
    path = Path(file_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    with open(path, mode="w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)

    print(f"[SUCCESS] JSON file written to {path.resolve()}")


if __name__ == "__main__":
    TARGET_URL = "https://jsonplaceholder.typicode.com/posts"
    OUTPUT_FILE = "data/raw_posts.json"

    try:
        data = fetch_api_with_retry(TARGET_URL)
        write_to_json(data, OUTPUT_FILE)
    except Exception as e:
        print(f"[FATAL] Pipeline stopped: {e}")